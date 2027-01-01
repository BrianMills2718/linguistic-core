"""Unit tests for the LinguisticCoreV2 query and coarse-to-fine roll-up API."""

from __future__ import annotations

from pathlib import Path

import pytest

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    ExternalLinkV2,
    HierarchyEdgeV2,
    VerticalSlicePackV2,
    export_v2_pack,
    load_approved_sumo_terms,
)
from linguistic_core.v2_query import LinguisticCoreV2


def _build_sample_pack(tmp_path: Path) -> Path:
    pack = VerticalSlicePackV2(
        lemmas=("buy", "acquire"),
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
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.thing_bought",
                        arg_position="ARG1",
                        local_name="thing_bought",
                        description="thing bought",
                    ),
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.price_paid",
                        arg_position="ARG3",
                        local_name="price_paid",
                        description="price paid",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Commerce_buy",
                        relation="exactMatch",
                        provenance="two_model_verified",
                        role_map={"buyer": "buyer", "goods": "thing_bought"},
                    ),
                ),
                sumo_links=(
                    ExternalLinkV2(
                        resource="sumo",
                        target_id="Buying",
                        relation="exactMatch",
                        provenance="linguist_native",
                    ),
                ),
            ),
            CanonicalPredicateV2(
                predicate_id="lc:acquire.01",
                propbank_id="acquire.01",
                lemma="acquire",
                name="get, acquire",
                aliases=("acquire:v", "acquisition:n"),
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.acquire.01.agent",
                        arg_position="ARG0",
                        local_name="agent",
                        description="agent acquiring something",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Getting",
                        relation="exactMatch",
                        provenance="two_model_verified",
                    ),
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Come_down_with",
                        relation="incompatibleWith",
                        provenance="rejected_by_two_models",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(
            HierarchyEdgeV2(
                sub_frame="Commerce_buy",
                super_frame="Getting",
                relation_type="Inherits from",
                role_transforms={"Buyer": "Recipient", "Goods": "Theme"},
            ),
            HierarchyEdgeV2(
                sub_frame="Getting",
                super_frame="Transfer",
                relation_type="Inherits from",
                role_transforms={"Recipient": "Recipient", "Theme": "Theme"},
            ),
        ),
    )
    out_dir = tmp_path / "0.4.0"
    export_v2_pack(pack, out_dir, version="0.4.0")
    return out_dir


def test_load_queries_and_rollup_with_dropped_roles(tmp_path: Path) -> None:
    pack_dir = _build_sample_pack(tmp_path)
    lc = LinguisticCoreV2.load(pack_dir)

    assert lc.version == "0.4.0"
    assert lc.get_predicate("buy.01") is not None
    assert [p.propbank_id for p in lc.find_by_alias("buying", pos="n")] == ["buy.01"]
    assert [p.propbank_id for p in lc.find_by_sumo("Buying")] == ["buy.01"]

    # Rejected native links are excluded by default AND even when include_unverified=True
    assert lc.find_by_frame("Come_down_with") == ()
    assert lc.find_by_frame("Come_down_with", include_unverified=True) == ()

    # Query-time roll-up: querying Getting with include_subframes=True returns both acquire.01 and buy.01!
    getting_preds = {p.propbank_id for p in lc.find_by_frame("Getting", include_subframes=True)}
    assert getting_preds == {"acquire.01", "buy.01"}

    # Explicit role-to-role roll-up from buy.01 -> Getting -> Transfer
    steps = lc.roll_up("lc:buy.01", max_depth=2)
    by_target = {s.to_frame: s for s in steps}
    assert by_target["Getting"].mapped_roles == {"buyer": "Recipient", "thing_bought": "Theme"}
    assert by_target["Getting"].dropped_roles == ("price_paid",)
    assert by_target["Getting"].lossy is True
    assert by_target["Transfer"].depth == 2
    assert by_target["Transfer"].mapped_roles == {"buyer": "Recipient", "thing_bought": "Theme"}


def test_load_rejects_tampered_jsonl_hash(tmp_path: Path) -> None:
    pack_dir = _build_sample_pack(tmp_path)
    (pack_dir / "predicates.jsonl").write_text('{"tampered": true}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="PACK_HASH_MISMATCH"):
        LinguisticCoreV2.load(pack_dir)


def test_rollup_preserves_multi_fe_roles_respects_direction_and_fanout(tmp_path: Path) -> None:
    pack = VerticalSlicePackV2(
        lemmas=("kill", "generic"),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:kill.01",
                propbank_id="kill.01",
                lemma="kill",
                name="cause to die",
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.kill.01.killer",
                        arg_position="ARG0",
                        local_name="killer",
                        description="killer",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Killing",
                        relation="exactMatch",
                        provenance="two_model_verified",
                        # Two FrameNet FEs map to the same local role; superframe only transforms Killer
                        role_map={"Killer": "killer", "Cause": "killer"},
                    ),
                ),
            ),
            CanonicalPredicateV2(
                predicate_id="lc:generic.01",
                propbank_id="generic.01",
                lemma="generic",
                name="broader predicate",
                roles=(),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Killing",
                        relation="broaderThan",
                        provenance="two_model_verified",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(
            HierarchyEdgeV2(
                sub_frame="Killing",
                super_frame="Transitive_action",
                relation_type="Inherits from",
                role_transforms={"Killer": "Agent"},
            ),
            HierarchyEdgeV2(
                sub_frame="Killing",
                super_frame="Death_perspective",
                relation_type="Perspective on",
                role_transforms={"Killer": "Causer"},
            ),
        ),
    )
    out_dir = tmp_path / "0.4.0"
    export_v2_pack(pack, out_dir, version="0.4.0")
    lc = LinguisticCoreV2.load(out_dir)

    # Multi-FE inversion keeps Killer -> Agent even though Cause also mapped to local role 'killer'
    steps = lc.roll_up("lc:kill.01", max_depth=1)
    assert [s.to_frame for s in steps] == ["Transitive_action"]
    assert steps[0].mapped_roles == {"killer": "Agent"}
    assert steps[0].dropped_roles == ()

    # Perspective edges are opt-in
    persp_steps = lc.roll_up("lc:kill.01", max_depth=1, include_perspectives=True)
    assert {s.to_frame for s in persp_steps} == {"Transitive_action", "Death_perspective"}

    # broaderThan links are excluded from upward roll-up by default
    assert lc.roll_up("lc:generic.01", max_depth=1) == ()
    assert len(lc.roll_up("lc:generic.01", max_depth=1, include_broader_links=True)) == 1

    # Fan-out limit suppresses generic super-frames
    assert lc.frame_predicate_count("Transitive_action", include_subframes=True) == 2
    assert lc.roll_up("lc:kill.01", max_depth=1, max_target_fanout=1) == ()


def test_reverse_lookup_excludes_negatives_and_counts_each_predicate_once(tmp_path: Path) -> None:
    core = LinguisticCoreV2.load(_build_sample_pack(tmp_path))
    pred = core.get_predicate("buy.01")
    buying = pred.sumo_links()[0]
    frame = pred.verified_framenet_links()[0]
    links = (
        buying, buying.model_copy(update={"relation": "narrowerThan"}),
        buying.model_copy(update={"target_id": "Selling", "relation": "incompatibleWith"}),
        buying.model_copy(update={"target_id": "Giving", "provenance": "rejected_by_majority"}),
        frame.model_copy(update={"relation": "incompatibleWith"}),
    )
    record = pred.model_copy(update={"external_links": links})
    reader = LinguisticCoreV2(version=core.version, predicates=(record,), hierarchy_edges=())
    assert reader.find_by_sumo("Buying") == (record,)
    assert reader.find_by_sumo("Selling") == reader.find_by_sumo("Giving") == ()
    assert reader.find_by_frame(frame.target_id) == record.verified_framenet_links() == ()
    assert reader.find_by_frame(frame.target_id, include_unverified=True) == ()
    assert record.external_links == links  # Negative evidence is still available.


def test_converging_roles_retain_initial_ambiguity(tmp_path: Path) -> None:
    core = LinguisticCoreV2.load(_build_sample_pack(tmp_path))
    pred = core.get_predicate("buy.01")
    link = pred.verified_framenet_links()[0].model_copy(update={"role_map": {"Buyer": "buyer", "Client": "buyer"}})
    record = pred.model_copy(update={"external_links": (link,), "roles": pred.roles[:1]})
    edge = core.hierarchy_edges[0].model_copy(update={"role_transforms": {"Buyer": "Recipient", "Client": "Recipient"}})
    reader = LinguisticCoreV2(version=core.version, predicates=(record,), hierarchy_edges=(edge,))
    step, = reader.roll_up("buy.01")
    assert step.mapped_roles == {"buyer": "Recipient"}
    assert step.lossy and step.retrieval_only
    assert reader.roll_up("buy.01", strict_projection=True) == ()


def test_rollup_keeps_all_targets_and_alternative_paths() -> None:
    core = LinguisticCoreV2.load_default("0.5.0")
    # Two interpretations of location must survive the next hop to Motion.
    steps = core.roll_up("ascend.01")
    for frame in ("Self_motion", "Motion"):
        step = next(s for s in steps if s.to_frame == frame)
        assert step.role_targets["location"] == ("Goal", "Source")
        assert step.ambiguous_roles == ("location",)
        assert "location" not in step.mapped_roles
        assert step.dropped_roles == ()
        assert step.lossy and step.retrieval_only

    # The competing routes to Event carry different bindings. Never union them.
    paths = {
        s.frame_path[1]: s.mapped_roles
        for s in core.roll_up("award.01")
        if s.from_frame == "Rewards_and_punishments" and s.to_frame == "Event"
    }
    assert paths == {"Intentionally_affect": {}, "Response": {"reason": "Event"}}


def test_rollup_strict_projection_filters_paths_and_terminates_cycles(tmp_path: Path) -> None:
    core = LinguisticCoreV2.load(_build_sample_pack(tmp_path))
    pred = core.get_predicate("buy.01")
    assert pred is not None
    assert core.roll_up("buy.01", strict_projection=True) == ()  # price_paid has no binding
    link = pred.verified_framenet_links()[0]
    links = (
        link,
        link.model_copy(update={"relation": "closeMatch"}),
        link.model_copy(update={"relation": "broaderThan"}),
        link.model_copy(update={"relation": "narrowerThan", "provenance": "three_model_disagreed"}),
    )
    complete = pred.model_copy(update={"roles": pred.roles[:2], "external_links": links})
    cycle = HierarchyEdgeV2(
        sub_frame="Getting", super_frame="Commerce_buy", relation_type="Inherits from",
        role_transforms={"Recipient": "Buyer", "Theme": "Goods"},
    )
    perspective = core.hierarchy_edges[1].model_copy(update={"relation_type": "Perspective on"})
    merged = core.hierarchy_edges[1].model_copy(update={
        "super_frame": "Collapsed", "role_transforms": {"Recipient": "Entity", "Theme": "Entity"}
    })
    reader = LinguisticCoreV2(
        version=core.version, predicates=(complete,),
        hierarchy_edges=(*core.hierarchy_edges, cycle, perspective, merged),
    )
    options = dict(include_perspectives=True, include_unverified=True, include_broader_links=True)
    steps = reader.roll_up("buy.01", max_depth=10, **options)
    assert len(steps) == 16  # four links, each with four acyclic paths
    assert all(len(s.frame_path) == len(set(s.frame_path)) for s in steps)
    assert all(s.lossy for s in steps if s.to_frame == "Collapsed")
    strict = reader.roll_up("buy.01", strict_projection=True, **options)
    assert strict == tuple(s for s in steps if not s.retrieval_only)
    assert [s.to_frame for s in strict] == ["Getting", "Transfer"]
    assert all(s.link_relation == "exactMatch" and s.link_provenance == "two_model_verified" for s in strict)
    assert all(not s.lossy and "Perspective on" not in s.relation_path for s in strict)


def test_installed_040_pack_loads_verifies_hashes_and_rolls_up() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    pack_dir = repo_root / "ontology_packs" / "linguistic_core" / "0.4.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    assert lc.version == "0.4.0"
    assert len(lc.predicates) == 9435
    assert len(lc.hierarchy_edges) == 1595
    assert len(lc.state_relations) == 35
    assert lc.get_state_relation("P108") is not None
    assert lc.get_state_relation("P108").relation_id == "lc.state:employer"
    assert lc.get_state_relation("lc.state:parent_organization").inverse_relation_id == "lc.state:subsidiary"
    assert any(r.wikidata_property_id == "P159" for r in lc.find_state_relations("headquartered"))
    assert any(p.propbank_id == "buy.01" for p in lc.find_by_frame("Getting", include_subframes=True))
    steps = lc.roll_up("lc:buy.01", max_depth=2)
    assert any(s.to_frame == "Getting" and s.mapped_roles.get("buyer") == "Recipient" for s in steps)

    # Fan-out cap prevents hire.01 / fire.02 collision on ultra-generic hubs
    hire_frames = {s.to_frame for s in lc.roll_up("hire.01", max_depth=2, max_target_fanout=100)}
    fire_frames = {s.to_frame for s in lc.roll_up("fire.02", max_depth=2, max_target_fanout=100)}
    assert hire_frames.isdisjoint(fire_frames)


def test_installed_040_pack_enforces_adr0040_sumo_module_allowlist() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    approved_terms = load_approved_sumo_terms(
        repo_root / "data" / "sumo_plus.db",
        repo_root / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    lc = LinguisticCoreV2.load(repo_root / "ontology_packs" / "linguistic_core" / "0.4.0")

    disallowed_pred_links = [
        (pred.propbank_id, link.target_id)
        for pred in lc.predicates
        for link in pred.sumo_links()
        if link.target_id not in approved_terms
    ]
    assert disallowed_pred_links == []

    disallowed_state_terms = []
    for sr in lc.state_relations:
        for field_name, term in (
            ("subject_sumo_type", sr.subject_sumo_type),
            ("object_sumo_type", sr.object_sumo_type),
            ("sumo_relation", sr.sumo_relation),
        ):
            if term is not None and term not in approved_terms:
                disallowed_state_terms.append((sr.relation_id, field_name, term))
    assert disallowed_state_terms == []


def test_installed_050_pack_loads_verifies_hashes_coverage_and_adr0040() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    approved_terms = load_approved_sumo_terms(
        repo_root / "data" / "sumo_plus.db",
        repo_root / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    lc = LinguisticCoreV2.load(
        repo_root / "ontology_packs" / "linguistic_core" / "0.5.0", verify_hashes=True
    )
    assert lc.version == "0.5.0"
    assert len(lc.predicates) == 9435
    assert len(lc.hierarchy_edges) == 1595
    assert len(lc.state_relations) == 138
    assert lc.get_state_relation("P108") is not None
    assert lc.get_state_relation("lc.state:spouse") is not None

    # 100% of predicates carry at least one SUMO link (native and/or jev_sumo_classified)
    sumo_covered = sum(1 for p in lc.predicates if p.sumo_links())
    assert sumo_covered == 9435

    # Verified FrameNet links with non-empty role_map jumped from 1,662 -> 5,932 (98.5%)
    fn_with_rm = sum(
        1 for p in lc.predicates for l in p.verified_framenet_links() if l.role_map
    )
    assert fn_with_rm >= 5900

    # State <-> PropBank predicate cross-links resolve verb-expressed states cleanly
    assert {sr.relation_id for sr in lc.find_state_relations_for_predicate("lc:wear.01")} >= {"lc.state:wears"}
    assert {sr.relation_id for sr in lc.find_state_relations_for_predicate("wear.01")} >= {"lc.state:wears"}
    assert {sr.relation_id for sr in lc.find_state_relations_for_predicate("lc:believe.01")} >= {"lc.state:believes"}
    assert {sr.relation_id for sr in lc.find_state_relations_for_predicate("lc:employ.01")} >= {"lc.state:employer"}
    assert {sr.relation_id for sr in lc.find_state_relations_for_predicate("lc:own.01")} >= {"lc.state:owned_by"}

    # Every SUMO term in 0.5.0 (both external_links and state_relations) is positively verified
    # against the 46 ADR-0040 approved modules.
    disallowed = [
        (p.propbank_id, l.target_id)
        for p in lc.predicates
        for l in p.sumo_links()
        if l.target_id not in approved_terms
    ]
    assert disallowed == []

    disallowed_state_terms = []
    for sr in lc.state_relations:
        for field_name, term in (
            ("subject_sumo_type", sr.subject_sumo_type),
            ("object_sumo_type", sr.object_sumo_type),
            ("sumo_relation", sr.sumo_relation),
        ):
            if term is not None and term not in approved_terms:
                disallowed_state_terms.append((sr.relation_id, field_name, term))
    assert disallowed_state_terms == []


def test_bundled_sumo_assets_enforce_adr0040_and_wheel_excludes_sumo_plus_db() -> None:
    """ADR-0040 blocking gate: wheel bundles clean Merge.kif JSON, and sumo_plus.db carries 0 excluded rows."""
    import json
    import sqlite3
    from linguistic_core.packaged_assets import installed_sumo_hierarchy_path

    repo_root = Path(__file__).resolve().parents[2]
    pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    assert '"data/sumo_merge_kif.json"' in pyproject_text
    assert '"data/sumo_plus.db"' not in pyproject_text

    # 1. Clean Merge.kif JSON loads cleanly and contains only approved terms
    merge_json = installed_sumo_hierarchy_path()
    assert merge_json.is_file()
    merge_data = json.loads(merge_json.read_text(encoding="utf-8"))
    children = merge_data["children"]
    parents = merge_data["parents"]
    assert "IntentionalProcess" in children.get("Process", [])
    assert "Buying" in parents

    approved_terms = load_approved_sumo_terms(
        repo_root / "data" / "sumo_plus.db",
        repo_root / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    all_merge_nodes = set(children) | set(parents)
    assert all_merge_nodes <= approved_terms

    # 2. Dev data/sumo_plus.db itself contains 0 rows from ADR-0040 excluded modules or sumo:unknown
    pub = json.loads(
        (repo_root / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json").read_text(
            encoding="utf-8"
        )
    )
    excluded = {
        f"sumo:{Path(e['path']).name}"
        for e in pub["module_dispositions"]
        if e["publication_disposition"] != "approved_for_linguistic_bounded_context"
    } | {"sumo:unknown"}

    conn = sqlite3.connect(repo_root / "data" / "sumo_plus.db")
    try:
        cur = conn.cursor()
        for tbl in ("types", "type_hierarchy", "type_disjointness", "relations", "relation_constraints", "case_roles"):
            sources = {str(r[0]) for r in cur.execute(f"SELECT DISTINCT source FROM {tbl}").fetchall()}
            bad = sorted(sources & excluded)
            assert bad == [], f"ADR-0040 violation in {tbl}: {bad}"
        emo_descs = cur.execute(
            "SELECT COUNT(*) FROM types WHERE source = 'sumo:emotion.kif' AND length(trim(coalesce(description, ''))) > 0"
        ).fetchone()[0]
        assert emo_descs == 0, "ADR-0040 Decision #2 forbids republishing emotion.kif descriptions"
    finally:
        conn.close()


def test_pure_vocabulary_pack_has_no_runtime_dependencies() -> None:
    """ADR-0049 blocking gate: linguistic-core ships only pure offline vocabulary pack & compiler code."""
    repo_root = Path(__file__).resolve().parents[2]
    pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    for forbidden_dep in ("datasketch", "dateparser", "fastembed", "sqlite-vec"):
        assert forbidden_dep not in pyproject_text, f"ADR-0049 violation: runtime dependency {forbidden_dep} in pyproject.toml"
    src_dir = repo_root / "src" / "linguistic_core"
    for retired_mod in (
        "entity_resolver.py",
        "graph_compare.py",
        "jev_sumo_router.py",
        "multi_event_extractor.py",
        "temporal.py",
    ):
        assert not (src_dir / retired_mod).exists(), f"ADR-0049 violation: retired runtime module {retired_mod} present"


def test_public_all_exports_resolve_cleanly() -> None:
    """Every public symbol in linguistic_core.__all__ must resolve without AttributeError."""
    import linguistic_core

    for name in linguistic_core.__all__:
        obj = getattr(linguistic_core, name)
        assert obj is not None, name
    pack_root = linguistic_core.installed_pack_root()
    assert pack_root.is_dir() and (pack_root / "0.5.0" / "manifest.yaml").is_file()


def test_curated_common_verb_sumo_links_present_and_in_merge_kif() -> None:
    """Curated everyday English verbs expose accurate Merge.kif SUMO links with valid pack hashes."""
    import json
    from linguistic_core.packaged_assets import installed_sumo_hierarchy_path

    lc = LinguisticCoreV2.load_default(verify_hashes=True)
    merge = json.loads(installed_sumo_hierarchy_path().read_text(encoding="utf-8"))
    merge_nodes = set(merge["children"]) | set(merge["parents"])
    expected = {
        "lc:bypass.01": {"IntentionalProcess", "Selecting"},
        "lc:keep.01": {"Keeping", "Maintaining"},
        "lc:remain.01": {"Maintaining", "Keeping", "StateChange"},
        "lc:include.91": {"Combining", "Putting"},
        "lc:propose.01": {"LinguisticCommunication", "Requesting", "Planning"},
        "lc:offer.01": {"Offering"},
    }
    for pid, must_have in expected.items():
        pred = lc.get_predicate(pid)
        assert pred is not None, pid
        targets = {lk.target_id for lk in pred.sumo_links()}
        assert must_have <= targets, f"{pid} missing curated SUMO links: {must_have - targets}"
        assert must_have <= merge_nodes
