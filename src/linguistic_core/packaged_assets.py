"""Locate installed ontology packs, trace adjuncts, and SUMO DB bundled with this package.

Works transparently in BOTH:
1. A non-editable wheel install (`site-packages/linguistic_core/...`, via `importlib.resources`
   populated by `[tool.hatch.build.targets.wheel.force-include]` in `pyproject.toml`), and
2. A local editable checkout (`<repo>/ontology_packs/`, `<repo>/data/sumo_plus.db`).
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path


def _repo_root_fallback() -> Path:
    return Path(__file__).resolve().parents[2]


def installed_ontology_packs_root() -> Path:
    """Return this package's own installed ontology_packs directory."""

    root = Path(str(resources.files("linguistic_core") / "ontology_packs"))
    if root.is_dir():
        return root
    return _repo_root_fallback() / "ontology_packs"


def installed_linguistic_trace_adjuncts_root() -> Path:
    """Return this package's own installed linguistic_trace_adjuncts directory."""

    root = Path(str(resources.files("linguistic_core") / "linguistic_trace_adjuncts"))
    if root.is_dir():
        return root
    return _repo_root_fallback() / "linguistic_trace_adjuncts"


def installed_pack_root() -> Path:
    """Return the path to the bundled `ontology_packs/linguistic_core/` directory."""

    return installed_ontology_packs_root() / "linguistic_core"


def installed_pack_dir(version: str = "0.5.0") -> Path:
    """Return the path to a specific compiled `linguistic_core` pack version."""

    return installed_ontology_packs_root() / "linguistic_core" / version


def installed_sumo_hierarchy_path() -> Path:
    """Return the bundled pure IEEE-SUMO `sumo_merge_kif.json` hierarchy path (wheel or checkout)."""

    pkg_json = Path(str(resources.files("linguistic_core") / "data" / "sumo_merge_kif.json"))
    if pkg_json.is_file():
        return pkg_json
    return _repo_root_fallback() / "data" / "sumo_merge_kif.json"


def installed_sumo_db_path() -> Path:
    """Return the bundled SUMO hierarchy path (prefers clean `sumo_merge_kif.json`, falls back to `sumo_plus.db`)."""

    clean_json = installed_sumo_hierarchy_path()
    if clean_json.is_file():
        return clean_json
    pkg_db = Path(str(resources.files("linguistic_core") / "data" / "sumo_plus.db"))
    if pkg_db.is_file():
        return pkg_db
    return _repo_root_fallback() / "data" / "sumo_plus.db"
