"""Public v2 Python API for `linguistic-core` (pure offline vocabulary pack, lazy-loaded via PEP 562)."""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "LinguisticCoreV2": ("linguistic_core.v2_query", "LinguisticCoreV2"),
    "PredicateRecordV2": ("linguistic_core.v2_query", "PredicateRecordV2"),
    "RollUpStepV2": ("linguistic_core.v2_query", "RollUpStepV2"),
    "StateRelationV1": ("linguistic_core.state_relations_v1", "StateRelationV1"),
    "installed_pack_root": ("linguistic_core.packaged_assets", "installed_pack_root"),
    "installed_sumo_hierarchy_path": ("linguistic_core.packaged_assets", "installed_sumo_hierarchy_path"),
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = target
    return getattr(import_module(mod_name), attr_name)
