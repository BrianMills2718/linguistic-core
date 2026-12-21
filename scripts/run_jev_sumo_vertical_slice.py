"""Run the 65-predicate Jev-only SUMO Merge.kif vertical slice: map predicates + benchmark routing."""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.jev_sumo_router import (
    JevSumoRouter,
    OpenRouterJevClient,
    PredicateSumoMappingV1,
    SumoMergeHierarchy,
    map_predicate_to_sumo,
)
from linguistic_core.v2_query import LinguisticCoreV2

VERTICAL_SLICE_PROPBANK_IDS: tuple[str, ...] = (
    # Core predicates from the 66-pair benchmark
    "acquire.01", "buy.01", "purchase.01", "sell.01", "obtain.01", "get.01",
    "kill.01", "murder.01", "say.01", "state.01", "claim.01", "announce.01",
    "give.01", "donate.01", "leave.02", "leave.11", "resign.01", "quit.01",
    "fire.02", "hire.01", "rise.01", "increase.01", "fall.01", "cut.01", "cut.02", "reduce.01",
    "file.01", "lawsuit.04", "lend.01", "borrow.01", "merge.01", "agree.01",
    "undertake.01", "plan.01", "offer.01", "negotiate.01", "attempt.01", "fail.01",
    "complete.01", "sign.01", "begin.01", "join.01", "join.04", "invest.01", "close.01",
    "consider.01", "aid.01", "help.01", "anticipate.01", "expect.01",
    # Idiom targets & distractors
    "dismiss.01", "terminate.01", "release.01", "cancel.01", "postpone.01", "delay.01",
    "bankrupt.01", "pay.01", "employ.01", "sever.01", "oust.01", "litigate.01",
    "manage.01", "end.01", "stop.01",
)

BENCHMARK_CASES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    # Idioms & non-lemma phrasings
    ("I01", "idiom", "Acme let Jane go.", ("fire.02", "dismiss.01", "terminate.01")),
    ("I02", "idiom", "The CEO stepped down from Acme.", ("resign.01", "quit.01")),
    ("I03", "idiom", "Acme took over Beta.", ("acquire.01", "buy.01", "purchase.01", "manage.01")),
    ("I04", "idiom", "Acme filed a lawsuit against Beta.", ("litigate.01", "lawsuit.04")),
    ("I05", "idiom", "Acme brought Jane on board.", ("hire.01", "employ.01")),
    ("I06", "idiom", "Acme called off the merger.", ("cancel.01", "terminate.01", "end.01", "stop.01")),
    ("I07", "idiom", "Acme pulled the plug on Project X.", ("cancel.01", "terminate.01", "end.01", "stop.01")),
    ("I08", "idiom", "Acme put off the shareholder vote.", ("postpone.01", "delay.01")),
    ("I09", "idiom", "Acme cut ties with Beta.", ("sever.01", "terminate.01", "end.01")),
    ("I10", "idiom", "Acme shelled out $5M for Beta.", ("buy.01", "pay.01", "purchase.01")),
    ("I11", "idiom", "Beta went belly up in 2024.", ("bankrupt.01", "fail.01")),
    ("I12", "idiom", "Acme gave Jane the ax.", ("fire.02", "dismiss.01", "terminate.01")),
    # Persistent state relations (Entity -> Relation)
    ("S01", "state", "Alice works for Acme.", ("lc.state:employer",)),
    ("S02", "state", "Acme is headquartered in Austin.", ("lc.state:headquarters_location",)),
    ("S03", "state", "Beta is owned by Acme.", ("lc.state:owned_by",)),
    ("S04", "state", "Alice is a citizen of Canada.", ("lc.state:country_of_citizenship",)),
    ("S05", "state", "Bob is the CEO of Acme.", ("lc.state:chief_executive_officer",)),
    ("S06", "state", "Alice was born in Chicago.", ("lc.state:place_of_birth",)),
    # Direct verbal, passive & nominalization sentences
    ("V01", "core", "Acme acquired Beta.", ("acquire.01", "obtain.01")),
    ("V02", "core", "Acme's acquisition of Beta.", ("acquire.01", "obtain.01")),
    ("V03", "core", "Beta was bought by Acme.", ("buy.01", "purchase.01")),
    ("V04", "core", "Gunmen murdered the diplomat.", ("murder.01", "kill.01")),
    ("V05", "core", "Revenue rose 8%.", ("rise.01", "increase.01")),
    ("V06", "core", "Acme agreed to acquire Beta.", ("agree.01", "undertake.01")),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.4.0",
    )
    parser.add_argument("--sumo-db", type=Path, default=_REPO_ROOT / "data" / "sumo_plus.db")
    parser.add_argument("--work-dir", type=Path, default=Path("out/jev_sumo_slice"))
    parser.add_argument("--max-workers", type=int, default=8)
    parser.add_argument("--max-leaf-predicates", type=int, default=8)
    args = parser.parse_args(argv)

    args.work_dir.mkdir(parents=True, exist_ok=True)
    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    hier = SumoMergeHierarchy.load(args.sumo_db)
    client = OpenRouterJevClient()

    # 1. Map all 65 vertical-slice predicates into SUMO Merge.kif (checkpointed)
    map_path = args.work_dir / "predicate_sumo_map.jsonl"
    existing: dict[str, PredicateSumoMappingV1] = {}
    if map_path.is_file():
        for line in map_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                m = PredicateSumoMappingV1.model_validate_json(line)
                existing[m.propbank_id] = m

    todo = [lc.get_predicate(pid) for pid in VERTICAL_SLICE_PROPBANK_IDS if pid not in existing]
    todo_preds = [p for p in todo if p is not None]
    t0 = time.perf_counter()
    if todo_preds:
        with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
            new_maps = list(pool.map(lambda p: map_predicate_to_sumo(p, hier, client), todo_preds))
        with map_path.open("a", encoding="utf-8") as fh:
            for m in new_maps:
                existing[m.propbank_id] = m
                fh.write(m.model_dump_json() + "\n")
    map_time = time.perf_counter() - t0
    mappings = tuple(existing[pid] for pid in VERTICAL_SLICE_PROPBANK_IDS if pid in existing)
    map_cost = sum(m.cost_usd for m in mappings)
    print(
        f"Mapped {len(mappings)} predicates into SUMO Merge.kif in {map_time:.2f}s (total map cost=${map_cost:.5f})",
        flush=True,
    )

    # 2. Route all 24 benchmark sentences top-down through SUMO Merge.kif with Jev
    router = JevSumoRouter(lc=lc, hierarchy=hier, mappings=mappings, client=client)
    t1 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        results = list(
            pool.map(
                lambda item: router.route(
                    item[2], max_leaf_predicates=args.max_leaf_predicates
                ),
                BENCHMARK_CASES,
            )
        )
    route_time = time.perf_counter() - t1

    by_group: dict[str, dict[str, int]] = {}
    rows = []
    for (cid, group, sent, expected), res in zip(BENCHMARK_CASES, results):
        exp = set(expected)
        top1 = res.selected_id in exp
        ranked = [k for k, _ in sorted(res.selected_probs.items(), key=lambda kv: -kv[1])]
        top3 = any(k in exp for k in ranked[:3])
        in_cands = any(k in exp for k in res.candidate_ids)
        g = by_group.setdefault(group, {"n": 0, "top1": 0, "top3": 0, "cand": 0})
        g["n"] += 1
        g["top1"] += int(top1)
        g["top3"] += int(top3)
        g["cand"] += int(in_cands)
        rows.append(
            {
                "id": cid,
                "group": group,
                "sentence": sent,
                "expected": list(expected),
                "top_kind": res.top_kind,
                "selected_id": res.selected_id,
                "top3_probs": sorted(res.selected_probs.items(), key=lambda kv: -kv[1])[:3],
                "top1_hit": top1,
                "top3_hit": top3,
                "in_candidates": in_cands,
                "candidate_count": len(res.candidate_ids),
                "jev_calls": res.jev_calls,
                "latency_s": res.latency_s,
                "cost_usd": res.cost_usd,
                "sumo_paths": [" -> ".join(lf.path) for lf in res.winning_sumo_leaves[:3]],
            }
        )

    total_route_cost = sum(r["cost_usd"] for r in rows)
    avg_calls = sum(r["jev_calls"] for r in rows) / len(rows)
    avg_lat = sum(r["latency_s"] for r in rows) / len(rows)
    summary = {
        "predicates_mapped": len(mappings),
        "map_cost_usd": round(map_cost, 6),
        "route_wall_s": round(route_time, 2),
        "route_cost_usd": round(total_route_cost, 6),
        "avg_jev_calls": round(avg_calls, 2),
        "avg_latency_s": round(avg_lat, 2),
        "by_group": by_group,
        "cases": rows,
    }
    (args.work_dir / "vertical_slice_results.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nRouted {len(rows)} sentences in {route_time:.2f}s wall (avg {avg_calls:.1f} calls, {avg_lat:.2f}s/sent, total cost=${total_route_cost:.5f}):")
    for grp, g in by_group.items():
        print(f"  {grp:6s}: top1={g['top1']}/{g['n']} | top3={g['top3']}/{g['n']} | in_candidates={g['cand']}/{g['n']}")
    print("")
    for r in rows:
        flag = "OK  " if r["top1_hit"] else ("TOP3" if r["top3_hit"] else "MISS")
        print(
            f"  [{flag}] {r['id']} ({r['group']:5s}) {r['sentence']!r} -> {r['selected_id']} "
            f"(exp={r['expected']}, cands={r['candidate_count']}, calls={r['jev_calls']}) | {r['sumo_paths'][:2]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
