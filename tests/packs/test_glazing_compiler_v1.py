"""Deterministic unit tests for the v2 glazing + SUMO compiler and 2+1 verifier."""

from __future__ import annotations

import json
from pathlib import Path

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    ExternalLinkV2,
    HierarchyEdgeV2,
    VerticalSlicePackV2,
    _rank_framenet_candidates,
    export_v2_pack,
    load_sumo_wordnet_verb_map,
)
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS
from linguistic_core.multi_model_verifier_v1 import (
    GapFillJudgmentV1,
    LinkAuditJudgmentV1,
    reconcile_audit_judgments,
    reconcile_gap_judgments,
    reconcile_three_audit_judgments,
    reconcile_three_gap_judgments,
)


def test_load_sumo_wordnet_verb_map_parses_exact_and_subsumed(tmp_path: Path) -> None:
    wn_dir = tmp_path / "WordNetMappings"
    wn_dir.mkdir()
    (wn_dir / "index.sense").write_text(
        "buy%2:40:00:: 02207206 1 102\nacquire%2:40:00:: 02210855 1 34\n",
        encoding="utf-8",
    )
    (wn_dir / "WordNetMappings30-verb.txt").write_text(
        "; comment line\n"
        "02207206 40 v 01 buy 0 000 | obtain by purchase &%Buying=\n"
        "02210855 40 v 01 acquire 0 000 | come into possession of &%Getting+\n",
        encoding="utf-8",
    )

    sense_to_offset, offset_to_sumo = load_sumo_wordnet_verb_map(tmp_path)
    assert sense_to_offset["buy%2:40:00::"] == "02207206"
    assert offset_to_sumo["02207206"] == (("Buying", "exactMatch"),)
    assert offset_to_sumo["02210855"] == (("Getting", "narrowerThan"),)

    # ADR-0040 allowlist filters out unapproved SUMO terms
    _, filtered = load_sumo_wordnet_verb_map(tmp_path, approved_sumo_terms={"Buying"})
    assert filtered == {"02207206": (("Buying", "exactMatch"),)}


def test_rank_framenet_candidates_prioritizes_lu_and_token_overlap() -> None:
    fn_index = {
        "Commerce_buy": (
            "commercial purchase transaction by a buyer",
            ("Buyer", "Goods"),
            {"buy", "purchase"},
            {"commercial", "purchase", "transaction", "buyer", "goods"},
        ),
        "Motion": (
            "theme moves from source to goal",
            ("Theme", "Goal"),
            {"move", "go"},
            {"theme", "moves", "source", "goal"},
        ),
    }
    cands = _rank_framenet_candidates("buy", "purchase", ("buyer", "thing bought"), fn_index, top_k=2)
    assert cands[0].frame_name == "Commerce_buy"
    assert cands[0].score > 5.0


def test_reconcile_audit_judgments_two_and_three_models() -> None:
    exact = LinkAuditJudgmentV1(relation="exactMatch", rationale="same sense")
    close = LinkAuditJudgmentV1(relation="closeMatch", rationale="near match")
    narrower = LinkAuditJudgmentV1(relation="narrowerThan", rationale="subtype")
    incomp = LinkAuditJudgmentV1(relation="incompatibleWith", rationale="wrong sense")

    assert reconcile_audit_judgments(exact, exact) == ("exactMatch", "two_model_verified")
    assert reconcile_audit_judgments(exact, close) == ("closeMatch", "two_model_verified")
    assert reconcile_audit_judgments(close, narrower) == ("narrowerThan", "two_model_verified")
    assert reconcile_audit_judgments(incomp, incomp) == ("incompatibleWith", "rejected_by_two_models")
    assert reconcile_audit_judgments(close, incomp) == ("unverified_native", "two_model_disagreed")

    # 3rd tie-breaker majority
    assert reconcile_three_audit_judgments(close, incomp, exact) == (
        "closeMatch",
        "three_model_majority",
    )
    assert reconcile_three_audit_judgments(close, incomp, incomp) == (
        "incompatibleWith",
        "rejected_by_majority",
    )


def test_reconcile_gap_judgments_two_and_three_models() -> None:
    a = GapFillJudgmentV1(selected_frame="Giving_birth", relation="closeMatch", rationale="baby")
    b = GapFillJudgmentV1(selected_frame="Giving_birth", relation="exactMatch", rationale="birth")
    c = GapFillJudgmentV1(selected_frame="Delivery", relation="closeMatch", rationale="package")
    n = GapFillJudgmentV1(selected_frame="NONE", relation="incompatibleWith", rationale="none")

    assert reconcile_gap_judgments(a, b, {"Giving_birth", "Delivery"}) == (
        "Giving_birth",
        "closeMatch",
        "two_model_verified",
    )
    assert reconcile_gap_judgments(a, c, {"Giving_birth", "Delivery"}) == (
        None,
        "unverified_native",
        "two_model_disagreed",
    )
    assert reconcile_gap_judgments(n, n, {"Giving_birth"}) == (
        None,
        "incompatibleWith",
        "unresolved",
    )
    assert reconcile_three_gap_judgments(a, c, b, {"Giving_birth", "Delivery"}) == (
        "Giving_birth",
        "closeMatch",
        "three_model_majority",
    )
    assert reconcile_three_gap_judgments(a, n, n, {"Giving_birth"}) == (
        None,
        "incompatibleWith",
        "unresolved",
    )


def test_export_v2_pack_writes_jsonl_and_manifest_hashes(tmp_path: Path) -> None:
    pack = VerticalSlicePackV2(
        lemmas=("buy",),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:buy.01",
                propbank_id="buy.01",
                lemma="buy",
                name="purchase",
                aliases=("buy:v", "buying:n"),
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.buyer",
                        arg_position="ARG0",
                        local_name="buyer",
                        description="buyer",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Commerce_buy",
                        relation="exactMatch",
                        provenance="two_model_verified",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(
            HierarchyEdgeV2(
                sub_frame="Commerce_buy",
                super_frame="Getting",
                relation_type="Inherits from",
                role_transforms={"Buyer": "Recipient"},
            ),
        ),
    )
    hashes = export_v2_pack(pack, tmp_path / "0.4.0", version="0.4.0")
    assert set(hashes) == {
        "predicates.jsonl",
        "roles.jsonl",
        "external_links.jsonl",
        "hierarchy_edges.jsonl",
    }
    assert (tmp_path / "0.4.0" / "manifest.yaml").is_file()
    pred_row = json.loads((tmp_path / "0.4.0" / "predicates.jsonl").read_text().strip())
    assert pred_row["aliases"] == ["buy:v", "buying:n"]

    hashes_with_states = export_v2_pack(
        pack,
        tmp_path / "0.4.0-with-states",
        version="0.4.0",
        state_relations=CANONICAL_STATE_RELATIONS[:2],
    )
    assert "state_relations.jsonl" in hashes_with_states
    assert (tmp_path / "0.4.0-with-states" / "state_relations.jsonl").is_file()
