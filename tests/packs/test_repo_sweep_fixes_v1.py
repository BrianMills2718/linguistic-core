"""Regression tests for surgical contract fixes from the 2026-12-20 repo sweep."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from linguistic_core.contracts import PackRef
from linguistic_core.relation_assertion_v1 import (
    FillerRefV1,
    RelationAssertionBundleV1,
    RelationAssertionV1,
    RoleBindingV1,
    validate_relation_assertion_bundle,
)
from linguistic_core.role_definition_v1 import RelationRoleDefinitionV1, RelationSchemaV1
from linguistic_core.role_slots_lookup import RoleSlotsError, RoleSlotsLookup
from linguistic_core.semantic_construction_v1 import (
    SemanticConstructionError,
    load_exact_pack_closure,
)


def test_relation_assertion_rejects_undeclared_relation_filler_and_cycles() -> None:
    schema_a = RelationSchemaV1(
        relation_schema_id="ns:rel_a",
        owner_namespace="ns",
        roles=(
            RelationRoleDefinitionV1(
                role_definition_id="ns.roledef.rel_a.next",
                relation_schema_id="ns:rel_a",
                local_name="next",
                presentation_ordinal=0,
                expected_filler_type="ns:rel_b",
                min_count=1,
                max_count=1,
            ),
        ),
    )
    schema_b = RelationSchemaV1(
        relation_schema_id="ns:rel_b",
        owner_namespace="ns",
        roles=(
            RelationRoleDefinitionV1(
                role_definition_id="ns.roledef.rel_b.next",
                relation_schema_id="ns:rel_b",
                local_name="next",
                presentation_ordinal=0,
                expected_filler_type="ns:rel_a",
                min_count=1,
                max_count=1,
            ),
        ),
    )
    cycle_bundle = RelationAssertionBundleV1(
        schema_version="relation-assertion-bundle.v1",
        schemas=(schema_a, schema_b),
        assertions=(
            RelationAssertionV1(
                assertion_id="a1",
                relation_schema_id="ns:rel_a",
                bindings=(
                    RoleBindingV1(
                        role_definition_id="ns.roledef.rel_a.next",
                        filler=FillerRefV1(filler_kind="relation_assertion", filler_id="b1"),
                    ),
                ),
            ),
            RelationAssertionV1(
                assertion_id="b1",
                relation_schema_id="ns:rel_b",
                bindings=(
                    RoleBindingV1(
                        role_definition_id="ns.roledef.rel_b.next",
                        filler=FillerRefV1(filler_kind="relation_assertion", filler_id="a1"),
                    ),
                ),
            ),
        ),
        top_assertion_id="a1",
    )
    with pytest.raises(ValueError, match="RELATION_ASSERTION_CYCLE_DETECTED"):
        validate_relation_assertion_bundle(cycle_bundle)

    schema_ref_only = RelationSchemaV1(
        relation_schema_id="ns:ref_only",
        owner_namespace="ns",
        roles=(
            RelationRoleDefinitionV1(
                role_definition_id="ns.roledef.ref_only.target",
                relation_schema_id="ns:ref_only",
                local_name="target",
                presentation_ordinal=0,
                expected_filler_type="ns:nonexistent_typo_schema",
                min_count=1,
                max_count=1,
            ),
        ),
    )
    bad_filler_bundle = RelationAssertionBundleV1(
        schema_version="relation-assertion-bundle.v1",
        schemas=(schema_ref_only, schema_a),
        assertions=(
            RelationAssertionV1(
                assertion_id="r1",
                relation_schema_id="ns:ref_only",
                bindings=(
                    RoleBindingV1(
                        role_definition_id="ns.roledef.ref_only.target",
                        filler=FillerRefV1(filler_kind="relation_assertion", filler_id="r1"),
                    ),
                ),
            ),
        ),
        top_assertion_id="r1",
    )
    with pytest.raises(ValueError, match="RELATION_ASSERTION_FILLER_NOT_ALLOWED"):
        validate_relation_assertion_bundle(bad_filler_bundle)


def test_role_slots_lookup_close_clears_cache_and_raises_domain_error(tmp_path: Path) -> None:
    db = tmp_path / "sumo_plus.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE predicates (name TEXT)")
    conn.execute(
        "CREATE TABLE role_slots ("
        "event_sense_id TEXT, named_label TEXT, arg_position TEXT, "
        "abstract_role TEXT, type_constraint TEXT, required INTEGER, source TEXT)"
    )
    conn.execute(
        "INSERT INTO role_slots VALUES ('buy_purchase', 'Buyer', 'ARG0', 'agent', 'Agent', 1, 'propbank')"
    )
    conn.commit()
    conn.close()

    lookup = RoleSlotsLookup(db)
    assert lookup.named_label("buy_purchase", "ARG0") == "Buyer"
    lookup.close()
    with pytest.raises(RoleSlotsError, match="closed"):
        lookup.named_label("buy_purchase", "ARG0")


def test_load_exact_pack_closure_rejects_traversal_and_hash_mismatch(tmp_path: Path) -> None:
    pack_dir = tmp_path / "linguistic_core" / "0.1.0"
    pack_dir.mkdir(parents=True)
    (pack_dir / "predicate_types.jsonl").write_text('{"predicate_id":"lc:a"}\n', encoding="utf-8")
    (pack_dir / "manifest.yaml").write_text(
        "pack:\n  id: linguistic_core\n  version: 0.1.0\n"
        "content:\n  predicate_types: ../escape.jsonl\n",
        encoding="utf-8",
    )
    with pytest.raises(SemanticConstructionError, match="INVALID_DECLARED_ASSET_PATH"):
        load_exact_pack_closure(tmp_path, PackRef(pack_id="linguistic_core", pack_version="0.1.0"))

    (pack_dir / "manifest.yaml").write_text(
        "pack:\n  id: linguistic_core\n  version: 0.1.0\n"
        'build:\n  artifact_sha256:\n    predicate_types.jsonl: "' + "a" * 64 + '"\n'
        "content:\n  predicate_types: predicate_types.jsonl\n",
        encoding="utf-8",
    )
    with pytest.raises(SemanticConstructionError, match="DECLARED_ASSET_HASH_MISMATCH"):
        load_exact_pack_closure(tmp_path, PackRef(pack_id="linguistic_core", pack_version="0.1.0"))
