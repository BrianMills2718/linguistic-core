"""Lightweight read-only query and coarse-to-fine roll-up API for linguistic_core v2 packs.

Requires only stdlib + pydantic + PyYAML (no `glazing` needed at runtime).
Verifies `manifest.yaml` SHA-256 hashes on load and supports:
- Predicate lookup by ID, lemma, or nominalization alias (`buying:n` -> `lc:buy.01`).
- Reverse lookup by FrameNet frame (optionally including narrower child frames)
  and by SUMO class.
- Coarse-to-fine `roll_up(predicate_id)` walking FrameNet inheritance/perspective
  edges with composed role-to-role transforms and explicit dropped-role receipts.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from linguistic_core.glazing_compiler_v1 import (
    CanonicalRoleV2,
    ExternalLinkV2,
    HierarchyEdgeV2,
    LinkProvenance,
    RelationKind,
)
from linguistic_core.packaged_assets import DEFAULT_PACK_VERSION, V2PackTables, installed_pack_dir
from linguistic_core.state_relations_v1 import StateRelationV1

_VERIFIED_PROVENANCES = frozenset({"two_model_verified", "three_model_majority", "curated_override"})
_REJECTED_PROVENANCES = frozenset({"rejected_by_two_models", "rejected_by_majority"})
_INHERITANCE_RELATIONS = frozenset({"Inherits from"})
_PERSPECTIVE_RELATIONS = frozenset({"Inherits from", "Perspective on"})
_PROJECTION_RELATIONS = frozenset({"exactMatch", "narrowerThan"})
_RoleTargets = dict[str, tuple[str, ...]]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PredicateRecordV2(_Strict):
    predicate_id: str
    propbank_id: str
    lemma: str
    name: str
    aliases: tuple[str, ...] = ()
    wordnet_keys: tuple[str, ...] = ()
    roles: tuple[CanonicalRoleV2, ...] = ()
    external_links: tuple[ExternalLinkV2, ...] = ()

    def verified_framenet_links(
        self,
        *,
        allowed_relations: frozenset[str] | None = None,
    ) -> tuple[ExternalLinkV2, ...]:
        return tuple(
            link
            for link in self.external_links
            if link.resource == "framenet"
            and link.provenance in _VERIFIED_PROVENANCES
            and link.relation != "incompatibleWith"
            and (allowed_relations is None or link.relation in allowed_relations)
        )

    def non_rejected_framenet_links(
        self,
        *,
        allowed_relations: frozenset[str] | None = None,
    ) -> tuple[ExternalLinkV2, ...]:
        return tuple(
            link
            for link in self.external_links
            if link.resource == "framenet"
            and link.provenance not in _REJECTED_PROVENANCES
            and link.relation != "incompatibleWith"
            and (allowed_relations is None or link.relation in allowed_relations)
        )

    def sumo_links(self) -> tuple[ExternalLinkV2, ...]:
        return tuple(link for link in self.external_links if link.resource == "sumo")

    def verbnet_links(self) -> tuple[ExternalLinkV2, ...]:
        return tuple(link for link in self.external_links if link.resource == "verbnet")


class RollUpStepV2(_Strict):
    """One route to an ancestor. Only unambiguous local roles have a scalar mapping."""

    source_predicate_id: str
    from_frame: str
    to_frame: str
    relation_path: tuple[str, ...]
    depth: int = Field(ge=1)
    mapped_roles: dict[str, str] = Field(default_factory=dict)
    dropped_roles: tuple[str, ...] = ()
    lossy: bool
    role_targets: _RoleTargets = Field(default_factory=dict)
    ambiguous_roles: tuple[str, ...] = ()
    frame_path: tuple[str, ...] = ()
    link_relation: RelationKind | None = None
    link_provenance: LinkProvenance | None = None
    retrieval_only: bool = True


def _compose_role_targets(current: _RoleTargets, edge: HierarchyEdgeV2) -> tuple[_RoleTargets, bool]:
    """Keep all surviving frame elements, even when spellings differ only by case."""
    transforms: dict[str, set[str]] = {}
    for source, target in edge.role_transforms.items():
        transforms.setdefault(source.casefold(), set()).add(target)

    result: _RoleTargets = {}
    incomplete = False
    for local, names in current.items():
        targets: set[str] = set()
        for name in names:
            matches = transforms.get(name.casefold())
            if matches:
                targets.update(matches)
            else:
                incomplete = True
        if targets:
            result[local] = tuple(sorted(targets))
    return result, incomplete


class LinguisticCoreV2:
    """In-memory indexed reader for a compiled linguistic_core v2 JSONL pack."""

    def __init__(
        self,
        *,
        version: str,
        predicates: tuple[PredicateRecordV2, ...],
        hierarchy_edges: tuple[HierarchyEdgeV2, ...],
        state_relations: tuple[StateRelationV1, ...] = (),
    ) -> None:
        self.version = version
        self.predicates = predicates
        self.hierarchy_edges = hierarchy_edges
        self.state_relations = state_relations

        self._state_by_key: dict[str, StateRelationV1] = {}
        self._states_by_predicate: dict[str, list[StateRelationV1]] = {}
        for sr in state_relations:
            self._state_by_key[sr.relation_id] = sr
            if sr.wikidata_property_id:
                self._state_by_key[sr.wikidata_property_id] = sr
            for pid in sr.related_predicate_ids:
                self._states_by_predicate.setdefault(pid, []).append(sr)
                short_id = pid.removeprefix("lc:")
                if short_id != pid:
                    self._states_by_predicate.setdefault(short_id, []).append(sr)

        self._by_id: dict[str, PredicateRecordV2] = {}
        self._by_lemma: dict[str, list[PredicateRecordV2]] = {}
        self._by_alias: dict[str, list[PredicateRecordV2]] = {}
        self._by_frame_verified: dict[str, list[PredicateRecordV2]] = {}
        self._by_frame_non_rejected: dict[str, list[PredicateRecordV2]] = {}
        self._by_sumo: dict[str, list[PredicateRecordV2]] = {}

        for pred in predicates:
            self._by_id[pred.predicate_id] = pred
            self._by_id[pred.propbank_id] = pred
            self._by_lemma.setdefault(pred.lemma.lower(), []).append(pred)
            for alias in pred.aliases:
                text = alias.split(":", 1)[0].lower()
                self._by_alias.setdefault(text, []).append(pred)
                self._by_alias.setdefault(alias.lower(), []).append(pred)
            seen_sumo: set[str] = set()
            for link in pred.external_links:
                if link.provenance in _REJECTED_PROVENANCES or link.relation == "incompatibleWith":
                    continue
                if link.resource == "framenet":
                    self._by_frame_non_rejected.setdefault(link.target_id, []).append(pred)
                    if link.provenance in _VERIFIED_PROVENANCES:
                        self._by_frame_verified.setdefault(link.target_id, []).append(pred)
                elif link.resource == "sumo" and link.target_id not in seen_sumo:
                    seen_sumo.add(link.target_id)
                    self._by_sumo.setdefault(link.target_id, []).append(pred)

        self._super_edges: dict[str, list[HierarchyEdgeV2]] = {}
        self._sub_edges: dict[str, list[HierarchyEdgeV2]] = {}
        for edge in hierarchy_edges:
            self._super_edges.setdefault(edge.sub_frame, []).append(edge)
            self._sub_edges.setdefault(edge.super_frame, []).append(edge)
        self._frame_fanout_cache: dict[tuple[str, bool, bool, int], int] = {}

    @classmethod
    def load_default(
        cls,
        version: str = DEFAULT_PACK_VERSION,
        *,
        verify_hashes: bool = True,
    ) -> "LinguisticCoreV2":
        """Load the bundled `linguistic_core` v2 pack (works in both wheel installs and checkouts)."""

        pack = cls.load(installed_pack_dir(version), verify_hashes=verify_hashes)
        if pack.version != version:
            raise ValueError(f"PACK_VERSION_MISMATCH expected={version} observed={pack.version}")
        return pack

    @classmethod
    def load(cls, pack_dir: Path, *, verify_hashes: bool = True) -> "LinguisticCoreV2":
        """Load a compiled v2 pack directory and verify its manifest SHA-256 hashes."""

        tables = V2PackTables(pack_dir, verify_hashes=verify_hashes)
        roles_by_pred: dict[str, list[CanonicalRoleV2]] = {}
        for row in tables.read("roles"):
            pid = str(row.pop("predicate_id"))
            roles_by_pred.setdefault(pid, []).append(CanonicalRoleV2.model_validate(row))

        links_by_pred: dict[str, list[ExternalLinkV2]] = {}
        for row in tables.read("external_links"):
            pid = str(row.pop("predicate_id"))
            links_by_pred.setdefault(pid, []).append(ExternalLinkV2.model_validate(row))

        predicates: list[PredicateRecordV2] = []
        predicate_ids: set[str] = set()
        propbank_ids: set[str] = set()
        for row in tables.read("predicates"):
            pid = str(row["predicate_id"])
            propbank_id = str(row["propbank_id"])
            if pid in predicate_ids or propbank_id in propbank_ids:
                raise ValueError(f"PACK_DUPLICATE_PREDICATE id={pid}")
            predicate_ids.add(pid)
            propbank_ids.add(propbank_id)
            roles = tuple(roles_by_pred.pop(pid, ()))
            links = tuple(links_by_pred.pop(pid, ()))
            local_names = {role.local_name for role in roles}
            if len(local_names) != len(roles):
                raise ValueError(f"PACK_DUPLICATE_ROLE id={pid}")
            for link in links:
                if not local_names.issuperset(link.role_map.values()):
                    raise ValueError(f"PACK_UNKNOWN_ROLE id={pid} target={link.target_id}")
            predicates.append(PredicateRecordV2(**row, roles=roles, external_links=links))

        if roles_by_pred or links_by_pred:
            raise ValueError(f"PACK_UNKNOWN_PREDICATE id={min(roles_by_pred.keys() | links_by_pred.keys())}")
        return cls(
            version=tables.version,
            predicates=tuple(predicates),
            hierarchy_edges=tuple(HierarchyEdgeV2.model_validate(row) for row in tables.read("hierarchy_edges")),
            state_relations=tuple(StateRelationV1.model_validate(row) for row in tables.states(predicate_ids)),
        )

    def get_state_relation(self, key: str) -> StateRelationV1 | None:
        """Look up a state relation by canonical ID (`lc.state:employer`) or Wikidata ID (`P108`)."""
        return self._state_by_key.get(key)

    def find_state_relations_for_predicate(self, predicate_id: str) -> tuple[StateRelationV1, ...]:
        """Return persistent state relations cross-linked to a PropBank predicate (`lc:wear.01` or `wear.01`)."""
        return tuple(self._states_by_predicate.get(predicate_id, ()))

    def find_state_relations(self, query: str) -> tuple[StateRelationV1, ...]:
        q = query.strip().lower()
        if not q:
            return ()
        return tuple(
            sr
            for sr in self.state_relations
            if q
            in f"{sr.relation_id} {sr.wikidata_property_id or ''} {sr.sumo_relation or ''} {sr.label} {sr.description} {' '.join(sr.aliases)}".lower()
        )

    def get_predicate(self, predicate_id: str) -> PredicateRecordV2 | None:
        return self._by_id.get(predicate_id)

    def find_by_lemma(self, lemma: str) -> tuple[PredicateRecordV2, ...]:
        return tuple(self._by_lemma.get(lemma.lower(), ()))

    def find_by_alias(self, alias: str, *, pos: str | None = None) -> tuple[PredicateRecordV2, ...]:
        key = f"{alias.lower()}:{pos.lower()}" if pos else alias.lower()
        seen: set[str] = set()
        out: list[PredicateRecordV2] = []
        for pred in self._by_alias.get(key, ()):
            if pred.predicate_id not in seen:
                seen.add(pred.predicate_id)
                out.append(pred)
        return tuple(out)

    def find_by_sumo(self, sumo_class: str) -> tuple[PredicateRecordV2, ...]:
        return tuple(self._by_sumo.get(sumo_class, ()))

    def descendant_frames(
        self,
        frame_name: str,
        *,
        max_depth: int = 4,
        include_perspectives: bool = False,
    ) -> tuple[str, ...]:
        """Return narrower frames that inherit from (and optionally give perspective on) `frame_name`."""

        allowed_edges = _PERSPECTIVE_RELATIONS if include_perspectives else _INHERITANCE_RELATIONS
        visited: set[str] = {frame_name}
        queue: deque[tuple[str, int]] = deque([(frame_name, 0)])
        out: list[str] = []
        while queue:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for edge in self._sub_edges.get(current, ()):
                if edge.relation_type not in allowed_edges:
                    continue
                if edge.sub_frame not in visited:
                    visited.add(edge.sub_frame)
                    out.append(edge.sub_frame)
                    queue.append((edge.sub_frame, depth + 1))
        return tuple(out)

    def frame_predicate_count(
        self,
        frame_name: str,
        *,
        include_subframes: bool = True,
        include_perspectives: bool = False,
        max_depth: int = 4,
    ) -> int:
        """Count verified predicates under `frame_name` (specificity / fan-out measure)."""

        cache_key = (frame_name, include_subframes, include_perspectives, max_depth)
        cached = self._frame_fanout_cache.get(cache_key)
        if cached is not None:
            return cached
        frames = (frame_name,) + (
            self.descendant_frames(
                frame_name, max_depth=max_depth, include_perspectives=include_perspectives
            )
            if include_subframes
            else ()
        )
        seen: set[str] = set()
        for fn in frames:
            for pred in self._by_frame_verified.get(fn, ()):
                seen.add(pred.predicate_id)
        count = len(seen)
        self._frame_fanout_cache[cache_key] = count
        return count

    def find_by_frame(
        self,
        frame_name: str,
        *,
        include_subframes: bool = False,
        include_perspectives: bool = False,
        include_unverified: bool = False,
        max_depth: int = 4,
    ) -> tuple[PredicateRecordV2, ...]:
        """Find predicates mapped to `frame_name` (never returning explicitly rejected links)."""

        frames = (frame_name,) + (
            self.descendant_frames(
                frame_name, max_depth=max_depth, include_perspectives=include_perspectives
            )
            if include_subframes
            else ()
        )
        index = self._by_frame_non_rejected if include_unverified else self._by_frame_verified
        seen: set[str] = set()
        out: list[PredicateRecordV2] = []
        for fn in frames:
            for pred in index.get(fn, ()):
                if pred.predicate_id not in seen:
                    seen.add(pred.predicate_id)
                    out.append(pred)
        return tuple(out)

    def roll_up(
        self,
        predicate_id: str,
        *,
        max_depth: int = 3,
        include_unverified: bool = False,
        include_perspectives: bool = False,
        include_broader_links: bool = False,
        max_target_fanout: int | None = None,
        strict_projection: bool = False,
    ) -> tuple[RollUpStepV2, ...]:
        """Return a distinct role mapping for each acyclic route to a parent frame.

        The default includes verified approximate matches for retrieval. Broader
        links, unverified links and perspective edges are separately opt-in.
        Strict projection requires verified exact or narrower links, inheritance
        edges and unambiguous role preservation throughout. Callers still need to
        check context and scope before drawing an inference.

        `role_targets` retains all alternatives. `mapped_roles` contains singleton
        bindings only. A missing binding, ambiguous choice or merged participant
        marks the path lossy. A fan-out cap hides a step without pruning its parents.
        """
        pred = self.get_predicate(predicate_id)
        if pred is None:
            return ()
        relations = _PROJECTION_RELATIONS | {"closeMatch"}
        if include_broader_links:
            relations |= {"broaderThan"}
        if include_unverified:
            relations |= {"unverified_native"}
        links = (
            pred.non_rejected_framenet_links(allowed_relations=relations)
            if include_unverified
            else pred.verified_framenet_links(allowed_relations=relations)
        )
        allowed_edges = _PERSPECTIVE_RELATIONS if include_perspectives else _INHERITANCE_RELATIONS
        local_roles = tuple(sorted(r.local_name for r in pred.roles))
        results: list[RollUpStepV2] = []

        for link in sorted(
            links, key=lambda item: (item.target_id, item.relation, item.provenance, sorted(item.role_map.items()))
        ):
            initial: _RoleTargets = {}
            for name, local in sorted(link.role_map.items()):
                initial[local] = (*initial.get(local, ()), name)
            verified_projection = (
                link.provenance in _VERIFIED_PROVENANCES
                and link.relation in _PROJECTION_RELATIONS
                and bool(local_roles)
                and set(initial) == set(local_roles)
            )
            # A global visited set would discard alternate routes with different bindings.
            # Different source bindings can converge to the same parent role.
            initial_ambiguity = any(len(names) > 1 for names in initial.values())
            queue: deque[tuple[tuple[str, ...], tuple[str, ...], _RoleTargets, bool]] = deque(
                [((link.target_id,), (), initial, initial_ambiguity)]
            )
            while queue:
                frames, path, current, prior_loss = queue.popleft()
                if len(path) >= max_depth:
                    continue
                edges = self._super_edges.get(frames[-1], ())
                for edge in sorted(
                    edges, key=lambda e: (e.super_frame, e.relation_type, sorted(e.role_transforms.items()))
                ):
                    if edge.relation_type not in allowed_edges or edge.super_frame in frames:
                        continue
                    targets, incomplete = _compose_role_targets(current, edge)
                    scalar = {k: names[0] for k, names in targets.items() if len(names) == 1}
                    ambiguous = tuple(k for k in targets if k not in scalar)
                    dropped = tuple(k for k in local_roles if k not in targets)
                    merged = len(set(scalar.values())) != len(scalar)
                    lossy = prior_loss or incomplete or bool(ambiguous or dropped) or merged
                    next_path = (*path, edge.relation_type)
                    next_frames = (*frames, edge.super_frame)
                    retrieval_only = not verified_projection or lossy or "Perspective on" in next_path
                    if strict_projection and retrieval_only:
                        continue
                    queue.append((next_frames, next_path, targets, lossy))
                    if max_target_fanout is not None and self.frame_predicate_count(
                        edge.super_frame, include_perspectives=include_perspectives
                    ) > max_target_fanout:
                        continue
                    results.append(
                        RollUpStepV2(
                            source_predicate_id=pred.predicate_id,
                            from_frame=link.target_id,
                            to_frame=edge.super_frame,
                            relation_path=next_path,
                            frame_path=next_frames,
                            depth=len(next_path),
                            link_relation=link.relation,
                            link_provenance=link.provenance,
                            role_targets=targets,
                            mapped_roles=scalar,
                            ambiguous_roles=ambiguous,
                            dropped_roles=dropped,
                            lossy=lossy,
                            retrieval_only=retrieval_only,
                        )
                    )
        return tuple(results)

    def search(self, query: str, *, limit: int = 20) -> tuple[PredicateRecordV2, ...]:
        q = query.strip().lower()
        if not q:
            return ()
        hits: list[PredicateRecordV2] = []
        for pred in self.predicates:
            haystack = f"{pred.propbank_id} {pred.lemma} {pred.name} {' '.join(pred.aliases)}".lower()
            if q in haystack:
                hits.append(pred)
                if len(hits) >= limit:
                    break
        return tuple(hits)
