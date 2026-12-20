"""Regression tests for surgical contract fixes from the 2026-12-20 repo sweep."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from linguistic_core.contracts import PackRef
from linguistic_core.linguistic_bundle_v1 import (
    LinguisticBundleError,
    _load_target_mappings,
)
from linguistic_core.linguistic_crosswalk_coverage_v1 import (
    LinguisticCrosswalkCoverageV1,
    SourceIdentityCoverageV1,
    _sha256 as _cov_sha256,
)
from linguistic_core.linguistic_crosswalk_v1 import (
    LinguisticCrosswalkRecordV1,
    LinguisticCrosswalkV1,
    _record_id,
    _sha256 as _cw_sha256,
    append_independent_reviewed_donor_records_v1,
)
from linguistic_core.linguistic_donor_review_v1 import (
    DonorMappingReviewCheckpointV1,
    DonorMappingReviewPassV1,
    LinguisticDonorReviewError,
    load_checkpointed_review_results_v1,
)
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


def test_crosswalk_coverage_supports_tentatively_verified_count() -> None:
    fam_sha = "a" * 64
    families = tuple(
        SourceIdentityCoverageV1(
            family=fam,
            source_identity_count=1,
            source_identity_sha256=fam_sha,
            donor_identifier_count=1,
            matched_count=1,
            missing_count=0,
            invalid_count=0,
            unavailable_count=0,
            extra_current_source_count=0,
        )
        for fam in ("propbank", "framenet", "sumo")
    )
    content = {
        "schema_version": "linguistic-crosswalk-coverage-v1",
        "donor_audit_sha256": "b" * 64,
        "crosswalk_content_sha256": "c" * 64,
        "families": families,
        "crosswalk_record_count": 2,
        "exact_current_source_count": 2,
        "missing_current_source_count": 0,
        "invalid_donor_id_count": 0,
        "not_applicable_count": 0,
        "candidate_count": 1,
        "rejected_count": 0,
        "unresolved_count": 0,
        "tentatively_verified_count": 1,
        "verified_count": 0,
    }
    cov = LinguisticCrosswalkCoverageV1.model_validate(
        {**content, "coverage_content_sha256": _cov_sha256(content)}
    )
    assert cov.tentatively_verified_count == 1
    assert cov.verified_count == 0


def test_checkpoint_rejects_same_model_or_tampered_outcome(tmp_path: Path) -> None:
    pass_ok = DonorMappingReviewPassV1(verdict="supports", rationale="matches definition")
    pass_no = DonorMappingReviewPassV1(verdict="contradicts", rationale="unrelated frame")

    with pytest.raises(ValidationError, match="different models"):
        DonorMappingReviewCheckpointV1(
            record_id="lcx1_" + "0" * 24,
            canonical_id="lc:buy_purchase",
            canonical_kind="predicate",
            model_a="model-x",
            model_b="model-x",
            pass_a=pass_ok,
            pass_b=pass_ok,
            outcome="tentatively_verified",
        )

    with pytest.raises(ValidationError, match="does not reconcile"):
        DonorMappingReviewCheckpointV1(
            record_id="lcx1_" + "0" * 24,
            canonical_id="lc:buy_purchase",
            canonical_kind="predicate",
            model_a="model-a",
            model_b="model-b",
            pass_a=pass_ok,
            pass_b=pass_no,
            outcome="tentatively_verified",
        )

    valid = DonorMappingReviewCheckpointV1(
        record_id="lcx1_" + "1" * 24,
        canonical_id="lc:buy_purchase",
        canonical_kind="predicate",
        model_a="model-a",
        model_b="model-b",
        pass_a=pass_ok,
        pass_b=pass_ok,
        outcome="tentatively_verified",
    )
    cp = tmp_path / "cp.jsonl"
    cp.write_text(valid.model_dump_json() + "\n" + valid.model_dump_json() + "\n", encoding="utf-8")
    with pytest.raises(LinguisticDonorReviewError, match="duplicate checkpoint record_id"):
        load_checkpointed_review_results_v1(cp)


def test_append_independent_review_rejects_unknown_and_mismatched_original() -> None:
    rid = _record_id(
        "lc:buy_purchase", "framenet_candidate", "Commerce_buy", "candidate_alignment", "ev:1"
    )
    orig = LinguisticCrosswalkRecordV1(
        record_id=rid,
        canonical_id="lc:buy_purchase",
        canonical_kind="predicate",
        source_key="framenet_candidate",
        source_id="Commerce_buy",
        relation="candidate_alignment",
        producer_method="llm",
        evidence_ref="ev:1",
        review_status="not_reviewed",
        source_identity_state="exact_current_source",
        state="candidate",
    )
    cw = LinguisticCrosswalkV1(
        donor_audit_sha256="a" * 64,
        input_mapping_count=1,
        reviewed_record_count=0,
        records=(orig,),
        candidate_count=1,
        rejected_count=0,
        unresolved_count=0,
        content_sha256=_cw_sha256((orig,)),
    )
    with pytest.raises(ValueError, match="unknown crosswalk record"):
        append_independent_reviewed_donor_records_v1(
            cw,
            reviewed_donor_mappings=(("lcx1_" + "f" * 24, "lc:buy_purchase", "predicate", "rejected"),),
        )
    with pytest.raises(ValueError, match="canonical identity does not match"):
        append_independent_reviewed_donor_records_v1(
            cw,
            reviewed_donor_mappings=((rid, "lc:other_pred", "predicate", "rejected"),),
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


def test_load_target_mappings_rejects_non_dict_jsonl_row(tmp_path: Path) -> None:
    p = tmp_path / "semantic_mappings.jsonl"
    p.write_text('["not", "a", "dict"]\n', encoding="utf-8")
    with pytest.raises(LinguisticBundleError, match="LINGUISTIC_BUNDLE_INVALID_SEMANTIC_MAPPINGS"):
        _load_target_mappings(p, "lc:buy_purchase")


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
        "build:\n  artifact_sha256:\n    predicate_types.jsonl: \"" + "a" * 64 + "\"\n"
        "content:\n  predicate_types: predicate_types.jsonl\n",
        encoding="utf-8",
    )
    with pytest.raises(SemanticConstructionError, match="DECLARED_ASSET_HASH_MISMATCH"):
        load_exact_pack_closure(tmp_path, PackRef(pack_id="linguistic_core", pack_version="0.1.0"))
