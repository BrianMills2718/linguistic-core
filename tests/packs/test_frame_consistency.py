"""Exercise FrameNet route comparison with the pinned baseline and small controlled graphs."""

from evaluation.semantic_preservation.consistency import audit
from linguistic_core import LinguisticCoreV2, PredicateRecordV2
from linguistic_core.glazing_compiler_v1 import CanonicalRoleV2, ExternalLinkV2, HierarchyEdgeV2


def _link(frame: str, role_map: dict[str, str], relation: str = "exactMatch") -> ExternalLinkV2:
    return ExternalLinkV2(
        resource="framenet", target_id=frame, relation=relation,
        role_map=role_map, provenance="two_model_verified",
    )


def _edge(child: str, parent: str, **transforms: str) -> HierarchyEdgeV2:
    return HierarchyEdgeV2(
        sub_frame=child, super_frame=parent, relation_type="Inherits from", role_transforms=transforms,
    )


def _core(links, edges) -> LinguisticCoreV2:
    roles = tuple(
        CanonicalRoleV2(
            local_name=key, description=key, role_definition_id=f"role.{key}", arg_position=f"ARG{i}",
        )
        for i, key in enumerate(("person", "place"))
    )
    pred = PredicateRecordV2(
        predicate_id="lc:leave.01", lemma="leave", propbank_id="leave.01", name="leave",
        roles=roles, external_links=tuple(links),
    )
    return LinguisticCoreV2(version="test", predicates=(pred,), hierarchy_edges=tuple(edges))


def test_audit_reproduces_baseline_and_preserves_evidence() -> None:
    report = audit(LinguisticCoreV2.load_default("0.5.1"))
    assert report["comparisons"] == 189
    assert report["counts"] == {
        "direct_one_hop": {"comparisons": 28, "partial": 0, "conflicts": 3},
        "direct_multi_hop": {"comparisons": 6, "partial": 0, "conflicts": 1},
        "inherited": {"comparisons": 155, "partial": 8, "conflicts": 6},
    }
    direct = {item["predicate"] for item in report["conflicts"] if item["kind"] == "direct_one_hop"}
    assert direct == {"lc:escape.01", "lc:peruse.01", "lc:stop.01"}
    inspect, = (c for c in report["conflicts"] if c["kind"] == "direct_multi_hop")
    assert (inspect["predicate"], inspect["role"]) == ("lc:inspect.01", "examiner")
    assert inspect["left"]["role_path"] == [["cognizer"]]
    assert inspect["right"]["frame_path"] == ["Inspecting", "Scrutinizing_for", "Scrutiny"]
    assert inspect["right"]["role_path"] == [["Inspector"], ["Cognizer"], ["Medium"]]


def test_default_pack_agrees_across_verified_inheritance_paths() -> None:
    core = LinguisticCoreV2.load_default()
    report = audit(core)
    assert all(c["comparisons"] > c["partial"] for c in report["counts"].values())
    assert not report["conflicts"], report["conflicts"]
    # Stopping an activity and halting motion remain distinguishable during retrieval.
    retrieval = audit(core, include_close=True)
    halt, = (
        item for item in retrieval["conflicts"]
        if item["predicate"] == "lc:stop.01" and item["right"]["frame_path"] == ["Halt", "Activity_stop"]
    )
    assert halt["left"]["role_path"] == [["Activity"]]
    assert halt["right"]["role_path"] == [["Theme"], ["Agent"]]
    assert halt["left"]["relation"] == halt["right"]["relation"] == "closeMatch"


def test_only_disjoint_complete_alternatives_conflict() -> None:
    link = _link("Child", {"Driver": "person", "Passenger": "person", "Start": "place"})
    direct = _link("Parent", {"theme": "person", "Source": "place"}, "narrowerThan")
    # The passenger interpretation agrees. Missing Start yields no comparison for place.
    edge = _edge("Child", "Parent", driver="Agent", Passenger="Theme")
    matched = audit(_core([link, direct], [edge]))
    assert matched["comparisons"] == 1 and not matched["conflicts"]
    # Losing the second alternative cannot turn the first into decisive evidence.
    partial = audit(_core([link, direct], [_edge("Child", "Parent", Driver="Agent")]))
    assert partial["counts"]["direct_one_hop"] == {"comparisons": 1, "partial": 1, "conflicts": 0}
    disjoint = audit(_core([link, direct], [_edge("Child", "Parent", Driver="Agent", Passenger="Goal")]))
    assert [c["role"] for c in disjoint["conflicts"]] == ["person"]


def test_one_to_many_edge_retains_every_target() -> None:
    child = _link("Child", {"Who": "person"})
    edge = HierarchyEdgeV2(
        sub_frame="Child", super_frame="Top", relation_type="Inherits from",
        role_alternatives={"Who": ("Agent", "Cause")},
    )
    for role in ("agent", "Cause"):
        match = audit(_core([child, _link("Top", {role: "person"})], [edge]))
        assert match["comparisons"] == 1 and not match["conflicts"]
    conflict, = audit(_core([child, _link("Top", {"Place": "person"})], [edge]))["conflicts"]
    assert conflict["right"]["role_path"] == [["Who"], ["Agent", "Cause"]]


def test_competing_long_paths_survive_cycles_and_reordering() -> None:
    links = [_link("Child", {"Who": "person"}), _link("Top", {"Theme": "person"})]
    edges = [
        _edge("Child", "Left", Who="A"), _edge("Child", "Right", Who="B"),
        _edge("Left", "Top", A="Theme"), _edge("Right", "Middle", B="C"),
        _edge("Middle", "Upper", C="D"), _edge("Upper", "Top", D="Agent"),
        _edge("Middle", "Child", C="Who"),
    ]
    report = audit(_core(links, edges))
    assert report == audit(_core(reversed(links), reversed(edges)))
    assert report["comparisons"] == 3
    assert {c["kind"] for c in report["conflicts"]} == {"direct_multi_hop", "inherited"}
    assert all(c["right"]["frame_path"] == ["Child", "Right", "Middle", "Upper", "Top"]
               for c in report["conflicts"])


def test_excludes_approximate_unverified_and_perspective_routes() -> None:
    links = [
        _link("Top", {"Theme": "person"}), _link("Perspective", {"Who": "person"}),
        _link("Approximate", {"Who": "person"}, "closeMatch"),
        _link("Broader", {"Who": "person"}, "broaderThan"),
        _link("Disputed", {"Who": "person"}).model_copy(update={"provenance": "three_model_disagreed"}),
    ]
    edges = [_edge(frame, "Top", Who="Agent") for frame in ("Approximate", "Broader", "Disputed")]
    edges.append(_edge("Perspective", "Top", Who="Agent").model_copy(update={"relation_type": "Perspective on"}))
    report = audit(_core(links, edges))
    assert report["comparisons"] == 0 and not report["conflicts"]
    retrieval = audit(_core(links, edges), include_close=True)
    assert retrieval["comparisons"] == 1
    assert [c["right"]["relation"] for c in retrieval["conflicts"]] == ["closeMatch"]
