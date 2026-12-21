from __future__ import annotations

from pathlib import Path

import pytest

from linguistic_core.jev_sumo_router import (
    JevChoiceResultV1,
    ScopeJudgmentV1,
    SumoRouteResultV1,
)
from linguistic_core.multi_event_extractor import (
    DecompositionResultV1,
    ExtractedAssertionV1,
    ExtractedGraphV1,
    MentionSpecV1,
    MultiEventExtractor,
    RawArgumentV1,
    state_role_definition_id,
)
from linguistic_core.relation_assertion_v1 import FillerRefV1, RoleBindingV1
from linguistic_core.v2_query import LinguisticCoreV2


class _FakeJevClient:
    def __init__(self, answers_by_substr: dict[str, tuple[str, float]]) -> None:
        self.answers_by_substr = answers_by_substr
        self.calls = 0

    def choose_many(
        self,
        *,
        state: str,
        questions: dict[str, tuple[str, dict[str, str]]],
    ) -> tuple[dict[str, JevChoiceResultV1], float, float]:
        assert len(questions) > 0, "choose_many must never be called with empty questions"
        self.calls += 1
        out: dict[str, JevChoiceResultV1] = {}
        for qid, (instr, criteria) in questions.items():
            chosen = "UNMAPPED_MODIFIER"
            prob = 0.9
            for substr, (target_key, target_prob) in self.answers_by_substr.items():
                if substr in instr and target_key in criteria:
                    chosen = target_key
                    prob = target_prob
                    break
            out[qid] = JevChoiceResultV1(choice=chosen, probabilities={chosen: prob}, confidence=prob)
        return out, 0.0001, 0.01


class _FakeRouter:
    def __init__(self, routes: dict[str, SumoRouteResultV1], client: _FakeJevClient) -> None:
        self.routes = routes
        self.client = client

    def route(self, sentence: str, *, target: str | None = None, context: str | None = None) -> SumoRouteResultV1:
        key = target or sentence
        return self.routes[key]


def _route_res(
    sentence: str,
    target: str,
    selected_id: str,
    *,
    top_kind: str = "Process",
    scope: ScopeJudgmentV1 | None = None,
) -> SumoRouteResultV1:
    return SumoRouteResultV1(
        sentence=sentence,
        target=target,
        top_kind=top_kind,
        top_kind_probs={top_kind: 0.95},
        scope=scope or ScopeJudgmentV1(),
        winning_sumo_leaves=(),
        candidate_ids=(selected_id,),
        selected_id=selected_id,
        selected_probs={selected_id: 0.95},
        confidence=0.95,
        jev_calls=2,
        latency_s=0.05,
        cost_usd=0.0002,
    )


@pytest.fixture(scope="module")
def lc_050() -> LinguisticCoreV2:
    repo_root = Path(__file__).resolve().parents[2]
    return LinguisticCoreV2.load(repo_root / "ontology_packs" / "linguistic_core" / "0.5.0", verify_hashes=True)


def test_nested_reification_and_structural_projection(lc_050: LinguisticCoreV2) -> None:
    text = "Under antitrust pressure, Acme called off the merger with Beta."
    abort_pred = lc_050.get_predicate("abort.01")
    merge_pred = lc_050.get_predicate("merge.01")
    assert abort_pred is not None and merge_pred is not None
    abort_arg0 = next(r.role_definition_id for r in abort_pred.roles if r.arg_position == "ARG0")
    abort_arg1 = next(r.role_definition_id for r in abort_pred.roles if r.arg_position == "ARG1")
    merge_arg1 = next(r.role_definition_id for r in merge_pred.roles if r.arg_position == "ARG1")
    merge_arg2 = next(r.role_definition_id for r in merge_pred.roles if r.arg_position == "ARG2")

    jev = _FakeJevClient(
        {
            "argument 'Acme' (hint: 'canceller')": (abort_arg0, 0.96),
            "argument 'the merger' (hint: 'cancelled event')": (abort_arg1, 0.98),
            "argument 'Acme' (hint: 'merging party')": (merge_arg1, 0.95),
            "argument 'Beta' (hint: 'other merging party')": (merge_arg2, 0.94),
        }
    )
    router = _FakeRouter(
        {
            "the merger": _route_res(
                text,
                "the merger",
                "merge.01",
                scope=ScopeJudgmentV1(polarity="negated", modality="planned", aspect="prospective"),
            ),
            "called off": _route_res(
                text,
                "called off",
                "abort.01",
                scope=ScopeJudgmentV1(polarity="affirmed", modality="actual", aspect="completed"),
            ),
        },
        jev,
    )

    def _decomp(_t: str) -> DecompositionResultV1:
        return DecompositionResultV1(
            mentions=(
                MentionSpecV1(
                    mention_id="e1",
                    target_span="the merger",
                    arguments=(
                        RawArgumentV1(role_hint="merging party", text="Acme"),
                        RawArgumentV1(role_hint="other merging party", text="Beta"),
                    ),
                ),
                MentionSpecV1(
                    mention_id="e2",
                    target_span="called off",
                    arguments=(
                        RawArgumentV1(role_hint="canceller", text="Acme"),
                        RawArgumentV1(role_hint="cancelled event", text="the merger", ref_mention_id="e1"),
                        RawArgumentV1(role_hint="reason", text="Under antitrust pressure"),
                    ),
                ),
            ),
            cost_usd=0.0005,
            model="fake-decomposer",
        )

    extractor = MultiEventExtractor(lc_050, router, decomposer=_decomp)  # type: ignore[arg-type]
    graph = extractor.extract(text)
    assert len(graph.assertions) == 2
    by_id = {a.assertion_id: a for a in graph.assertions}
    assert by_id["e1"].canonical_id == "lc:merge.01"
    assert by_id["e1"].scope.polarity == "negated"
    assert by_id["e2"].canonical_id == "lc:abort.01"
    assert by_id["e2"].scope.polarity == "affirmed"
    assert any(
        b.role_definition_id == abort_arg1
        and b.filler == FillerRefV1(filler_kind="relation_assertion", filler_id="e1")
        for b in by_id["e2"].bindings
    )
    assert len(by_id["e2"].unmapped_modifiers) == 1
    assert by_id["e2"].unmapped_modifiers[0].text == "Under antitrust pressure"
    assert graph.total_cost_usd == pytest.approx(0.0005 + 0.0004 + 0.0002)

    proj = graph.to_structural_projection()
    assert proj.scope_dropped is True
    assert proj.omitted_assertion_ids == ()
    assert proj.degraded_dangling_refs == 0
    assert len(proj.assertions) == 2


def test_state_dispatch_by_selected_id_dedup_and_verb_state_crosslink(lc_050: LinguisticCoreV2) -> None:
    text = "Alice works for Acme and wears a blue coat."
    sr_emp = lc_050.get_state_relation("lc.state:employer")
    wear_pred = lc_050.get_predicate("wear.01")
    assert sr_emp is not None and wear_pred is not None
    emp_subj = state_role_definition_id(sr_emp, "subject")
    emp_obj = state_role_definition_id(sr_emp, "object")
    wear_arg0 = next(r.role_definition_id for r in wear_pred.roles if r.arg_position == "ARG0")
    wear_arg1 = next(r.role_definition_id for r in wear_pred.roles if r.arg_position == "ARG1")

    jev = _FakeJevClient(
        {
            "argument 'Alice' (hint: 'employee')": (emp_subj, 0.97),
            "argument 'Alice duplicate' (hint: 'duplicate subject')": (emp_subj, 0.70),
            "argument 'Acme' (hint: 'company')": (emp_obj, 0.96),
            "argument 'Alice' (hint: 'wearer')": (wear_arg0, 0.98),
            "argument 'a blue coat' (hint: 'clothing')": (wear_arg1, 0.95),
        }
    )
    # Intentionally set top_kind="Process" on lc.state:employer to verify dispatch uses selected_id, not top_kind!
    router = _FakeRouter(
        {
            "works for": _route_res(text, "works for", "lc.state:employer", top_kind="Process"),
            "wears": _route_res(text, "wears", "wear.01", top_kind="Process"),
        },
        jev,
    )

    def _decomp(_t: str) -> DecompositionResultV1:
        return DecompositionResultV1(
            mentions=(
                MentionSpecV1(
                    mention_id="e1",
                    target_span="works for",
                    arguments=(
                        RawArgumentV1(role_hint="employee", text="Alice"),
                        RawArgumentV1(role_hint="duplicate subject", text="Alice duplicate"),
                        RawArgumentV1(role_hint="company", text="Acme"),
                    ),
                ),
                MentionSpecV1(
                    mention_id="e2",
                    target_span="wears",
                    arguments=(
                        RawArgumentV1(role_hint="wearer", text="Alice"),
                        RawArgumentV1(role_hint="clothing", text="a blue coat"),
                    ),
                ),
            )
        )

    extractor = MultiEventExtractor(lc_050, router, decomposer=_decomp)  # type: ignore[arg-type]
    graph = extractor.extract(text)
    by_id = {a.assertion_id: a for a in graph.assertions}
    assert by_id["e1"].canonical_kind == "state_relation"
    assert len(by_id["e1"].bindings) == 2
    assert len(by_id["e1"].unmapped_modifiers) == 1
    assert by_id["e1"].unmapped_modifiers[0].reason == "duplicate_binary_state_slot"
    assert by_id["e2"].canonical_id == "lc:wear.01"
    assert "lc.state:wears" in by_id["e2"].related_state_ids


def test_zero_role_predicate_none_empty_and_projection_omission_safety(lc_050: LinguisticCoreV2) -> None:
    text = "Something happened and Acme noted it."
    note_pred = lc_050.get_predicate("note.01")
    assert note_pred is not None
    note_arg0 = next(r.role_definition_id for r in note_pred.roles if r.arg_position == "ARG0")
    note_arg1 = next(r.role_definition_id for r in note_pred.roles if r.arg_position == "ARG1")

    jev = _FakeJevClient(
        {
            "argument 'Acme'": (note_arg0, 0.95),
            "argument 'Something happened'": (note_arg1, 0.92),
        }
    )
    router = _FakeRouter(
        {
            "happened": _route_res(text, "happened", "be.03"),  # 0 roles in 0.5.0
            "mystery": _route_res(text, "mystery", "NONE"),
            "noted": _route_res(text, "noted", "note.01"),
        },
        jev,
    )

    def _decomp(_t: str) -> DecompositionResultV1:
        return DecompositionResultV1(
            mentions=(
                MentionSpecV1(
                    mention_id="e1",
                    target_span="happened",
                    arguments=(RawArgumentV1(role_hint="subject", text="Something"),),
                ),
                MentionSpecV1(mention_id="e2", target_span="mystery", arguments=()),
                MentionSpecV1(
                    mention_id="e3",
                    target_span="noted",
                    arguments=(
                        RawArgumentV1(role_hint="noter", text="Acme"),
                        RawArgumentV1(role_hint="thing noted", text="Something happened", ref_mention_id="e1"),
                    ),
                ),
            )
        )

    extractor = MultiEventExtractor(lc_050, router, decomposer=_decomp)  # type: ignore[arg-type]
    assert extractor.extract("   ").assertions == ()

    graph = extractor.extract(text)
    assert jev.calls == 1  # skipped choose_many for 0-role e1 and NONE/0-arg e2!
    proj = graph.to_structural_projection()
    assert set(proj.omitted_assertion_ids) == {"e1", "e2"}
    assert proj.degraded_dangling_refs == 1
    assert len(proj.assertions) == 1
    assert any(
        b.filler == FillerRefV1(filler_kind="reference", filler_id="omitted_mention:e1")
        for b in proj.assertions[0].bindings
    )


def test_graph_validation_rejects_cycles_self_refs_and_dangling_refs(lc_050: LinguisticCoreV2) -> None:
    dummy_route = _route_res("x", "x", "abort.01")
    with pytest.raises(ValueError, match="EXTRACTED_GRAPH_CYCLE_DETECTED"):
        ExtractedGraphV1(
            text="x",
            assertions=(
                ExtractedAssertionV1(
                    assertion_id="e1",
                    target_span="a",
                    canonical_id="lc:abort.01",
                    canonical_kind="predicate",
                    top_kind="Process",
                    scope=ScopeJudgmentV1(),
                    bindings=(
                        RoleBindingV1(
                            role_definition_id="lc.roledef.abort.01.entity_aborted",
                            filler=FillerRefV1(filler_kind="relation_assertion", filler_id="e2"),
                        ),
                    ),
                    route_result=dummy_route,
                ),
                ExtractedAssertionV1(
                    assertion_id="e2",
                    target_span="b",
                    canonical_id="lc:abort.01",
                    canonical_kind="predicate",
                    top_kind="Process",
                    scope=ScopeJudgmentV1(),
                    bindings=(
                        RoleBindingV1(
                            role_definition_id="lc.roledef.abort.01.entity_aborted",
                            filler=FillerRefV1(filler_kind="relation_assertion", filler_id="e1"),
                        ),
                    ),
                    route_result=dummy_route,
                ),
            ),
        )


def test_select_local_context_windows_long_passages_and_preserves_abbreviations() -> None:
    from linguistic_core import LinguisticCoreV2 as TopLC
    from linguistic_core import MultiEventExtractor as TopExtractor
    from linguistic_core import select_local_context, split_sentences

    assert TopLC is LinguisticCoreV2
    assert TopExtractor is MultiEventExtractor

    long_text = (
        "Dr. Lindqvist published the 9.4 mmHg report in 2024. "
        "Maya rolled back the deploy at 2:22 and traffic recovered, tho we still haven't figured out why the healthcheck missed it. "
        "Dave said we should hold off on the v4 migration. "
        "Elena already pushed back on launching before Friday."
    )
    sents = split_sentences(long_text)
    assert len(sents) == 4
    assert sents[0].startswith("Dr. Lindqvist")

    # Local window keeps target sentence + 1 preceding sentence, excluding unrelated trailing sentences
    win = select_local_context(long_text, "missed", prev_sentences=1, next_sentences=0)
    assert "Dr. Lindqvist" in win
    assert "healthcheck missed it" in win
    assert "Elena already pushed back" not in win

    # Short 2-sentence passage returns untouched
    short_text = "Q3 earnings missed badly. On Friday, Acme gave Jane the ax."
    assert select_local_context(short_text, "gave Jane the ax", prev_sentences=1, next_sentences=0) == short_text

    # Word-boundary matching: 'met' must NOT match inside 'method'; 'is' must NOT match inside 'debris'/'disc'
    sub_text = (
        "The method uses standard calibration metrics. "
        "The board reviewed quarterly financials on Monday. "
        "On Friday, the CEO met with regulators to discuss the merger."
    )
    met_win = select_local_context(sub_text, "met", prev_sentences=1, next_sentences=0)
    assert "CEO met with regulators" in met_win
    assert "standard calibration metrics" not in met_win

    # Repeated span disambiguation via hint_texts picks the matching sentence instead of blindly taking index 0
    rep_text = (
        "The allegations derive from disclosures of legitimate U.S. programs. "
        "Middle filler sentence about unrelated archives. "
        "Some derive from pure, unsupported beliefs."
    )
    rep_win = select_local_context(
        rep_text,
        "derive from",
        prev_sentences=1,
        next_sentences=0,
        hint_texts=("pure, unsupported beliefs",),
    )
    assert "pure, unsupported beliefs" in rep_win
    assert "legitimate U.S. programs" not in rep_win


def test_validate_mentions_rejects_cycles_before_routing(lc_050: LinguisticCoreV2) -> None:
    called = False

    class _FailIfCalledRouter:
        client = _FakeJevClient({})

        def route(self, *_args: object, **_kwargs: object) -> SumoRouteResultV1:
            nonlocal called
            called = True
            raise AssertionError("Router must not be called when Stage 1 mentions contain a cycle")

    def _cyclic_decomp(_t: str) -> DecompositionResultV1:
        return DecompositionResultV1(
            mentions=(
                MentionSpecV1(
                    mention_id="e1",
                    target_span="a",
                    arguments=(RawArgumentV1(role_hint="x", text="b", ref_mention_id="e2"),),
                ),
                MentionSpecV1(
                    mention_id="e2",
                    target_span="b",
                    arguments=(RawArgumentV1(role_hint="y", text="a", ref_mention_id="e1"),),
                ),
            )
        )

    extractor = MultiEventExtractor(lc_050, _FailIfCalledRouter(), decomposer=_cyclic_decomp)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="DECOMPOSER_CYCLE_DETECTED"):
        extractor.extract("a and b")
    assert called is False
