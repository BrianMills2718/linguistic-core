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
    intervals_overlap,
    parse_temporal_interval,
)
from linguistic_core.entity_resolver import extract_explicit_acronyms
from linguistic_core.multi_event_extractor import UnmappedModifierV1, _sanitize_local_antecedent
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
    modifiers: tuple[UnmappedModifierV1, ...] = (),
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
        unmapped_modifiers=modifiers,
        valid_at=valid_at,
        invalid_at=invalid_at,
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

    # With ADR-0044/0045 resolver snapshot (local antecedent + concept overlap):
    # "UFO programs" ~ "UAP technologies" (`overlap`) is compatible in principle, so it grades as
    # `overlap_tension` rather than a strict `polarity_contradiction`!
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
        allow_unreviewed_frame_equivalence=True,
        resolution=snap,
        doc_a_id="whistle",
        doc_b_id="aaro",
    )
    assert len(resolved.polarity_contradictions) == 0
    assert len(resolved.overlap_tensions) == 1
    t = resolved.overlap_tensions[0]
    assert t.shared_frame == "Hiding_objects"
    assert t.participant_overlap == 1.0
    assert t.reason.startswith("overlap_tension(overlap:")
    assert t.aligned_roles[0].match_relation == "overlap"
    # Document-local antecedent ("He" -> "Grusch") also unlocks Statement framing shift match!
    assert any(m.canonical_a == "lc:repeat.01" and m.canonical_b == "lc:attest.01" for m in resolved.matches)


def test_directed_subset_vs_superset_graded_contradictions(lc_050: LinguisticCoreV2) -> None:
    """ADR-0045: narrow-YES vs broad-NO is strict contradiction; broad-YES vs narrow-NO is overlap_tension."""
    g_narrow_yes = ExtractedGraphV1(
        text="Officials hid a flying disc.",
        assertions=(
            _mk_assertion(
                "e1",
                "hid",
                "lc:hide.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
                bindings=(("lc.roledef.hide.01.thing_hidden", "a flying disc"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.hide.01.thing_hidden",
                        surface_text="a flying disc",
                        reference_kind="generic",
                        quantifier="exists",
                    ),
                ),
            ),
        ),
    )
    g_broad_no = ExtractedGraphV1(
        text="Officials did not conceal any UAP.",
        assertions=(
            _mk_assertion(
                "e1",
                "conceal",
                "lc:conceal.01",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
                bindings=(("lc.roledef.conceal.01.thing_hidden", "any UAP"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.conceal.01.thing_hidden",
                        surface_text="any UAP",
                        reference_kind="quantified",
                        quantifier="none",
                    ),
                ),
            ),
        ),
    )
    g_broad_yes = ExtractedGraphV1(
        text="Officials hid a UAP.",
        assertions=(
            _mk_assertion(
                "e1",
                "hid",
                "lc:hide.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
                bindings=(("lc.roledef.hide.01.thing_hidden", "any UAP"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.hide.01.thing_hidden",
                        surface_text="any UAP",
                        reference_kind="generic",
                        quantifier="exists",
                    ),
                ),
            ),
        ),
    )
    g_narrow_no = ExtractedGraphV1(
        text="Officials did not conceal a flying disc.",
        assertions=(
            _mk_assertion(
                "e1",
                "conceal",
                "lc:conceal.01",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="completed"),
                bindings=(("lc.roledef.conceal.01.thing_hidden", "a flying disc"),),
                metadata=(
                    ArgumentMetadataV1(
                        role_definition_id="lc.roledef.conceal.01.thing_hidden",
                        surface_text="a flying disc",
                        reference_kind="generic",
                        quantifier="none",
                    ),
                ),
            ),
        ),
    )

    with EntityResolver(":memory:") as resolver:
        resolver.record_concept_relation("a flying disc", "any UAP", "subset", confidence=0.9, method="test")
        snap = resolver.resolve()

    # 1. Narrow YES ("a flying disc") vs Broad NO ("not any UAP") -> STRICT polarity_contradiction
    strict = compare_graphs(
        lc_050,
        g_narrow_yes,
        g_broad_no,
        require_participant_overlap=True,
        allow_unreviewed_frame_equivalence=True,
        resolution=snap,
    )
    assert len(strict.polarity_contradictions) == 1
    assert len(strict.overlap_tensions) == 0
    assert strict.polarity_contradictions[0].aligned_roles[0].match_relation == "subset"

    # Symmetric order (Broad NO as A, Narrow YES as B) -> still STRICT polarity_contradiction
    strict_rev = compare_graphs(
        lc_050,
        g_broad_no,
        g_narrow_yes,
        require_participant_overlap=True,
        allow_unreviewed_frame_equivalence=True,
        resolution=snap,
    )
    assert len(strict_rev.polarity_contradictions) == 1
    assert len(strict_rev.overlap_tensions) == 0
    assert strict_rev.polarity_contradictions[0].aligned_roles[0].match_relation == "superset"

    # 2. Broad YES ("a UAP") vs Narrow NO ("not a flying disc") -> compatible overlap_tension (NOT strict!)
    compat = compare_graphs(
        lc_050,
        g_broad_yes,
        g_narrow_no,
        require_participant_overlap=True,
        allow_unreviewed_frame_equivalence=True,
        resolution=snap,
    )
    assert len(compat.polarity_contradictions) == 0
    assert len(compat.overlap_tensions) == 1
    assert compat.overlap_tensions[0].reason.startswith("overlap_tension(superset:")


def test_bitemporal_dateparser_and_temporal_change_classification(lc_050: LinguisticCoreV2) -> None:
    """ADR-0045: non-overlapping real-world time windows classify as temporal_change, not contradiction."""
    iv_2022 = parse_temporal_interval("in 2022")
    iv_2025 = parse_temporal_interval("in 2025")
    iv_since_2020 = parse_temporal_interval("since 2020")
    iv_last_yr = parse_temporal_interval("last year", reference_time="2025-06-15")
    iv_mar = parse_temporal_interval("in March 2023")
    iv_range = parse_temporal_interval("from 2019 to 2022")
    iv_pre1970 = parse_temporal_interval("before 1947")

    assert iv_2022 and iv_2022.valid_at == "2022-01-01" and iv_2022.invalid_at == "2022-12-31"
    assert iv_since_2020 and iv_since_2020.valid_at == "2020-01-01" and iv_since_2020.invalid_at is None
    assert iv_last_yr and iv_last_yr.valid_at == "2024-01-01" and iv_last_yr.invalid_at == "2024-12-31"
    assert iv_mar and iv_mar.valid_at == "2023-03-01" and iv_mar.invalid_at == "2023-03-31"
    assert iv_range and iv_range.valid_at == "2019-01-01" and iv_range.invalid_at == "2022-12-31"
    assert iv_pre1970 and iv_pre1970.valid_at is None and iv_pre1970.invalid_at == "1946-12-31"
    assert intervals_overlap(iv_2022, iv_2025) is False
    assert intervals_overlap(iv_2022, iv_since_2020) is True

    g_2022 = ExtractedGraphV1(
        text="Jane worked for Acme in 2022.",
        assertions=(
            _mk_assertion(
                "e1",
                "worked for",
                "lc.state:employer",
                kind="state_relation",
                bindings=(
                    ("lc.state.roledef.employer.employee", "Jane"),
                    ("lc.state.roledef.employer.employer", "Acme"),
                ),
                modifiers=(UnmappedModifierV1(role_hint="time", text="in 2022"),),
            ),
        ),
    )
    g_2025 = ExtractedGraphV1(
        text="Jane did not work for Acme last year.",
        assertions=(
            _mk_assertion(
                "e1",
                "work for",
                "lc.state:employer",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.employer.employee", "Jane"),
                    ("lc.state.roledef.employer.employer", "Acme"),
                ),
                modifiers=(UnmappedModifierV1(role_hint="time", text="last year"),),
            ),
        ),
    )
    g_since_2020_no = ExtractedGraphV1(
        text="Jane has not worked for Acme since 2020.",
        assertions=(
            _mk_assertion(
                "e1",
                "worked for",
                "lc.state:employer",
                kind="state_relation",
                scope=ScopeJudgmentV1(polarity="negated", modality="actual", aspect="ongoing"),
                bindings=(
                    ("lc.state.roledef.employer.employee", "Jane"),
                    ("lc.state.roledef.employer.employer", "Acme"),
                ),
                modifiers=(UnmappedModifierV1(role_hint="time", text="since 2020"),),
            ),
        ),
    )

    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("doc_2022", g_2022, published_at="2022-09-01")
        resolver.ingest_graph("doc_2025", g_2025, published_at="2026-02-01")  # "last year" -> 2025!
        resolver.ingest_graph("doc_dispute", g_since_2020_no, published_at="2026-03-01")
        snap = resolver.resolve()

        # Multi-source preservation: ingesting doc_dispute must NOT expire doc_2022's assertion!
        assert snap.get_assertion_interval("doc_2022", "e1") is not None
        assert snap.get_assertion_interval("doc_2025", "e1") is not None
        assert snap.get_assertion_interval("doc_2025", "e1").valid_at == "2025-01-01"  # type: ignore[union-attr]

    # 2022 (affirmed) vs 2025 (negated) -> temporal_change, NOT contradiction!
    chg = compare_graphs(
        lc_050,
        g_2022,
        g_2025,
        require_participant_overlap=True,
        resolution=snap,
        doc_a_id="doc_2022",
        doc_b_id="doc_2025",
    )
    assert len(chg.polarity_contradictions) == 0
    assert len(chg.temporal_changes) == 1
    assert chg.temporal_changes[0].reason.startswith("non_overlapping_time(")

    # 2022 (affirmed) vs since 2020 (negated) -> overlapping window -> STRICT contradiction!
    dispute = compare_graphs(
        lc_050,
        g_2022,
        g_since_2020_no,
        require_participant_overlap=True,
        resolution=snap,
        doc_a_id="doc_2022",
        doc_b_id="doc_dispute",
    )
    assert len(dispute.polarity_contradictions) == 1
    assert len(dispute.temporal_changes) == 0


def test_datasketch_syndication_deduplication_and_sqlite_persistence(tmp_path: Path) -> None:
    """ADR-0045: near-duplicate wire reposts collapse into 1 syndication group across DB restarts."""
    db_file = tmp_path / "syndication.sqlite"
    wire_1 = (
        "Global semiconductor markets rallied sharply on Tuesday after central bank officials announced "
        "an unexpected interest rate cut during the quarterly policy meeting in Washington."
    )
    wire_2 = (
        "Global semiconductor markets rallied sharply on Tuesday following central bank officials announcing "
        "an unexpected interest rate cut during the quarterly policy meeting in Washington today."
    )
    wire_3 = (
        "Global semiconductor markets rallied sharply on Tuesday after central bank officials announced "
        "an unexpected interest rate cut during the quarterly policy meeting in Washington, analysts said."
    )
    distinct_story = (
        "City planning commissioners approved new downtown transit zoning rules for commercial buildings "
        "and pedestrian plazas along the riverfront corridor."
    )

    with EntityResolver(db_file, syndication_threshold=0.5) as resolver:
        resolver.ingest_graph("outlet_a", ExtractedGraphV1(text=wire_1))
        resolver.ingest_graph("outlet_b", ExtractedGraphV1(text=wire_2))
        resolver.ingest_graph("local_news", ExtractedGraphV1(text=distinct_story))
        snap1 = resolver.resolve()
        assert snap1.syndication_groups["outlet_a"] == snap1.syndication_groups["outlet_b"]
        assert snap1.syndication_groups["outlet_a"] != snap1.syndication_groups["local_news"]
        assert snap1.independent_source_count == 2

    # Reopen persisted SQLite DB and ingest a 3rd syndicated repost -> LSH rebuild catches it!
    with EntityResolver(db_file, syndication_threshold=0.5) as resolver2:
        resolver2.ingest_graph("outlet_c", ExtractedGraphV1(text=wire_3))
        snap2 = resolver2.resolve()
        assert snap2.syndication_groups["outlet_c"] == snap2.syndication_groups["outlet_a"]
        assert snap2.independent_source_count == 2


def test_anti_bridge_clustering_prevents_bare_mention_chaining_homonyms() -> None:
    """ADR-0045: a bare 'Alex Morgan' must never bridge 'Alex Morgan (surgeon)' and 'Alex Morgan (engineer)'."""
    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph(
            "doc_surgeon",
            ExtractedGraphV1(
                text="Alex Morgan performed surgery.",
                assertions=(
                    _mk_assertion("e1", "performed", "lc:perform.01", bindings=(("lc.roledef.perform.01.agent", "Alex Morgan"),)),
                ),
            ),
        )
        resolver.ingest_graph(
            "doc_bare",
            ExtractedGraphV1(
                text="Alex Morgan spoke at the conference.",
                assertions=(
                    _mk_assertion("e1", "spoke", "lc:speak.01", bindings=(("lc.roledef.speak.01.speaker", "Alex Morgan"),)),
                ),
            ),
        )
        resolver.ingest_graph(
            "doc_engineer",
            ExtractedGraphV1(
                text="Alex Morgan wrote the compiler.",
                assertions=(
                    _mk_assertion("e1", "wrote", "lc:write.01", bindings=(("lc.roledef.write.01.writer", "Alex Morgan"),)),
                ),
            ),
        )
        resolver.record_property("doc_surgeon", "Alex Morgan", "lc.state:occupation", "surgeon")
        resolver.record_property("doc_engineer", "Alex Morgan", "lc.state:occupation", "software engineer")

        # Also check that non-overlapping time-varying employers do NOT falsely split the same person!
        resolver.ingest_graph(
            "doc_sam_1",
            ExtractedGraphV1(
                text="Sam Rivera worked at Acme.",
                assertions=(
                    _mk_assertion("e1", "worked", "lc:work.01", bindings=(("lc.roledef.work.01.worker", "Sam Rivera"),)),
                ),
            ),
        )
        resolver.ingest_graph(
            "doc_sam_2",
            ExtractedGraphV1(
                text="Sam Rivera worked at Beta.",
                assertions=(
                    _mk_assertion("e1", "worked", "lc:work.01", bindings=(("lc.roledef.work.01.worker", "Sam Rivera"),)),
                ),
            ),
        )
        resolver.record_property(
            "doc_sam_1", "Sam Rivera", "lc.state:employer", "Acme", valid_at="2019-01-01", invalid_at="2021-12-31"
        )
        resolver.record_property(
            "doc_sam_2", "Sam Rivera", "lc.state:employer", "Beta", valid_at="2022-01-01", invalid_at="2025-12-31"
        )

        snap = resolver.resolve()

        # Surgeon and software engineer stay separate, and bare mention does NOT bridge them!
        assert snap.entities_match("Alex Morgan", "Alex Morgan", doc_a="doc_surgeon", doc_b="doc_engineer") is False
        assert snap.entities_match("Alex Morgan", "Alex Morgan", doc_a="doc_surgeon", doc_b="doc_bare") is False
        assert snap.entities_match("Alex Morgan", "Alex Morgan", doc_a="doc_engineer", doc_b="doc_bare") is False
        assert any("disjoint_attribute_guard" in r for _, _, r in snap.blocked_merges)
        assert any("ambiguous_bridge:alex morgan" in r for _, _, r in snap.blocked_merges)

        # Sequential employers in non-overlapping years still merge cleanly!
        assert snap.entities_match("Sam Rivera", "Sam Rivera", doc_a="doc_sam_1", doc_b="doc_sam_2") is True


def test_name_weighted_bm25_and_combined_parenthetical_acronym_linking() -> None:
    """ADR-0046: entities_fts finds partial names & combined parenthetical acronyms link cleanly."""
    g1 = ExtractedGraphV1(
        text="Samuel Harris Altman leads OpenAI Group PBC. He spoke about the National Basketball Association (NBA).",
        assertions=(
            _mk_assertion(
                "e1",
                "leads",
                "lc:lead.02",
                bindings=(
                    ("lc.roledef.lead.02.leader", "Samuel Harris Altman"),
                    ("lc.roledef.lead.02.entity_lead", "OpenAI Group PBC"),
                ),
            ),
            _mk_assertion(
                "e2",
                "spoke",
                "lc:speak.01",
                bindings=(("lc.roledef.speak.01.topic", "the National Basketball Association (NBA)"),),
            ),
        ),
    )
    g2 = ExtractedGraphV1(
        text="OpenAI reinstated Sam Altman. The NBA season began.",
        assertions=(
            _mk_assertion(
                "e1",
                "reinstated",
                "lc:reinstate.01",
                bindings=(
                    ("lc.roledef.reinstate.01.agent", "OpenAI"),
                    ("lc.roledef.reinstate.01.theme", "Sam Altman"),
                ),
            ),
            _mk_assertion(
                "e2",
                "began",
                "lc:begin.01",
                bindings=(("lc.roledef.begin.01.theme", "NBA"),),
            ),
        ),
    )

    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("d1", g1)
        resolver.ingest_graph("d2", g2)
        snap = resolver.resolve()

        # Combined parenthetical acronym links "the National Basketball Association (NBA)" <-> "NBA"!
        assert snap.entities_match("the National Basketball Association (NBA)", "NBA", doc_a="d1", doc_b="d2") is True

        # Name-weighted BM25 retrieves partial-name candidates cleanly
        hits_altman = resolver.search_entities_bm25("Samuel Harris Altman", limit=5)
        assert any(h["display_text"] == "Sam Altman" for h in hits_altman)
        hits_openai = resolver.search_entities_bm25("OpenAI Group PBC", limit=5)
        assert any(h["display_text"] == "OpenAI" for h in hits_openai)

        cands = resolver.generate_candidate_pairs()
        pairs = {tuple(sorted((c.text_a, c.text_b))) for c in cands}
        assert ("Sam Altman", "Samuel Harris Altman") in pairs
        assert ("OpenAI", "OpenAI Group PBC") in pairs
        # Candidate generation never auto-merges before explicit adjudication!
        assert snap.entities_match("Samuel Harris Altman", "Sam Altman", doc_a="d1", doc_b="d2") is False


def test_sqlite_vec_hybrid_knn_retrieves_zero_word_overlap_without_auto_merge(lc_050: LinguisticCoreV2) -> None:
    """ADR-0046: sqlite-vec cosine KNN catches zero-word-overlap aliases ('DoD' <-> 'the Pentagon') and never auto-merges."""
    pytest.importorskip("sqlite_vec")

    def _fake_embed(texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for t in texts:
            low = t.lower()
            if "dod" in low or "pentagon" in low or "defense" in low:
                out.append([0.98, 0.20, 0.0, 0.0])
            elif "grusch" in low or "intelligence officer" in low:
                out.append([0.0, 0.99, 0.14, 0.0])
            else:
                out.append([0.0, 0.0, 0.0, 1.0])
        return out

    g1 = ExtractedGraphV1(
        text="DoD rejected the claim. David Grusch testified.",
        assertions=(
            _mk_assertion("e1", "rejected", "lc:reject.01", bindings=(("lc.roledef.reject.01.rejecter", "DoD"),)),
            _mk_assertion("e2", "testified", "lc:attest.01", bindings=(("lc.roledef.attest.01.attestor_agent", "David Grusch"),)),
        ),
    )
    g2 = ExtractedGraphV1(
        text="The Pentagon denied the report. The former intelligence officer spoke.",
        assertions=(
            _mk_assertion("e1", "denied", "lc:deny.01", bindings=(("lc.roledef.deny.01.denier", "The Pentagon"),)),
            _mk_assertion("e2", "spoke", "lc:speak.01", bindings=(("lc.roledef.speak.01.speaker", "The former intelligence officer"),)),
        ),
    )

    with EntityResolver(":memory:", enable_vectors=True, embed_fn=_fake_embed, vector_dim=4) as resolver:
        resolver.ingest_graph("d1", g1)
        resolver.ingest_graph("d2", g2)

        # Zero-word-overlap vector search retrieves The Pentagon for DoD
        vhits = resolver.search_candidates_vector("DoD defense agency", limit=4, max_distance=0.2)
        assert any(h["display_text"] == "The Pentagon" for h in vhits)

        # Hybrid 3-channel candidate generator surfaces both zero-word-overlap pairs via vector_knn / event_role
        cands = resolver.generate_candidate_pairs(graphs={"d1": g1, "d2": g2}, lc=lc_050, max_vector_distance=0.2)
        by_pair = {tuple(sorted((c.text_a, c.text_b))): c for c in cands}
        assert ("DoD", "The Pentagon") in by_pair
        assert "vector_knn" in by_pair[("DoD", "The Pentagon")].channels
        assert ("David Grusch", "The former intelligence officer") in by_pair
        assert "vector_knn" in by_pair[("David Grusch", "The former intelligence officer")].channels

        # Hard safety invariant: vector retrieval NEVER auto-merges before explicit adjudication!
        snap = resolver.resolve()
        assert snap.entities_match("DoD", "The Pentagon", doc_a="d1", doc_b="d2") is False


def test_bare_demonstratives_excluded_from_entity_clustering() -> None:
    """ADR-0046: unresolved bare demonstratives ('This', 'That') never enter identity clustering."""
    g = ExtractedGraphV1(
        text="This includes FAIR.",
        assertions=(
            _mk_assertion(
                "e1",
                "includes",
                "lc:include.01",
                bindings=(
                    ("lc.roledef.include.01.group", "This"),
                    ("lc.roledef.include.01.agent", "FAIR"),
                ),
            ),
        ),
    )
    with EntityResolver(":memory:") as resolver:
        resolver.ingest_graph("d1", g)
        snap = resolver.resolve()
        assert snap.resolve_entity_id("This", doc_id="d1") is None
        assert snap.resolve_entity_id("FAIR", doc_id="d1") is not None
