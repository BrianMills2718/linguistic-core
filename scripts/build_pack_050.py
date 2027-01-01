"""Build deterministic `linguistic_core@0.5.0` pack from `0.4.0` + Jev SUMO links, role maps, and Merge.kif states."""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib import require_staging_directory
from _build_lib.jev_sumo_router import PredicateSumoMappingV1
from linguistic_core.glazing_compiler_v1 import ExternalLinkV2, load_approved_sumo_terms
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS, StateRelationV1
from linguistic_core.v2_query import LinguisticCoreV2


def _load_type_parents(sumo_db: Path) -> dict[str, tuple[str, ...]]:
    """Load `child -> sorted(parents)` from `sumo_plus.db` `type_hierarchy`."""
    conn = sqlite3.connect(sumo_db)
    try:
        parents_map: dict[str, set[str]] = collections.defaultdict(set)
        for child, parent in conn.execute("SELECT child, parent FROM type_hierarchy").fetchall():
            parents_map[str(child)].add(str(parent))
        return {k: tuple(sorted(v)) for k, v in parents_map.items()}
    finally:
        conn.close()


def _resolve_approved_sumo_type(
    term: str,
    approved_sumo: set[str],
    type_parents: dict[str, tuple[str, ...]],
) -> str:
    """Walk `type_hierarchy` upward to the nearest ADR-0040-approved ancestor before falling back to `Entity`."""
    if term in approved_sumo:
        return term
    visited: set[str] = {term}
    frontier: list[str] = [term]
    while frontier:
        next_frontier: list[str] = []
        approved_at_depth: list[str] = []
        for node in frontier:
            for parent in type_parents.get(node, ()):
                if parent in visited:
                    continue
                visited.add(parent)
                if parent in approved_sumo:
                    approved_at_depth.append(parent)
                next_frontier.append(parent)
        non_entity = [p for p in approved_at_depth if p != "Entity"]
        if non_entity:
            return sorted(non_entity)[0]
        if approved_at_depth:
            return "Entity"
        frontier = next_frontier
    return "Entity"


def _camel_to_snake(name: str) -> str:
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1).lower()


def _camel_to_label(name: str) -> str:
    return _camel_to_snake(name).replace("_", " ")


def _load_sumo_maps(path: Path, base: LinguisticCoreV2) -> dict[str, PredicateSumoMappingV1]:
    """A model abstention has an explicit checkpoint. A missing row is a build failure."""
    mappings = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = PredicateSumoMappingV1.model_validate_json(line)
        if record.predicate_id in mappings:
            raise ValueError(f"Duplicate SUMO checkpoint {record.predicate_id}")
        mappings[record.predicate_id] = record
    if set(mappings) != {p.predicate_id for p in base.predicates}:
        raise ValueError("SUMO checkpoint must include each predicate, including abstentions")
    return mappings


def _state_links(path: Path) -> dict[str, tuple[str, ...]]:
    links = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            pids = tuple(sorted(item.get("related_predicate_ids") or ()))
            if pids:
                links[item["relation_id"]] = pids
    return links


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.4.0",
    )
    parser.add_argument(
        "--out-pack-dir",
        type=Path,
        default=_REPO_ROOT / "out" / "0.5.0",
    )
    parser.add_argument(
        "--sumo-map-path",
        type=Path,
        default=Path("out/jev_sumo_full/predicate_sumo_map_full.jsonl"),
    )
    parser.add_argument(
        "--role-map-path",
        type=Path,
        default=Path("out/jev_role_maps/gap_role_maps.jsonl"),
    )
    parser.add_argument(
        "--merge-states-path",
        type=Path,
        default=Path("out/jev_merge_states/merge_state_relations.jsonl"),
    )
    parser.add_argument(
        "--state-pred-links-path",
        type=Path,
        default=Path("out/jev_state_pred_links/state_predicate_links.jsonl"),
    )
    parser.add_argument("--sumo-db", type=Path, default=_REPO_ROOT / "data" / "sumo_plus.db")
    parser.add_argument(
        "--sumo-pub",
        type=Path,
        default=_REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    parser.add_argument("--bootstrap", action="store_true", help="Stage the pack before generating state links")
    args = parser.parse_args(argv)
    require_staging_directory(args.out_pack_dir)
    if not args.bootstrap and not args.state_pred_links_path.is_file():
        parser.error("Missing state link checkpoint. Use --bootstrap only for the provisional pass.")

    # Verify base pack and ADR-0040 approved SUMO terms
    base_pack = LinguisticCoreV2.load(args.base_pack_dir, verify_hashes=True)
    approved_sumo = load_approved_sumo_terms(args.sumo_db, args.sumo_pub)
    type_parents = _load_type_parents(args.sumo_db)

    sumo_maps = _load_sumo_maps(args.sumo_map_path, base_pack)

    # 2. Load Jev gap-fill FrameNet role maps
    gap_role_maps: dict[tuple[str, str], dict[str, str]] = {}
    for line in args.role_map_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if row.get("role_map"):
                gap_role_maps[(str(row["predicate_id"]), str(row["frame_name"]))] = dict(
                    row["role_map"]
                )

    # 3. Copy predicates.jsonl, roles.jsonl, hierarchy_edges.jsonl unchanged from 0.4.0
    args.out_pack_dir.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    counts: dict[str, int] = {}
    for fname in ("predicates.jsonl", "roles.jsonl", "hierarchy_edges.jsonl"):
        raw = (args.base_pack_dir / fname).read_bytes()
        (args.out_pack_dir / fname).write_bytes(raw)
        hashes[fname] = hashlib.sha256(raw).hexdigest()
        counts[fname.removesuffix(".jsonl")] = sum(1 for l in raw.splitlines() if l.strip())

    # 4. Build enriched external_links.jsonl:
    #    - Fill role_map on all verified FrameNet links missing one (keeping provenance/relation untouched)
    #    - Add supported Jev labels only. Native evidence stays with its original source.
    base_links = [
        json.loads(l)
        for l in (args.base_pack_dir / "external_links.jsonl").read_text("utf-8").splitlines()
        if l.strip()
    ]
    existing_sumo_pairs: set[tuple[str, str]] = {
        (l["predicate_id"], l["target_id"]) for l in base_links if l["resource"] == "sumo"
    }
    enriched_links: list[dict[str, object]] = []
    role_maps_added = 0
    for row in base_links:
        if (
            row["resource"] == "framenet"
            and row.get("provenance") in ("two_model_verified", "three_model_majority")
            and not row.get("role_map")
        ):
            rm = gap_role_maps.get((row["predicate_id"], row["target_id"]))
            if rm:
                row = {**row, "role_map": rm, "note": (row.get("note") or "") + " | role_map=jev"}
                role_maps_added += 1
        enriched_links.append(row)

    jev_sumo_added = 0
    for pid in sorted(sumo_maps):
        m = sumo_maps[pid]
        if m.top_kind is None or not m.paths:
            continue
        for cls_name in m.sumo_classes:
            if cls_name in m.native_sumo_classes or cls_name not in approved_sumo:
                continue
            if (pid, cls_name) in existing_sumo_pairs:
                continue
            existing_sumo_pairs.add((pid, cls_name))
            link_obj = ExternalLinkV2(
                resource="sumo",
                target_id=cls_name,
                relation="narrowerThan",
                provenance="jev_sumo_classified",
                source_detail=f"jev_sumo_merge_kif:{m.top_kind}",
            )
            enriched_links.append({"predicate_id": pid, **link_obj.model_dump(mode="json")})
            jev_sumo_added += 1

    enriched_links.sort(key=lambda r: (str(r["predicate_id"]), str(r["resource"]), str(r["target_id"])))
    links_bytes = (
        "\n".join(json.dumps(r, sort_keys=True) for r in enriched_links) + "\n"
    ).encode("utf-8")
    (args.out_pack_dir / "external_links.jsonl").write_bytes(links_bytes)
    hashes["external_links.jsonl"] = hashlib.sha256(links_bytes).hexdigest()
    counts["external_links"] = len(enriched_links)

    # 5. Build expanded state_relations.jsonl (35 CC0 Wikidata + factual Merge.kif SUMO relations)
    #    with Jev-verified related_predicate_ids cross-linking verb/adj states <-> lc.state:*
    state_pred_links = {} if args.bootstrap else _state_links(args.state_pred_links_path)

    all_states: list[StateRelationV1] = [
        sr.model_copy(update={"related_predicate_ids": state_pred_links.get(sr.relation_id, ())})
        for sr in CANONICAL_STATE_RELATIONS
    ]
    used_ids = {sr.relation_id for sr in all_states}
    used_sumo = {sr.sumo_relation for sr in all_states if sr.sumo_relation}
    merge_states_added = 0
    for line in args.merge_states_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        sumo_rel = str(item["sumo_relation"])
        if sumo_rel in used_sumo or sumo_rel not in approved_sumo:
            continue
        subj_t = _resolve_approved_sumo_type(
            str(item.get("subject_sumo_type") or "Entity"), approved_sumo, type_parents
        )
        obj_t = _resolve_approved_sumo_type(
            str(item.get("object_sumo_type") or "Entity"), approved_sumo, type_parents
        )
        snake = _camel_to_snake(sumo_rel)
        rel_id = f"lc.state:{snake}"
        if rel_id in used_ids:
            rel_id = f"lc.state:sumo_{snake}"
        used_ids.add(rel_id)
        used_sumo.add(sumo_rel)
        desc = str(item.get("description") or "").strip() or f"SUMO Merge.kif relation {sumo_rel}."
        all_states.append(
            StateRelationV1(
                relation_id=rel_id,
                wikidata_property_id=None,
                label=_camel_to_label(sumo_rel),
                description=desc,
                subject_role="subject",
                object_role="object",
                subject_sumo_type=subj_t,
                object_sumo_type=obj_t,
                sumo_relation=sumo_rel,
                related_predicate_ids=state_pred_links.get(rel_id, ()),
                aliases=(sumo_rel, _camel_to_label(sumo_rel)),
                source="sumo_merge_kif",
                license="IEEE-SUMO",
            )
        )
        merge_states_added += 1

    all_states.sort(key=lambda r: r.relation_id)
    states_bytes = (
        "\n".join(json.dumps(sr.model_dump(mode="json"), sort_keys=True) for sr in all_states) + "\n"
    ).encode("utf-8")
    (args.out_pack_dir / "state_relations.jsonl").write_bytes(states_bytes)
    hashes["state_relations.jsonl"] = hashlib.sha256(states_bytes).hexdigest()
    counts["state_relations"] = len(all_states)

    manifest = {
        "pack": {
            "id": "linguistic_core",
            "version": "0.5.0",
            "schema_version": "linguistic-core-v2",
            "description": (
                "v2 predicate/role/hierarchy/state pack compiled from PropBank 3.4, FrameNet 1.7, "
                "VerbNet 3.4, WordNet 3.1, CC0 Wikidata, and ADR-0040-approved SUMO Merge.kif, "
                "with optional Jev SUMO labels, Jev FrameNet gap role maps, "
                f"and {len(all_states)} persistent state relations."
            ),
        },
        "counts": counts,
        "build": {
            "compiler_version": "glazing-compiler-v1+jev-0.5.0",
            "artifact_sha256": hashes,
        },
        "content": {k.removesuffix(".jsonl"): k for k in hashes},
    }
    (args.out_pack_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
    )

    # Verify round-trip load and hash integrity immediately
    loaded = LinguisticCoreV2.load(args.out_pack_dir, verify_hashes=True)
    sumo_cov = sum(1 for p in loaded.predicates if p.sumo_links())
    fn_verified_total = sum(
        1 for p in loaded.predicates for _l in p.verified_framenet_links()
    )
    fn_rm_cov = sum(
        1
        for p in loaded.predicates
        for l in p.verified_framenet_links()
        if l.role_map
    )
    linked_states = sum(1 for s in loaded.state_relations if s.related_predicate_ids)
    total_state_pred_links = sum(len(s.related_predicate_ids) for s in loaded.state_relations)
    print(
        f"Built & verified linguistic_core@0.5.0:\n"
        f"  predicates={len(loaded.predicates)} | roles={counts['roles']} | hierarchy_edges={len(loaded.hierarchy_edges)}\n"
        f"  external_links={counts['external_links']} (+{jev_sumo_added} Jev SUMO links -> {sumo_cov}/{len(loaded.predicates)} SUMO coverage)\n"
        f"  verified FrameNet links with role_map={fn_rm_cov}/{fn_verified_total} (+{role_maps_added} Jev role maps)\n"
        f"  state_relations={len(loaded.state_relations)} ({len(CANONICAL_STATE_RELATIONS)} Wikidata + {merge_states_added} Merge.kif factual states; {linked_states} cross-linked to {total_state_pred_links} PropBank predicates)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
