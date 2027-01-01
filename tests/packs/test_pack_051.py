"""Pin published snapshots, reproduce the correction offline and check its semantic changes."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from linguistic_core import LinguisticCoreV2
from linguistic_core.glazing_compiler_v1 import load_approved_sumo_terms
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS
from scripts import build_pack_051 as builder

# Add one entry per new release. Rewriting the manifest alongside a table
# must not make changes to an existing release pass verification.
_RELEASES = {
    "0.1.0": "45f2bf2bcd2b2bf807905915eda892a62b60e8c08c2aae1223a555c2257e2ac8",
    "0.2.0": "402ed1ce87670046d3f4bb4b1fdfef34b7494ae3ec2b50fdec6b001c81f35611",
    "0.3.0": "6df65179cf424f52bd2f04ba3698b1f14cdd09ad278f09b809e519b2c7320f59",
    "0.3.1": "d7e7d831401a8959088bdbfbb2e7412d9e5f3574f11959994cd10d25f65ad1db",
    "0.3.2": "f913522de06412f62adf535a4a8bc9a70a7dd7eef915443e5d045c04ba530bc4",
    "0.3.3": "309717fcfbb17f5d56252ffff767974920580e47335ea03bd5e896c2c89ed594",
    "0.4.0": "94dd78301dd1174d3652b2409d367d5607e63facbb34977e582afc0c46245a41",
    "0.5.0": "456c8f248ffbbf277aafcecc47abd261a0a548945200925f766b27ae2fe07e4d",
    "0.5.1": "c2bb298659354487ece064d070ce4d15c5e9f7b03fc7a3a57d0e7202b8d6f512",
    "0.5.2": "b0d5c6daf783276f3d8e1f0afcdd5f6d8722c8944fd3cae57ef298c1797c11c8",
}


def _digest(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(directory).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def test_previous_releases_are_immutable() -> None:
    actual = {d.name: _digest(d) for d in builder.PACKS.glob("[0-9]*") if d.is_dir()}
    assert actual == _RELEASES


def test_offline_build_reproduces_every_byte(tmp_path: Path) -> None:
    output = tmp_path / "rebuild"
    builder.build(output)
    assert _digest(output) == _RELEASES["0.5.1"]
    with pytest.raises(FileExistsError):
        builder.build(output)


@pytest.fixture(scope="module")
def candidate() -> LinguisticCoreV2:
    pack = LinguisticCoreV2.load_default("0.5.1")
    assert pack.version == "0.5.1"
    return pack


def test_direction_survives_serialization(candidate: LinguisticCoreV2) -> None:
    expected = {s.wikidata_property_id: s.sumo_relation_inverse for s in CANONICAL_STATE_RELATIONS}
    observed = {s.wikidata_property_id: s.sumo_relation_inverse for s in candidate.state_relations if s.wikidata_property_id}
    assert observed == expected
    assert {key for key, value in observed.items() if value} == {
        "P36", "P108", "P123", "P127", "P155", "P170", "P527"
    }
    assert all("sumo_relation_inverse" in s.model_fields_set for s in candidate.state_relations)


def test_disputed_votes_retain_evidence_but_lose_approval(candidate: LinguisticCoreV2) -> None:
    original = builder.PACKS / "0.5.0" / "external_links.jsonl"
    changed = []
    for line in original.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["resource"] != "framenet":
            continue
        pred = candidate.get_predicate(row["predicate_id"])
        target = row["target_id"]
        link = next(l for l in pred.external_links if l.resource == "framenet" and l.target_id == target)
        assert link.note.startswith(row["note"])
        if link.provenance != row["provenance"]:
            assert row["provenance"] == "three_model_majority"
            assert (link.provenance, link.relation) == ("three_model_disagreed", "unverified_native")
            assert pred not in candidate.find_by_frame(target)
            assert pred in candidate.find_by_frame(target, include_unverified=True)
            changed.append((pred.predicate_id, target))
    assert len(changed) == 26
    assert ("lc:combust.01", "Catching_fire") in changed


def test_approved_sumo_evidence(candidate: LinguisticCoreV2) -> None:
    approved = load_approved_sumo_terms(
        builder.ROOT / "data/sumo_plus.db",
        builder.ROOT / "docs/runs/artifacts/plan0147_sumo_module_publication_v2.json",
    )
    links = Counter((p.predicate_id, l.target_id, l.relation) for p in candidate.predicates for l in p.sumo_links())
    assert all(n == 1 and term in approved for (_, term, _), n in links.items())
    for s in candidate.state_relations:
        assert {s.subject_sumo_type, s.object_sumo_type, s.sumo_relation} <= approved | {None}
    operation = candidate.get_predicate("appendectomy.01")
    assert any(l.target_id == "Surgery" and l.provenance == "curated_override" for l in operation.sumo_links())


@pytest.mark.parametrize("fault,code", [
    ("no_states", "PACK_FILE_MISSING"),
    ("no_hash", "PACK_HASH_SET_MISMATCH"),
    ("no_hashes", "PACK_HASH_SET_MISMATCH"),
    ("wrong_count", "PACK_COUNT_MISMATCH"),
    ("orphan_link", "PACK_UNKNOWN_PREDICATE"),
    ("orphan_state", "PACK_UNKNOWN_PREDICATE"),
    ("role_typo", "PACK_UNKNOWN_ROLE"),
    ("duplicate", "PACK_DUPLICATE_PREDICATE"),
])
def test_invalid_tables_are_rejected(tmp_path: Path, fault: str, code: str) -> None:
    # A minimal pack gives malformed joins valid counts and digests.
    source = builder.PACKS / "0.5.1"
    manifest = yaml.safe_load((source / "manifest.yaml").read_bytes())
    hashes = manifest["build"]["artifact_sha256"]
    for table, name in manifest["content"].items():
        data = b""
        if table == "predicates":
            data = (source / name).read_bytes().splitlines(keepends=True)[0]
            if fault == "duplicate":
                data *= 2
        if table == "external_links" and fault in {"orphan_link", "role_typo"}:
            row = json.loads((source / name).read_bytes().splitlines()[0])
            if fault == "orphan_link":
                row["predicate_id"] = "lc:missing.01"
            else:
                row["role_map"] = {"Entity": "nonexistent"}
            data = json.dumps(row).encode()
        if table == "state_relations" and fault == "orphan_state":
            data = next(line for line in (source / name).read_bytes().splitlines() if json.loads(line)["related_predicate_ids"])
        (tmp_path / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
        manifest["counts"][table] = len(data.splitlines())
    if fault == "no_states":
        (tmp_path / "state_relations.jsonl").unlink()
    if fault == "no_hash":
        del hashes["roles.jsonl"]
    if fault == "no_hashes":
        del manifest["build"]["artifact_sha256"]
    if fault == "wrong_count":
        manifest["counts"]["roles"] = 1
    (tmp_path / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=code):
        LinguisticCoreV2.load(tmp_path)


def test_construction_targets_staging_only(tmp_path: Path) -> None:
    from scripts._build_lib import require_staging_directory

    require_staging_directory(tmp_path / "0.5.0")
    for version in _RELEASES:
        with pytest.raises(ValueError, match="staging directory"):
            require_staging_directory(builder.PACKS / version)
