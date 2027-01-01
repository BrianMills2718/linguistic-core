"""Compare the same local role at the same FrameNet destination across inheritance paths."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from itertools import combinations
from typing import NamedTuple

from linguistic_core import LinguisticCoreV2, PredicateRecordV2


_RELATIONS = frozenset({"exactMatch", "narrowerThan"})
_Parents = dict[str, list[tuple[str, dict[str, set[str]]]]]


class _Route(NamedTuple):
    frame_path: tuple[str, ...]
    role_path: tuple[tuple[str, ...], ...]
    relation: str
    provenance: str
    partial: bool = False

    def evidence(self) -> dict:
        return {
            "frame_path": list(self.frame_path),
            "role_path": [list(names) for names in self.role_path],
            "relation": self.relation,
            "provenance": self.provenance,
        }


def _parents(core: LinguisticCoreV2) -> _Parents:
    parents = defaultdict(list)
    for edge in core.hierarchy_edges:
        if edge.relation_type != "Inherits from":
            continue
        transforms = defaultdict(set)
        for name, target in edge.role_pairs():
            transforms[name.casefold()].add(target)
        parents[edge.sub_frame].append((edge.super_frame, transforms))
    return parents


def _routes(
    pred: PredicateRecordV2, parents: _Parents, relations: frozenset[str],
) -> dict[tuple[str, str], set[_Route]]:
    """Trace each local role separately so a dropped *other* role cannot mask a conflict."""
    routes = defaultdict(set)
    for link in pred.verified_framenet_links(allowed_relations=relations):
        initial = defaultdict(set)
        for name, local in link.role_map.items():
            initial[local].add(name)
        for local, names in initial.items():
            pending = [_Route((link.target_id,), (tuple(sorted(names)),), link.relation, link.provenance)]
            while pending:
                route = pending.pop()
                frame = route.frame_path[-1]
                group = routes[frame, local]
                if route in group:
                    continue
                group.add(route)
                for parent, transforms in parents.get(frame, ()):
                    if parent in route.frame_path:
                        continue
                    source = {name.casefold() for name in route.role_path[-1]}
                    targets = set().union(*(transforms.get(key, ()) for key in source))
                    if targets:
                        pending.append(_Route(
                            (*route.frame_path, parent), (*route.role_path, tuple(sorted(targets))),
                            route.relation, route.provenance, route.partial or not source.issubset(transforms),
                        ))
    return routes


def audit(core: LinguisticCoreV2, *, include_close: bool = False) -> dict:
    """Compare all acyclic verified routes, counting each pair once per surviving role.

    A shared alternative is compatible. Losing any alternative for this role leaves
    the comparison partial and prevents a definitive conflict. Wholly missing roles
    cannot be compared. A disjoint pair warrants review of both starting links
    and the transformations along each path. Include close matches only to
    examine looser retrieval paths where differing readings may be legitimate.
    """
    parents = _parents(core)
    relations = _RELATIONS | {"closeMatch"} if include_close else _RELATIONS
    counts = {
        kind: {"comparisons": 0, "partial": 0, "conflicts": 0}
        for kind in ("direct_one_hop", "direct_multi_hop", "inherited")
    }
    conflicts = []
    for pred in sorted(core.predicates, key=lambda p: p.predicate_id):
        for (frame, local), routes in sorted(_routes(pred, parents, relations).items()):
            ordered = sorted(routes, key=lambda r: (len(r.frame_path), r))
            for left, right in combinations(ordered, 2):
                if len(right.frame_path) == 1:
                    continue  # Both links are direct.
                kind = "inherited"
                if len(left.frame_path) == 1:
                    kind = "direct_one_hop" if len(right.frame_path) == 2 else "direct_multi_hop"
                counts[kind]["comparisons"] += 1
                if left.partial or right.partial:
                    counts[kind]["partial"] += 1
                    continue
                targets = {name.casefold() for name in left.role_path[-1]}
                if targets.isdisjoint(name.casefold() for name in right.role_path[-1]):
                    counts[kind]["conflicts"] += 1
                    conflicts.append({
                        "predicate": pred.predicate_id, "target": frame, "role": local, "kind": kind,
                        "left": left.evidence(), "right": right.evidence(),
                    })
    return {
        "pack": core.version, "include_close": include_close,
        "comparisons": sum(c["comparisons"] for c in counts.values()),
        "counts": counts, "conflicts": conflicts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="*", help="Pack versions to compare using the current reader")
    parser.add_argument("--include-close", action="store_true", help="Also inspect approximate retrieval links")
    parser.add_argument("--details", action="store_true", help="Show each conflicting route and its role targets")
    args = parser.parse_args()
    reports = []
    for version in args.versions or [None]:
        pack = LinguisticCoreV2.load_default(version) if version else LinguisticCoreV2.load_default()
        report = audit(pack, include_close=args.include_close)
        if not args.details:
            conflicts = report.pop("conflicts")
            report["conflict_count"] = len(conflicts)
            report["affected_predicates"] = sorted({c["predicate"] for c in conflicts})
        reports.append(report)
    print(json.dumps(reports, indent=2))
