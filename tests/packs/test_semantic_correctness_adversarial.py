"""ADR-0048 Adversarial Minimal-Pair Suite: Logical Eligibility, Abstention, Mapping Loss & Compiler Role Uniqueness.

Varies one semantic dimension at a time (subject, object, role order, unresolved pronoun, time window,
modality/commitment, nested attribution, lossy roll-up, and candidate retrieval separation) so similarity
can never silently masquerade as logical equivalence or strict contradiction.
"""

from __future__ import annotations

import json
from collections import Counter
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
    propose_event_pairs,
)
from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    VerticalSlicePackV2,
    export_v2_pack,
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
    event_bindings: tuple[tuple[str, str], ...] = (),
    valid_at: str | None = None,
    invalid_at: str | None = None,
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
    all_bindings = [
        RoleBindingV1(role_definition_id=rid, filler=FillerRefV1(filler_kind="reference", filler_id=val))
        for rid, val in bindings
    ] + [
        RoleBindingV1(role_definition_id=rid, filler=FillerRefV1(filler_kind="relation_assertion", filler_id=val))
        for rid, val in event_bindings
    ]
    return ExtractedAssertionV1(
        assertion_id=aid,
        target_span=span,
        canonical_id=canonical_id,
        canonical_kind=kind,  # type: ignore[arg-type]
        top_kind=dummy_route.top_kind,
        scope=scope or ScopeJudgmentV1(),
        bindings=tuple(all_bindings),
        valid_at=valid_at,
        invalid_at=invalid_at,
        route_result=dummy_route,
    )


def test_p0_subject_and_attribute_flips_never_produce_false_contradiction(lc_050: LinguisticCoreV2) -> None:
    """Exact reproduction from external review: 'Alice is awake' vs 'Bob is not awake' MUST NOT contradict."""
    alice_awake = ExtractedGraphV1(
        text="Alice is awake.",
        assertions=(
            _mk_assertion(
                "e1",
                "is",
                "lc.state:attribute",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.attribute.subject", "Alice"),
                    ("lc.state.roledef.attribute.object", "awake"),
                ),
            ),
        ),
    )
    alice_not_awake = ExtractedGraphV1(
        text="Alice is not awake.",
        assertions=(
            _mk_assertion(
                "e1",
                "is not",
                "lc.state:attribute",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.attribute.subject", "Alice"),
                    ("lc.state.roledef.attribute.object", "awake"),
                ),
            ),
        ),
    )
    bob_not_awake = ExtractedGraphV1(
        text="Bob is not awake.",
        assertions=(
            _mk_assertion(
                "e1",
                "is not",
                "lc.state:attribute",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.attribute.subject", "Bob"),
                    ("lc.state.roledef.attribute.object", "awake"),
                ),
            ),
        ),
    )
    bob_not_hungry = ExtractedGraphV1(
        text="Bob is not hungry.",
        assertions=(
            _mk_assertion(
                "e1",
                "is not",
                "lc.state:attribute",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.attribute.subject", "Bob"),
                    ("lc.state.roledef.attribute.object", "hungry"),
                ),
            ),
        ),
    )

    # 1. Alice is awake vs Alice is not awake -> STRICT polarity_contradiction (temporal_status="unknown")
    c1 = compare_graphs(lc_050, alice_awake, alice_not_awake)
    assert len(c1.polarity_contradictions) == 1
    assert c1.polarity_contradictions[0].temporal_status == "unknown"
    assert c1.polarity_contradictions[0].unmatched_roles == ()

    # 2. Alice is awake vs Bob is not awake -> DISTINCT (0 contradictions, even with default compare_graphs!)
    c2 = compare_graphs(lc_050, alice_awake, bob_not_awake)
    assert len(c2.polarity_contradictions) == 0
    assert len(c2.matches) == 0
    raw2 = compare_assertions(lc_050, alice_awake.assertions[0], bob_not_awake.assertions[0])
    assert raw2.relation == "distinct"
    assert raw2.reason.startswith("argument_mismatch(")
    assert any("Alice!=Bob" in u for u in raw2.unmatched_roles)

    # 3. Alice is awake vs Bob is not hungry -> DISTINCT (even with default compare_graphs!)
    c3 = compare_graphs(lc_050, alice_awake, bob_not_hungry)
    assert len(c3.polarity_contradictions) == 0
    assert len(c3.matches) == 0

    # 4. Candidate retrieval `propose_event_pairs()` STILL retrieves vocabulary-compatible pairs for EntityResolver
    cands = propose_event_pairs(lc_050, alice_awake, bob_not_awake)
    assert len(cands) == 1
    assert cands[0].vocabulary_match_via == "exact_id:lc.state:attribute"


def test_object_flip_role_reversal_and_unresolved_pronoun_abstention(lc_050: LinguisticCoreV2) -> None:
    acq = lc_050.get_predicate("acquire.01")
    assert acq is not None
    r0 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG0")
    r1 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG1")

    alice_acme = _mk_assertion("e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"), (r1, "Acme")))
    alice_not_beta = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
        bindings=((r0, "Alice"), (r1, "Beta")),
    )
    acme_not_alice = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
        bindings=((r0, "Acme"), (r1, "Alice")),
    )
    he_not_acme = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
        bindings=((r0, "He"), (r1, "Acme")),
    )

    # Object flip (Acme vs Beta): distinct, NOT contradiction
    assert compare_assertions(lc_050, alice_acme, alice_not_beta).relation == "distinct"
    # Swapped roles (Alice acquired Acme vs Acme did not acquire Alice): distinct, NOT contradiction
    assert compare_assertions(lc_050, alice_acme, acme_not_alice).relation == "distinct"
    # Unresolved pronoun (He vs Alice): explicit abstention -> undecidable!
    cmp_pron = compare_assertions(lc_050, alice_acme, he_not_acme)
    assert cmp_pron.relation == "undecidable"
    assert cmp_pron.reason.startswith("unresolved_argument(")


def test_same_proposition_different_time_modality_and_attribution(lc_050: LinguisticCoreV2) -> None:
    """Reviewer's 5-sentence identity matrix: 2020 vs 2025, attempted, possible-negated, Bob claimed."""
    acq = lc_050.get_predicate("acquire.01")
    assert acq is not None
    r0 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG0")
    r1 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG1")

    acq_2020 = _mk_assertion(
        "e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"), (r1, "Acme")), valid_at="2020-01-01", invalid_at="2020-12-31"
    )
    acq_2025 = _mk_assertion(
        "e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"), (r1, "Acme")), valid_at="2025-01-01", invalid_at="2025-12-31"
    )
    not_acq_2020 = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
        bindings=((r0, "Alice"), (r1, "Acme")),
        valid_at="2020-01-01",
        invalid_at="2020-12-31",
    )
    attempted = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="affirmed", modality="attempted", aspect="completed"),
        bindings=((r0, "Alice"), (r1, "Acme")),
    )
    possible_yes = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="affirmed", modality="possible", aspect="prospective"),
        bindings=((r0, "Alice"), (r1, "Acme")),
    )
    possible_no = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="possible", aspect="prospective"),
        bindings=((r0, "Alice"), (r1, "Acme")),
    )

    # 1. Same polarity + disjoint years (2020 vs 2025) -> temporal_change, NOT match!
    cmp_years = compare_assertions(lc_050, acq_2020, acq_2025)
    assert cmp_years.relation == "temporal_change"
    assert cmp_years.temporal_status == "disjoint"

    # 2. Opposite polarity + confirmed overlapping year (2020 vs 2020) -> strict contradiction + confirmed_overlap!
    cmp_same_yr = compare_assertions(lc_050, acq_2020, not_acq_2020)
    assert cmp_same_yr.relation == "polarity_contradiction"
    assert cmp_same_yr.temporal_status == "confirmed_overlap"

    # 3. Actual vs attempted -> modality_divergence
    assert compare_assertions(lc_050, acq_2020, attempted).relation == "modality_divergence"

    # 4. Actual affirmed vs possible negated -> modality_divergence (NOT strict factual contradiction!)
    cmp_pos_neg = compare_assertions(lc_050, acq_2020, possible_no)
    assert cmp_pos_neg.relation == "modality_divergence"
    assert cmp_pos_neg.reason.startswith("non_actual_polarity_contrast(")

    # 5. Possible affirmed vs possible negated ("might acquire" vs "might not acquire") -> compatible modality_divergence!
    assert compare_assertions(lc_050, possible_yes, possible_no).relation == "modality_divergence"

    # 6. Outer attributed claim ("Bob claimed Alice acquired Acme") vs bare assertion ("Alice acquired Acme")
    claim_outer = _mk_assertion(
        "e_outer",
        "claimed",
        "lc:claim.01",
        bindings=(("lc.roledef.claim.01.claimer_asserter", "Bob"),),
        event_bindings=(("lc.roledef.claim.01.thing_claimed", "e1"),),
    )
    assert compare_assertions(lc_050, claim_outer, acq_2020).relation == "distinct"


def test_lossy_framenet_rollup_abstains_instead_of_dropping_bound_price(lc_050: LinguisticCoreV2) -> None:
    """ADR-0048: rolling buy.01 -> Getting drops bound price_paid -> abstains as undecidable."""
    buy_pred = lc_050.get_predicate("buy.01")
    acq_pred = lc_050.get_predicate("acquire.01")
    assert buy_pred is not None and acq_pred is not None
    b_buyer = next(r.role_definition_id for r in buy_pred.roles if r.local_name == "buyer")
    b_thing = next(r.role_definition_id for r in buy_pred.roles if r.local_name == "thing_bought")
    b_price = next(r.role_definition_id for r in buy_pred.roles if r.local_name == "price_paid")
    a_agent = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG0")
    a_thing = next(r.role_definition_id for r in acq_pred.roles if r.arg_position == "ARG1")

    buy_with_price = _mk_assertion(
        "e1",
        "bought",
        "lc:buy.01",
        bindings=((b_buyer, "Acme"), (b_thing, "Beta"), (b_price, "$50M")),
    )
    not_acq = _mk_assertion(
        "e1",
        "acquire",
        "lc:acquire.01",
        scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
        bindings=((a_agent, "Acme"), (a_thing, "Beta")),
    )
    cmp = compare_assertions(lc_050, buy_with_price, not_acq)
    assert cmp.relation == "undecidable"
    assert cmp.mapping_lossy is True
    assert "a:price_paid" in cmp.dropped_roles
    assert cmp.reason.startswith("lossy_rollup_dropped_roles(")


def test_compiler_refuses_duplicate_roles_and_050_pack_has_unique_roles(tmp_path: Path) -> None:
    """Issue #33 compiler guardrail + 0.5.0 pack uniqueness & lc:down.03 audit."""
    bad_dup_id = VerticalSlicePackV2(
        lemmas=("be",),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:be.01",
                propbank_id="be.01",
                lemma="be",
                name="copula",
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.be.01.attribute",
                        arg_position="ARG1",
                        local_name="topic",
                        description="topic",
                    ),
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.be.01.attribute",
                        arg_position="ARG2",
                        local_name="comment",
                        description="comment",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(),
    )
    with pytest.raises(ValueError, match="DUPLICATE_ROLE_DEFINITION_ID"):
        export_v2_pack(bad_dup_id, tmp_path / "bad_id")

    bad_dup_local = VerticalSlicePackV2(
        lemmas=("be",),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:be.01",
                propbank_id="be.01",
                lemma="be",
                name="copula",
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.be.01.a",
                        arg_position="ARG1",
                        local_name="attribute",
                        description="topic",
                    ),
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.be.01.b",
                        arg_position="ARG2",
                        local_name="attribute",
                        description="comment",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(),
    )
    with pytest.raises(ValueError, match="DUPLICATE_ROLE_LOCAL_NAME"):
        export_v2_pack(bad_dup_local, tmp_path / "bad_local")

    # Audit published 0.5.0 pack directly: 24,353 unique role_definition_ids & local_names
    repo_root = Path(__file__).resolve().parents[2]
    rows = [
        json.loads(line)
        for line in (repo_root / "ontology_packs" / "linguistic_core" / "0.5.0" / "roles.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    assert len(rows) == 24353
    assert len({(r["predicate_id"], r["role_definition_id"]) for r in rows}) == len(rows)
    assert len({(r["predicate_id"], r["local_name"]) for r in rows}) == len(rows)

    # Confirm Issue #33's be.01 has distinct topic & comment roles, and down.03's upstream dual ARG4 preserves both slots
    be_roles = {r["local_name"] for r in rows if r["predicate_id"] == "lc:be.01"}
    assert {"topic", "comment"} <= be_roles
    down_arg4 = [r for r in rows if r["predicate_id"] == "lc:down.03" and r["arg_position"] == "ARG4"]
    assert {r["local_name"] for r in down_arg4} == {"axis", "anchor"}
    arg_pos_dups = [k for k, v in Counter((r["predicate_id"], r["arg_position"]) for r in rows).items() if v > 1]
    assert arg_pos_dups == [("lc:down.03", "ARG4")]


def test_shared_framenet_opposites_never_match_or_contradict(lc_050: LinguisticCoreV2) -> None:
    """Opposites in the same FrameNet frame (increase/decrease, win/lose, love/hate, buy/steal) return `related`."""
    def _mk_pred(cid: str, pol: str, role_vals: list[tuple[int, str]]) -> ExtractedAssertionV1:
        p = lc_050.get_predicate(cid)
        assert p is not None
        return _mk_assertion(
            "e1",
            cid,
            cid,
            scope=ScopeJudgmentV1(polarity=pol, modality="actual", aspect="completed"),  # type: ignore[arg-type]
            bindings=tuple((p.roles[idx].role_definition_id, val) for idx, val in role_vals),
        )

    pairs = [
        (_mk_pred("lc:increase.01", "affirmed", [(1, "rates")]), _mk_pred("lc:decrease.01", "affirmed", [(1, "rates")])),
        (_mk_pred("lc:increase.01", "affirmed", [(1, "rates")]), _mk_pred("lc:decrease.01", "negated", [(1, "rates")])),
        (_mk_pred("lc:win.01", "affirmed", [(0, "Alice"), (1, "race")]), _mk_pred("lc:lose.03", "affirmed", [(0, "Alice"), (1, "race")])),
        (_mk_pred("lc:love.01", "affirmed", [(0, "Alice"), (1, "Bob")]), _mk_pred("lc:hate.01", "affirmed", [(0, "Alice"), (1, "Bob")])),
        (_mk_pred("lc:buy.01", "affirmed", [(0, "Alice"), (1, "car")]), _mk_pred("lc:steal.01", "negated", [(0, "Alice"), (1, "car")])),
    ]
    for a, b in pairs:
        cmp = compare_assertions(lc_050, a, b)
        assert cmp.relation in ("related", "undecidable"), f"{a.canonical_id} vs {b.canonical_id} got {cmp.relation}"
        assert cmp.relation not in ("match", "polarity_contradiction")


def test_asymmetric_unbound_roles_nested_contradiction_multi_filler_and_unicode(lc_050: LinguisticCoreV2) -> None:
    """Guard against asymmetric missing roles, contradictory nested events, multi-filler truncation, and Unicode names."""
    acq = lc_050.get_predicate("acquire.01")
    own = lc_050.get_predicate("own.01")
    assert acq is not None and own is not None
    r0 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG0")
    r1 = next(r.role_definition_id for r in acq.roles if r.arg_position == "ARG1")

    # 1. Asymmetric unbound role: "Alice acquired [unbound]" vs "Alice did not acquire Beta" -> undecidable!
    a_unbound = _mk_assertion("e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"),))
    b_bound = _mk_assertion(
        "e1", "acquire", "lc:acquire.01", scope=ScopeJudgmentV1(polarity="negated"), bindings=((r0, "Alice"), (r1, "Beta"))
    )
    cmp_asym = compare_assertions(lc_050, a_unbound, b_bound)
    assert cmp_asym.relation == "undecidable"
    assert cmp_asym.reason.startswith("asymmetric_unbound_roles(")

    # 2. Cross-linked state with unaligned object role: "Meta owns WhatsApp" vs "Instagram is not owned by Meta" -> undecidable!
    a_own = _mk_assertion(
        "e1", "owns", "lc:own.01", bindings=((own.roles[0].role_definition_id, "Meta"), (own.roles[1].role_definition_id, "WhatsApp"))
    ).model_copy(update={"related_state_ids": ("lc.state:owned_by",)})
    b_own = _mk_assertion(
        "e1",
        "owned by",
        "lc.state:owned_by",
        kind="state_relation",
        scope=ScopeJudgmentV1(polarity="negated"),
        bindings=(("lc.state.roledef.owned_by.owned_entity", "Instagram"), ("lc.state.roledef.owned_by.owner", "Meta")),
    )
    assert compare_assertions(lc_050, a_own, b_own).relation == "undecidable"

    # 3. Nested contradictory child events must NEVER make outer claims match!
    g_claim_yes = ExtractedGraphV1(
        text="Bob claimed Alice acquired Acme.",
        assertions=(
            _mk_assertion("e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"), (r1, "Acme"))),
            _mk_assertion(
                "e2",
                "claimed",
                "lc:claim.01",
                bindings=(("lc.roledef.claim.01.claimer_asserter", "Bob"),),
                event_bindings=(("lc.roledef.claim.01.thing_claimed", "e1"),),
            ),
        ),
    )
    g_claim_no = ExtractedGraphV1(
        text="Bob claimed Alice did not acquire Acme.",
        assertions=(
            _mk_assertion(
                "e1", "acquire", "lc:acquire.01", scope=ScopeJudgmentV1(polarity="negated"), bindings=((r0, "Alice"), (r1, "Acme"))
            ),
            _mk_assertion(
                "e2",
                "claimed",
                "lc:claim.01",
                bindings=(("lc.roledef.claim.01.claimer_asserter", "Bob"),),
                event_bindings=(("lc.roledef.claim.01.thing_claimed", "e1"),),
            ),
        ),
    )
    cmp_nested = compare_graphs(lc_050, g_claim_yes, g_claim_no)
    assert len(cmp_nested.matches) == 0
    assert len(cmp_nested.polarity_contradictions) == 1

    # 4. Multi-filler role comparison is order-independent and never drops fillers after index 0
    a_multi = _mk_assertion("e1", "acquired", "lc:acquire.01", bindings=((r0, "Alice"), (r0, "Bob"), (r1, "Acme")))
    b_multi_diff = _mk_assertion(
        "e1", "acquire", "lc:acquire.01", scope=ScopeJudgmentV1(polarity="negated"), bindings=((r0, "Alice"), (r0, "Carol"), (r1, "Acme"))
    )
    b_multi_reordered = _mk_assertion("e1", "acquired", "lc:acquire.01", bindings=((r0, "Bob"), (r0, "Alice"), (r1, "Acme")))
    assert compare_assertions(lc_050, a_multi, b_multi_diff).relation == "distinct"
    assert compare_assertions(lc_050, a_multi, b_multi_reordered).relation == "match"

    # 5. Symmetric state relation (spouse(Alice, Bob) == spouse(Bob, Alice)) + Unicode names
    sp_a = _mk_assertion(
        "e1", "married", "lc.state:spouse", kind="state_relation",
        bindings=(("lc.state.roledef.spouse.subject", "Иван Иванов"), ("lc.state.roledef.spouse.object", "Анна Петрова")),
    )
    sp_b = _mk_assertion(
        "e1", "married", "lc.state:spouse", kind="state_relation",
        bindings=(("lc.state.roledef.spouse.subject", "Анна Петрова"), ("lc.state.roledef.spouse.object", "Иван Иванов")),
    )
    assert compare_assertions(lc_050, sp_a, sp_b).relation == "match"


def test_pronoun_overwrite_directed_part_of_fts_reingest_and_temporal_determinism(lc_050: LinguisticCoreV2) -> None:
    """Reproduce and verify fixes for multi-speaker pronouns, directed is_related, FTS re-ingest, and temporal determinism."""
    from linguistic_core import ArgumentMetadataV1, EntityResolver, intervals_overlap, parse_temporal_interval

    # 1. Multi-speaker document with repeated "he" must NOT overwrite earlier speaker in EntityResolver
    g_two = ExtractedGraphV1(
        text="Grusch testified he saw craft. Kirkpatrick said he found nothing.",
        assertions=(
            _mk_assertion(
                "e1", "saw", "lc:see.01",
                bindings=(("lc.roledef.see.01.viewer", "he"), ("lc.roledef.see.01.thing_viewed", "craft")),
            ).model_copy(
                update={
                    "argument_metadata": (
                        ArgumentMetadataV1(
                            role_definition_id="lc.roledef.see.01.viewer",
                            surface_text="he",
                            reference_kind="individual",
                            antecedent_text="Grusch",
                        ),
                    )
                }
            ),
            _mk_assertion(
                "e2", "found", "lc:find.01",
                bindings=(("lc.roledef.find.01.finder", "he"), ("lc.roledef.find.01.thing_found", "nothing")),
            ).model_copy(
                update={
                    "argument_metadata": (
                        ArgumentMetadataV1(
                            role_definition_id="lc.roledef.find.01.finder",
                            surface_text="he",
                            reference_kind="individual",
                            antecedent_text="Kirkpatrick",
                        ),
                    )
                }
            ),
        ),
    )
    g_other = ExtractedGraphV1(
        text="Kirkpatrick did not see craft.",
        assertions=(
            _mk_assertion(
                "e1", "see", "lc:see.01",
                scope=ScopeJudgmentV1(polarity="negated"),
                bindings=(("lc.roledef.see.01.viewer", "Kirkpatrick"), ("lc.roledef.see.01.thing_viewed", "craft")),
            ),
        ),
    )
    with EntityResolver(":memory:") as er:
        er.ingest_graph("doc1", g_two)
        er.ingest_graph("doc2", g_other)
        # Re-ingesting doc2 must NOT duplicate mentions_fts rows
        fts_before = er._conn.execute("SELECT COUNT(*) FROM mentions_fts").fetchone()[0]
        er.ingest_graph("doc2", g_other)
        fts_after = er._conn.execute("SELECT COUNT(*) FROM mentions_fts").fetchone()[0]
        assert fts_after == fts_before

        # Directed part_of must NOT return True in reversed direction
        er.record_entity_relation("AARO", "lc.state:part_of", "Department of Defense")
        snap = er.resolve()
        assert snap.is_related("AARO", "Department of Defense", relation_id="lc.state:part_of") is True
        assert snap.is_related("Department of Defense", "AARO", relation_id="lc.state:part_of") is False
        assert snap.is_related("Department of Defense", "AARO", relation_id="lc.state:part_of", directed=False) is True

        cmp = compare_graphs(lc_050, g_two, g_other, resolution=snap, doc_a_id="doc1", doc_b_id="doc2")
        assert len(cmp.polarity_contradictions) == 0

    # 2. Temporal determinism & exclusive "after YYYY" + decade support
    iv_after = parse_temporal_interval("after 2023")
    iv_2023 = parse_temporal_interval("in 2023")
    assert iv_after is not None and iv_after.valid_at == "2024-01-01" and iv_after.invalid_at is None
    assert intervals_overlap(iv_after, iv_2023) is False

    iv_90s = parse_temporal_interval("in the 1990s")
    assert iv_90s is not None and iv_90s.valid_at == "1990-01-01" and iv_90s.invalid_at == "1999-12-31"
    assert intervals_overlap(iv_90s, parse_temporal_interval("in 1995")) is True

    # Without reference_time, relative/year-less expressions MUST return None (never anchor to system clock!)
    assert parse_temporal_interval("March 15") is None
    assert parse_temporal_interval("yesterday") is None
    assert parse_temporal_interval("5 years") is None
