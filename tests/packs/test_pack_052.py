"""Check the offline successor against donor evidence, earlier snapshots and concrete readings."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from evaluation.semantic_preservation.consistency import audit
from linguistic_core import LinguisticCoreV2
from linguistic_core.glazing_compiler_v1 import HierarchyEdgeV2, _extract_hierarchy_edges
from scripts import build_pack_052 as builder
from scripts.snapshot_framenet_17 import snapshot


@pytest.fixture(scope="module")
def core():
    pack = LinguisticCoreV2.load_default()
    assert pack.version == "0.5.2"
    return pack


def _link(core, pid, frame):
    return next(link for link in core.get_predicate(pid).verified_framenet_links() if link.target_id == frame)


def test_rebuild_is_byte_identical_and_protects_input(tmp_path):
    target = tmp_path / "fresh"
    builder.build(target)
    expected = builder.BASE.parent / "0.5.2"
    assert {p.name: p.read_bytes() for p in expected.iterdir()} == {p.name: p.read_bytes() for p in target.iterdir()}
    with pytest.raises(FileExistsError):
        builder.build(target)
    with pytest.raises(ValueError, match="outside"):
        builder.build(builder.BASE / "new")


@pytest.mark.skipif(not os.environ.get("FRAMENET_17_ARCHIVE"), reason="external FrameNet archive unavailable")
def test_inventory_matches_framenet_source():
    assert snapshot(Path(os.environ["FRAMENET_17_ARCHIVE"])) == builder.INVENTORY.read_bytes()


def test_review_coverage_and_evidence(core):
    baseline = LinguisticCoreV2.load_default("0.5.1")
    inventory = json.loads(builder.INVENTORY.read_bytes())
    builder.validate(core, inventory)
    reviews = json.loads(builder.CONFIG.read_bytes())["reviews"]
    reviewed = {(r["predicate"], r["frame"]): r for r in reviews}
    counts = Counter()
    for before in baseline.predicates:
        after = core.get_predicate(before.predicate_id)
        assert after.roles == before.roles
        old = {(link.resource, link.target_id): link for link in before.external_links}
        new = {(link.resource, link.target_id): link for link in after.external_links}
        assert old.keys() <= new.keys()
        for key, link in new.items():
            if old.get(key) == link:
                continue
            assert link.resource == "framenet"
            review = reviewed[before.predicate_id, link.target_id]
            assert review["why"]
            if key in old:
                assert link.note.startswith(old[key].note)
                assert old[key].relation != "incompatibleWith"
            if "relation" in review:
                assert link.provenance == "curated_override"
        for link in before.verified_framenet_links():
            names = {r.local_name for r in before.roles}
            if link.relation != "exactMatch" or names <= set(link.role_map.values()):
                continue
            assert (before.predicate_id, link.target_id) in reviewed
            effective = _link(core, before.predicate_id, link.target_id)
            counts[effective.relation, names <= set(effective.role_map.values())] += 1
    assert counts == {("exactMatch", True): 84, ("exactMatch", False): 70,
                      ("closeMatch", True): 2, ("closeMatch", False): 2}


def test_rejected_evidence_is_immutable():
    with pytest.raises(ValueError, match="rejected"):
        builder._apply({"relation": "incompatibleWith"}, {"relation": "exactMatch"})


def test_preserved_participants_and_context(core):
    paths = core.roll_up("escape.01", strict_projection=True)
    step = next(s for s in paths if s.frame_path == ("Escaping", "Departing"))
    assert step.mapped_roles == {"entity_escaping": "Theme", "place_or_thing_escaped": "Source"}
    assert _link(core, "peruse.01", "Scrutiny").role_map["Ground"] == "thing_perused"
    assert _link(core, "fast.02", "Speed_description").role_map["Attribute"] == "speed"
    assert _link(core, "shoot.02", "Hit_target").relation == _link(core, "shoot.02", "Killing").relation == "closeMatch"
    assert _link(core, "shoot.02", "Use_firearm").relation == "narrowerThan"
    assert _link(core, "stop.01", "Halt").relation == _link(core, "stop.01", "Activity_stop").relation == "closeMatch"
    assert not core.roll_up("stop.01", strict_projection=True)
    assert _link(core, "handcuff.01", "Attaching").role_map["Connector"] == "handcuffs"
    assert _link(core, "award.01", "Rewards_and_punishments").role_map["Evaluee"] == "beneficiary"
    assert _link(core, "unseat.01", "Change_of_leadership").role_map["Old_leader"] == "thing_being_removed"
    assert _link(core, "overthrow.01", "Change_of_leadership").role_map["Old_order"] == "entity_overthrown"
    assert _link(core, "debug.01", "Emptying").role_map["Source"] == "software_machine"
    step = next(s for s in core.roll_up("inspect.01") if s.frame_path == ("Inspecting", "Scrutinizing_for", "Scrutiny"))
    assert step.role_targets["examiner"] == ("Cognizer", "Medium")
    assert "examiner" not in step.mapped_roles and step.retrieval_only


def test_only_recorded_contextual_disagreements_remain(core):
    report = audit(core, include_close=True)
    assert Counter((r["predicate"], r["role"]) for r in report["conflicts"]) == {
        ("lc:award.01", "reason"): 2, ("lc:join.01", "instrument_string"): 1,
        ("lc:stop.01", "theme_action_or_object_being_stopped"): 1, ("lc:tie.01", "instrument_string"): 1,
    }
    assert all("closeMatch" in (r["left"]["relation"], r["right"]["relation"]) for r in report["conflicts"])


def test_compiler_preserves_all_pairs_even_when_split_across_relations(core):
    def edge(target):
        pair = SimpleNamespace(sub_fe_name="Who", super_fe_name=target)
        return SimpleNamespace(sub_frame_name="S", super_frame_name="T", type="Inherits from", fe_relations=[pair])

    relations = [edge("Agent"), edge("Cause"), edge("Agent")]
    result, = _extract_hierarchy_edges([SimpleNamespace(frame_relations=relations)])
    assert not result.role_transforms and result.role_alternatives == {"Who": ("Agent", "Cause")}
    assert _extract_hierarchy_edges([SimpleNamespace(frame_relations=relations[1:])]) == (result,)
    assert sum(len(e.role_alternatives) for e in core.hierarchy_edges) == 70
    assert sum(1 for e in core.hierarchy_edges for _ in e.role_pairs()) == 9224


@pytest.mark.parametrize("alternatives", [("Agent",), ("Agent", "agent", "Cause"), ("", "Cause")])
def test_malformed_alternatives_rejected(alternatives):
    with pytest.raises(ValidationError):
        HierarchyEdgeV2(sub_frame="A", super_frame="B", relation_type="Inherits from",
                        role_alternatives={"Role": alternatives})


def test_round_trip_keeps_singletons_separate_from_alternatives(tmp_path):
    from linguistic_core.glazing_compiler_v1 import VerticalSlicePackV2, export_v2_pack

    edge = HierarchyEdgeV2(sub_frame="S", super_frame="T", relation_type="Inherits from",
                           role_transforms={"What": "Theme"}, role_alternatives={"Who": ("Agent", "Cause")})
    pack = VerticalSlicePackV2(lemmas=(), predicates=(), hierarchy_edges=(edge,))
    export_v2_pack(pack, tmp_path)
    saved, = LinguisticCoreV2.load(tmp_path).hierarchy_edges
    assert saved == edge
    assert set(saved.role_pairs()) == {("What", "Theme"), ("Who", "Agent"), ("Who", "Cause")}
    with pytest.raises(ValidationError):
        HierarchyEdgeV2(**{**edge.model_dump(), "role_transforms": {"who": "Agent"}})


def test_build_candidates_use_current_frame_inventory(tmp_path):
    import sqlite3
    from scripts.build_jev_framenet_role_maps import _collect_frame_elements

    db = tmp_path / "definitions.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE frames (id TEXT, description TEXT)")
    elements, _ = _collect_frame_elements(db)
    assert "Patient" in elements["Destroying"] and "Undergoer" not in elements["Destroying"]
    assert {"Cognizer", "Medium"} <= set(elements["Scrutiny"])
