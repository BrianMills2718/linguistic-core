"""Export pure IEEE-licensed SUMO Merge.kif hierarchy JSON and sanitize `data/sumo_plus.db` per ADR-0040.

Produces `data/sumo_merge_kif.json` (used by `JevSumoRouter` and bundled in wheels) and removes
all ADR-0040-excluded no-license SUMO module rows plus `emotion.kif` Wikipedia descriptions from
`data/sumo_plus.db`.
"""

from __future__ import annotations

import collections
import json
import sqlite3
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    pub_path = _REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json"
    db_path = _REPO_ROOT / "data" / "sumo_plus.db"
    out_path = _REPO_ROOT / "data" / "sumo_merge_kif.json"

    pub = json.loads(pub_path.read_text(encoding="utf-8"))
    disps = {Path(e["path"]).name: e["publication_disposition"] for e in pub["module_dispositions"]}
    approved = {k for k, v in disps.items() if v == "approved_for_linguistic_bounded_context"}
    excluded = {k for k, v in disps.items() if v != "approved_for_linguistic_bounded_context"}

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 1. Export pure IEEE-licensed Merge.kif hierarchy JSON for runtime JevSumoRouter
    ch_map: dict[str, set[str]] = collections.defaultdict(set)
    pa_map: dict[str, set[str]] = collections.defaultdict(set)
    merge_nodes: set[str] = set()
    for child, parent in cur.execute(
        "SELECT child, parent FROM type_hierarchy WHERE source='sumo:Merge.kif'"
    ).fetchall():
        c, p = str(child), str(parent)
        ch_map[p].add(c)
        pa_map[c].add(p)
        merge_nodes.add(c)
        merge_nodes.add(p)

    descs: dict[str, str] = {}
    for tid, desc, src in cur.execute("SELECT id, description, source FROM types").fetchall():
        t = str(tid)
        if t not in merge_nodes:
            continue
        mod = str(src or "").removeprefix("sumo:")
        if mod == "Merge.kif":
            descs[t] = " ".join(str(desc or "").replace("&%", "").split())[:220]
        elif mod in approved and mod != "emotion.kif" and t not in descs:
            descs[t] = " ".join(str(desc or "").replace("&%", "").split())[:220]

    out_obj = {
        "schema_version": "sumo-merge-kif-hierarchy-v1",
        "source": "sumo:Merge.kif",
        "license": "IEEE-SUMO",
        "children": {k: sorted(v) for k, v in sorted(ch_map.items())},
        "parents": {k: sorted(v) for k, v in sorted(pa_map.items())},
        "descriptions": dict(sorted(descs.items())),
    }
    out_path.write_text(json.dumps(out_obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"Wrote {out_path.relative_to(_REPO_ROOT)} "
        f"({out_path.stat().st_size / 1024:.1f} KB, {len(merge_nodes)} nodes, {len(descs)} descriptions)"
    )

    # 2. Strip ALL ADR-0040 excluded SUMO modules + sumo:unknown + emotion.kif descriptions from sumo_plus.db
    excluded_sources = tuple(f"sumo:{m}" for m in sorted(excluded)) + ("sumo:unknown",)
    placeholders = ",".join("?" for _ in excluded_sources)
    for tbl in ("types", "type_hierarchy", "type_disjointness", "relations", "relation_constraints", "case_roles"):
        before = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        cur.execute(f"DELETE FROM {tbl} WHERE source IN ({placeholders})", excluded_sources)
        after = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"Cleaned {tbl}: {before} -> {after} (-{before - after})")

    cur.execute("UPDATE types SET description = '' WHERE source = 'sumo:emotion.kif'")
    print(f"Cleared emotion.kif descriptions: {cur.rowcount}")
    conn.commit()
    cur.execute("VACUUM")
    conn.close()
    print(f"Cleaned {db_path.relative_to(_REPO_ROOT)} size: {db_path.stat().st_size / (1024 * 1024):.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
