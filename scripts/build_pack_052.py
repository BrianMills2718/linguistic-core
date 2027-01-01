"""Reproduce pack 0.5.2 using only 0.5.1, the review ledger and the pinned FrameNet inventory."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from linguistic_core.v2_query import LinguisticCoreV2

BASE = ROOT / "ontology_packs/linguistic_core/0.5.1"
CONFIG = ROOT / "config/pack_052.json"
INVENTORY = ROOT / "config/framenet_17_elements.json"
CURATION = "curated_pack_052"


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _edges(core: LinguisticCoreV2, inventory: dict) -> list[dict]:
    edges = {(e.sub_frame, e.super_frame, e.relation_type): e.model_dump(exclude={"role_alternatives"})
             for e in core.hierarchy_edges}
    if len(edges) != len(core.hierarchy_edges):
        raise ValueError("Duplicate hierarchy edge")
    for sub, sup, kind, name, targets in inventory["alternatives"]:
        row = edges[sub, sup, kind]
        if (row["role_transforms"].pop(name, None) not in targets
                or name not in inventory["elements"][sub]
                or not set(targets) <= set(inventory["elements"][sup])):
            raise ValueError(f"Invalid alternatives on {sub}.{name} → {sup}")
        row.setdefault("role_alternatives", {})[name] = targets
    return list(edges.values())


def _apply(row: dict, review: dict) -> None:
    """Record role corrections separately from changes to the relation decision."""
    if row["relation"] == "incompatibleWith" or row["provenance"].startswith("rejected_by"):
        raise ValueError("Cannot overwrite rejected evidence")
    if "relation" in review:
        if review["relation"] not in {"exactMatch", "narrowerThan", "closeMatch", "broaderThan"}:
            raise ValueError("Invalid curated relation")
        row["note"] += f" | previous={row['provenance']}/{row['relation']}"
        row.update(relation=review["relation"], provenance="curated_override")
    if "bindings" in review:
        row["role_map"] = review["bindings"]
    if "bindings" in review or "relation" in review:
        row["note"] += f" | review={CURATION}"


def _links(core: LinguisticCoreV2, reviews: list[dict]) -> list[dict]:
    pending = {(r["predicate"], r["frame"]): r for r in reviews}
    if len(pending) != len(reviews) or not all(r["why"].strip() for r in reviews):
        raise ValueError("Expected unique reviews with rationales")
    rows = []
    for pred in core.predicates:
        for link in pred.external_links:
            row = {"predicate_id": pred.predicate_id, **link.model_dump()}
            if link.resource == "framenet":
                review = pending.pop((pred.predicate_id, link.target_id), None)
                if review:
                    _apply(row, review)
            rows.append(row)
    for (pid, frame), review in sorted(pending.items()):
        if not core.get_predicate(pid) or not review.get("relation") or not review.get("bindings"):
            raise ValueError(f"Incomplete new mapping {pid} → {frame}")
        rows.append(dict(predicate_id=pid, resource="framenet", target_id=frame,
                         relation=review["relation"], provenance="curated_override",
                         role_map=review["bindings"], source_detail=CURATION, note=review["why"]))
    return rows


def validate(core: LinguisticCoreV2, inventory: dict) -> None:
    """Check effective maps. Raw PropBank annotations in roles.jsonl remain source evidence."""
    names = {f: {key.casefold() for key in keys} for f, keys in inventory["elements"].items()}
    for pred in core.predicates:
        seen = set()
        for link in pred.verified_framenet_links():
            keys = {name.casefold() for name in link.role_map}
            frame = link.target_id
            if frame in seen or frame not in names or len(keys) != len(link.role_map) or not keys <= names[frame]:
                raise ValueError(f"Invalid FrameNet mapping {pred.predicate_id} → {frame}")
            seen.add(frame)


def build(output: Path) -> None:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Refusing to replace {output}")
    if output.resolve().is_relative_to(BASE.parent.resolve()):
        raise ValueError("Build outside the bundled packs, then review the result")
    spec = json.loads(CONFIG.read_bytes())
    if _hash(BASE / "manifest.yaml") != spec["base_manifest_sha256"] or _hash(INVENTORY) != spec["inventory_sha256"]:
        raise ValueError("Unexpected input digest")
    core = LinguisticCoreV2.load(BASE)
    inventory = json.loads(INVENTORY.read_bytes())
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        pack = Path(tmp) / "pack"
        shutil.copytree(BASE, pack)
        manifest = yaml.safe_load((BASE / "manifest.yaml").read_bytes())
        manifest["pack"].update(version="0.5.2", description="Reviewed FrameNet role bindings and hierarchy alternatives")
        build_info = manifest["build"]
        build_info.update(compiler_version="build_pack_052", corrections_sha256=_hash(CONFIG),
                          base_manifest_sha256=spec["base_manifest_sha256"], inventory_sha256=spec["inventory_sha256"])
        for table, rows in (("hierarchy_edges", _edges(core, inventory)), ("external_links", _links(core, spec["reviews"]))):
            path = pack / manifest["content"][table]
            path.write_bytes("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows).encode())
            manifest["counts"][table] = len(rows)
            build_info["artifact_sha256"][path.name] = _hash(path)
        (pack / "manifest.yaml").write_bytes(yaml.safe_dump(manifest, sort_keys=False).encode())
        validate(LinguisticCoreV2.load(pack), inventory)
        pack.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-pack-dir", type=Path, default=ROOT / "out" / "0.5.2")
    build(parser.parse_args().out_pack_dir)
