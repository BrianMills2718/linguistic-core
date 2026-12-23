"""Public v2 Python API for `linguistic-core` (lazy-loaded via PEP 562)."""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "AlignedRolePairV1": ("linguistic_core.graph_compare", "AlignedRolePairV1"),
    "ArgumentMetadataV1": ("linguistic_core.multi_event_extractor", "ArgumentMetadataV1"),
    "AssertionComparisonV1": ("linguistic_core.graph_compare", "AssertionComparisonV1"),
    "CandidatePairV1": ("linguistic_core.entity_resolver", "CandidatePairV1"),
    "EntityRelationEdgeV1": ("linguistic_core.entity_resolver", "EntityRelationEdgeV1"),
    "EntityResolver": ("linguistic_core.entity_resolver", "EntityResolver"),
    "ExtractedAssertionV1": ("linguistic_core.multi_event_extractor", "ExtractedAssertionV1"),
    "ExtractedGraphV1": ("linguistic_core.multi_event_extractor", "ExtractedGraphV1"),
    "GraphComparisonV1": ("linguistic_core.graph_compare", "GraphComparisonV1"),
    "JevEntityAdjudicator": ("linguistic_core.entity_resolver", "JevEntityAdjudicator"),
    "JevSumoRouter": ("linguistic_core.jev_sumo_router", "JevSumoRouter"),
    "LinguisticCoreV2": ("linguistic_core.v2_query", "LinguisticCoreV2"),
    "MultiEventExtractor": ("linguistic_core.multi_event_extractor", "MultiEventExtractor"),
    "OpenRouterJevClient": ("linguistic_core.jev_sumo_router", "OpenRouterJevClient"),
    "OpenRouterMentionDecomposer": ("linguistic_core.multi_event_extractor", "OpenRouterMentionDecomposer"),
    "PredicateRecordV2": ("linguistic_core.v2_query", "PredicateRecordV2"),
    "ResolutionSnapshotV1": ("linguistic_core.entity_resolver", "ResolutionSnapshotV1"),
    "RollUpStepV2": ("linguistic_core.v2_query", "RollUpStepV2"),
    "ScopeJudgmentV1": ("linguistic_core.jev_sumo_router", "ScopeJudgmentV1"),
    "StateRelationV1": ("linguistic_core.state_relations_v1", "StateRelationV1"),
    "StructuralProjectionV1": ("linguistic_core.multi_event_extractor", "StructuralProjectionV1"),
    "SumoRouteResultV1": ("linguistic_core.jev_sumo_router", "SumoRouteResultV1"),
    "TemporalIntervalV1": ("linguistic_core.temporal", "TemporalIntervalV1"),
    "compare_assertions": ("linguistic_core.graph_compare", "compare_assertions"),
    "compare_graphs": ("linguistic_core.graph_compare", "compare_graphs"),
    "intervals_overlap": ("linguistic_core.temporal", "intervals_overlap"),
    "parse_temporal_interval": ("linguistic_core.temporal", "parse_temporal_interval"),
    "propose_event_pairs": ("linguistic_core.graph_compare", "propose_event_pairs"),
    "select_local_context": ("linguistic_core.multi_event_extractor", "select_local_context"),
    "split_sentences": ("linguistic_core.multi_event_extractor", "split_sentences"),
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = target
    return getattr(import_module(mod_name), attr_name)
