"""Align PropBank roles to FrameNet Frame Elements on verified 0.4.0 links via Jev.

Uses `OpenRouterJevClient.choose_many()` so all roles of a predicate (`ARG0`, `ARG1`, ...)
are aligned to the target FrameNet frame's elements in ONE single Jev call per link.
Covers both gap-filled and native verified links that lack a `role_map`.
Checkpointed to JSONL so runs resume cleanly with zero wasted spend.
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib.jev_sumo_router import OpenRouterJevClient
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2


def _collect_frame_elements(pack_dir: Path, sumo_db: Path) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    edges = [
        json.loads(l)
        for l in (pack_dir / "hierarchy_edges.jsonl").read_text("utf-8").splitlines()
        if l.strip()
    ]
    links = [
        json.loads(l)
        for l in (pack_dir / "external_links.jsonl").read_text("utf-8").splitlines()
        if l.strip()
    ]
    roles = [
        json.loads(l)
        for l in (pack_dir / "roles.jsonl").read_text("utf-8").splitlines()
        if l.strip()
    ]
    fes: dict[str, set[str]] = collections.defaultdict(set)
    for e in edges:
        for sub_fe, sup_fe in (e.get("role_transforms") or {}).items():
            fes[e["sub_frame"]].add(sub_fe)
            fes[e["super_frame"]].add(sup_fe)
    for l in links:
        if l["resource"] == "framenet":
            for fe in (l.get("role_map") or {}).keys():
                fes[l["target_id"]].add(fe)
    for r in roles:
        for fr in r.get("framenet_roles") or ():
            if ":" in fr:
                fn, fe = fr.split(":", 1)
                fes[fn].add(fe)

    # Normalize case duplicates per frame (prefer Title_case if present)
    norm_fes: dict[str, tuple[str, ...]] = {}
    for fn, raw_set in fes.items():
        by_lower: dict[str, str] = {}
        for fe in sorted(raw_set):
            key = fe.lower()
            if key not in by_lower or (fe[0].isupper() and not by_lower[key][0].isupper()):
                by_lower[key] = fe
        norm_fes[fn] = tuple(sorted(by_lower.values()))

    con = sqlite3.connect(sumo_db)
    cur = con.cursor()
    frame_defs = {
        str(r[0]): " ".join(str(r[1] or "").split())[:320]
        for r in cur.execute("SELECT id, description FROM frames").fetchall()
    }
    con.close()
    return norm_fes, frame_defs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.4.0",
    )
    parser.add_argument("--sumo-db", type=Path, default=_REPO_ROOT / "data" / "sumo_plus.db")
    parser.add_argument(
        "--checkpoint-path",
        type=Path,
        default=Path("out/jev_role_maps/gap_role_maps.jsonl"),
    )
    parser.add_argument("--min-prob", type=float, default=0.55)
    parser.add_argument("--max-workers", type=int, default=48)
    parser.add_argument("--max-total-cost", type=float, default=1.00)
    parser.add_argument("--progress-every", type=int, default=500)
    parser.add_argument(
        "--gap-fill-only",
        action="store_true",
        help="Only align multi_model_gap_fill links (default aligns all verified links missing role_map).",
    )
    args = parser.parse_args(argv)

    args.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    frame_fes, frame_defs = _collect_frame_elements(args.pack_dir, args.sumo_db)
    client = OpenRouterJevClient()

    existing: dict[tuple[str, str], dict[str, object]] = {}
    if args.checkpoint_path.is_file():
        for line in args.checkpoint_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[(row["predicate_id"], row["frame_name"])] = row

    jobs: list[tuple[PredicateRecordV2, str]] = []
    skipped_no_fe = 0
    skipped_no_roles = 0
    for pred in lc.predicates:
        for link in pred.verified_framenet_links():
            if link.role_map:
                continue
            if args.gap_fill_only and link.source_detail != "multi_model_gap_fill":
                continue
            if (pred.predicate_id, link.target_id) in existing:
                continue
            if not pred.roles:
                skipped_no_roles += 1
                continue
            if not frame_fes.get(link.target_id):
                skipped_no_fe += 1
                continue
            jobs.append((pred, link.target_id))

    total_target = len(existing) + len(jobs)
    lock = threading.Lock()
    state = {
        "done": len(existing),
        "spend": sum(float(r.get("cost_usd", 0.0)) for r in existing.values()),
        "errors": 0,
        "budget_hit": False,
    }
    t0 = time.perf_counter()
    print(
        f"Aligning gap-fill FrameNet role_maps via Jev: {len(existing)}/{total_target} done, "
        f"{len(jobs)} remaining (skipped_no_fe={skipped_no_fe}, skipped_no_roles={skipped_no_roles})",
        flush=True,
    )

    def _align_one(pred: PredicateRecordV2, frame_name: str) -> dict[str, object] | None:
        with lock:
            if state["spend"] >= args.max_total_cost:
                state["budget_hit"] = True
                return None
        fes = frame_fes[frame_name][:240]
        fdef = frame_defs.get(frame_name, "")
        roles_block = "\n".join(
            f"- {r.arg_position} ({r.local_name}): {r.description}" for r in pred.roles
        )
        state_text = (
            f"PropBank predicate: {pred.propbank_id} ({pred.name})\n"
            f"PropBank roles:\n{roles_block}\n\n"
            f"Target FrameNet frame: {frame_name}\n"
            f"Frame definition: {fdef}\n"
            f"Available Frame Elements: {', '.join(fes)}"
        )
        criteria = {fe: f"Frame Element '{fe}' of frame {frame_name}" for fe in fes}
        criteria["NONE"] = "No Frame Element in this frame accurately matches this PropBank role."

        questions = {
            f"r_{i}": (
                f"Which FrameNet Frame Element of '{frame_name}' aligns with PropBank role "
                f"{r.arg_position} ('{r.description}') of {pred.propbank_id}? Choose NONE if none matches.",
                criteria,
            )
            for i, r in enumerate(pred.roles)
        }
        try:
            answers, cost_usd, _lat = client.choose_many(state=state_text, questions=questions)
        except Exception as exc:
            with lock:
                state["errors"] += 1
                if state["errors"] <= 10:
                    print(f"ERROR on {pred.propbank_id}->{frame_name}: {exc}", flush=True)
            return None

        role_map: dict[str, str] = {}
        role_probs: dict[str, float] = {}
        for i, r in enumerate(pred.roles):
            ans = answers[f"r_{i}"]
            chosen_fe = ans.choice
            prob = float(ans.probabilities.get(chosen_fe, 0.0))
            if chosen_fe != "NONE" and prob >= args.min_prob:
                # Store fn_fe -> local_name (matching 0.4.0 ExternalLinkV2 convention)
                if chosen_fe not in role_map or prob > role_probs.get(chosen_fe, 0.0):
                    role_map[chosen_fe] = r.local_name
                    role_probs[chosen_fe] = round(prob, 4)

        record = {
            "predicate_id": pred.predicate_id,
            "propbank_id": pred.propbank_id,
            "frame_name": frame_name,
            "role_map": role_map,
            "role_probs": role_probs,
            "total_roles": len(pred.roles),
            "mapped_roles": len(role_map),
            "cost_usd": round(cost_usd, 6),
        }
        with lock:
            existing[(pred.predicate_id, frame_name)] = record
            state["done"] += 1
            state["spend"] += cost_usd
            with args.checkpoint_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, sort_keys=True) + "\n")
            if args.progress_every and state["done"] % args.progress_every == 0:
                elapsed = time.perf_counter() - t0
                rate = (state["done"] - (total_target - len(jobs))) / max(0.1, elapsed)
                print(
                    f"[{state['done']}/{total_target}] spend=${state['spend']:.4f} | rate={rate:.1f}/s | errors={state['errors']}",
                    flush=True,
                )
        return record

    if jobs:
        with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
            futs = [pool.submit(_align_one, pred, fn) for pred, fn in jobs]
            for fut in as_completed(futs):
                fut.result()

    non_empty = sum(1 for r in existing.values() if r["role_map"])
    total_role_pairs = sum(int(r["mapped_roles"]) for r in existing.values())
    summary = {
        "processed_links": len(existing),
        "links_with_non_empty_role_map": non_empty,
        "total_role_alignments": total_role_pairs,
        "skipped_no_fe": skipped_no_fe,
        "skipped_no_roles": skipped_no_roles,
        "errors": state["errors"],
        "budget_hit": state["budget_hit"],
        "total_cost_usd": round(state["spend"], 6),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (args.checkpoint_path.parent / "role_map_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if state["errors"] == 0 and not state["budget_hit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
