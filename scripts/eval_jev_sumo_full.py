"""Evaluate the full-scale (9,435-predicate + 35-state) Jev-only SUMO Merge.kif router.

Runs two benchmarks over the full 0.4.0 pack with zero keyword lookup and zero embeddings:
1. 24-sentence idiom / state / nominalization routing accuracy (top-1, top-3, shortlist recall).
2. Full 66-pair canonicalization key (exact_propbank, shared_framenet, hierarchy_rollup
   with max_target_fanout=100), comparing:
   - `jev_top1`: Jev-only SUMO top-down selected predicate (no LLM predicate override)
   - `jev_shortlist_extract`: Jev SUMO top-8 candidate shortlist -> structured role/scope extraction
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.jev_sumo_router import (
    JevSumoRouter,
    OpenRouterJevClient,
    PredicateSumoMappingV1,
    SumoMergeHierarchy,
    SumoRouteResultV1,
    format_predicate_card,
    load_openrouter_api_key,
)
from linguistic_core.v2_query import LinguisticCoreV2

_OUT_OF_SCOPE_COREF = frozenset({"D07", "D08"})
_KEY_CONTESTED_IDS = frozenset({"A11", "C13"})
_SYMMETRIC_ROLESETS = frozenset({"merge.01", "meet.01", "marry.01", "agree.01"})

BENCHMARK_24: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("I01", "idiom", "Acme let Jane go.", ("fire.02", "dismiss.01", "terminate.01")),
    ("I02", "idiom", "The CEO stepped down from Acme.", ("resign.01", "quit.01")),
    ("I03", "idiom", "Acme took over Beta.", ("acquire.01", "buy.01", "purchase.01", "manage.01", "take_over.12", "take.12")),
    ("I04", "idiom", "Acme filed a lawsuit against Beta.", ("litigate.01", "lawsuit.04")),
    ("I05", "idiom", "Acme brought Jane on board.", ("hire.01", "employ.01", "recruit.01", "onboard.01")),
    ("I06", "idiom", "Acme called off the merger.", ("cancel.01", "abort.01", "terminate.01", "end.01", "stop.01", "call_off.06")),
    ("I07", "idiom", "Acme pulled the plug on Project X.", ("cancel.01", "terminate.01", "end.01", "stop.01", "discontinue.01", "abort.01")),
    ("I08", "idiom", "Acme put off the shareholder vote.", ("postpone.01", "delay.01", "defer.01")),
    ("I09", "idiom", "Acme cut ties with Beta.", ("sever.01", "terminate.01", "end.01", "disconnect.01")),
    ("I10", "idiom", "Acme shelled out $5M for Beta.", ("buy.01", "pay.01", "purchase.01", "spend.01")),
    ("I11", "idiom", "Beta went belly up in 2024.", ("bankrupt.01", "fail.01", "collapse.01", "fold.06")),
    ("I12", "idiom", "Acme gave Jane the ax.", ("fire.02", "dismiss.01", "terminate.01", "oust.01", "axe.01")),
    ("S01", "state", "Alice works for Acme.", ("lc.state:employer",)),
    ("S02", "state", "Acme is headquartered in Austin.", ("lc.state:headquarters_location",)),
    ("S03", "state", "Beta is owned by Acme.", ("lc.state:owned_by",)),
    ("S04", "state", "Alice is a citizen of Canada.", ("lc.state:country_of_citizenship",)),
    ("S05", "state", "Bob is the CEO of Acme.", ("lc.state:chief_executive_officer",)),
    ("S06", "state", "Alice was born in Chicago.", ("lc.state:place_of_birth",)),
    ("V01", "core", "Acme acquired Beta.", ("acquire.01", "obtain.01")),
    ("V02", "core", "Acme's acquisition of Beta.", ("acquire.01", "obtain.01")),
    ("V03", "core", "Beta was bought by Acme.", ("buy.01", "purchase.01")),
    ("V04", "core", "Gunmen murdered the diplomat.", ("murder.01", "kill.01")),
    ("V05", "core", "Revenue rose 8%.", ("rise.01", "increase.01")),
    ("V06", "core", "Acme agreed to acquire Beta.", ("agree.01", "undertake.01")),
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExtractedEventRolesV2(_Strict):
    propbank_id: str = Field(
        description="Selected PropBank roleset ID from the Jev SUMO shortlist, or 'NONE'."
    )
    actor: str = Field(description="Normalized lowercase primary actor/agent/subject, or ''.")
    target: str = Field(description="Normalized lowercase primary target/patient/object, or ''.")
    target_qualifier: str = Field(
        default="",
        description="Explicit partial/subset/asset qualifier ('30% stake', 'assets', 'stake'), or ''.",
    )
    time: str = Field(default="", description="Explicit year/month/date modifier, or ''.")
    price_or_amount: str = Field(
        default="", description="Explicit money/percentage/quantity modifier, or ''."
    )
    polarity: Literal["affirmed", "negated"]
    modality: Literal["actual", "agreed", "planned", "possible", "attempted", "required"]
    aspect: Literal["completed", "ongoing", "prospective"]


def _norm_ent(s: str) -> str:
    s = re.sub(r"\b(the|a|an|corp|corporation|inc|ltd|company)\b", " ", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _norm_mod(s: str) -> str:
    return re.sub(r"[^a-z0-9$%]+", " ", s.lower()).strip()


def _entities_match(a: ExtractedEventRolesV2, b: ExtractedEventRolesV2, pid_a: str, pid_b: str) -> bool:
    if _norm_mod(a.target_qualifier) != _norm_mod(b.target_qualifier):
        return False
    if _norm_mod(a.time) != _norm_mod(b.time):
        return False
    if _norm_mod(a.price_or_amount) != _norm_mod(b.price_or_amount):
        return False
    aa, at = _norm_ent(a.actor), _norm_ent(a.target)
    ba, bt = _norm_ent(b.actor), _norm_ent(b.target)
    if aa == ba and at == bt:
        return True
    if pid_a == pid_b and pid_a in _SYMMETRIC_ROLESETS:
        return aa == bt and at == ba
    return False


def _scope_matches(a: ExtractedEventRolesV2, b: ExtractedEventRolesV2) -> bool:
    return a.polarity == b.polarity and a.modality == b.modality and a.aspect == b.aspect


def _frame_closure(propbank_id: str, lc: LinguisticCoreV2, max_depth: int, fanout: int) -> set[str]:
    pred = lc.get_predicate(propbank_id)
    if pred is None:
        return set()
    frames = {l.target_id for l in pred.verified_framenet_links()}
    if max_depth > 0:
        for step in lc.roll_up(pred.predicate_id, max_depth=max_depth, max_target_fanout=fanout):
            frames.add(step.to_frame)
    return frames


def _score(preds: list[bool], golds: list[bool]) -> dict[str, float | int]:
    tp = sum(p and g for p, g in zip(preds, golds))
    fp = sum(p and not g for p, g in zip(preds, golds))
    fn = sum(not p and g for p, g in zip(preds, golds))
    tn = sum(not p and not g for p, g in zip(preds, golds))
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return {
        "tp": tp,
        "fp_over_collapse": fp,
        "fn_under_collapse": fn,
        "tn": tn,
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.4.0",
    )
    parser.add_argument("--sumo-db", type=Path, default=_REPO_ROOT / "data" / "sumo_plus.db")
    parser.add_argument(
        "--map-path",
        type=Path,
        default=Path("out/jev_sumo_full/predicate_sumo_map_full.jsonl"),
    )
    parser.add_argument(
        "--key-path",
        type=Path,
        default=_REPO_ROOT / "evaluation" / "_archive" / "canonicalization" / "canonicalization_key.jsonl",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("out/jev_sumo_full_eval"))
    parser.add_argument("--extract-model", default="openrouter/anthropic/claude-haiku-5.5")
    parser.add_argument("--max-target-fanout", type=int, default=100)
    parser.add_argument("--max-workers", type=int, default=12)
    parser.add_argument("--plan-id", default="linguistic-core-roadmap@14")
    parser.add_argument("--skip-66", action="store_true")
    args = parser.parse_args(argv)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    os.environ["OPENROUTER_API_KEY"] = load_openrouter_api_key()
    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    hier = SumoMergeHierarchy.load(args.sumo_db)
    mappings = tuple(
        PredicateSumoMappingV1.model_validate_json(line)
        for line in args.map_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    client = OpenRouterJevClient()
    router = JevSumoRouter(lc=lc, hierarchy=hier, mappings=mappings, client=client)

    # 1. Full-scale 24-sentence idiom/state/core benchmark
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        res_24 = list(pool.map(lambda item: router.route(item[2]), BENCHMARK_24))
    wall_24 = time.perf_counter() - t0

    by_group: dict[str, dict[str, int]] = {}
    rows_24 = []
    for (cid, group, sent, expected), res in zip(BENCHMARK_24, res_24):
        exp = set(expected)
        ranked = [k for k, _ in sorted(res.selected_probs.items(), key=lambda kv: -kv[1])]
        top1 = res.selected_id in exp
        top3 = any(k in exp for k in ranked[:3])
        top5 = any(k in exp for k in ranked[:5])
        in_cands = any(k in exp for k in res.candidate_ids)
        g = by_group.setdefault(group, {"n": 0, "top1": 0, "top3": 0, "top5": 0, "cand": 0})
        g["n"] += 1
        g["top1"] += int(top1)
        g["top3"] += int(top3)
        g["top5"] += int(top5)
        g["cand"] += int(in_cands)
        rows_24.append(
            {
                "id": cid,
                "group": group,
                "sentence": sent,
                "expected": list(expected),
                "top_kind": res.top_kind,
                "selected_id": res.selected_id,
                "top5": sorted(res.selected_probs.items(), key=lambda kv: -kv[1])[:5],
                "top1_hit": top1,
                "top3_hit": top3,
                "top5_hit": top5,
                "in_candidates": in_cands,
                "candidate_count": len(res.candidate_ids),
                "jev_calls": res.jev_calls,
                "latency_s": res.latency_s,
                "cost_usd": res.cost_usd,
                "sumo_paths": [" -> ".join(lf.path) for lf in res.winning_sumo_leaves[:2]],
            }
        )

    cost_24 = sum(r["cost_usd"] for r in rows_24)
    avg_calls_24 = sum(r["jev_calls"] for r in rows_24) / len(rows_24)
    avg_lat_24 = sum(r["latency_s"] for r in rows_24) / len(rows_24)
    print(
        f"=== Full-scale ({len(mappings)} preds) 24-sentence Jev-only SUMO benchmark ===\n"
        f"Wall={wall_24:.2f}s | avg_calls={avg_calls_24:.1f} | avg_lat={avg_lat_24:.2f}s | cost=${cost_24:.5f}",
        flush=True,
    )
    for grp, g in by_group.items():
        print(
            f"  {grp:6s}: top1={g['top1']}/{g['n']} | top3={g['top3']}/{g['n']} | "
            f"top5={g['top5']}/{g['n']} | in_pool={g['cand']}/{g['n']}",
            flush=True,
        )
    for r in rows_24:
        flag = "OK  " if r["top1_hit"] else ("TOP3" if r["top3_hit"] else ("TOP5" if r["top5_hit"] else "MISS"))
        print(
            f"  [{flag}] {r['id']} ({r['group']:5s}) {r['sentence']!r} -> {r['selected_id']} "
            f"(top3={[k for k, _ in r['top5'][:3]]}, calls={r['jev_calls']}, pool={r['candidate_count']})",
            flush=True,
        )

    summary_out: dict[str, object] = {
        "mapped_predicates": len(mappings),
        "benchmark_24": {
            "wall_s": round(wall_24, 2),
            "avg_calls": round(avg_calls_24, 2),
            "avg_latency_s": round(avg_lat_24, 2),
            "total_cost_usd": round(cost_24, 6),
            "by_group": by_group,
            "cases": rows_24,
        },
    }

    if not args.skip_66:
        import llm_client
        from llm_client import call_llm_structured

        pairs = [
            json.loads(l)
            for l in args.key_path.read_text(encoding="utf-8").splitlines()
            if l.strip()
        ]
        unique_sents = sorted({p["a"] for p in pairs} | {p["b"] for p in pairs})
        t1 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
            routed_list = list(pool.map(router.route, unique_sents))
        jev_66_wall = time.perf_counter() - t1
        routed_by_sent: dict[str, SumoRouteResultV1] = dict(zip(unique_sents, routed_list))
        jev_66_cost = sum(r.cost_usd for r in routed_list)
        jev_66_avg_calls = sum(r.jev_calls for r in routed_list) / len(routed_list)

        run_id = int(time.time())
        os.environ.setdefault("LLM_CLIENT_PLAN_ID", args.plan_id)

        def _extract_one(pair_id: str, side: str, sentence: str) -> tuple[ExtractedEventRolesV2, float]:
            rr = routed_by_sent[sentence]
            top_ids = [
                k for k, _ in sorted(rr.selected_probs.items(), key=lambda kv: -kv[1])[:10]
                if not k.startswith("lc.state:")
            ]
            cand_lines = []
            for pid in top_ids:
                pred = lc.get_predicate(pid)
                if pred is not None:
                    cand_lines.append(
                        f"- {pid} (jev_p={rr.selected_probs.get(pid, 0.0):.2f}): {format_predicate_card(pred)}"
                    )
            prompt = (
                "Extract the primary event roles, modifiers, and scope from this sentence, "
                "selecting the best PropBank roleset ID from the Jev SUMO-routed shortlist.\n"
                f"Sentence: {sentence}\n\n"
                "Jev SUMO-routed candidate PropBank rolesets:\n"
                + ("\n".join(cand_lines) if cand_lines else "- (none; use NONE)")
                + "\n\nRules:\n"
                "- Pick the most accurate PropBank roleset ID from the list (or 'NONE' if none fits).\n"
                "- Normalize passive voice and nominalizations so `actor` is the semantic agent/doer.\n"
                "- Preserve explicit modifiers: `time` ('2019', 'june'), `price_or_amount` ('$1m', '8%', '400 jobs'), "
                "`target_qualifier` ('30% stake', 'assets', 'stake'). Leave '' when absent.\n"
                "- Distinguish modality carefully: 'agreed to acquire' -> agreed/prospective; "
                "'planned to acquire' -> planned; 'may acquire' -> possible; 'attempted/failed' -> attempted (negated for failed); "
                "'was/began acquiring' -> ongoing; 'acquired' -> actual/completed."
            )
            ev, meta = call_llm_structured(
                args.extract_model,
                [{"role": "user", "content": prompt}],
                ExtractedEventRolesV2,
                fallback_models=[],
                reasoning_effort="none",
                task="linguistic_core_jev_sumo_paraphrase_eval",
                trace_id=f"lc-jev-para-{run_id}:{pair_id}:{side}",
                max_budget=0.5,
                model_justification="Full-scale Jev SUMO routing evaluation on 66-pair key",
            )
            return ev, float(getattr(meta, "cost", 0.0) or 0.0)

        jobs = [(p["id"], "a", p["a"]) for p in pairs] + [(p["id"], "b", p["b"]) for p in pairs]
        extracted: dict[tuple[str, str], ExtractedEventRolesV2] = {}
        extract_cost = 0.0
        with llm_client.experiment_run(
            dataset="canonicalization_key_66",
            model=args.extract_model,
            condition_id="jev_sumo_full_9435",
            run_id=f"lc-jev-para-{run_id}",
            provenance={"plan_id": args.plan_id, "router": "jev_sumo_merge_kif", "predicates": len(mappings)},
            feature_profile="linguistic_core_jev_sumo_eval",
        ):
            with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
                futs = {(pid, side): pool.submit(_extract_one, pid, side, sent) for pid, side, sent in jobs}
                for key, fut in futs.items():
                    ev, c = fut.result()
                    extracted[key] = ev
                    extract_cost += c

        golds = [p["label"] == "same-object" for p in pairs]
        in_scope_mask = [
            p["id"] not in _OUT_OF_SCOPE_COREF and p["id"] not in _KEY_CONTESTED_IDS for p in pairs
        ]

        def _eval_mode(use_jev_top1: bool) -> dict[str, object]:
            p_ex, p_fn, p_ro = [], [], []
            for p in pairs:
                ea, eb = extracted[(p["id"], "a")], extracted[(p["id"], "b")]
                pid_a = routed_by_sent[p["a"]].selected_id if use_jev_top1 else ea.propbank_id
                pid_b = routed_by_sent[p["b"]].selected_id if use_jev_top1 else eb.propbank_id
                base_ok = (
                    pid_a != "NONE"
                    and pid_b != "NONE"
                    and _scope_matches(ea, eb)
                    and _entities_match(ea, eb, pid_a, pid_b)
                )
                p_ex.append(base_ok and pid_a == pid_b)
                fa0 = _frame_closure(pid_a, lc, 0, args.max_target_fanout)
                fb0 = _frame_closure(pid_b, lc, 0, args.max_target_fanout)
                p_fn.append(base_ok and (pid_a == pid_b or bool(fa0 & fb0)))
                fa2 = _frame_closure(pid_a, lc, 2, args.max_target_fanout)
                fb2 = _frame_closure(pid_b, lc, 2, args.max_target_fanout)
                p_ro.append(base_ok and (pid_a == pid_b or bool(fa2 & fb2)))

            def _m(seq: list[bool]) -> list[bool]:
                return [v for v, keep in zip(seq, in_scope_mask) if keep]

            return {
                "full_66": {
                    "exact_propbank": _score(p_ex, golds),
                    "shared_framenet": _score(p_fn, golds),
                    "hierarchy_rollup": _score(p_ro, golds),
                },
                "in_scope_62": {
                    "exact_propbank": _score(_m(p_ex), _m(golds)),
                    "shared_framenet": _score(_m(p_fn), _m(golds)),
                    "hierarchy_rollup": _score(_m(p_ro), _m(golds)),
                },
            }

        scores_jev_top1 = _eval_mode(use_jev_top1=True)
        scores_jev_shortlist = _eval_mode(use_jev_top1=False)
        summary_out["benchmark_66"] = {
            "unique_sentences": len(unique_sents),
            "jev_route_wall_s": round(jev_66_wall, 2),
            "jev_route_avg_calls": round(jev_66_avg_calls, 2),
            "jev_route_cost_usd": round(jev_66_cost, 6),
            "extract_cost_usd": round(extract_cost, 6),
            "scores_jev_top1": scores_jev_top1,
            "scores_jev_shortlist": scores_jev_shortlist,
        }
        print("\n=== Full-scale 66-pair benchmark (Jev SUMO Merge.kif router over all 9,435 predicates) ===")
        print(
            f"Jev routing: {len(unique_sents)} unique sentences in {jev_66_wall:.2f}s "
            f"(avg {jev_66_avg_calls:.1f} calls, cost=${jev_66_cost:.5f}) | role extraction cost=${extract_cost:.4f}"
        )
        print("Pure Jev top-1 predicate (66 pairs / 62 in-scope):")
        print(json.dumps(scores_jev_top1, indent=2))
        print("Jev SUMO top-10 shortlist + Haiku role extraction (66 pairs / 62 in-scope):")
        print(json.dumps(scores_jev_shortlist, indent=2))

    (args.out_dir / "summary.json").write_text(
        json.dumps(summary_out, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
