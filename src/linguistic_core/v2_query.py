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

import hashlib
import json
from collections import deque
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from linguistic_core.glazing_compiler_v1 import (
    CanonicalRoleV2,
    ExternalLinkV2,
    HierarchyEdgeV2,
)
from linguistic_core.state_relations_v1 import StateRelationV1

_VERIFIED_PROVENANCES = frozenset({"two_model_verified", "three_model_majority", "curated_override"})
_REJECTED_PROVENANCES = frozenset({"rejected_by_two_models", "rejected_by_majority"})
_INHERITANCE_RELATIONS = frozenset({"Inherits from"})
_PERSPECTIVE_RELATIONS = frozenset({"Inherits from", "Perspective on"})
_ROLLUP_COMPATIBLE_LINK_RELATIONS = frozenset({"exactMatch", "closeMatch", "narrowerThan"})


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
    source_predicate_id: str
    from_frame: str
    to_frame: str
    relation_path: tuple[str, ...]
    depth: int = Field(ge=1)
    mapped_roles: dict[str, str] = Field(default_factory=dict)
    dropped_roles: tuple[str, ...] = ()
    lossy: bool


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
            for link in pred.external_links:
                if link.resource == "framenet":
                    if (
                        link.provenance not in _REJECTED_PROVENANCES
                        and link.relation != "incompatibleWith"
                    ):
                        self._by_frame_non_rejected.setdefault(link.target_id, []).append(pred)
                    if link.provenance in _VERIFIED_PROVENANCES:
                        self._by_frame_verified.setdefault(link.target_id, []).append(pred)
                elif link.resource == "sumo":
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
        version: str = "0.5.0",
        *,
        verify_hashes: bool = True,
    ) -> "LinguisticCoreV2":
        """Load the bundled `linguistic_core` v2 pack (works in both wheel installs and checkouts)."""

        from linguistic_core.packaged_assets import installed_pack_dir

        return cls.load(installed_pack_dir(version), verify_hashes=verify_hashes)

    @classmethod
    def load(cls, pack_dir: Path, *, verify_hashes: bool = True) -> "LinguisticCoreV2":
        """Load a compiled v2 pack directory and verify its manifest SHA-256 hashes."""

        manifest_path = pack_dir / "manifest.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        version = str(manifest["pack"]["version"])
        declared_hashes = (manifest.get("build") or {}).get("artifact_sha256") or {}

        def _read_jsonl(filename: str) -> list[dict[str, object]]:
            fpath = pack_dir / filename
            raw = fpath.read_bytes()
            if verify_hashes and filename in declared_hashes:
                observed = hashlib.sha256(raw).hexdigest()
                if observed != declared_hashes[filename]:
                    raise ValueError(
                        f"PACK_HASH_MISMATCH file={filename} expected={declared_hashes[filename]} observed={observed}"
                    )
            return [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]

        roles_by_pred: dict[str, list[CanonicalRoleV2]] = {}
        for row in _read_jsonl("roles.jsonl"):
            pid = str(row.pop("predicate_id"))
            roles_by_pred.setdefault(pid, []).append(CanonicalRoleV2.model_validate(row))

        links_by_pred: dict[str, list[ExternalLinkV2]] = {}
        for row in _read_jsonl("external_links.jsonl"):
            pid = str(row.pop("predicate_id"))
            links_by_pred.setdefault(pid, []).append(ExternalLinkV2.model_validate(row))

        predicates: list[PredicateRecordV2] = []
        for row in _read_jsonl("predicates.jsonl"):
            pid = str(row["predicate_id"])
            predicates.append(
                PredicateRecordV2(
                    predicate_id=pid,
                    propbank_id=str(row["propbank_id"]),
                    lemma=str(row["lemma"]),
                    name=str(row["name"]),
                    aliases=tuple(row.get("aliases") or ()),
                    wordnet_keys=tuple(row.get("wordnet_keys") or ()),
                    roles=tuple(roles_by_pred.get(pid, ())),
                    external_links=tuple(links_by_pred.get(pid, ())),
                )
            )

        edges = tuple(
            HierarchyEdgeV2.model_validate(row) for row in _read_jsonl("hierarchy_edges.jsonl")
        )
        state_rels: tuple[StateRelationV1, ...] = ()
        if (pack_dir / "state_relations.jsonl").is_file():
            state_rels = tuple(
                StateRelationV1.model_validate(row)
                for row in _read_jsonl("state_relations.jsonl")
            )
        return cls(
            version=version,
            predicates=tuple(predicates),
            hierarchy_edges=edges,
            state_relations=state_rels,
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
    ) -> tuple[RollUpStepV2, ...]:
        """Walk up FrameNet inheritance edges with composed role-to-role transforms.

        By default:
        - Only walks verified FrameNet links whose relation supports upward projection
          (`exactMatch`, `closeMatch`, `narrowerThan`; excludes `broaderThan` unless
          `include_broader_links=True`).
        - Walks `Inherits from` edges only (`include_perspectives=True` adds `Perspective on`).
        - Preserves multi-FE-to-local-role mappings without silently overwriting earlier FEs.
        - When `max_target_fanout` is set, omits overly generic super-frames whose verified
          predicate fan-out exceeds the threshold.
        """

        pred = self.get_predicate(predicate_id)
        if pred is None:
            return ()
        allowed_link_rels = None if include_broader_links else _ROLLUP_COMPATIBLE_LINK_RELATIONS
        links = (
            pred.non_rejected_framenet_links(allowed_relations=allowed_link_rels)
            if include_unverified
            else pred.verified_framenet_links(allowed_relations=allowed_link_rels)
        )
        allowed_edges = _PERSPECTIVE_RELATIONS if include_perspectives else _INHERITANCE_RELATIONS
        all_local_roles = tuple(r.local_name for r in pred.roles)
        results: list[RollUpStepV2] = []

        for link in links:
            # Invert link.role_map (fn_role -> local_name) into local_name -> tuple[fn_role, ...]
            # preserving all FrameNet FEs that bind to the same predicate-local role.
            initial_map: dict[str, tuple[str, ...]] = {}
            for fn_role, local_name in link.role_map.items():
                prev = initial_map.get(local_name, ())
                if fn_role not in prev:
                    initial_map[local_name] = (*prev, fn_role)

            visited: set[str] = {link.target_id}
            # Queue entries: (current_frame, rel_path, depth, local_to_current_fes)
            queue: deque[tuple[str, tuple[str, ...], int, dict[str, tuple[str, ...]]]] = deque(
                [(link.target_id, (), 0, initial_map)]
            )
            while queue:
                curr_frame, rel_path, depth, cur_map = queue.popleft()
                if depth >= max_depth:
                    continue
                for edge in self._super_edges.get(curr_frame, ()):
                    if edge.relation_type not in allowed_edges:
                        continue
                    if edge.super_frame in visited:
                        continue
                    visited.add(edge.super_frame)
                    # Compose role transforms across all FEs mapped to each local role
                    xform_ci = {k.lower(): v for k, v in edge.role_transforms.items()}
                    next_map_multi: dict[str, tuple[str, ...]] = {}
                    next_map_flat: dict[str, str] = {}
                    for local_name, fe_names in cur_map.items():
                        mapped_targets: list[str] = []
                        for fe_name in fe_names:
                            mapped_super = xform_ci.get(fe_name.lower())
                            if mapped_super and mapped_super not in mapped_targets:
                                mapped_targets.append(mapped_super)
                        if mapped_targets:
                            next_map_multi[local_name] = tuple(mapped_targets)
                            next_map_flat[local_name] = mapped_targets[0]
                    dropped = tuple(r for r in all_local_roles if r not in next_map_flat)
                    next_path = (*rel_path, edge.relation_type)
                    if (
                        max_target_fanout is None
                        or self.frame_predicate_count(
                            edge.super_frame,
                            include_subframes=True,
                            include_perspectives=include_perspectives,
                        )
                        <= max_target_fanout
                    ):
                        results.append(
                            RollUpStepV2(
                                source_predicate_id=pred.predicate_id,
                                from_frame=link.target_id,
                                to_frame=edge.super_frame,
                                relation_path=next_path,
                                depth=depth + 1,
                                mapped_roles=next_map_flat,
                                dropped_roles=dropped,
                                lossy=bool(dropped),
                            )
                        )
                    queue.append((edge.super_frame, next_path, depth + 1, next_map_multi))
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
