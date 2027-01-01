"""Offline regressions for abstaining at the root and retaining a supported parent."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from linguistic_core.glazing_compiler_v1 import ExternalLinkV2
from linguistic_core.v2_query import PredicateRecordV2
from scripts._build_lib.jev_sumo_router import (
    ABSTAIN_OPTION,
    STAY_AT_PARENT_OPTION,
    JevChoiceResultV1,
    OpenRouterJevClient,
    PredicateSumoMappingV1,
    SumoMergeHierarchy,
    map_predicate_to_sumo,
)


_TREE = SumoMergeHierarchy(
    children={
        "Process": ("NaturalProcess", "Repairing"),
        "NaturalProcess": ("GeologicalProcess",),
        "Repairing": ("TherapeuticProcess",),
        "TherapeuticProcess": ("Surgery",),
        "Attribute": ("ColorAttribute",),
    },
    parents={},
    descriptions={},
)
_PRED = PredicateRecordV2(
    predicate_id="lc:rain.01", propbank_id="rain.01", lemma="rain", name="rain", aliases=("rain:v",)
)


def _route(*answers: tuple[str, dict[str, float]], pred: PredicateRecordV2 = _PRED) -> PredicateSumoMappingV1:
    pending = list(answers)

    def decide(_state: str, _instructions: str, choices: dict[str, str]) -> JevChoiceResultV1:
        choice, scores = pending.pop(0)
        assert choice in choices
        return JevChoiceResultV1(choice=choice, probabilities=scores, cost_usd=0.01)

    with OpenRouterJevClient(decide_fn=decide) as client:
        result = map_predicate_to_sumo(pred, _TREE, client)
    assert not pending
    assert result.cost_usd == round(0.01 * len(answers), 6)
    return result


@pytest.mark.parametrize(
    "answer",
    [
        (ABSTAIN_OPTION, {ABSTAIN_OPTION: 0.6, "NaturalProcess": 0.4}),
        ("NaturalProcess", {"NaturalProcess": 0.5, ABSTAIN_OPTION: 0.5}),
        ("NaturalProcess", {"NaturalProcess": 0.14}),
        ("NaturalProcess", {}),
        ("NaturalProcess", {"Surgery": 1.0}),  # A valid class in the wrong branch.
    ],
)
def test_root_can_abstain_without_fabricating_a_fallback(answer) -> None:
    result = _route(answer)
    assert result.sumo_classes == result.paths == ()
    assert PredicateSumoMappingV1.model_validate_json(result.model_dump_json()) == result


def test_abstention_preserves_native_evidence_without_a_model_path() -> None:
    native = ExternalLinkV2(
        resource="sumo", target_id="NaturalProcess", relation="narrowerThan", provenance="linguist_native"
    )
    incompatible = native.model_copy(update={"target_id": "Surgery", "relation": "incompatibleWith"})
    pred = _PRED.model_copy(update={"external_links": (native, incompatible)})
    result = _route((ABSTAIN_OPTION, {ABSTAIN_OPTION: 1.0}), pred=pred)
    assert result.sumo_classes == result.native_sumo_classes == ("NaturalProcess",)
    assert not result.paths


def test_nonverbal_kind_and_attribute_root_can_each_abstain() -> None:
    pred = _PRED.model_copy(update={"aliases": ("rain:n",)})
    neither = _route((ABSTAIN_OPTION, {ABSTAIN_OPTION: 1.0}), pred=pred)
    assert neither.top_kind is None and not neither.sumo_classes
    weak = _route(("Attribute", {"Attribute": 0.96}), ("ColorAttribute", {"ColorAttribute": 0.1}), pred=pred)
    assert weak.top_kind == "Attribute" and not weak.sumo_classes


def test_weak_child_keeps_last_supported_parent_and_records_why() -> None:
    result = _route(
        ("NaturalProcess", {"NaturalProcess": 0.99}),
        ("GeologicalProcess", {"GeologicalProcess": 0.14, STAY_AT_PARENT_OPTION: 0.1}),
    )
    assert result.sumo_classes == ("NaturalProcess",)
    assert result.paths[0].endswith("NO_SUPPORTED_CHILD")


def test_supported_specific_subclasses_remain_reachable() -> None:
    result = _route(
        ("NaturalProcess", {"NaturalProcess": 0.99}),
        ("GeologicalProcess", {"GeologicalProcess": 0.9, STAY_AT_PARENT_OPTION: 0.1}),
    )
    assert result.sumo_classes == ("GeologicalProcess",)


def test_resume_counts_a_completed_abstention_separately_from_coverage(tmp_path: Path, monkeypatch) -> None:
    from scripts import build_jev_sumo_index as index

    record = _route((ABSTAIN_OPTION, {ABSTAIN_OPTION: 1.0}))
    checkpoint = tmp_path / "checkpoint.jsonl"
    checkpoint.write_text(record.model_dump_json() + "\n", encoding="utf-8")
    monkeypatch.setattr(index.LinguisticCoreV2, "load", lambda *a, **kw: SimpleNamespace(predicates=(_PRED,)))
    monkeypatch.setattr(index.SumoMergeHierarchy, "load", lambda *_: _TREE)
    monkeypatch.setattr(index, "OpenRouterJevClient", object)
    assert index.main(["--checkpoint-path", str(checkpoint)]) == 0
    stats = json.loads((tmp_path / "index_summary.json").read_text(encoding="utf-8"))
    assert stats["completed_predicates"] == stats["unmapped_predicates"] == stats["model_abstentions"] == 1
    assert stats["mapped_predicates"] == 0


def test_builder_distinguishes_missing_and_abstaining_checkpoints(tmp_path: Path) -> None:
    from scripts.build_pack_050 import _load_sumo_maps

    base = SimpleNamespace(predicates=(_PRED,))
    path = tmp_path / "maps.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="each predicate"):
        _load_sumo_maps(path, base)
    record = _route((ABSTAIN_OPTION, {ABSTAIN_OPTION: 1.0}))
    path.write_text(record.model_dump_json() + "\n", encoding="utf-8")
    assert not _load_sumo_maps(path, base)[_PRED.predicate_id].sumo_classes
    path.write_text(path.read_text(encoding="utf-8") * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        _load_sumo_maps(path, base)
