"""Integrity checks for the shipped `linguistic_core@0.5.0` SUMO links and the curation script's relabelling."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import yaml

from linguistic_core.glazing_compiler_v1 import load_approved_sumo_terms

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PACK_DIR = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
_CFG_PATH = _REPO_ROOT / "config" / "sumo_link_curations_v1.yaml"
_MERGE_PATH = _REPO_ROOT / "data" / "sumo_merge_kif.json"
_SUMO_DB = _REPO_ROOT / "data" / "sumo_plus.db"
_SUMO_PUB = _REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json"


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _sumo_rows() -> list[dict]:
    return [r for r in _read_jsonl(_PACK_DIR / "external_links.jsonl") if r["resource"] == "sumo"]


def test_shipped_sumo_links_are_approved_unique_and_attached_to_real_predicates() -> None:
    sumo = _sumo_rows()
    predicate_ids = {r["predicate_id"] for r in _read_jsonl(_PACK_DIR / "predicates.jsonl")}
    approved = load_approved_sumo_terms(_SUMO_DB, _SUMO_PUB)

    assert not [r["target_id"] for r in sumo if r["target_id"] not in approved]
    assert not [r["predicate_id"] for r in sumo if r["predicate_id"] not in predicate_ids]
    pairs = Counter((r["predicate_id"], r["target_id"], r["relation"]) for r in sumo)
    assert not [p for p, n in pairs.items() if n > 1]
    assert predicate_ids == {r["predicate_id"] for r in sumo}


def test_shipped_curations_are_present_merge_kif_and_labelled_curated_override() -> None:
    cfg = yaml.safe_load(_CFG_PATH.read_text(encoding="utf-8"))
    merge = json.loads(_MERGE_PATH.read_text(encoding="utf-8"))
    merge_nodes = set(merge["children"]) | set(merge["parents"])
    by_pair = {(r["predicate_id"], r["target_id"]): r for r in _sumo_rows()}

    expected: set[tuple[str, str]] = set()
    for item in cfg["curations"]:
        for cls_name in item.get("add_sumo_classes") or ():
            assert cls_name in merge_nodes
            expected.add((item["predicate_id"], cls_name))
        for cls_name in item.get("remove_sumo_classes") or ():
            assert (item["predicate_id"], cls_name) not in by_pair

    assert expected
    for pair in expected:
        row = by_pair.get(pair)
        assert row is not None, f"curated link missing from pack: {pair}"
        if row["source_detail"] == cfg["source_detail"]:
            assert row["provenance"] == "curated_override", f"curated link mislabelled: {pair}"
    labelled = {pair for pair, r in by_pair.items() if r["source_detail"] == cfg["source_detail"]}
    assert labelled <= expected, f"rows claim curation source but are not in the curation file: {labelled - expected}"


def test_apply_curations_relabels_prior_curation_rows_and_is_idempotent(tmp_path: Path) -> None:
    pack_dir = tmp_path / "pack"
    pack_dir.mkdir()
    for name in ("predicates.jsonl", "roles.jsonl", "hierarchy_edges.jsonl", "state_relations.jsonl", "manifest.yaml"):
        (pack_dir / name).write_bytes((_PACK_DIR / name).read_bytes())
    rows = _read_jsonl(_PACK_DIR / "external_links.jsonl")
    for r in rows:
        if r["source_detail"] == "curated_sumo_merge_kif_v1":
            r["provenance"] = "jev_sumo_classified"
    (pack_dir / "external_links.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n", encoding="utf-8", newline="\n"
    )

    spec = importlib.util.spec_from_file_location("_apply_sumo", _REPO_ROOT / "scripts" / "apply_sumo_link_curations.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    kwargs = dict(pack_dir=pack_dir, cfg_path=_CFG_PATH, merge_path=_MERGE_PATH, sumo_db=_SUMO_DB, sumo_pub=_SUMO_PUB)

    added, removed, _ = mod.apply_sumo_link_curations(**kwargs)
    assert (added, removed) == (27, 0)
    assert (pack_dir / "external_links.jsonl").read_bytes() == (_PACK_DIR / "external_links.jsonl").read_bytes()
    assert mod.apply_sumo_link_curations(**kwargs)[:2] == (0, 0)
