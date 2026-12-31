"""Clean v2 vocabulary slice compiler built on top of `glazing` + SUMO.

Reuses `glazing` for PropBank 3.4, FrameNet 1.7, VerbNet 3.4, and WordNet 3.1
loading, then adds what `glazing` lacks:
1. Deterministic WordNet-key -> SUMO class links (`exactMatch` / `narrowerThan`)
   from SUMO's official `WordNetMappings/index.sense` + `WordNetMappings30-verb.txt`.
2. Predicate-local role definitions (`lc.roledef.<roleset>.<local>`) with explicit
   PropBank / VerbNet / FrameNet role maps.
3. FrameNet specificity-hierarchy edges (`narrowerThan`, `perspectiveOn`,
   `subframeOf`, `uses`, `causativeOf`) carrying exact role-to-role transforms
   for query-time roll-up and coarse-to-fine extraction.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


RelationKind = Literal[
    "exactMatch",
    "closeMatch",
    "narrowerThan",
    "broaderThan",
    "incompatibleWith",
    "unverified_native",
]
LinkProvenance = Literal[
    "linguist_native",
    "two_model_verified",
    "three_model_majority",
    "jev_sumo_classified",
    "curated_override",
    "rejected_by_two_models",
    "rejected_by_majority",
    "two_model_disagreed",
    "three_model_disagreed",
    "unresolved",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CanonicalRoleV2(_Strict):
    role_definition_id: str = Field(min_length=1)
    arg_position: str = Field(min_length=1)
    local_name: str = Field(min_length=1)
    description: str
    verbnet_roles: tuple[str, ...] = ()
    framenet_roles: tuple[str, ...] = ()


class ExternalLinkV2(_Strict):
    resource: Literal["propbank", "framenet", "verbnet", "wordnet", "sumo"]
    target_id: str = Field(min_length=1)
    relation: RelationKind
    provenance: LinkProvenance
    role_map: dict[str, str] = Field(default_factory=dict)
    source_detail: str = ""
    note: str = ""


class FrameCandidateV2(_Strict):
    frame_name: str
    definition: str
    core_elements: tuple[str, ...]
    score: float


class CanonicalPredicateV2(_Strict):
    predicate_id: str = Field(pattern=r"^lc:")
    propbank_id: str = Field(min_length=1)
    lemma: str = Field(min_length=1)
    name: str
    aliases: tuple[str, ...] = ()
    roles: tuple[CanonicalRoleV2, ...]
    framenet_links: tuple[ExternalLinkV2, ...] = ()
    verbnet_links: tuple[ExternalLinkV2, ...] = ()
    wordnet_keys: tuple[str, ...] = ()
    sumo_links: tuple[ExternalLinkV2, ...] = ()
    framenet_gap_candidates: tuple[FrameCandidateV2, ...] = ()


class HierarchyEdgeV2(_Strict):
    sub_frame: str
    super_frame: str
    relation_type: str
    role_transforms: dict[str, str] = Field(default_factory=dict)
    provenance: Literal["framenet_native"] = "framenet_native"


class VerticalSlicePackV2(_Strict):
    schema_version: Literal["linguistic-core-v2-slice"] = "linguistic-core-v2-slice"
    lemmas: tuple[str, ...]
    predicates: tuple[CanonicalPredicateV2, ...]
    hierarchy_edges: tuple[HierarchyEdgeV2, ...]


_SUMO_TAG_RE = re.compile(r"&%([A-Za-z0-9_-]+)([=+@:\[\]])")
_SUMO_OP_TO_RELATION: dict[str, RelationKind] = {
    "=": "exactMatch", "+": "narrowerThan", "[": "broaderThan", "@": "closeMatch",
}
_WN_SS_TYPE_TO_POS: dict[str, str] = {"1": "n", "2": "v", "3": "a", "4": "r", "5": "a"}
_WN_POS_FILES: tuple[tuple[str, str], ...] = (
    ("n", "WordNetMappings30-noun.txt"),
    ("v", "WordNetMappings30-verb.txt"),
    ("a", "WordNetMappings30-adj.txt"),
    ("r", "WordNetMappings30-adv.txt"),
)
_RELATION_PRIORITY: dict[str, int] = {"exactMatch": 4, "closeMatch": 3, "narrowerThan": 2, "broaderThan": 1}
_TOKEN_RE = re.compile(r"[a-z]{3,}")
_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into",
    "something", "someone", "entity", "thing", "person", "agent",
    "action", "event", "state", "which", "have", "being", "about",
    "over", "under", "some", "one", "other",
})


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return cleaned[:40] or "role"


def _strip_markup(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text).strip()


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS}


def load_approved_sumo_terms(
    sumo_db_path: Path,
    publication_artifact_path: Path,
) -> set[str]:
    """Return SUMO type/relation IDs positively sourced from ADR-0040 approved modules."""

    pub = json.loads(publication_artifact_path.read_text(encoding="utf-8"))
    approved_modules = {
        Path(entry["path"]).name
        for entry in pub.get("module_dispositions", ())
        if entry.get("publication_disposition") == "approved_for_linguistic_bounded_context"
    }
    approved_terms: set[str] = set()
    conn = sqlite3.connect(sumo_db_path)
    try:
        cur = conn.cursor()
        for table in ("types", "relations"):
            for term_id, source in cur.execute(f"SELECT id, source FROM {table}").fetchall():
                module_name = str(source or "").removeprefix("sumo:")
                if module_name in approved_modules:
                    approved_terms.add(str(term_id))
        # Also include classes declared in approved-module subclass axioms (e.g., Merge.kif
        # classes like Stating/Killing whose types.source was overwritten by a later module).
        for child, parent, source in cur.execute(
            "SELECT child, parent, source FROM type_hierarchy"
        ).fetchall():
            module_name = str(source or "").removeprefix("sumo:")
            if module_name in approved_modules:
                approved_terms.add(str(child))
                approved_terms.add(str(parent))
    finally:
        conn.close()
    return approved_terms


def _parse_sumo_wordnet_mapping_file(
    map_path: Path,
    *,
    approved_sumo_terms: set[str] | None = None,
) -> dict[str, tuple[tuple[str, RelationKind], ...]]:
    """Parse a single SUMO `WordNetMappings30-<pos>.txt` file into `offset -> ((term, relation), ...)`."""

    offset_to_sumo: dict[str, tuple[tuple[str, RelationKind], ...]] = {}
    for line in map_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        offset = line[:8]
        if not offset.isdigit():
            continue
        matches: list[tuple[str, RelationKind]] = []
        for term, op in _SUMO_TAG_RE.findall(line):
            if approved_sumo_terms is not None and term not in approved_sumo_terms:
                continue
            rel = _SUMO_OP_TO_RELATION.get(op)
            if rel is not None:
                matches.append((term, rel))
        if matches:
            seen: set[tuple[str, str]] = set()
            deduped: list[tuple[str, RelationKind]] = []
            for item in matches:
                if item not in seen:
                    seen.add(item)
                    deduped.append(item)
            offset_to_sumo[offset] = tuple(deduped)
    return offset_to_sumo


def load_sumo_wordnet_map(
    sumo_root: Path,
    *,
    approved_sumo_terms: set[str] | None = None,
) -> tuple[dict[str, str], dict[str, tuple[tuple[str, RelationKind], ...]]]:
    """Load deterministic WordNet 3.0 sense_key -> `pos:offset` -> SUMO `(class, relation)` maps.

    Loads all present POS mapping files (`noun`, `verb`, `adj`, `adv`), falling back cleanly
    when a minimal fixture provides only a subset (e.g., verb-only). Supports SUMO operators
    `=` (`exactMatch`), `+` (`narrowerThan`), `[` (`broaderThan`), and `@` (`closeMatch`).
    When `approved_sumo_terms` is provided (ADR-0040 compliance), unapproved SUMO terms are excluded.
    """

    wn_dir = sumo_root / "WordNetMappings"
    sense_to_pos_offset: dict[str, str] = {}
    index_path = wn_dir / "index.sense"
    for line in index_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) < 2 or "%" not in parts[0]:
            continue
        sense_key = parts[0]
        ss_part = sense_key.split("%", 1)[1].split(":", 1)[0]
        pos = _WN_SS_TYPE_TO_POS.get(ss_part)
        if pos is not None:
            sense_to_pos_offset[sense_key] = f"{pos}:{parts[1]}"

    pos_offset_to_sumo: dict[str, tuple[tuple[str, RelationKind], ...]] = {}
    for pos, filename in _WN_POS_FILES:
        map_path = wn_dir / filename
        if not map_path.is_file():
            continue
        for offset, entries in _parse_sumo_wordnet_mapping_file(
            map_path, approved_sumo_terms=approved_sumo_terms
        ).items():
            pos_offset_to_sumo[f"{pos}:{offset}"] = entries
    return sense_to_pos_offset, pos_offset_to_sumo


def load_sumo_wordnet_verb_map(
    sumo_root: Path,
    *,
    approved_sumo_terms: set[str] | None = None,
) -> tuple[dict[str, str], dict[str, tuple[tuple[str, RelationKind], ...]]]:
    """Load verb-only WordNet 3.0 sense_key -> offset -> SUMO `(class, relation)` maps.

    Preserves the bare-offset return shape for existing callers while supporting all SUMO
    mapping operators (`=`, `+`, `[`, `@`) and ADR-0040 allowlist filtering.
    """

    wn_dir = sumo_root / "WordNetMappings"
    sense_to_offset: dict[str, str] = {}
    index_path = wn_dir / "index.sense"
    for line in index_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) >= 2 and "%2:" in parts[0]:
            sense_to_offset[parts[0]] = parts[1]

    verb_map_path = wn_dir / "WordNetMappings30-verb.txt"
    offset_to_sumo = (
        _parse_sumo_wordnet_mapping_file(verb_map_path, approved_sumo_terms=approved_sumo_terms)
        if verb_map_path.is_file()
        else {}
    )
    return sense_to_offset, offset_to_sumo


def _rank_framenet_candidates(
    lemma: str,
    roleset_name: str,
    role_descriptions: tuple[str, ...],
    fn_index: dict[str, tuple[str, tuple[str, ...], set[str], set[str]]],
    top_k: int = 8,
) -> tuple[FrameCandidateV2, ...]:
    """Deterministically retrieve top-k candidate FrameNet frames by LU + token overlap."""

    query_tokens = _tokens(f"{lemma} {roleset_name} " + " ".join(role_descriptions))
    scored: list[tuple[float, str, str, tuple[str, ...]]] = []
    lemma_l = lemma.lower()
    for frame_name, (defn, core_fes, lu_lemmas, frame_tokens) in fn_index.items():
        score = 0.0
        if lemma_l in lu_lemmas:
            score += 5.0
        if lemma_l in frame_name.lower():
            score += 2.0
        overlap = len(query_tokens & frame_tokens)
        if overlap:
            score += overlap / max(1.0, len(query_tokens) ** 0.5)
        if score > 0:
            scored.append((round(score, 3), frame_name, defn, core_fes))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return tuple(
        FrameCandidateV2(
            frame_name=name,
            definition=defn[:320],
            core_elements=core_fes,
            score=score,
        )
        for score, name, defn, core_fes in scored[:top_k]
    )


def _matches_verbnet_version(version: str | None, expected: str | None) -> bool:
    if expected is None:
        return True
    return (version or "").endswith(expected)


def _extract_aliases(rs: object) -> tuple[str, ...]:
    raw_aliases = getattr(rs, "aliases", None)
    alias_list = getattr(raw_aliases, "alias", None) if raw_aliases is not None else None
    if alias_list is None and isinstance(raw_aliases, (list, tuple)):
        alias_list = raw_aliases
    return tuple(
        sorted(
            {
                f"{getattr(a, 'text', '').strip()}:{getattr(a, 'pos', '').strip()}"
                for a in (alias_list or ())
                if getattr(a, "text", "").strip()
            }
        )
    )


def _build_framenet_index(
    frames: object,
) -> tuple[dict[str, object], dict[str, tuple[str, tuple[str, ...], set[str], set[str]]]]:
    fn_by_name: dict[str, object] = {}
    fn_index: dict[str, tuple[str, tuple[str, ...], set[str], set[str]]] = {}
    for frame in frames:  # type: ignore[attr-defined]
        fn_by_name[frame.name] = frame
        defn = _strip_markup(frame.definition.plain_text if frame.definition else "")
        core_fes = tuple(
            fe.name for fe in frame.frame_elements if getattr(fe, "core_type", "") == "Core"
        )
        lu_lemmas = {
            lu.name.split(".")[0].lower()
            for lu in (frame.lexical_units or ())
            if getattr(lu, "name", None)
        }
        toks = _tokens(f"{frame.name.replace('_', ' ')} {defn} " + " ".join(core_fes))
        fn_index[frame.name] = (defn, core_fes, lu_lemmas, toks)
    return fn_by_name, fn_index


def _build_verbnet_by_pb(vn_classes: object) -> dict[str, list[tuple[str, object]]]:
    vn_by_pb: dict[str, list[tuple[str, object]]] = {}

    def _walk_vn(cls_obj: object) -> None:
        cls_id = cls_obj.id  # type: ignore[attr-defined]
        for member in cls_obj.members:  # type: ignore[attr-defined]
            for pm in member.propbank_mappings or ():
                vn_by_pb.setdefault(pm.target_id, []).append((cls_id, member))
        for sub in cls_obj.subclasses or ():  # type: ignore[attr-defined]
            _walk_vn(sub)

    for cls_obj in vn_classes:  # type: ignore[attr-defined]
        _walk_vn(cls_obj)
    return vn_by_pb


def _compile_roles(
    rs: object, verbnet_version: str | None
) -> tuple[list[CanonicalRoleV2], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    rs_id = rs.id  # type: ignore[attr-defined]
    used_local_names: set[str] = set()
    roles: list[CanonicalRoleV2] = []
    fn_role_maps: dict[str, dict[str, str]] = {}
    vn_role_maps: dict[str, dict[str, str]] = {}

    for role in rs.roles:  # type: ignore[attr-defined]
        arg_pos = f"ARG{role.n}"
        base_local = _slug(role.descr or arg_pos)
        local_name = base_local if base_local not in used_local_names else f"{base_local}_{str(role.n).lower()}"
        used_local_names.add(local_name)

        vn_r: list[str] = []
        fn_r: list[str] = []
        for rl in role.rolelinks or ():
            res_l = (rl.resource or "").lower()
            if res_l == "verbnet" and _matches_verbnet_version(rl.version, verbnet_version):
                vn_r.append(f"{rl.class_name}:{rl.role}")
                vn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name
            elif res_l == "framenet":
                fn_r.append(f"{rl.class_name}:{rl.role}")
                fn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name

        roles.append(
            CanonicalRoleV2(
                role_definition_id=f"lc.roledef.{rs_id}.{local_name}",
                arg_position=arg_pos,
                local_name=local_name,
                description=role.descr or "",
                verbnet_roles=tuple(sorted(set(vn_r))),
                framenet_roles=tuple(sorted(set(fn_r))),
            )
        )
    return roles, fn_role_maps, vn_role_maps


def _collect_sumo_links(
    wn_keys: set[str],
    sense_to_pos_offset: dict[str, str],
    pos_offset_to_sumo: dict[str, tuple[tuple[str, RelationKind], ...]],
) -> tuple[ExternalLinkV2, ...]:
    sumo_links_by_target: dict[str, ExternalLinkV2] = {}
    for sk in sorted(wn_keys):
        pos_offset = sense_to_pos_offset.get(sk)
        if not pos_offset:
            continue
        for sumo_term, rel in pos_offset_to_sumo.get(pos_offset, ()):
            prev = sumo_links_by_target.get(sumo_term)
            if prev is None or _RELATION_PRIORITY.get(rel, 0) > _RELATION_PRIORITY.get(prev.relation, 0):
                sumo_links_by_target[sumo_term] = ExternalLinkV2(
                    resource="sumo",
                    target_id=sumo_term,
                    relation=rel,
                    provenance="linguist_native",
                    source_detail=f"sumo_wn30:{sk}->{pos_offset}",
                )
    return tuple(sumo_links_by_target.values())


def _collect_external_links(
    rs: object,
    *,
    fn_by_name: dict[str, object],
    fn_role_maps: dict[str, dict[str, str]],
    vn_role_maps: dict[str, dict[str, str]],
    vn_members: list[tuple[str, object]],
    verbnet_version: str | None,
    touched_frames: set[str] | None,
) -> tuple[dict[str, ExternalLinkV2], dict[str, ExternalLinkV2], set[str]]:
    fn_links: dict[str, ExternalLinkV2] = {}
    vn_links: dict[str, ExternalLinkV2] = {}
    wn_keys: set[str] = set()
    vn_tag = f"verbnet{verbnet_version}" if verbnet_version else "verbnet"

    for ll in rs.lexlinks or ():  # type: ignore[attr-defined]
        res_l = (ll.resource or "").lower()
        detail = f"propbank_lexlink:{ll.src or 'native'}:conf={ll.confidence}"
        if res_l == "framenet" and ll.class_name in fn_by_name:
            if touched_frames is not None:
                touched_frames.add(ll.class_name)
            fn_links[ll.class_name] = ExternalLinkV2(
                resource="framenet",
                target_id=ll.class_name,
                relation="unverified_native",
                provenance="linguist_native",
                role_map=fn_role_maps.get(ll.class_name, {}),
                source_detail=detail,
            )
        elif res_l == "verbnet" and _matches_verbnet_version(ll.version, verbnet_version):
            vn_links[ll.class_name] = ExternalLinkV2(
                resource="verbnet",
                target_id=ll.class_name,
                relation="unverified_native",
                provenance="linguist_native",
                role_map=vn_role_maps.get(ll.class_name, {}),
                source_detail=detail,
            )

    for cls_id, member in vn_members:
        vn_links.setdefault(
            cls_id,
            ExternalLinkV2(
                resource="verbnet",
                target_id=cls_id,
                relation="unverified_native",
                provenance="linguist_native",
                role_map=vn_role_maps.get(cls_id, {}),
                source_detail=f"{vn_tag}_propbank_mapping",
            ),
        )
        wn_keys.update(wm.sense_key for wm in (member.wordnet_mappings or ()) if wm.sense_key)  # type: ignore[attr-defined]
        for fm in member.framenet_mappings or ():  # type: ignore[attr-defined]
            if fm.frame_name in fn_by_name and fm.frame_name not in fn_links:
                if touched_frames is not None:
                    touched_frames.add(fm.frame_name)
                fn_links[fm.frame_name] = ExternalLinkV2(
                    resource="framenet",
                    target_id=fm.frame_name,
                    relation="unverified_native",
                    provenance="linguist_native",
                    role_map=fn_role_maps.get(fm.frame_name, {}),
                    source_detail=f"{vn_tag}_fn_mapping:{cls_id}",
                )
    return fn_links, vn_links, wn_keys


def _compile_roleset(
    rs: object,
    lemma: str,
    *,
    aliases: tuple[str, ...],
    fn_by_name: dict[str, object],
    fn_index: dict[str, tuple[str, tuple[str, ...], set[str], set[str]]],
    vn_by_pb: dict[str, list[tuple[str, object]]],
    sense_to_pos_offset: dict[str, str],
    pos_offset_to_sumo: dict[str, tuple[tuple[str, RelationKind], ...]],
    verbnet_version: str | None = None,
    touched_frames: set[str] | None = None,
) -> CanonicalPredicateV2:
    """Compile one PropBank roleset into a `CanonicalPredicateV2` with unified links and aliases."""

    rs_id = rs.id  # type: ignore[attr-defined]
    roles, fn_role_maps, vn_role_maps = _compile_roles(rs, verbnet_version)
    fn_links, vn_links, wn_keys = _collect_external_links(
        rs,
        fn_by_name=fn_by_name,
        fn_role_maps=fn_role_maps,
        vn_role_maps=vn_role_maps,
        vn_members=vn_by_pb.get(rs_id, []),
        verbnet_version=verbnet_version,
        touched_frames=touched_frames,
    )
    sumo_links = _collect_sumo_links(wn_keys, sense_to_pos_offset, pos_offset_to_sumo)
    gap_candidates = (
        ()
        if fn_links
        else _rank_framenet_candidates(
            lemma,
            rs.name or "",  # type: ignore[attr-defined]
            tuple(r.description for r in roles),
            fn_index,
        )
    )
    return CanonicalPredicateV2(
        predicate_id=f"lc:{rs_id}",
        propbank_id=rs_id,
        lemma=lemma,
        name=rs.name or "",  # type: ignore[attr-defined]
        aliases=aliases,
        roles=tuple(roles),
        framenet_links=tuple(fn_links.values()),
        verbnet_links=tuple(vn_links.values()),
        wordnet_keys=tuple(sorted(wn_keys)),
        sumo_links=sumo_links,
        framenet_gap_candidates=gap_candidates,
    )


def _extract_hierarchy_edges(frames: object) -> tuple[HierarchyEdgeV2, ...]:
    hierarchy_edges_map: dict[tuple[str, str, str], HierarchyEdgeV2] = {}
    for frame in frames:  # type: ignore[attr-defined]
        if frame is None:
            continue
        for rel in frame.frame_relations or ():
            if rel.type not in ("Inherits from", "Perspective on", "Subframe of", "Uses", "Causative of"):
                continue
            key = (rel.sub_frame_name, rel.super_frame_name, rel.type)
            if key in hierarchy_edges_map:
                continue
            transforms = {
                fe_rel.sub_fe_name: fe_rel.super_fe_name
                for fe_rel in (rel.fe_relations or ())
                if fe_rel.sub_fe_name and fe_rel.super_fe_name
            }
            hierarchy_edges_map[key] = HierarchyEdgeV2(
                sub_frame=rel.sub_frame_name,
                super_frame=rel.super_frame_name,
                relation_type=rel.type,
                role_transforms=transforms,
            )
    return tuple(hierarchy_edges_map.values())


def compile_vertical_slice(
    lemmas: tuple[str, ...],
    *,
    glazing_data_dir: Path,
    sumo_root: Path,
    max_rolesets_per_lemma: int = 2,
    approved_sumo_terms: set[str] | None = None,
    verbnet_version: str | None = None,
) -> VerticalSlicePackV2:
    """Compile a clean v2 slice for the given lemmas using `glazing` + SUMO."""

    prev_glazing_dir = os.environ.get("GLAZING_DATA_DIR")
    os.environ["GLAZING_DATA_DIR"] = str(glazing_data_dir)
    try:
        from glazing.framenet.loader import FrameNetLoader
        from glazing.propbank.loader import PropBankLoader
        from glazing.verbnet.loader import VerbNetLoader

        pb = PropBankLoader()
        fn = FrameNetLoader()
        vn = VerbNetLoader()
        sense_to_pos_offset, pos_offset_to_sumo = load_sumo_wordnet_map(
            sumo_root, approved_sumo_terms=approved_sumo_terms
        )

        fn_by_name, fn_index = _build_framenet_index(fn.frames)
        vn_by_pb = _build_verbnet_by_pb(vn.classes.values())

        predicates: list[CanonicalPredicateV2] = []
        touched_frames: set[str] = set()

        for lemma in lemmas:
            fs = pb.get_frameset(lemma)
            if fs is None:
                continue
            selected_rolesets = [
                rs for rs in fs.rolesets if rs.id.startswith(f"{lemma}.")
            ][:max_rolesets_per_lemma]

            for rs in selected_rolesets:
                predicates.append(
                    _compile_roleset(
                        rs,
                        lemma,
                        aliases=_extract_aliases(rs),
                        fn_by_name=fn_by_name,
                        fn_index=fn_index,
                        vn_by_pb=vn_by_pb,
                        sense_to_pos_offset=sense_to_pos_offset,
                        pos_offset_to_sumo=pos_offset_to_sumo,
                        verbnet_version=verbnet_version,
                        touched_frames=touched_frames,
                    )
                )

        hierarchy_edges = _extract_hierarchy_edges(
            fn_by_name.get(frame_name) for frame_name in sorted(touched_frames)
        )
        return VerticalSlicePackV2(
            lemmas=lemmas,
            predicates=tuple(predicates),
            hierarchy_edges=hierarchy_edges,
        )
    finally:
        if prev_glazing_dir is None:
            os.environ.pop("GLAZING_DATA_DIR", None)
        else:
            os.environ["GLAZING_DATA_DIR"] = prev_glazing_dir


def compile_full_pack(
    *,
    glazing_data_dir: Path,
    sumo_root: Path,
    verbs_only: bool = False,
    approved_sumo_terms: set[str] | None = None,
    verbnet_version: str | None = None,
) -> VerticalSlicePackV2:
    """Compile the full PropBank inventory + FrameNet + VerbNet + SUMO."""

    prev_glazing_dir = os.environ.get("GLAZING_DATA_DIR")
    os.environ["GLAZING_DATA_DIR"] = str(glazing_data_dir)
    try:
        from glazing.framenet.loader import FrameNetLoader
        from glazing.propbank.loader import PropBankLoader
        from glazing.verbnet.loader import VerbNetLoader

        pb = PropBankLoader()
        fn = FrameNetLoader()
        vn = VerbNetLoader()
        sense_to_pos_offset, pos_offset_to_sumo = load_sumo_wordnet_map(
            sumo_root, approved_sumo_terms=approved_sumo_terms
        )

        fn_by_name, fn_index = _build_framenet_index(fn.frames)
        vn_by_pb = _build_verbnet_by_pb(vn.classes.values())

        framesets = pb.framesets.values() if isinstance(pb.framesets, dict) else pb.framesets
        predicates: list[CanonicalPredicateV2] = []
        lemmas_seen: list[str] = []
        seen_rs_ids: set[str] = set()

        for fs in sorted(framesets, key=lambda x: getattr(x, "predicate_lemma", "")):
            lemma = getattr(fs, "predicate_lemma", "") or ""
            if not lemma:
                continue
            added_for_lemma = False
            for rs in fs.rolesets:
                if not rs.id or rs.id in seen_rs_ids:
                    continue
                aliases = _extract_aliases(rs)
                if verbs_only and not any(a.endswith(":v") for a in aliases):
                    continue
                seen_rs_ids.add(rs.id)
                added_for_lemma = True
                predicates.append(
                    _compile_roleset(
                        rs,
                        lemma,
                        aliases=aliases,
                        fn_by_name=fn_by_name,
                        fn_index=fn_index,
                        vn_by_pb=vn_by_pb,
                        sense_to_pos_offset=sense_to_pos_offset,
                        pos_offset_to_sumo=pos_offset_to_sumo,
                        verbnet_version=verbnet_version,
                    )
                )
            if added_for_lemma:
                lemmas_seen.append(lemma)

        return VerticalSlicePackV2(
            lemmas=tuple(lemmas_seen),
            predicates=tuple(predicates),
            hierarchy_edges=_extract_hierarchy_edges(fn.frames),
        )
    finally:
        if prev_glazing_dir is None:
            os.environ.pop("GLAZING_DATA_DIR", None)
        else:
            os.environ["GLAZING_DATA_DIR"] = prev_glazing_dir


def export_v2_pack(
    pack: VerticalSlicePackV2,
    out_dir: Path,
    *,
    version: str = "0.4.0",
    state_relations: tuple[BaseModel, ...] = (),
) -> dict[str, str]:
    """Export a v2 pack to deterministic JSONL files + manifest.yaml with SHA-256 hashes."""

    out_dir.mkdir(parents=True, exist_ok=True)
    pred_lines: list[str] = []
    role_lines: list[str] = []
    link_lines: list[str] = []

    for pred in sorted(pack.predicates, key=lambda p: p.predicate_id):
        pred_lines.append(
            json.dumps(
                {
                    "predicate_id": pred.predicate_id,
                    "propbank_id": pred.propbank_id,
                    "lemma": pred.lemma,
                    "name": pred.name,
                    "aliases": list(pred.aliases),
                    "wordnet_keys": list(pred.wordnet_keys),
                },
                sort_keys=True,
            )
        )
        seen_role_def_ids: set[str] = set()
        seen_local_names: set[str] = set()
        for role in pred.roles:
            if role.role_definition_id in seen_role_def_ids:
                raise ValueError(
                    f"DUPLICATE_ROLE_DEFINITION_ID predicate={pred.predicate_id} role_definition_id={role.role_definition_id}"
                )
            if role.local_name in seen_local_names:
                raise ValueError(
                    f"DUPLICATE_ROLE_LOCAL_NAME predicate={pred.predicate_id} local_name={role.local_name}"
                )
            seen_role_def_ids.add(role.role_definition_id)
            seen_local_names.add(role.local_name)
            role_lines.append(
                json.dumps(
                    {"predicate_id": pred.predicate_id, **role.model_dump(mode="json")},
                    sort_keys=True,
                )
            )
        for link in (*pred.framenet_links, *pred.verbnet_links, *pred.sumo_links):
            link_lines.append(
                json.dumps(
                    {"predicate_id": pred.predicate_id, **link.model_dump(mode="json")},
                    sort_keys=True,
                )
            )

    edge_lines = [
        json.dumps(edge.model_dump(mode="json"), sort_keys=True)
        for edge in sorted(
            pack.hierarchy_edges,
            key=lambda e: (e.sub_frame, e.super_frame, e.relation_type),
        )
    ]

    files: dict[str, str] = {
        "predicates.jsonl": "\n".join(pred_lines) + ("\n" if pred_lines else ""),
        "roles.jsonl": "\n".join(role_lines) + ("\n" if role_lines else ""),
        "external_links.jsonl": "\n".join(link_lines) + ("\n" if link_lines else ""),
        "hierarchy_edges.jsonl": "\n".join(edge_lines) + ("\n" if edge_lines else ""),
    }
    counts: dict[str, int] = {
        "predicates": len(pred_lines),
        "roles": len(role_lines),
        "external_links": len(link_lines),
        "hierarchy_edges": len(edge_lines),
    }
    if state_relations:
        ordered_states = sorted(state_relations, key=lambda r: getattr(r, "relation_id", ""))
        state_lines = [
            json.dumps(sr.model_dump(mode="json"), sort_keys=True) for sr in ordered_states
        ]
        files["state_relations.jsonl"] = "\n".join(state_lines) + "\n"
        counts["state_relations"] = len(state_lines)

    hashes: dict[str, str] = {}
    for fname, content in files.items():
        fpath = out_dir / fname
        data = content.encode("utf-8")
        fpath.write_bytes(data)
        hashes[fname] = hashlib.sha256(data).hexdigest()

    manifest = {
        "pack": {
            "id": "linguistic_core",
            "version": version,
            "schema_version": "linguistic-core-v2",
            "description": (
                "Clean v2 predicate/role/hierarchy pack compiled from PropBank 3.4, "
                "FrameNet 1.7, VerbNet 3.4, WordNet 3.1 (via glazing), and ADR-0040-approved "
                "SUMO WordNetMappings, with multi-model verification provenance."
            ),
        },
        "counts": counts,
        "build": {
            "compiler_version": "glazing-compiler-v1",
            "artifact_sha256": hashes,
        },
        "content": {k.removesuffix(".jsonl"): k for k in files},
    }
    (out_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
    )
    return hashes
