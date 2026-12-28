"""Apply curated Merge.kif SUMO links to `ontology_packs/linguistic_core/0.5.0` with SHA-256 verification."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.glazing_compiler_v1 import ExternalLinkV2, load_approved_sumo_terms
from linguistic_core.v2_query import LinguisticCoreV2


def main() -> int:
    """Validate curated SUMO links against ADR-0040 + Merge.kif and update pack `0.5.0` deterministically."""
    cfg_path = _REPO_ROOT / "config" / "sumo_link_curations_v1.yaml"
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    merge_path = _REPO_ROOT / "data" / "sumo_merge_kif.json"
    sumo_db = _REPO_ROOT / "data" / "sumo_plus.db"
    sumo_pub = _REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json"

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
    existing = {(r["predicate_id"], r["target_id"]) for r in rows if r["resource"] == "sumo"}

    added = 0
    for item in cfg["curations"]:
        pid = str(item["predicate_id"])
        for cls_name in item["add_sumo_classes"]:
            if cls_name not in merge_nodes:
                raise ValueError(f"{pid}: SUMO class {cls_name!r} is not in data/sumo_merge_kif.json")
            if cls_name not in approved_sumo:
                raise ValueError(f"{pid}: SUMO class {cls_name!r} violates ADR-0040 approved allowlist")
            if (pid, cls_name) in existing:
                continue
            existing.add((pid, cls_name))
            link_obj = ExternalLinkV2(
                resource="sumo",
                target_id=cls_name,
                relation="narrowerThan",
                provenance="jev_sumo_classified",
                source_detail=source_detail,
            )
            rows.append({"predicate_id": pid, **link_obj.model_dump(mode="json")})
            added += 1

    rows.sort(key=lambda r: (str(r["predicate_id"]), str(r["resource"]), str(r["target_id"])))
    links_bytes = ("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n").encode("utf-8")
    links_path.write_bytes(links_bytes)

    manifest_path = pack_dir / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["counts"]["external_links"] = len(rows)
    manifest["build"]["artifact_sha256"]["external_links.jsonl"] = hashlib.sha256(links_bytes).hexdigest()
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    loaded = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    print(f"Applied {added} curated Merge.kif SUMO links (total external_links={len(rows)}, predicates={len(loaded.predicates)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
