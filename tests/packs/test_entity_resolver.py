"""Offline unit tests for ADR-0044: local reference guardrails, reversible SQLite EntityResolver, and quantified comparison."""

from __future__ import annotations

from pathlib import Path

import pytest

from linguistic_core import (
    ArgumentMetadataV1,
    EntityResolver,
    ExtractedAssertionV1,
    ExtractedGraphV1,
    LinguisticCoreV2,
    ScopeJudgmentV1,
    SumoRouteResultV1,
    compare_graphs,
)
from linguistic_core.entity_resolver import extract_explicit_acronyms
from linguistic_core.multi_event_extractor import _sanitize_local_antecedent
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
    metadata: tuple[ArgumentMetadataV1, ...] = (),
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
        bindings=tuple(
            RoleBindingV1(role_definition_id=rid, filler=FillerRefV1(filler_kind="reference", filler_id=val))
            for rid, val in bindings
        ),
        argument_metadata=metadata,
        route_result=dummy_route,
    )


def test_local_antecedent_guardrails_reject_invented_names_and_possessive_collapse() -> None:
    passage = "Grusch testified that his office had not received the documents. He repeated his claims."
    # Valid in-passage pronoun antecedent
    assert _sanitize_local_antecedent(passage, "He", "Grusch") == "Grusch"
    # Invented world name absent from passage is rejected
    assert _sanitize_local_antecedent(passage, "his office", "All-domain Anomaly Resolution Office") is None
    # Possessive NP ("his office") must NOT collapse onto the possessor ("Grusch")
    assert _sanitize_local_antecedent(passage, "his office", "Grusch") is None
    # Bare pronoun cannot be an antecedent
    assert _sanitize_local_antecedent(passage, "He", "he") is None


def test_homonym_splitting_blocks_merge_on_conflicting_birthdates_and_keeps_graphs_separate(
    lc_050: LinguisticCoreV2,
) -> None:
    g_a = ExtractedGraphV1(
        text="Alex Morgan (born 1962) works for Acme.",
        assertions=(
            _mk_assertion(
                "e1",
                "works for",
                "lc.state:employer",
                kind="state_relation",
                bindings=(
                    ("lc.state.roledef.employer.employee", "Alex Morgan"),
                    ("lc.state.roledef.employer.employer", "Acme"),
                ),
            ),
        ),
    )
    g_b = ExtractedGraphV1(
        text="Alex Morgan (born 1988) works for Acme.",
        assertions=(
            _mk_assertion(
                "e1",
                "works for",
                "lc.state:employer",
                kind="state_relation",
                bindings=(
                    ("lc.state.roledef.employer.employee", "Alex Morgan"),
                    ("lc.state.roledef.employer.employer", "Acme"),
                ),
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
            ),
        ),
    )

    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("doc_a", g_a)
        resolver.ingest_graph("doc_b", g_b)
        resolver.record_property("doc_a", "Alex Morgan", "lc.state:date_of_birth", "1962")
        resolver.record_property("doc_b", "Alex Morgan", "lc.state:date_of_birth", "1988")
        snap = resolver.resolve()

        # Conflicting birthdates block automatic merge!
        assert snap.entities_match("Alex Morgan", "Alex Morgan", doc_a="doc_a", doc_b="doc_b") is False
        assert any("date_of_birth" in reason for _, _, reason in snap.blocked_merges)

        # In compare_graphs, Alex Morgan (1962) vs Alex Morgan (1988) does NOT count as a matching employee!
        cmp = compare_graphs(
            lc_050,
            g_a,
            g_b,
            require_participant_overlap=True,
            min_participant_overlap=0.75,
            resolution=snap,
            doc_a_id="doc_a",
            doc_b_id="doc_b",
        )
        assert len(cmp.polarity_contradictions) == 0


def test_reversible_supersession_constrained_clustering_and_separate_part_of() -> None:
    g1 = ExtractedGraphV1(
        text="AARO (All-domain Anomaly Resolution Office) operates inside the Department of Defense.",
        assertions=(
            _mk_assertion(
                "e1",
                "operates inside",
                "lc.state:part_of",
                kind="state_relation",
                bindings=(
                    ("lc.state.roledef.part_of.part", "AARO"),
                    ("lc.state.roledef.part_of.whole", "the Department of Defense"),
                ),
            ),
            _mk_assertion(
                "e2",
                "said",
                "lc:say.01",
                bindings=(("lc.roledef.say.01.sayer", "All-domain Anomaly Resolution Office"),),
            ),
        ),
    )
    g2 = ExtractedGraphV1(
        text="The Pentagon rejected the proposal.",
        assertions=(
            _mk_assertion(
                "e1",
                "rejected",
                "lc:reject.01",
                bindings=(("lc.roledef.reject.01.rejecter", "The Pentagon"),),
            ),
        ),
    )

    assert extract_explicit_acronyms(g1.text) == (("AARO", "All-domain Anomaly Resolution Office"),)

    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("d1", g1)
        resolver.ingest_graph("d2", g2)
        # Explicit acronym auto-merges AARO <-> All-domain Anomaly Resolution Office
        # Meanwhile AARO != Department of Defense, yet AARO is part_of Department of Defense!
        resolver.record_identity_decision("AARO", "the Department of Defense", "different", method="test")
        resolver.record_identity_decision("the Department of Defense", "The Pentagon", "same", confidence=0.9, method="test")

        snap1 = resolver.resolve()
        assert snap1.entities_match("AARO", "All-domain Anomaly Resolution Office", doc_a="d1", doc_b="d1") is True
        assert snap1.entities_match("the Department of Defense", "The Pentagon", doc_a="d1", doc_b="d2") is True
        assert snap1.entities_match("AARO", "the Department of Defense", doc_a="d1", doc_b="d1") is False
        assert snap1.is_related("AARO", "The Pentagon", relation_id="lc.state:part_of", doc_a="d1", doc_b="d2") is True

        # Constrained clustering: even if someone adds same(AARO, The Pentagon), explicit different(AARO, DoD) blocks merge!
        resolver.record_identity_decision("AARO", "The Pentagon", "same", confidence=0.7, method="noisy_model")
        snap2 = resolver.resolve()
        assert snap2.entities_match("AARO", "The Pentagon", doc_a="d1", doc_b="d2") is False
        assert any("explicit_different_conflict" in r for _, _, r in snap2.blocked_merges)

        # Reversible supersession: supersede same(DoD, Pentagon) with different -> splits cleanly!
        resolver.record_identity_decision(
            "the Department of Defense",
            "The Pentagon",
            "different",
            method="correction",
            supersede_previous=True,
        )
        snap3 = resolver.resolve()
        assert snap3.entities_match("the Department of Defense", "The Pentagon", doc_a="d1", doc_b="d2") is False

        # SQLite FTS5 BM25 retrieval works cleanly on ingested mentions
        hits = resolver.search_candidates_bm25("Anomaly Resolution", limit=3)
        assert any("Anomaly" in h["surface_text"] for h in hits)


def test_local_antecedent_and_quantifier_concept_contradiction_in_compare_graphs(lc_050: LinguisticCoreV2) -> None:
    g_whistle = ExtractedGraphV1(
        text="Grusch claimed officials concealed UFO programs. He repeated the claim.",
        assertions=(
            _mk_assertion(
                "e1",
                "concealed",
                "lc:conceal.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
                bindings=(("lc.roledef.conceal.01.thing_hidden", "UFO programs"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.conceal.01.thing_hidden",
                        surface_text="UFO programs",
                        reference_kind="generic",
                        quantifier="exists",
                    ),
                ),
            ),
            _mk_assertion(
                "e2",
                "repeated",
                "lc:repeat.01",
                bindings=(("lc.roledef.repeat.01.speaker_agent", "He"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.repeat.01.speaker_agent",
                        surface_text="He",
                        reference_kind="individual",
                        antecedent_text="Grusch",
                    ),
                ),
            ),
        ),
    )
    g_aaro = ExtractedGraphV1(
        text="AARO rejected claims that the government was hiding UAP technologies. Grusch testified.",
        assertions=(
            _mk_assertion(
                "e1",
                "hiding",
                "lc:hide.01",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(("lc.roledef.hide.01.thing_hidden", "UAP technologies"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.hide.01.thing_hidden",
                        surface_text="UAP technologies",
                        reference_kind="generic",
                        quantifier="none",
                    ),
                ),
            ),
            _mk_assertion(
                "e2",
                "testified",
                "lc:attest.01",
                bindings=(("lc.roledef.attest.01.attestor_agent", "Grusch"),),
            ),
        ),
    )

    # Baseline without resolution: 0 contradictions (UFO programs != UAP technologies), 0 pronoun matches (He != Grusch)
    base = compare_graphs(lc_050, g_whistle, g_aaro, require_participant_overlap=True, min_participant_overlap=0.5)
    assert len(base.polarity_contradictions) == 0

    # With ADR-0044 resolver snapshot (local antecedent + concept overlap):
    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("whistle", g_whistle)
        resolver.ingest_graph("aaro", g_aaro)
        resolver.record_concept_relation("UFO programs", "UAP technologies", "overlap", confidence=0.88, method="jev")
        snap = resolver.resolve()

    resolved = compare_graphs(
        lc_050,
        g_whistle,
        g_aaro,
        require_participant_overlap=True,
        min_participant_overlap=0.5,
        resolution=snap,
        doc_a_id="whistle",
        doc_b_id="aaro",
    )
    assert len(resolved.polarity_contradictions) == 1
    c = resolved.polarity_contradictions[0]
    assert c.shared_frame == "Hiding_objects"
    assert c.participant_overlap == 1.0
    assert c.reason.startswith("quantifier_contradiction")
    # Document-local antecedent ("He" -> "Grusch") also unlocks Statement framing shift match!
    assert any(m.canonical_a == "lc:repeat.01" and m.canonical_b == "lc:attest.01" for m in resolved.matches)
