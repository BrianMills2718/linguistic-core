"""Regression tests for 2026-12-30 Phase 1 root-cause cleanup fixes."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    ExternalLinkV2,
    VerticalSlicePackV2,
    _collect_sumo_links,
    _compile_roleset,
    _extract_aliases,
    _iter_sumo_wordnet_tags,
    _matches_verbnet_version,
    compile_vertical_slice,
    export_v2_pack,
    load_sumo_wordnet_map,
    load_sumo_wordnet_verb_map,
)
from linguistic_core.multi_model_verifier_v1 import (
    AuditRelation,
    GapFillJudgmentV1,
    LinkAuditJudgmentV1,
    reconcile_three_audit_judgments,
    reconcile_three_gap_judgments,
)
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS, StateRelationV1
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_script_module(script_name: str):
    script_path = _REPO_ROOT / "scripts" / script_name
    mod_name = f"_test_script_{script_path.stem}"
    spec = importlib.util.spec_from_file_location(mod_name, script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- Fix 1: Reproducible 0.5.0 build script imports & ADR-0049 purity ---


@pytest.mark.parametrize(
    "script_name",
    [
        "build_jev_sumo_index.py",
        "build_jev_framenet_role_maps.py",
        "build_state_predicate_links.py",
        "build_merge_state_relations.py",
        "build_pack_050.py",
    ],
)
def test_050_build_scripts_import_cleanly_via_build_lib(script_name: str) -> None:
    mod = _load_script_module(script_name)
    assert hasattr(mod, "main")


def test_src_package_remains_pure_with_zero_build_lib_or_jev_imports() -> None:
    src_dir = _REPO_ROOT / "src" / "linguistic_core"
    assert not (src_dir / "jev_sumo_router.py").exists()
    for py_file in src_dir.glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "jev_sumo_router" not in text, f"{py_file.name} references retired jev_sumo_router"
        assert "_build_lib" not in text, f"{py_file.name} imports scripts/_build_lib"


# --- Fix 2: Honest curation provenance & add/remove support ---


def test_curated_override_provenance_and_add_remove_curations(tmp_path: Path) -> None:
    pack = VerticalSlicePackV2(
        lemmas=("handle",),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:handle.01",
                propbank_id="handle.01",
                lemma="handle",
                name="manage or deal with",
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.handle.01.agent",
                        arg_position="ARG0",
                        local_name="agent",
                        description="manager",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Operating_a_system",
                        relation="closeMatch",
                        provenance="curated_override",
                    ),
                ),
                sumo_links=(
                    ExternalLinkV2(
                        resource="sumo",
                        target_id="Surgery",
                        relation="narrowerThan",
                        provenance="jev_sumo_classified",
                        source_detail="jev_sumo_merge_kif:Process",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(),
    )
    pack_dir = tmp_path / "pack"
    export_v2_pack(pack, pack_dir, version="0.5.0-test")

    # Verify LinguisticCoreV2 treats curated_override FrameNet links as verified
    lc_before = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    assert [p.propbank_id for p in lc_before.find_by_frame("Operating_a_system")] == ["handle.01"]

    cfg_path = tmp_path / "curations.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "schema": "linguistic_core.sumo_link_curations.v1",
                "source_detail": "test_curations_v1",
                "curations": [
                    {
                        "predicate_id": "lc:handle.01",
                        "add_sumo_classes": ["Managing"],
                        "remove_sumo_classes": ["Surgery"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    mod = _load_script_module("apply_sumo_link_curations.py")
    added, removed, n_preds = mod.apply_sumo_link_curations(
        pack_dir=pack_dir,
        cfg_path=cfg_path,
        merge_path=_REPO_ROOT / "data" / "sumo_merge_kif.json",
        sumo_db=_REPO_ROOT / "data" / "sumo_plus.db",
        sumo_pub=_REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    assert (added, removed, n_preds) == (1, 1, 1)

    lc_after = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    pred = lc_after.get_predicate("lc:handle.01")
    assert pred is not None
    sumo_links = pred.sumo_links()
    assert len(sumo_links) == 1
    assert sumo_links[0].target_id == "Managing"
    assert sumo_links[0].provenance == "curated_override"
    assert sumo_links[0].source_detail == "test_curations_v1"

    # Overlapping add + remove must fail loudly
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "curations": [
                    {
                        "predicate_id": "lc:handle.01",
                        "add_sumo_classes": ["Managing"],
                        "remove_sumo_classes": ["Managing"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="both add and remove"):
        mod.apply_sumo_link_curations(
            pack_dir=pack_dir,
            cfg_path=cfg_path,
            merge_path=_REPO_ROOT / "data" / "sumo_merge_kif.json",
            sumo_db=_REPO_ROOT / "data" / "sumo_plus.db",
            sumo_pub=_REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
        )


# --- Fix 3: Multi-POS WordNet->SUMO, mapping operators, VerbNet version, env restore, aliases ---


def test_load_sumo_wordnet_map_all_pos_and_positive_operators(tmp_path: Path) -> None:
    wn_dir = tmp_path / "WordNetMappings"
    wn_dir.mkdir()
    (wn_dir / "index.sense").write_text(
        "bank%1:14:00:: 00001234 1 10\n"
        "bank%2:40:00:: 00001234 1 5\n"
        "red%3:00:00:: 00005678 1 20\n"
        "crimson%5:00:00:red:00 00005678 1 3\n"
        "quickly%4:02:00:: 00009999 1 8\n",
        encoding="utf-8",
    )
    # Same numeric offset 00001234 across noun & verb must not collide
    (wn_dir / "WordNetMappings30-noun.txt").write_text(
        "00001234 14 n 01 bank 0 000 | financial institution &%FinancialOrganization=\n",
        encoding="utf-8",
    )
    (wn_dir / "WordNetMappings30-verb.txt").write_text(
        "00001234 40 v 01 bank 0 000 | deposit money &%Depositing[ &%FinancialTransaction@\n",
        encoding="utf-8",
    )
    (wn_dir / "WordNetMappings30-adj.txt").write_text(
        "00005678 00 a 01 red 0 000 | color &%Red=\n",
        encoding="utf-8",
    )
    (wn_dir / "WordNetMappings30-adv.txt").write_text(
        "00009999 02 r 01 quickly 0 000 | fast &%Fast+\n",
        encoding="utf-8",
    )

    sense_to_key, key_to_sumo = load_sumo_wordnet_map(tmp_path)
    assert sense_to_key["bank%1:14:00::"] == "n:00001234"
    assert sense_to_key["bank%2:40:00::"] == "v:00001234"
    assert sense_to_key["crimson%5:00:00:red:00"] == "a:00005678"
    assert sense_to_key["quickly%4:02:00::"] == "r:00009999"

    assert key_to_sumo["n:00001234"] == (("FinancialOrganization", "exactMatch"),)
    assert key_to_sumo["v:00001234"] == (("FinancialTransaction", "instanceOf"),)
    assert key_to_sumo["a:00005678"] == (("Red", "exactMatch"),)
    assert key_to_sumo["r:00009999"] == (("Fast", "narrowerThan"),)

    # The bare-offset wrapper has the same positive-only semantics.
    _, verb_map = load_sumo_wordnet_verb_map(tmp_path)
    assert verb_map["00001234"] == key_to_sumo["v:00001234"]

    # Missing POS files degrade cleanly
    (wn_dir / "WordNetMappings30-noun.txt").unlink()
    (wn_dir / "WordNetMappings30-adj.txt").unlink()
    (wn_dir / "WordNetMappings30-adv.txt").unlink()
    _, verb_only_pos = load_sumo_wordnet_map(tmp_path)
    assert "v:00001234" in verb_only_pos
    assert "n:00001234" not in verb_only_pos


def test_wordnet_complements_preserve_source_tags_without_positive_links(tmp_path: Path) -> None:
    wn_dir = tmp_path / "WordNetMappings"
    wn_dir.mkdir()
    (wn_dir / "index.sense").write_text("miss%2:39:00:: 02127853 1 16\n", encoding="utf-8")
    mapping = wn_dir / "WordNetMappings30-verb.txt"
    mapping.write_text(
        "; header example &%Motion[\n"
        "02127853 39 v 01 miss 0 000 | fail to notice &%Perception[\n"
        "00000002 39 v 01 other 0 000 | synthetic complements &%A: &%B]\n",
        encoding="utf-8",
    )
    assert list(_iter_sumo_wordnet_tags(mapping)) == [
        ("02127853", "Perception", "["),
        ("00000002", "A", ":"),
        ("00000002", "B", "]"),
    ]
    assert list(_iter_sumo_wordnet_tags(mapping, approved_sumo_terms={"Perception"})) == [
        ("02127853", "Perception", "["),
    ]
    senses, targets = load_sumo_wordnet_map(tmp_path)
    assert senses == {"miss%2:39:00::": "v:02127853"}
    assert targets == {}
    assert load_sumo_wordnet_verb_map(tmp_path)[1] == {}
    assert _collect_sumo_links(set(senses), senses, targets) == ()


def test_wordnet_instance_and_class_links_survive_for_the_same_target(tmp_path: Path) -> None:
    wn_dir = tmp_path / "WordNetMappings"
    wn_dir.mkdir()
    (wn_dir / "index.sense").write_text(
        "paris%1:15:00:: 00000001 1 1\ncity%1:15:00:: 00000002 1 1\n"
        "capital%1:15:00:: 00000003 1 1\n",
        encoding="utf-8",
    )
    (wn_dir / "WordNetMappings30-noun.txt").write_text(
        "00000001 15 n 01 paris 0 000 | &%City@ &%City@ &%Other@\n"
        "00000002 15 n 01 city 0 000 | &%City=\n"
        "00000003 15 n 01 capital 0 000 | &%City+\n",
        encoding="utf-8",
    )
    senses, targets = load_sumo_wordnet_map(tmp_path, approved_sumo_terms={"City"})
    assert targets["n:00000001"] == (("City", "instanceOf"),)
    links = _collect_sumo_links(set(senses), senses, targets)
    assert len(links) == 3
    assert {(link.target_id, link.relation) for link in links} == {
        ("City", "exactMatch"), ("City", "narrowerThan"), ("City", "instanceOf"),
    }
    instance = next(link for link in links if link.relation == "instanceOf")
    assert instance.source_detail == "sumo_wn30:paris%1:15:00::->n:00000001"
    assert ExternalLinkV2.model_validate_json(instance.model_dump_json()) == instance


def test_verbnet_version_parameterized_and_roleset_preserves_aliases() -> None:
    assert _matches_verbnet_version("3.4", None) is True
    assert _matches_verbnet_version("3.5", None) is True
    assert _matches_verbnet_version(None, None) is True
    assert _matches_verbnet_version("vn-3.4", "3.4") is True
    assert _matches_verbnet_version("vn-3.5", "3.4") is False

    fake_rs = SimpleNamespace(
        id="buy.01",
        name="purchase",
        aliases=SimpleNamespace(
            alias=[
                SimpleNamespace(text="buy", pos="v"),
                SimpleNamespace(text="buying", pos="n"),
            ]
        ),
        roles=[
            SimpleNamespace(
                n="0",
                descr="buyer",
                rolelinks=[
                    SimpleNamespace(resource="verbnet", version="3.5", class_name="get-13.5.1", role="Agent"),
                ],
            )
        ],
        lexlinks=[
            SimpleNamespace(resource="verbnet", version="3.5", class_name="get-13.5.1", src="pb", confidence=1.0),
        ],
    )
    aliases = _extract_aliases(fake_rs)
    assert aliases == ("buy:v", "buying:n")
    pred = _compile_roleset(
        fake_rs,
        "buy",
        aliases=aliases,
        fn_by_name={},
        fn_index={},
        vn_by_pb={},
        sense_to_pos_offset={},
        pos_offset_to_sumo={},
        verbnet_version=None,
    )
    assert pred.aliases == ("buy:v", "buying:n")
    assert [lk.target_id for lk in pred.verbnet_links] == ["get-13.5.1"]
    assert pred.roles[0].verbnet_roles == ("get-13.5.1:Agent",)


def test_compile_vertical_slice_restores_glazing_data_dir_on_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GLAZING_DATA_DIR", "original_value_sentinel")
    with pytest.raises(Exception):
        compile_vertical_slice(("buy",), glazing_data_dir=tmp_path / "missing", sumo_root=tmp_path)
    assert os.environ.get("GLAZING_DATA_DIR") == "original_value_sentinel"


# --- Fix 4: build_state_predicate_links budget cap, no endswith("t"), no roles[:4] ---


def test_build_state_predicate_links_candidates_and_budget_cap(tmp_path: Path) -> None:
    mod = _load_script_module("build_state_predicate_links.py")
    src_text = (_REPO_ROOT / "scripts" / "build_state_predicate_links.py").read_text(encoding="utf-8")
    assert 'endswith("t")' not in src_text
    assert "roles[:4]" not in src_text

    lc = LinguisticCoreV2(
        version="0.5.0-test",
        predicates=(
            PredicateRecordV2(
                predicate_id="lc:weigh.01",
                propbank_id="weigh.01",
                lemma="weigh",
                name="have weight",
                external_links=(
                    ExternalLinkV2(
                        resource="sumo",
                        target_id="Weight",
                        relation="narrowerThan",
                        provenance="jev_sumo_classified",
                    ),
                ),
            ),
            PredicateRecordV2(
                predicate_id="lc:star.01",
                propbank_id="star.01",
                lemma="star",
                name="play lead role",
            ),
            PredicateRecordV2(
                predicate_id="lc:bear.02",
                propbank_id="bear.02",
                lemma="bear",
                name="give birth",
            ),
        ),
        hierarchy_edges=(),
    )

    sr_weight = StateRelationV1(
        relation_id="lc.state:weight",
        label="weight",
        description="physical mass",
        subject_role="object",
        object_role="measure",
        subject_sumo_type="Object",
        object_sumo_type="MassMeasure",
        sumo_relation="weight",
    )
    cands = mod._gather_candidates(sr_weight, lc, derivational_lookup=lambda _t: ())
    assert [p.propbank_id for p in cands] == ["weigh.01"]

    # WordNet derivational lookup catches irregular derivations (birth -> bear) without suffix hacks
    sr_birth = StateRelationV1(
        relation_id="lc.state:birth_test",
        label="birth",
        description="origin event",
        subject_role="person",
        object_role="place",
        subject_sumo_type="Human",
        object_sumo_type="GeographicArea",
    )
    cands_drv = mod._gather_candidates(
        sr_birth, lc, derivational_lookup=lambda t: {"bear"} if t == "birth" else set()
    )
    assert [p.propbank_id for p in cands_drv] == ["bear.02"]

    # No trailing-t chopping: 'start' must NOT match 'star.01'
    sr_start = StateRelationV1(
        relation_id="lc.state:start_test",
        label="start",
        description="beginning point",
        subject_role="entity",
        object_role="time",
        subject_sumo_type="Entity",
        object_sumo_type="TimePosition",
    )
    assert mod._gather_candidates(sr_start, lc, derivational_lookup=lambda _t: ()) == []

    # Budget cap enforced before calling OpenRouterJevClient
    pack = VerticalSlicePackV2(lemmas=(), predicates=(), hierarchy_edges=())
    pack_dir = tmp_path / "pack"
    export_v2_pack(pack, pack_dir, version="0.5.0-test", state_relations=(sr_weight, sr_birth))
    cp_path = tmp_path / "cp" / "state_predicate_links.jsonl"
    cp_path.parent.mkdir(parents=True)
    cp_path.write_text(
        json.dumps({"relation_id": "lc.state:weight", "related_predicate_ids": [], "cost_usd": 0.50}) + "\n",
        encoding="utf-8",
    )

    calls: list[object] = []

    class _FailIfCalledClient:
        def choose_many(self, **_kwargs: object) -> object:
            calls.append(_kwargs)
            raise AssertionError("Budget cap should prevent any API calls")

    orig_client = mod.OpenRouterJevClient
    mod.OpenRouterJevClient = lambda: _FailIfCalledClient()
    try:
        rc = mod.main(
            [
                "--pack-dir",
                str(pack_dir),
                "--checkpoint-path",
                str(cp_path),
                "--max-total-cost",
                "0.25",
                "--max-workers",
                "1",
            ]
        )
    finally:
        mod.OpenRouterJevClient = orig_client

    assert rc == 1
    assert calls == []
    summary = json.loads((cp_path.parent / "summary.json").read_text(encoding="utf-8"))
    assert summary["budget_hit"] is True


# --- Fix 5: StateRelationV1 argument inversion ---


def test_state_relation_sumo_argument_orientation_flags() -> None:
    by_id = {sr.relation_id: sr for sr in CANONICAL_STATE_RELATIONS}
    assert by_id["lc.state:part_of"].sumo_relation == "part"
    assert by_id["lc.state:part_of"].sumo_relation_inverse is False
    assert by_id["lc.state:has_part"].sumo_relation == "part"
    assert by_id["lc.state:has_part"].sumo_relation_inverse is True

    expected_inverses = {
        "lc.state:has_part",
        "lc.state:capital",
        "lc.state:employer",
        "lc.state:publisher",
        "lc.state:creator",
        "lc.state:owned_by",
        "lc.state:follows",
    }
    observed_inverses = {sr.relation_id for sr in CANONICAL_STATE_RELATIONS if sr.sumo_relation_inverse}
    assert observed_inverses == expected_inverses

    # Backward-compatible deserialization when field is omitted in existing JSONL packs
    sr_legacy = StateRelationV1.model_validate(
        {
            "relation_id": "lc.state:legacy_test",
            "label": "legacy",
            "description": "legacy state",
            "subject_role": "s",
            "object_role": "o",
            "subject_sumo_type": "Entity",
            "object_sumo_type": "Entity",
        }
    )
    assert sr_legacy.sumo_relation_inverse is False


# --- Fix 6: Order-independent symmetric 2-of-3 tie-breaker ---


def test_reconcile_three_judgments_is_order_independent() -> None:
    all_rels: tuple[AuditRelation, ...] = (
        "exactMatch",
        "closeMatch",
        "narrowerThan",
        "broaderThan",
        "incompatibleWith",
    )
    # Exhaustive symmetry check across all 125 relation triples
    for ra in all_rels:
        for rb in all_rels:
            for rc in all_rels:
                ja = LinkAuditJudgmentV1(relation=ra, rationale="a")
                jb = LinkAuditJudgmentV1(relation=rb, rationale="b")
                jc = LinkAuditJudgmentV1(relation=rc, rationale="c")
                assert reconcile_three_audit_judgments(ja, jb, jc) == reconcile_three_audit_judgments(
                    jb, ja, jc
                ), f"Order bias detected for ({ra}, {rb}, {rc})"

    # Concrete ambiguous case: (narrower, broader, close) reconciles (a,c)->narrower and (b,c)->broader
    narrower = LinkAuditJudgmentV1(relation="narrowerThan", rationale="n")
    broader = LinkAuditJudgmentV1(relation="broaderThan", rationale="b")
    close = LinkAuditJudgmentV1(relation="closeMatch", rationale="c")
    assert reconcile_three_audit_judgments(narrower, broader, close) == (
        "unverified_native",
        "three_model_disagreed",
    )
    assert reconcile_three_audit_judgments(broader, narrower, close) == (
        "unverified_native",
        "three_model_disagreed",
    )

    # Same symmetry for gap-fill tie-breaker
    ga = GapFillJudgmentV1(selected_frame="Giving_birth", relation="narrowerThan", rationale="n")
    gb = GapFillJudgmentV1(selected_frame="Giving_birth", relation="broaderThan", rationale="b")
    gc = GapFillJudgmentV1(selected_frame="Giving_birth", relation="closeMatch", rationale="c")
    assert reconcile_three_gap_judgments(ga, gb, gc, {"Giving_birth"}) == (
        None,
        "unverified_native",
        "three_model_disagreed",
    )
    assert reconcile_three_gap_judgments(gb, ga, gc, {"Giving_birth"}) == (
        None,
        "unverified_native",
        "three_model_disagreed",
    )


# --- Fix 7: build_pack_050 nearest approved SUMO ancestor walk & dynamic counts ---


def test_build_pack_050_resolves_nearest_approved_ancestor_and_has_no_hardcoded_counts() -> None:
    mod = _load_script_module("build_pack_050.py")
    approved = {"Entity", "Physical", "Organism", "Human"}
    type_parents = {
        "UnapprovedSpecialHuman": ("UnapprovedMidHuman",),
        "UnapprovedMidHuman": ("Human", "Entity"),
        "UnapprovedOrphan": ("AlsoUnapproved",),
        "CycleA": ("CycleB",),
        "CycleB": ("CycleA",),
    }

    assert mod._resolve_approved_sumo_type("Human", approved, type_parents) == "Human"
    # Walks upward and prefers specific approved ancestor 'Human' over 'Entity'
    assert mod._resolve_approved_sumo_type("UnapprovedSpecialHuman", approved, type_parents) == "Human"
    # Falls back to Entity when no approved ancestor exists or cycle encountered
    assert mod._resolve_approved_sumo_type("UnapprovedOrphan", approved, type_parents) == "Entity"
    assert mod._resolve_approved_sumo_type("CycleA", approved, type_parents) == "Entity"

    src_text = (_REPO_ROOT / "scripts" / "build_pack_050.py").read_text(encoding="utf-8")
    assert "/6024" not in src_text
    assert "and 138 persistent state relations" not in src_text


# --- Fix 8: Jev SUMO router STAY_AT_PARENT prevents forced descent into narrow leaves ---


def test_jev_sumo_router_stays_at_parent_instead_of_forcing_narrow_leaf() -> None:
    import sys

    scripts_dir = str(_REPO_ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from _build_lib.jev_sumo_router import (
        STAY_AT_PARENT_OPTION,
        JevChoiceResultV1,
        OpenRouterJevClient,
        SumoMergeHierarchy,
        map_predicate_to_sumo,
    )

    hierarchy = SumoMergeHierarchy(
        children={
            "Process": ("InternalChange", "IntentionalProcess"),
            "InternalChange": ("StateChange",),
            "StateChange": ("Melting", "Freezing"),
            "IntentionalProcess": ("TherapeuticProcess",),
            "TherapeuticProcess": ("Surgery",),
        },
        parents={
            "InternalChange": ("Process",),
            "IntentionalProcess": ("Process",),
            "StateChange": ("InternalChange",),
            "Melting": ("StateChange",),
            "Freezing": ("StateChange",),
            "TherapeuticProcess": ("IntentionalProcess",),
            "Surgery": ("TherapeuticProcess",),
        },
        descriptions={
            "Process": "An event or process.",
            "InternalChange": "Altering an internal property.",
            "StateChange": "Changing state.",
            "Melting": "Solid to liquid phase change.",
            "Freezing": "Liquid to solid phase change.",
            "IntentionalProcess": "Purposeful action.",
            "TherapeuticProcess": "Treating an ailment.",
            "Surgery": "Invasive medical procedure.",
        },
    )

    seen_criteria: list[dict[str, str]] = []

    def _fake_decide(_state: str, _instructions: str, criteria: dict[str, str]) -> JevChoiceResultV1:
        seen_criteria.append(dict(criteria))
        if "InternalChange" in criteria:
            assert STAY_AT_PARENT_OPTION not in criteria  # root node must descend
            return JevChoiceResultV1(choice="InternalChange", probabilities={"InternalChange": 0.9, "IntentionalProcess": 0.1})
        if "StateChange" in criteria:
            assert STAY_AT_PARENT_OPTION in criteria
            return JevChoiceResultV1(choice="StateChange", probabilities={"StateChange": 0.85, STAY_AT_PARENT_OPTION: 0.15})
        if "Melting" in criteria:
            assert STAY_AT_PARENT_OPTION in criteria
            return JevChoiceResultV1(
                choice=STAY_AT_PARENT_OPTION,
                probabilities={STAY_AT_PARENT_OPTION: 0.80, "Melting": 0.12, "Freezing": 0.08},
            )
        raise AssertionError(f"Unexpected criteria: {criteria}")

    pred = PredicateRecordV2(
        predicate_id="lc:adapt.01",
        propbank_id="adapt.01",
        lemma="adapt",
        name="adjust to new conditions",
        aliases=("adapt:v",),
        external_links=(
            ExternalLinkV2(
                resource="sumo",
                target_id="Surgery",
                relation="narrowerThan",
                provenance="jev_sumo_classified",
            ),
        ),
    )
    client = OpenRouterJevClient(decide_fn=_fake_decide)
    mapping = map_predicate_to_sumo(pred, hierarchy, client)
    assert mapping.sumo_classes == ("StateChange",)
    assert mapping.native_sumo_classes == ()
    assert "Melting" not in mapping.sumo_classes
    assert "Freezing" not in mapping.sumo_classes
    assert "Surgery" not in mapping.sumo_classes
    assert any("STAY(" in p for p in mapping.paths)
