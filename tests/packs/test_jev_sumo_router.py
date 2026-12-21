"""Deterministic offline unit tests for the Jev-only SUMO Merge.kif router."""

from __future__ import annotations

from pathlib import Path

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    VerticalSlicePackV2,
    export_v2_pack,
)
from linguistic_core.jev_sumo_router import (
    JevChoiceResultV1,
    JevSumoRouter,
    OpenRouterJevClient,
    PredicateSumoMappingV1,
    SumoMergeHierarchy,
    map_predicate_to_sumo,
)
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS
from linguistic_core.v2_query import LinguisticCoreV2


def _sample_lc(tmp_path: Path) -> LinguisticCoreV2:
    pack = VerticalSlicePackV2(
        lemmas=("fire", "buy", "release"),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:fire.02",
                propbank_id="fire.02",
                lemma="fire",
                name="cause to cease employment",
                aliases=("fire:v", "firing:n"),
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.fire.02.employer",
                        arg_position="ARG0",
                        local_name="employer",
                        description="employer",
                    ),
                ),
            ),
            CanonicalPredicateV2(
                predicate_id="lc:buy.01",
                propbank_id="buy.01",
                lemma="buy",
                name="purchase",
                aliases=("buy:v", "buying:n"),
                roles=(),
            ),
            CanonicalPredicateV2(
                predicate_id="lc:release.01",
                propbank_id="release.01",
                lemma="release",
                name="let go, set free",
                aliases=("release:v",),
                roles=(),
            ),
        ),
        hierarchy_edges=(),
    )
    out = tmp_path / "0.4.0"
    export_v2_pack(pack, out, version="0.4.0", state_relations=CANONICAL_STATE_RELATIONS[:3])
    return LinguisticCoreV2.load(out)


def test_sumo_merge_hierarchy_loads_expected_branches() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hier = SumoMergeHierarchy.load(repo_root / "data" / "sumo_plus.db")
    assert "IntentionalProcess" in hier.child_options("Process")
    assert "SingleAgentProcess" not in hier.child_options("Process")
    assert "Firing" in hier.child_options("OrganizationalProcess")
    assert "Buying" in hier.process_nodes


def test_jev_sumo_router_walks_multi_label_process_and_routes_state_relations(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hier = SumoMergeHierarchy.load(repo_root / "data" / "sumo_plus.db")
    lc = _sample_lc(tmp_path)

    mappings = (
        PredicateSumoMappingV1(
            propbank_id="fire.02",
            predicate_id="lc:fire.02",
            sumo_classes=("Firing",),
        ),
        PredicateSumoMappingV1(
            propbank_id="buy.01",
            predicate_id="lc:buy.01",
            sumo_classes=("Buying", "Transaction"),
        ),
        PredicateSumoMappingV1(
            propbank_id="release.01",
            predicate_id="lc:release.01",
            sumo_classes=("Releasing",),
        ),
    )

    def _fake_decide(state: str, _instructions: str, criteria: dict[str, str]) -> JevChoiceResultV1:
        if "Process" in criteria and "Relation" in criteria:
            if "headquartered" in state or "born in" in state:
                return JevChoiceResultV1(
                    choice="Relation",
                    probabilities={"Process": 0.02, "Relation": 0.96, "Attribute": 0.02},
                    confidence=0.95,
                )
            return JevChoiceResultV1(
                choice="Process",
                probabilities={"Process": 0.98, "Relation": 0.01, "Attribute": 0.01},
                confidence=0.98,
            )
        if "IntentionalProcess" in criteria and "Motion" in criteria:
            return JevChoiceResultV1(
                choice="IntentionalProcess",
                probabilities={"IntentionalProcess": 0.55, "Motion": 0.35, "DualObjectProcess": 0.10},
                confidence=0.6,
            )
        if "OrganizationalProcess" in criteria:
            return JevChoiceResultV1(
                choice="OrganizationalProcess",
                probabilities={"OrganizationalProcess": 0.95},
                confidence=0.95,
            )
        if "fire.02" in criteria:
            return JevChoiceResultV1(
                choice="fire.02",
                probabilities={"fire.02": 0.94, "release.01": 0.06},
                confidence=0.94,
            )
        if "lc.state:place_of_birth" in criteria:
            return JevChoiceResultV1(
                choice="lc.state:place_of_birth",
                probabilities={"lc.state:place_of_birth": 0.97},
                confidence=0.97,
            )
        first = next(iter(criteria))
        return JevChoiceResultV1(choice=first, probabilities={first: 1.0}, confidence=1.0)

    client = OpenRouterJevClient(decide_fn=_fake_decide)
    router = JevSumoRouter(lc=lc, hierarchy=hier, mappings=mappings, client=client)

    # Multi-label buy.01 is reachable under both Buying and DualObjectProcess -> Transaction
    assert "buy.01" in router.subtree_predicates("Buying")
    assert "buy.01" in router.subtree_predicates("DualObjectProcess")

    # Idiom event routes through Process -> IntentionalProcess/Motion -> fire.02
    ev_res = router.route("Acme let Jane go.", max_leaf_predicates=1)
    assert ev_res.top_kind == "Process"
    assert ev_res.selected_id == "fire.02"
    assert "fire.02" in ev_res.candidate_ids
    assert "release.01" in ev_res.candidate_ids
    leaf_keys = [(lf.sumo_class, lf.path) for lf in ev_res.winning_sumo_leaves]
    assert len(leaf_keys) == len(set(leaf_keys))

    # Persistent state routes cleanly through Entity -> Relation -> state relation
    st_res = router.route("Alice was born in Austin.")
    assert st_res.top_kind == "Relation"
    assert st_res.selected_id == "lc.state:place_of_birth"


def test_map_predicate_to_sumo_returns_multi_label_classes(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hier = SumoMergeHierarchy.load(repo_root / "data" / "sumo_plus.db")
    lc = _sample_lc(tmp_path)
    pred = lc.get_predicate("fire.02")
    assert pred is not None

    def _fake_decide(_state: str, _instructions: str, criteria: dict[str, str]) -> JevChoiceResultV1:
        for preferred in ("IntentionalProcess", "OrganizationalProcess", "Firing"):
            if preferred in criteria:
                return JevChoiceResultV1(
                    choice=preferred, probabilities={preferred: 0.95}, confidence=0.95
                )
        first = next(iter(criteria))
        return JevChoiceResultV1(choice=first, probabilities={first: 1.0}, confidence=1.0)

    mapping = map_predicate_to_sumo(pred, hier, OpenRouterJevClient(decide_fn=_fake_decide))
    assert mapping.propbank_id == "fire.02"
    assert "Firing" in mapping.sumo_classes


def test_dense_leaf_tournament_avoids_alphabetical_truncation(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hier = SumoMergeHierarchy.load(repo_root / "data" / "sumo_plus.db")
    # Build 10 predicates all mapped to Firing, force max_final_candidates=4 -> chunked tournament
    preds = tuple(
        CanonicalPredicateV2(
            predicate_id=f"lc:act{i:02d}.01",
            propbank_id=f"act{i:02d}.01",
            lemma=f"act{i:02d}",
            name=f"action {i}",
            aliases=(f"act{i:02d}:v",),
            roles=(),
        )
        for i in range(10)
    )
    out = tmp_path / "0.4.0"
    export_v2_pack(
        VerticalSlicePackV2(lemmas=tuple(p.lemma for p in preds), predicates=preds, hierarchy_edges=()),
        out,
        version="0.4.0",
    )
    lc = LinguisticCoreV2.load(out)
    mappings = tuple(
        PredicateSumoMappingV1(
            propbank_id=p.propbank_id, predicate_id=p.predicate_id, sumo_classes=("Firing",)
        )
        for p in preds
    )

    seen_instructions: list[str] = []

    def _fake_decide(_state: str, instructions: str, criteria: dict[str, str]) -> JevChoiceResultV1:
        seen_instructions.append(instructions)
        if "Process" in criteria and "Relation" in criteria:
            return JevChoiceResultV1(choice="Process", probabilities={"Process": 1.0}, confidence=1.0)
        # Target is the LAST predicate alphabetically (act09.01) — must survive tournament!
        if "act09.01" in criteria:
            return JevChoiceResultV1(choice="act09.01", probabilities={"act09.01": 0.95}, confidence=0.95)
        first = next(iter(criteria))
        return JevChoiceResultV1(choice=first, probabilities={first: 1.0}, confidence=1.0)

    router = JevSumoRouter(lc=lc, hierarchy=hier, mappings=mappings, client=OpenRouterJevClient(decide_fn=_fake_decide))
    res = router.route("Outer verb modifies Target action 9", target="action 9", max_final_candidates=4)
    assert res.selected_id == "act09.01"
    # Every dense-leaf tournament instruction must preserve the explicit target span focus
    tournament_instrs = [ins for ins in seen_instructions if "closest canonical PropBank predicate" in ins]
    assert tournament_instrs
    assert all("action 9" in ins for ins in tournament_instrs)


def test_route_bundles_scope_and_supports_target_in_context(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    hier = SumoMergeHierarchy.load(repo_root / "data" / "sumo_plus.db")
    lc = _sample_lc(tmp_path)
    mappings = (
        PredicateSumoMappingV1(propbank_id="fire.02", predicate_id="lc:fire.02", sumo_classes=("Firing",)),
        PredicateSumoMappingV1(propbank_id="buy.01", predicate_id="lc:buy.01", sumo_classes=("Buying",)),
    )
    seen_states: list[str] = []

    def _fake_decide(state: str, _instructions: str, criteria: dict[str, str]) -> JevChoiceResultV1:
        seen_states.append(state)
        if "Process" in criteria and "Relation" in criteria:
            return JevChoiceResultV1(choice="Process", probabilities={"Process": 0.99, "Relation": 0.01}, confidence=0.99)
        if "affirmed" in criteria and "negated" in criteria:
            return JevChoiceResultV1(choice="negated", probabilities={"negated": 0.96, "affirmed": 0.04}, confidence=0.96)
        if "agreed" in criteria and "actual" in criteria:
            return JevChoiceResultV1(choice="agreed", probabilities={"agreed": 0.91, "actual": 0.09}, confidence=0.91)
        if "prospective" in criteria and "completed" in criteria:
            return JevChoiceResultV1(choice="prospective", probabilities={"prospective": 0.93, "completed": 0.07}, confidence=0.93)
        if "fire.02" in criteria:
            return JevChoiceResultV1(choice="fire.02", probabilities={"fire.02": 0.98}, confidence=0.98)
        first = next(iter(criteria))
        return JevChoiceResultV1(choice=first, probabilities={first: 1.0}, confidence=1.0)

    router = JevSumoRouter(lc=lc, hierarchy=hier, mappings=mappings, client=OpenRouterJevClient(decide_fn=_fake_decide))
    res = router.route(
        "After Q3 budget cuts, Acme did not agree to give Jane the ax.",
        target="give Jane the ax",
    )
    assert res.target == "give Jane the ax"
    assert res.selected_id == "fire.02"
    assert res.scope.polarity == "negated"
    assert res.scope.modality == "agreed"
    assert res.scope.aspect == "prospective"
    assert any("Target mention to classify: give Jane the ax" in s for s in seen_states)
