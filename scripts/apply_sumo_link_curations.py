"""Apply curated Merge.kif SUMO links to a staged vocabulary pack."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib import require_staging_directory
from linguistic_core.glazing_compiler_v1 import ExternalLinkV2, load_approved_sumo_terms
from linguistic_core.v2_query import LinguisticCoreV2


def apply_sumo_link_curations(
    *,
    pack_dir: Path,
    cfg_path: Path,
    merge_path: Path,
    sumo_db: Path,
    sumo_pub: Path,
) -> tuple[int, int, int]:
    """Validate and apply add/remove Merge.kif SUMO curations to `pack_dir` with `curated_override` provenance."""

    require_staging_directory(pack_dir)
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    source_detail = str(cfg.get("source_detail") or "curated_sumo_merge_kif_v1")
    merge_data = json.loads(merge_path.read_text(encoding="utf-8"))
    merge_nodes = set(merge_data["children"]) | set(merge_data["parents"])
    approved_sumo = load_approved_sumo_terms(sumo_db, sumo_pub)

    links_path = pack_dir / "external_links.jsonl"
    rows = [
        json.loads(line)
        for line in links_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    removals: set[tuple[str, str]] = set()
    additions: list[tuple[str, str]] = []
    for item in cfg.get("curations") or ():
        pid = str(item["predicate_id"])
        add_list = [str(c) for c in (item.get("add_sumo_classes") or ())]
        rem_list = [str(c) for c in (item.get("remove_sumo_classes") or ())]
        overlap = set(add_list) & set(rem_list)
        if overlap:
            raise ValueError(f"{pid}: SUMO classes appear in both add and remove: {sorted(overlap)}")
        for cls_name in rem_list:
            removals.add((pid, cls_name))
        for cls_name in add_list:
            if cls_name not in merge_nodes:
                raise ValueError(f"{pid}: SUMO class {cls_name!r} is not in {merge_path.name}")
            if cls_name not in approved_sumo:
                raise ValueError(f"{pid}: SUMO class {cls_name!r} violates ADR-0040 approved allowlist")
            additions.append((pid, cls_name))

    before_count = len(rows)
    rows = [
        r
        for r in rows
        if not (r["resource"] == "sumo" and (str(r["predicate_id"]), str(r["target_id"])) in removals)
    ]
    removed = before_count - len(rows)

    existing = {(str(r["predicate_id"]), str(r["target_id"])): r for r in rows if r["resource"] == "sumo"}
    added = 0
    for pid, cls_name in additions:
        prior = existing.get((pid, cls_name))
        if prior is not None:
            # Rows written by an earlier run of this curation file but labelled with another provenance are
            # relabelled; rows independently produced by another source keep their own attribution.
            if prior["source_detail"] == source_detail and prior["provenance"] != "curated_override":
                prior["provenance"] = "curated_override"
                added += 1
            continue
        link_obj = ExternalLinkV2(
            resource="sumo",
            target_id=cls_name,
            relation="narrowerThan",
            provenance="curated_override",
            source_detail=source_detail,
        )
        rows.append({"predicate_id": pid, **link_obj.model_dump(mode="json")})
        existing[(pid, cls_name)] = rows[-1]
        added += 1

    rows.sort(key=lambda r: (str(r["predicate_id"]), str(r["resource"]), str(r["target_id"])))
    links_bytes = ("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n").encode("utf-8")
    links_path.write_bytes(links_bytes)

    manifest_path = pack_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["counts"]["external_links"] = len(rows)
    manifest["build"]["artifact_sha256"]["external_links.jsonl"] = hashlib.sha256(links_bytes).hexdigest()
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8", newline="\n")

    loaded = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    return added, removed, len(loaded.predicates)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, default=_REPO_ROOT / "out" / "0.5.0")
    args = parser.parse_args()
    added, removed, n_preds = apply_sumo_link_curations(
        pack_dir=args.pack_dir,
        cfg_path=_REPO_ROOT / "config" / "sumo_link_curations_v1.yaml",
        merge_path=_REPO_ROOT / "data" / "sumo_merge_kif.json",
        sumo_db=_REPO_ROOT / "data" / "sumo_plus.db",
        sumo_pub=_REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    print(f"Applied curated Merge.kif SUMO links (+{added}, -{removed}; predicates={n_preds})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
