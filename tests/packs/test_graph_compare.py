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
    # Default: unreviewed shared FrameNet frame returns `related` (never auto-certifies opposites as `match`)
    assert cmp.relation == "related"
    assert cmp.shared_frame == "Getting"
    assert cmp.vocabulary_match_via == "rollup_frame:Getting"
    assert cmp.participant_overlap == 1.0
    assert len(cmp.aligned_roles) >= 2
    assert all(r.filler_match for r in cmp.aligned_roles)

    # Explicit opt-in still promotes role-aligned frame roll-up to `match`
    cmp_opt = compare_assertions(lc_050, a, b, allow_unreviewed_frame_equivalence=True)
    assert cmp_opt.relation == "match"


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

    # Exact content-token equality (ignoring corporate suffixes like "Inc.") matches "Meta Platforms" <-> "Meta Platforms, Inc.",
    # while partial-name subset ("Meta" vs "Meta AI" or "Meta Platforms") requires explicit EntityResolver resolution.
    c = _mk_assertion("e1", "owns", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta Platforms"),))
    d = _mk_assertion("e1", "Owned by", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta Platforms, Inc."),))
    cmp2 = compare_assertions(lc_050, c, d)
    assert cmp2.participant_overlap == 1.0

    e = _mk_assertion("e1", "owns", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta"),))
    f = _mk_assertion("e1", "owns", "lc.state:owned_by", kind="state_relation", bindings=(("lc.state.roledef.owned_by.owner", "Meta AI"),))
    cmp3 = compare_assertions(lc_050, e, f)
    assert cmp3.participant_overlap == 0.0
    assert cmp3.relation == "distinct"


def test_cross_graph_rejects_bare_pronoun_and_local_event_id_collisions(lc_050: LinguisticCoreV2) -> None:
    # Regression caught on multi-source UAP framing corpus:
    # 1) Unresolved bare pronouns ("He" in doc A vs "he" in doc B) must NOT match across graphs.
    a_pron = _mk_assertion("e1", "claims", "lc:claim.01", bindings=(("lc.roledef.claim.01.claimer_asserter", "He"),))
    b_pron = _mk_assertion("e1", "said", "lc:say.01", bindings=(("lc.roledef.say.01.sayer", "he"),))
    cmp_pron = compare_assertions(lc_050, a_pron, b_pron)
    assert cmp_pron.participant_overlap == 0.0
    assert cmp_pron.aligned_roles[0].filler_match is False

    # 2) Graph-local nested event IDs (`event:e2` in doc A vs `event:e2` in doc B) must NOT match
    #    by string equality when the referenced child assertions are unrelated!
    child_a = _mk_assertion("e2", "was informed", "lc:inform.01")
    child_b = _mk_assertion("e2", "create", "lc:launch.01")
    parent_a = ExtractedAssertionV1(
        assertion_id="e1",
        target_span="said",
        canonical_id="lc:say.01",
        canonical_kind="predicate",
        top_kind="Process",
        scope=ScopeJudgmentV1(),
        bindings=(
            RoleBindingV1(
                role_definition_id="lc.roledef.say.01.sayer",
                filler=FillerRefV1(filler_kind="reference", filler_id="Alice"),
            ),
            RoleBindingV1(
                role_definition_id="lc.roledef.say.01.utterance",
                filler=FillerRefV1(filler_kind="relation_assertion", filler_id="e2"),
            ),
        ),
        route_result=child_a.route_result,
    )
    parent_b = ExtractedAssertionV1(
        assertion_id="e1",
        target_span="proposed",
        canonical_id="lc:propose.01",
        canonical_kind="predicate",
        top_kind="Process",
        scope=ScopeJudgmentV1(),
        bindings=(
            RoleBindingV1(
                role_definition_id="lc.roledef.propose.01.proposer",
                filler=FillerRefV1(filler_kind="reference", filler_id="Bob"),
            ),
            RoleBindingV1(
                role_definition_id="lc.roledef.propose.01.proposition",
                filler=FillerRefV1(filler_kind="relation_assertion", filler_id="e2"),
            ),
        ),
        route_result=child_b.route_result,
    )
    ga = ExtractedGraphV1(text="Alice said she was informed.", assertions=(parent_a, child_a))
    gb = ExtractedGraphV1(text="Bob proposed to create it.", assertions=(parent_b, child_b))
    res = compare_graphs(lc_050, ga, gb, require_participant_overlap=True, min_participant_overlap=0.25)
    assert len(res.matches) == 0

    # 3) When the two referenced child assertions DO semantically match AND share participants,
    #    nested event filler alignment succeeds; when they have disjoint participants, it rejects!
    acq_pred = lc_050.get_predicate("acquire.01")
    buy_pred = lc_050.get_predicate("buy.01")
    assert acq_pred is not None and buy_pred is not None
    acq_r0 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG0")
    acq_r1 = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG1")
    buy_r0 = next(r.role_definition_id for r in buy_pred.roles if r.arg_position == "ARG0")
    buy_r1 = next(r.role_definition_id for r in buy_pred.roles if r.arg_position == "ARG1")

    child_c = _mk_assertion("e2", "acquired", "lc:acquire.01", bindings=((acq_r0, "Acme"), (acq_r1, "Beta")))
    child_d = _mk_assertion("e2", "acquired", "lc:acquire.01", bindings=((acq_r0, "Acme"), (acq_r1, "Beta")))
    gc = ExtractedGraphV1(text="Alice said Acme acquired Beta.", assertions=(parent_a, child_c))
    gd = ExtractedGraphV1(text="Bob proposed Acme acquired Beta.", assertions=(parent_b, child_d))
    res2 = compare_graphs(lc_050, gc, gd, require_participant_overlap=True, min_participant_overlap=0.25)
    # ADR-0048: inner child proposition matches (Acme acquired Beta == Acme acquired Beta),
    # while outer speech acts have disagreed speakers (Alice != Bob) -> distinct, NOT a match!
    assert len(res2.matches) == 1
    assert res2.matches[0].assertion_a_id == "e2" and res2.matches[0].assertion_b_id == "e2"

    # When both outer speakers ARE Alice and outer predicate is the same, both outer speech act and inner proposition match!
    parent_b_alice = ExtractedAssertionV1(
        assertion_id="e1",
        target_span="said",
        canonical_id="lc:say.01",
        canonical_kind="predicate",
        top_kind="Process",
        scope=ScopeJudgmentV1(),
        bindings=(
            RoleBindingV1(
                role_definition_id="lc.roledef.say.01.sayer",
                filler=FillerRefV1(filler_kind="reference", filler_id="Alice"),
            ),
            RoleBindingV1(
                role_definition_id="lc.roledef.say.01.utterance",
                filler=FillerRefV1(filler_kind="relation_assertion", filler_id="e2"),
            ),
        ),
        route_result=child_b.route_result,
    )
    gd_alice = ExtractedGraphV1(text="Alice said Acme acquired Beta.", assertions=(parent_b_alice, child_d))
    res2_same_speaker = compare_graphs(lc_050, gc, gd_alice, require_participant_overlap=True, min_participant_overlap=0.25)
    assert len(res2_same_speaker.matches) == 2
    parent_match = next(m for m in res2_same_speaker.matches if m.assertion_a_id == "e1" and m.assertion_b_id == "e1")
    assert any(r.shared_role == "utterance" and r.filler_match for r in parent_match.aligned_roles)

    child_disjoint = _mk_assertion("e2", "bought", "lc:buy.01", bindings=((buy_r0, "OtherCorp"), (buy_r1, "Gamma")))
    ge = ExtractedGraphV1(text="Bob proposed OtherCorp bought Gamma.", assertions=(parent_b, child_disjoint))
    res3 = compare_graphs(lc_050, gc, ge, require_participant_overlap=True, min_participant_overlap=0.25)
    assert len(res3.matches) == 0


def test_depth0_multi_fe_broader_fanout_and_state_role_direction(lc_050: LinguisticCoreV2) -> None:
    # 1) Multi-FE local role mapping at depth 0 must NOT drop secondary FEs (drain.01 vs ablate.01 on Removing:source)
    drain_pred = lc_050.get_predicate("drain.01")
    ablate_pred = lc_050.get_predicate("ablate.01")
    assert drain_pred is not None and ablate_pred is not None
    drain_src = next(r.role_definition_id for r in drain_pred.roles if r.local_name == "container")
    ablate_src = next(r.role_definition_id for r in ablate_pred.roles if "ablation" in r.local_name)
    a_drain = _mk_assertion("e1", "drained", "lc:drain.01", bindings=((drain_src, "tank"),))
    b_ablate = _mk_assertion("e1", "ablated", "lc:ablate.01", bindings=((ablate_src, "tank"),))
    cmp_fe = compare_assertions(lc_050, a_drain, b_ablate)
    assert cmp_fe.shared_frame == "Removing"
    assert any(r.shared_role == "source" and r.filler_match for r in cmp_fe.aligned_roles)

    # 2) Depth 0 must honor include_broader_links=False (abate.01 broaderThan vs add.02)
    abate = _mk_assertion("e1", "abated", "lc:abate.01")
    add = _mk_assertion("e1", "added", "lc:add.02")
    assert compare_assertions(lc_050, abate, add).relation == "distinct"
    cmp_broader = compare_assertions(lc_050, abate, add, include_broader_links=True)
    assert cmp_broader.vocabulary_match_via != "none"
    assert cmp_broader.relation == "undecidable"  # ADR-0048: zero bound arguments -> abstain!

    # 3) Depth 0 must honor max_direct_fanout (act.02 vs act.05 only share ultra-generic Intentionally_act, fanout 1406)
    act2 = _mk_assertion("e1", "acted", "lc:act.02")
    act5 = _mk_assertion("e1", "acted", "lc:act.05")
    assert compare_assertions(lc_050, act2, act5).relation == "distinct"
    cmp_unbounded = compare_assertions(lc_050, act2, act5, max_direct_fanout=None)
    assert cmp_unbounded.vocabulary_match_via != "none"
    assert cmp_unbounded.relation == "undecidable"  # ADR-0048: zero bound arguments -> abstain!

    # 4) Cross-linked state match must preserve role direction (swapped employer/employee -> 0.0 overlap)
    st_swapped = _mk_assertion(
        "e1",
        "works for",
        "lc.state:employer",
        kind="state_relation",
        bindings=(("lc.state.roledef.employer.employee", "Acme"), ("lc.state.roledef.employer.employer", "Alice")),
    )
    verb_emp = _mk_assertion(
        "e1",
        "employs",
        "lc:employ.01",
        related_states=("lc.state:employer",),
        bindings=(("lc.roledef.employ.01.employer", "Acme"), ("lc.roledef.employ.01.employee", "Alice")),
    )
    cmp_swap = compare_assertions(lc_050, st_swapped, verb_emp)
    assert cmp_swap.vocabulary_match_via == "cross_linked_state:lc.state:employer"
    assert len(cmp_swap.aligned_roles) == 2
    assert cmp_swap.participant_overlap == 0.0
