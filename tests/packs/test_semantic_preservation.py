"""Require semantic controls and deterministic projections on the shipped default pack."""

from evaluation.semantic_preservation.benchmark import evaluate
from linguistic_core import LinguisticCoreV2


def test_default_pack_preserves_meaning_and_role_order() -> None:
    core = LinguisticCoreV2.load_default()
    report = evaluate(core, details=True)
    assert not report["failed_controls"], report["failed_controls"]
    assert not report["order_failures"], report["order_failures"]
    assert not report["strict_failures"], report["strict_failures"]
    assert 0 < report["strict_paths"] < report["paths"]
    assert sum(report["verified_links"].values()) == sum(
        len(pred.verified_framenet_links()) for pred in core.predicates
    )
    exact = report["exact_links"]
    assert exact["partial"] + exact["empty"] == len(report["exact_omissions"])
