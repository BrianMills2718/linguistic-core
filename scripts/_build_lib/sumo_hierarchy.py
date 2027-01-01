"""Read and traverse the unmodified SUMO Merge.kif hierarchy for offline pack construction."""

from __future__ import annotations

import collections
import json
import sqlite3
from pathlib import Path

# SUMO Merge.kif nodes with 0 subclasses and purely structural meaning
_SKIP_EMPTY_PROCESS_BRANCHES = frozenset({"SingleAgentProcess"})


class SumoMergeHierarchy:
    """Read-only view of unmodified SUMO `Merge.kif` class hierarchy from `sumo_plus.db` or JSON."""

    def __init__(
        self,
        *,
        children: dict[str, tuple[str, ...]],
        parents: dict[str, tuple[str, ...]],
        descriptions: dict[str, str],
    ) -> None:
        self.children = children
        self.parents = parents
        self.descriptions = descriptions
        self.process_nodes: frozenset[str] = self._collect_descendants("Process")
        self.attribute_nodes: frozenset[str] = self._collect_descendants("Attribute")

    @classmethod
    def load(cls, sumo_path: Path) -> "SumoMergeHierarchy":
        if sumo_path.suffix.lower() == ".json":
            data = json.loads(sumo_path.read_text(encoding="utf-8"))
            return cls(
                children={str(k): tuple(str(x) for x in v) for k, v in (data.get("children") or {}).items()},
                parents={str(k): tuple(str(x) for x in v) for k, v in (data.get("parents") or {}).items()},
                descriptions={str(k): str(v) for k, v in (data.get("descriptions") or {}).items()},
            )
        conn = sqlite3.connect(sumo_path)
        try:
            cur = conn.cursor()
            ch_map: dict[str, set[str]] = collections.defaultdict(set)
            pa_map: dict[str, set[str]] = collections.defaultdict(set)
            for child, parent in cur.execute(
                "SELECT child, parent FROM type_hierarchy WHERE source='sumo:Merge.kif'"
            ).fetchall():
                ch_map[str(parent)].add(str(child))
                pa_map[str(child)].add(str(parent))
            descs: dict[str, str] = {}
            for tid, desc in cur.execute("SELECT id, description FROM types").fetchall():
                cleaned = " ".join(str(desc or "").replace("&%", "").split())
                descs[str(tid)] = cleaned[:220]
        finally:
            conn.close()
        return cls(
            children={k: tuple(sorted(v)) for k, v in ch_map.items()},
            parents={k: tuple(sorted(v)) for k, v in pa_map.items()},
            descriptions=descs,
        )

    def _collect_descendants(self, root: str) -> frozenset[str]:
        visited: set[str] = {root}
        q: collections.deque[str] = collections.deque([root])
        while q:
            u = q.popleft()
            for v in self.children.get(u, ()):
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        return frozenset(visited)

    def descendants(self, node: str) -> frozenset[str]:
        return self._collect_descendants(node)

    def ancestors(self, node: str) -> frozenset[str]:
        visited: set[str] = {node}
        q: collections.deque[str] = collections.deque([node])
        while q:
            u = q.popleft()
            for p in self.parents.get(u, ()):
                if p not in visited:
                    visited.add(p)
                    q.append(p)
        return frozenset(visited)

    def child_options(self, node: str) -> tuple[str, ...]:
        return tuple(c for c in self.children.get(node, ()) if c not in _SKIP_EMPTY_PROCESS_BRANCHES)

    def describe(self, node: str) -> str:
        return self.descriptions.get(node) or node
