"""Checkpointed full-pack (9,435 predicates) Jev multi-label SUMO Merge.kif indexer."""

from __future__ import annotations

import argparse
import collections
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib.jev_sumo_router import (
    OpenRouterJevClient,
    PredicateSumoMappingV1,
    SumoMergeHierarchy,
    map_predicate_to_sumo,
)
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2


def _record_error(state: dict[str, object], propbank_id: str, exc: Exception) -> None:
    state["errors"] = int(state["errors"]) + 1
    if "status=402" in str(exc):
        if not state.get("credits_exhausted"):
            print(f"STOPPING: OpenRouter credits exhausted (HTTP 402) on {propbank_id}: {exc}", flush=True)
        state["credits_exhausted"] = True
    elif int(state["errors"]) <= 10:
        print(f"ERROR on {propbank_id}: {exc}", flush=True)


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
        default=Path("out/jev_sumo_full/predicate_sumo_map_full.jsonl"),
    )
    parser.add_argument("--max-workers", type=int, default=24)
    parser.add_argument("--max-total-cost", type=float, default=2.50)
    parser.add_argument("--progress-every", type=int, default=500)
    args = parser.parse_args(argv)

    args.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    hier = SumoMergeHierarchy.load(args.sumo_db)
    client = OpenRouterJevClient()

    existing: dict[str, PredicateSumoMappingV1] = {}
    if args.checkpoint_path.is_file():
        for line in args.checkpoint_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = PredicateSumoMappingV1.model_validate_json(line)
                existing[item.propbank_id] = item

    todo = [p for p in lc.predicates if p.propbank_id not in existing]
    total = len(lc.predicates)
    lock = threading.Lock()
    state = {
        "done": len(existing),
        "spend": sum(m.cost_usd for m in existing.values()),
        "errors": 0,
        "budget_hit": False,
    }
    t0 = time.perf_counter()
    print(
        f"Starting full SUMO Merge.kif Jev indexing: {len(existing)}/{total} already done, "
        f"{len(todo)} remaining (workers={args.max_workers}, cap=${args.max_total_cost:.2f})",
        flush=True,
    )

    def _run_one(pred: PredicateRecordV2) -> PredicateSumoMappingV1 | None:
        with lock:
            if state["spend"] >= args.max_total_cost:
                state["budget_hit"] = True
                return None
            if state.get("credits_exhausted"):
                return None
        try:
            res = map_predicate_to_sumo(pred, hier, client)
        except Exception as exc:
            with lock:
                _record_error(state, pred.propbank_id, exc)
            return None
        with lock:
            existing[res.propbank_id] = res
            state["done"] += 1
            state["spend"] += res.cost_usd
            with args.checkpoint_path.open("a", encoding="utf-8") as fh:
                fh.write(res.model_dump_json() + "\n")
            if args.progress_every and state["done"] % args.progress_every == 0:
                elapsed = time.perf_counter() - t0
                rate = (state["done"] - (total - len(todo))) / max(0.1, elapsed)
                eta_s = (total - state["done"]) / max(0.1, rate)
                print(
                    f"[{state['done']}/{total}] spend=${state['spend']:.4f} | "
                    f"rate={rate:.1f}/s | eta={eta_s:.0f}s | errors={state['errors']}",
                    flush=True,
                )
        return res

    if todo:
        with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
            futs = [pool.submit(_run_one, p) for p in todo]
            for fut in as_completed(futs):
                fut.result()

    elapsed = time.perf_counter() - t0
    kind_counts = collections.Counter(m.top_kind for m in existing.values() if m.top_kind)
    cls_counts = collections.Counter(c for m in existing.values() for c in m.sumo_classes)
    mapped = sum(bool(m.sumo_classes) for m in existing.values())
    summary = {
        "total_predicates": total,
        "completed_predicates": len(existing),
        "mapped_predicates": mapped,
        "unmapped_predicates": len(existing) - mapped,
        # Native links can survive a model abstention.
        "model_abstentions": sum(not m.paths for m in existing.values()),
        "errors": state["errors"],
        "budget_hit": state["budget_hit"],
        "total_cost_usd": round(state["spend"], 6),
        "elapsed_s": round(elapsed, 2),
        "top_kind_counts": dict(kind_counts),
        "unique_sumo_classes_used": len(cls_counts),
        "top_20_sumo_classes": cls_counts.most_common(20),
    }
    summary_path = args.checkpoint_path.parent / "index_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if len(existing) == total and not state["budget_hit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
