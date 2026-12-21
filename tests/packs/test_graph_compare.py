"""Deterministic offline unit tests for cross-passage assertion & graph comparison (`graph_compare.py`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from linguistic_core import (
    ExtractedAssertionV1,
    ExtractedGraphV1,
    LinguisticCoreV2,
    ScopeJudgmentV1,
    SumoRouteResultV1,
    compare_assertions,
    compare_graphs,
)
from linguistic_core.relation_assertion_v1 import FillerRefV1, RoleBindingV1


@pytest.fixture(scope="module")
def lc_050() -> LinguisticCoreV2:
    repo_root = Path(__file__).resolve().parents[2]
    return LinguisticCoreV2.load(repo_root / "ontology_packs" / "linguistic_core" / "0.5.0", verify_hashes=True)


def _mk_assertion(
    aid: str,
    span: str,
    canonical_id: str,
    *,
    kind: str = "predicate",
    scope: ScopeJudgmentV1 | None = None,
    bindings: tuple[tuple[str, str], ...] = (),
    related_states: tuple[str, ...] = (),
) -> ExtractedAssertionV1:
    dummy_route = SumoRouteResultV1(
        sentence=span,
        target=span,
        top_kind="Relation" if kind == "state_relation" else "Process",
        top_kind_probs={"Process": 1.0},
        scope=scope or ScopeJudgmentV1(),
        winning_sumo_leaves=(),
        candidate_ids=(canonical_id,),
        selected_id=canonical_id,
        selected_probs={canonical_id: 1.0},
        confidence=1.0,
        jev_calls=1,
        latency_s=0.01,
        cost_usd=0.0,
    )
    return ExtractedAssertionV1(
        assertion_id=aid,
        target_span=span,
        canonical_id=canonical_id,
        canonical_kind=kind,  # type: ignore[arg-type]
        top_kind=dummy_route.top_kind,
        scope=scope or ScopeJudgmentV1(),
        related_state_ids=related_states,
        bindings=tuple(
            RoleBindingV1(role_definition_id=rid, filler=FillerRefV1(filler_kind="reference", filler_id=val))
            for rid, val in bindings
        ),
        route_result=dummy_route,
    )


def test_rollup_paraphrase_match_aligns_roles_via_framenet_role_maps(lc_050: LinguisticCoreV2) -> None:
    buy_pred = lc_050.get_predicate("buy.01")
    acq_pred = lc_050.get_predicate("acquire.01")
    assert buy_pred is not None and acq_pred is not None
    buy_r0 = next(r.role_definition_id for r in buy_pred.roles if r.arg_position == "ARG0")
    buy_r1 = next(r.role_definition_id for r in buy_pred.roles if r.arg_position == "ARG1")
    acq_r0 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG0")
    acq_r1 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG1")

    a = _mk_assertion("e1", "bought", "lc:buy.01", bindings=((buy_r0, "Acme"), (buy_r1, "Beta")))
    b = _mk_assertion("e1", "acquisition", "lc:acquire.01", bindings=((acq_r0, "Acme"), (acq_r1, "Beta")))

    cmp = compare_assertions(lc_050, a, b)
    assert cmp.relation == "match"
    assert cmp.shared_frame == "Getting"
    assert cmp.vocabulary_match_via == "rollup_frame:Getting"
    assert cmp.participant_overlap == 1.0
    assert len(cmp.aligned_roles) >= 2
    assert all(r.filler_match for r in cmp.aligned_roles)


def test_state_crosslink_match_and_opposite_blocking(lc_050: LinguisticCoreV2) -> None:
    # lc.state:employer matches lc:employ.01 via related_predicate_ids
    st = _mk_assertion(
        "e1",
        "works for",
        "lc.state:employer",
        kind="state_relation",
        bindings=(("lc.state.roledef.employer.employee", "Alice"), ("lc.state.roledef.employer.employer", "Acme")),
    )
    verb = _mk_assertion(
        "e1",
        "employs",
        "lc:employ.01",
        related_states=("lc.state:employer",),
        bindings=(("lc.roledef.employ.01.employer", "Acme"), ("lc.roledef.employ.01.employee", "Alice")),
    )
    cmp = compare_assertions(lc_050, st, verb)
    assert cmp.relation == "match"
    assert cmp.vocabulary_match_via == "cross_linked_state:lc.state:employer"
    assert cmp.participant_overlap == 1.0

    # Opposites hire.01 vs fire.02 remain distinct under max_target_fanout=100
    hire = _mk_assertion("e1", "hired", "lc:hire.01")
    fire = _mk_assertion("e1", "fired", "lc:fire.02")
    assert compare_assertions(lc_050, hire, fire).relation == "distinct"


def test_polarity_contradiction_modality_divergence_and_participant_filter(lc_050: LinguisticCoreV2) -> None:
    acq_pred = lc_050.get_predicate("acquire.01")
    assert acq_pred is not None
    r0 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG0")
    r1 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG1")

    g_affirmed = ExtractedGraphV1(
        text="Acme acquired Beta.",
        assertions=(
            _mk_assertion(
                "e1",
                "acquired",
                "lc:acquire.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
                bindings=((r0, "Acme"), (r1, "Beta")),
            ),
        ),
    )
    g_negated_and_planned = ExtractedGraphV1(
        text="Acme did not acquire Beta; Acme agreed to acquire Gamma.",
        assertions=(
            _mk_assertion(
                "e1",
                "acquire",
                "lc:acquire.01",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
                bindings=((r0, "Acme"), (r1, "Beta")),
            ),
            _mk_assertion(
                "e2",
                "acquire",
                "lc:acquire.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="agreed", aspect="prospective"),
                bindings=((r0, "Acme"), (r1, "Beta")),
            ),
            _mk_assertion(
                "e3",
                "acquire",
                "lc:acquire.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
                bindings=((r0, "OtherCorp"), (r1, "Gamma")),
            ),
        ),
    )

    res = compare_graphs(lc_050, g_affirmed, g_negated_and_planned, require_participant_overlap=True)
    # e3 has different participants (OtherCorp/Gamma) so participant_overlap=0.0 is filtered out!
    assert len(res.matches) == 0
    assert len(res.polarity_contradictions) == 1
    assert res.polarity_contradictions[0].assertion_b_id == "e1"
    assert len(res.modality_divergences) == 1
    assert res.modality_divergences[0].assertion_b_id == "e2"


def test_filler_match_rejects_pronoun_substring_false_positives(lc_050: LinguisticCoreV2) -> None:
    # Regression caught on live Wikipedia (Satya Nadella vs Microsoft):
    # "He" must NEVER match "The company" via character substring ("he" in "the")!
    a = _mk_assertion("e1", "became", "lc:become.01", bindings=(("lc.roledef.become.01.entity_changing", "He"),))
    b = _mk_assertion("e1", "became", "lc:become.01", bindings=(("lc.roledef.become.01.entity_changing", "The company"),))
    cmp = compare_assertions(lc_050, a, b)
    assert cmp.participant_overlap == 0.0
    assert cmp.aligned_roles[0].filler_match is False

    # Whole-token containment still matches "Meta" <-> "Meta Platforms, Inc."
    c = _mk_assertion("e1", "owns", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta"),))
    d = _mk_assertion("e1", "Owned by", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta Platforms, Inc."),))
    cmp2 = compare_assertions(lc_050, c, d)
    assert cmp2.participant_overlap == 1.0
