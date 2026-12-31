"""Filter SUMO Merge.kif binary relations via Jev to extract factual persistent state relations.

Separates real-world factual state relations (e.g., `spouse`, `believes`, `wants`,
`contains`, `connected`, `age`, `weight`, `wears`) from formal logic/math plumbing
(`subclass`, `valence`, `trichotomizingOn`) and event case roles (`agent`, `patient`),
then deduplicates against the 35 curated Wikidata state relations.
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib.jev_sumo_router import OpenRouterJevClient
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS

_CLASSIFY_CRITERIA: dict[str, str] = {
    "factual_state": (
        "A real-world persistent state, social/family/organizational relationship, mental attitude, "
        "spatial containment/connection, or physical property/measurement between concrete entities "
        "(e.g., spouse, brother, acquaintance, believes, wants, wears, contains, connected, inhabits, age, weight, width, material)."
    ),
    "logic_or_math_plumbing": (
        "Formal ontology, set theory, logic, graph theory, geometry, or meta-modeling plumbing "
        "(e.g., subclass, instance, valence, range, disjoint, closedOn, totalOrderingOn, subrelation, subset, arcWeight, angleOfFigure, entails, truth)."
    ),
    "event_case_role": (
        "A thematic/case role linking an Event/Process to one of its participants, times, or locations "
        "(e.g., agent, patient, instrument, destination, origin, result, experiencer, subProcess, causes, cooccur, before, earlier, time)."
    ),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sumo-db", type=Path, default=_REPO_ROOT / "data" / "sumo_plus.db")
    parser.add_argument(
        "--out-path",
        type=Path,
        default=Path("out/jev_merge_states/merge_state_relations.jsonl"),
    )
    parser.add_argument("--max-workers", type=int, default=24)
    args = parser.parse_args(argv)

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(args.sumo_db)
    cur = con.cursor()
    case_roles = {r[0] for r in cur.execute("SELECT id FROM case_roles").fetchall()}
    rows = cur.execute(
        "SELECT id, description, parent_relation FROM relations "
        "WHERE source='sumo:Merge.kif' AND arity=2 AND id NOT LIKE '%Fn' ORDER BY id"
    ).fetchall()
    constraints: dict[tuple[str, int], str] = {}
    for rel_id, arg_pos, req_type in cur.execute(
        "SELECT relation_id, arg_position, required_type FROM relation_constraints WHERE source='sumo:Merge.kif'"
    ).fetchall():
        constraints[(str(rel_id), int(arg_pos))] = str(req_type)
    con.close()

    existing_sumo_rels = {
        sr.sumo_relation for sr in CANONICAL_STATE_RELATIONS if sr.sumo_relation is not None
    }
    client = OpenRouterJevClient()

    candidates = [r for r in rows if r[0] not in case_roles and r[0] not in existing_sumo_rels]
    print(
        f"Merge.kif binary non-Fn relations={len(rows)} | excluded case_roles/already-in-35={len(rows)-len(candidates)} | classifying {len(candidates)} via Jev...",
        flush=True,
    )

    def _classify_one(row: tuple[str, str | None, str | None]) -> dict[str, object]:
        rel_id, desc, parent_rel = row
        clean_desc = " ".join(str(desc or "").replace("&%", "").split())
        arg1_type = constraints.get((rel_id, 1), "Entity")
        arg2_type = constraints.get((rel_id, 2), "Entity")
        state = (
            f"SUMO Merge.kif binary relation: {rel_id}\n"
            f"Parent relation: {parent_rel or 'none'}\n"
            f"Domain (arg1): {arg1_type} | Range (arg2): {arg2_type}\n"
            f"Definition: {clean_desc[:350]}"
        )
        res = client.choose(
            state=state,
            instructions=(
                "Classify this SUMO Merge.kif binary relation: is it a real-world factual persistent state "
                "between concrete entities, formal logic/math/ontology plumbing, or an event/temporal/causal case role?"
            ),
            criteria=_CLASSIFY_CRITERIA,
        )
        return {
            "sumo_relation": rel_id,
            "parent_relation": parent_rel,
            "subject_sumo_type": arg1_type,
            "object_sumo_type": arg2_type,
            "description": clean_desc[:300],
            "category": res.choice,
            "factual_prob": round(res.probabilities.get("factual_state", 0.0), 4),
            "probabilities": res.probabilities,
            "cost_usd": round(res.cost_usd, 6),
        }

    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        classified = list(pool.map(_classify_one, candidates))

    counts = collections.Counter(c["category"] for c in classified)
    factual = [c for c in classified if c["category"] == "factual_state" and c["factual_prob"] >= 0.60]
    total_cost = sum(float(c["cost_usd"]) for c in classified)

    (args.out_path.parent / "all_classified.json").write_text(
        json.dumps(
            {
                "total_classified": len(classified),
                "counts": dict(counts),
                "accepted_factual_count": len(factual),
                "total_cost_usd": round(total_cost, 6),
                "items": classified,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    args.out_path.write_text(
        "\n".join(json.dumps(item, sort_keys=True) for item in factual) + ("\n" if factual else ""),
        encoding="utf-8",
    )
    print(f"Done! Counts={dict(counts)} | accepted factual (>=0.60)={len(factual)} | cost=${total_cost:.5f}")
    print("Accepted factual Merge.kif state relations:", [f["sumo_relation"] for f in factual])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
