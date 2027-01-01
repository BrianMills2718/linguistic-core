"""Rebuild the 0.5.1 correction offline from the pinned 0.5.0 snapshot and recorded decisions."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from apply_sumo_link_curations import apply_sumo_link_curations
from linguistic_core.multi_model_verifier_v1 import (
    LinkAuditJudgmentV1,
    reconcile_audit_judgments,
    reconcile_three_audit_judgments,
)
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS, write_state_relations_to_pack
from linguistic_core.v2_query import LinguisticCoreV2

PACKS = ROOT / "ontology_packs" / "linguistic_core"
CONFIG = ROOT / "config" / "pack_051.yaml"


def _replay_native_votes(row: dict) -> None:
    """Replay only the native relation votes. Gap filling votes also select a frame."""
    if row["source_detail"] == "multi_model_gap_fill":
        return
    match = re.fullmatch(r"A=(\w+); B=(\w+)(?:; C=(\w+))?", row["note"].split(" | ")[0])
    if not match:
        raise ValueError(f"Missing native votes for {row['predicate_id']} {row['target_id']}")
    votes = [LinkAuditJudgmentV1(relation=v, rationale="Recorded 0.5.0 vote") for v in match.groups() if v]
    reconcile = reconcile_audit_judgments if len(votes) == 2 else reconcile_three_audit_judgments
    row["relation"], row["provenance"] = reconcile(*votes)


def _update_links(directory: Path, pack: LinguisticCoreV2, spec: dict) -> None:
    additions = {(item["predicate_id"], item["frame"]): item["roles"] for item in spec["role_additions"]}
    if len(additions) != len(spec["role_additions"]):
        raise ValueError("Duplicate role curation")
    elements = {(edge.sub_frame, role) for edge in pack.hierarchy_edges for role in edge.role_transforms}
    path = directory / "external_links.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["resource"] != "framenet":
            continue
        _replay_native_votes(row)
        key = row["predicate_id"], row["target_id"]
        if key not in additions:
            continue
        existing = {name.casefold() for name in row["role_map"]}
        for role, local in additions.pop(key).items():
            if (key[1], role) not in elements or role.casefold() in existing:
                raise ValueError(f"Unknown or already mapped frame element {key} {role}")
            row["role_map"][role] = local
        # Keep the original judgment and its origin. Only the role additions are curated.
        row["note"] += f" | role_additions={spec['source_detail']}"
    if additions:
        raise ValueError(f"Missing curation targets {sorted(additions)}")
    path.write_bytes("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows).encode())


def build(output: Path) -> None:
    """Write to a new directory only. No model, checkpoint cache or network access is needed."""
    if output.exists():
        raise FileExistsError(f"Refusing to replace {output}")
    base = PACKS / "0.5.0"
    spec = yaml.safe_load(CONFIG.read_bytes())
    base_hash = hashlib.sha256((base / "manifest.yaml").read_bytes()).hexdigest()
    if base_hash != spec["base_manifest_sha256"]:
        raise ValueError("Unexpected 0.5.0 input manifest")
    pack = LinguisticCoreV2.load(base)
    definitions = {s.relation_id: s for s in CANONICAL_STATE_RELATIONS}
    states = []
    for state in pack.state_relations:
        if state.source == "wikidata_cc0":
            definition = definitions.pop(state.relation_id)
            if state.sumo_relation != definition.sumo_relation or state.wikidata_property_id != definition.wikidata_property_id:
                raise ValueError(f"State identity differs for {state.relation_id}")
            state = state.model_copy(update={"sumo_relation_inverse": definition.sumo_relation_inverse})
        states.append(state)
    if definitions:
        raise ValueError(f"Missing state definitions {sorted(definitions)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "pack"
        shutil.copytree(base, staged)
        _update_links(staged, pack, spec)
        write_state_relations_to_pack(staged, tuple(states))
        manifest_path = staged / "manifest.yaml"
        manifest = yaml.safe_load(manifest_path.read_bytes())
        manifest["pack"].update(version="0.5.1", description="Offline semantic corrections to linguistic_core@0.5.0")
        manifest["build"].update(
            compiler_version="build_pack_051",
            base_manifest_sha256=base_hash,
            corrections_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        )
        manifest_path.write_bytes(yaml.safe_dump(manifest, sort_keys=False).encode())
        # This also recomputes the link hash and count and runs full loader validation.
        apply_sumo_link_curations(
            pack_dir=staged,
            cfg_path=CONFIG,
            merge_path=ROOT / "data" / "sumo_merge_kif.json",
            sumo_db=ROOT / "data" / "sumo_plus.db",
            sumo_pub=ROOT / "docs/runs/artifacts/plan0147_sumo_module_publication_v2.json",
        )
        staged.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-pack-dir", type=Path, default=ROOT / "out" / "0.5.1")
    build(parser.parse_args().out_pack_dir)
