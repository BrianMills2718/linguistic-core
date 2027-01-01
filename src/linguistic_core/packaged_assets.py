"""Locate installed ontology packs, trace adjuncts, and SUMO DB bundled with this package.

Works transparently in BOTH:
1. A non-editable wheel install (`site-packages/linguistic_core/...`, via `importlib.resources`
   populated by `[tool.hatch.build.targets.wheel.force-include]` in `pyproject.toml`), and
2. A local editable checkout (`<repo>/ontology_packs/`, `<repo>/data/sumo_plus.db`).
"""

from __future__ import annotations

import hashlib
import json
from importlib import resources
from pathlib import Path

import yaml


DEFAULT_PACK_VERSION = "0.5.1"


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


def installed_pack_dir(version: str = DEFAULT_PACK_VERSION) -> Path:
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


class V2PackTables:
    """Verify the v2 manifest, then validate one table at a time to limit memory use."""

    def __init__(self, directory: Path, *, verify_hashes: bool = True) -> None:
        manifest = yaml.safe_load((directory / "manifest.yaml").read_bytes())
        metadata = manifest["pack"]
        if metadata.get("id") != "linguistic_core" or metadata.get("schema_version") != "linguistic-core-v2":
            raise ValueError("PACK_SCHEMA_MISMATCH")
        self.directory = directory
        self.version = str(metadata["version"])
        self.counts = manifest.get("counts") or {}
        content = manifest.get("content") or {}
        tables = {"predicates", "roles", "external_links", "hierarchy_edges"}
        # State tables are optional on slices, but cannot be partly declared.
        if "state_relations" in content or (directory / "state_relations.jsonl").exists():
            tables.add("state_relations")
        expected = {name: f"{name}.jsonl" for name in tables}
        if content != expected or set(self.counts) != tables:
            raise ValueError("PACK_TABLE_MISMATCH")
        self._hashes = (manifest.get("build") or {}).get("artifact_sha256") if verify_hashes else None
        if verify_hashes and set(self._hashes or {}) != set(expected.values()):
            raise ValueError("PACK_HASH_SET_MISMATCH")
        for filename in sorted(expected.values()):
            if not (directory / filename).is_file():
                raise ValueError(f"PACK_FILE_MISSING file={filename}")

    def read(self, table: str) -> list[dict]:
        count = self.counts[table]
        filename = f"{table}.jsonl"
        raw = (self.directory / filename).read_bytes()
        if self._hashes is not None:
            observed = hashlib.sha256(raw).hexdigest()
            if observed != self._hashes[filename]:
                raise ValueError(
                    f"PACK_HASH_MISMATCH file={filename} expected={self._hashes[filename]} observed={observed}"
                )
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        if type(count) is not int or len(rows) != count:
            raise ValueError(f"PACK_COUNT_MISMATCH file={filename} expected={count} observed={len(rows)}")
        return rows

    def states(self, predicate_ids: set[str]) -> list[dict]:
        """Reject duplicate state keys and references to missing predicates."""
        if "state_relations" not in self.counts:
            return []
        rows = self.read("state_relations")
        keys: set[str] = set()
        for row in rows:
            for key in (row["relation_id"], row.get("wikidata_property_id")):
                if key is None:
                    continue
                if key in keys:
                    raise ValueError(f"PACK_DUPLICATE_STATE id={key}")
                keys.add(key)
            for pid in row.get("related_predicate_ids", ()):
                if pid not in predicate_ids:
                    raise ValueError(f"PACK_UNKNOWN_PREDICATE id={pid} state={row['relation_id']}")
        return rows
