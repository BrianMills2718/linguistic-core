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
_TOKEN_RE = re.compile(r"[a-z]{3,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "something",
        "someone",
        "entity",
        "thing",
        "person",
        "agent",
        "action",
        "event",
        "state",
        "which",
        "have",
        "being",
        "about",
        "over",
        "under",
        "some",
        "one",
        "other",
    }
)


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


def load_sumo_wordnet_verb_map(
    sumo_root: Path,
    *,
    approved_sumo_terms: set[str] | None = None,
) -> tuple[dict[str, str], dict[str, tuple[tuple[str, Literal["exactMatch", "narrowerThan"]], ...]]]:
    """Load deterministic WordNet 3.0 sense_key -> offset -> SUMO (class, relation) maps.

    When `approved_sumo_terms` is provided (ADR-0040 compliance), any SUMO term not
    positively present in the approved-module allowlist is excluded.
    """

    wn_dir = sumo_root / "WordNetMappings"
    sense_to_offset: dict[str, str] = {}
    index_path = wn_dir / "index.sense"
    for line in index_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) >= 2 and "%2:" in parts[0]:
            sense_to_offset[parts[0]] = parts[1]

    offset_to_sumo: dict[str, tuple[tuple[str, Literal["exactMatch", "narrowerThan"]], ...]] = {}
    verb_map_path = wn_dir / "WordNetMappings30-verb.txt"
    for line in verb_map_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip() or line.startswith(";"):
            continue
        offset = line[:8]
        if not offset.isdigit():
            continue
        matches: list[tuple[str, Literal["exactMatch", "narrowerThan"]]] = []
        for term, op in _SUMO_TAG_RE.findall(line):
            if approved_sumo_terms is not None and term not in approved_sumo_terms:
                continue
            if op == "=":
                matches.append((term, "exactMatch"))
            elif op == "+":
                matches.append((term, "narrowerThan"))
        if matches:
            # Deduplicate preserving order
            seen: set[tuple[str, str]] = set()
            deduped: list[tuple[str, Literal["exactMatch", "narrowerThan"]]] = []
            for item in matches:
                if item not in seen:
                    seen.add(item)
                    deduped.append(item)
            offset_to_sumo[offset] = tuple(deduped)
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


def compile_vertical_slice(
    lemmas: tuple[str, ...],
    *,
    glazing_data_dir: Path,
    sumo_root: Path,
    max_rolesets_per_lemma: int = 2,
    approved_sumo_terms: set[str] | None = None,
) -> VerticalSlicePackV2:
    """Compile a clean v2 slice for the given verb lemmas using `glazing` + SUMO."""

    os.environ["GLAZING_DATA_DIR"] = str(glazing_data_dir)
    from glazing.framenet.loader import FrameNetLoader
    from glazing.propbank.loader import PropBankLoader
    from glazing.verbnet.loader import VerbNetLoader

    pb = PropBankLoader()
    fn = FrameNetLoader()
    vn = VerbNetLoader()
    sense_to_offset, offset_to_sumo = load_sumo_wordnet_verb_map(
        sumo_root, approved_sumo_terms=approved_sumo_terms
    )

    # Index FrameNet frames, definitions, lexical units, and hierarchy relations
    fn_by_name = {frame.name: frame for frame in fn.frames}
    fn_index: dict[str, tuple[str, tuple[str, ...], set[str], set[str]]] = {}
    for frame in fn.frames:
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

    # Index VerbNet 3.4 members by PropBank roleset ID and by lemma
    vn_by_pb: dict[str, list[tuple[str, object]]] = {}
    vn_by_lemma: dict[str, list[tuple[str, object]]] = {}

    def _walk_vn(cls_obj: object) -> None:
        cls_id = cls_obj.id  # type: ignore[attr-defined]
        for member in cls_obj.members:  # type: ignore[attr-defined]
            vn_by_lemma.setdefault(member.name.lower(), []).append((cls_id, member))
            for pm in member.propbank_mappings or ():
                vn_by_pb.setdefault(pm.target_id, []).append((cls_id, member))
        for sub in cls_obj.subclasses or ():  # type: ignore[attr-defined]
            _walk_vn(sub)

    for cls_obj in vn.classes.values():
        _walk_vn(cls_obj)

    predicates: list[CanonicalPredicateV2] = []
    touched_frames: set[str] = set()

    for lemma in lemmas:
        fs = pb.get_frameset(lemma)
        if fs is None:
            continue
        selected_rolesets = [
            rs
            for rs in fs.rolesets
            if rs.id.startswith(f"{lemma}.")
        ][:max_rolesets_per_lemma]

        for rs in selected_rolesets:
            pred_id = f"lc:{rs.id}"
            used_local_names: set[str] = set()
            roles: list[CanonicalRoleV2] = []
            fn_role_maps: dict[str, dict[str, str]] = {}
            vn_role_maps: dict[str, dict[str, str]] = {}

            for role in rs.roles:
                arg_pos = f"ARG{role.n}"
                base_local = _slug(role.descr or arg_pos)
                local_name = base_local
                if local_name in used_local_names:
                    local_name = f"{base_local}_{role.n.lower()}"
                used_local_names.add(local_name)
                roledef_id = f"lc.roledef.{rs.id}.{local_name}"

                vn_r: list[str] = []
                fn_r: list[str] = []
                for rl in role.rolelinks or ():
                    res_l = (rl.resource or "").lower()
                    if res_l == "verbnet" and (rl.version or "").endswith("3.4"):
                        vn_r.append(f"{rl.class_name}:{rl.role}")
                        vn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name
                    elif res_l == "framenet":
                        fn_r.append(f"{rl.class_name}:{rl.role}")
                        fn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name

                roles.append(
                    CanonicalRoleV2(
                        role_definition_id=roledef_id,
                        arg_position=arg_pos,
                        local_name=local_name,
                        description=role.descr or "",
                        verbnet_roles=tuple(sorted(set(vn_r))),
                        framenet_roles=tuple(sorted(set(fn_r))),
                    )
                )

            # Collect built-in FrameNet links (PropBank lexlinks + VerbNet fn_mapping)
            fn_links_by_target: dict[str, ExternalLinkV2] = {}
            for ll in rs.lexlinks or ():
                if (ll.resource or "").lower() == "framenet" and ll.class_name in fn_by_name:
                    touched_frames.add(ll.class_name)
                    fn_links_by_target[ll.class_name] = ExternalLinkV2(
                        resource="framenet",
                        target_id=ll.class_name,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=fn_role_maps.get(ll.class_name, {}),
                        source_detail=f"propbank_lexlink:{ll.src or 'native'}:conf={ll.confidence}",
                    )

            # Collect VerbNet 3.4 links + WordNet sense keys
            vn_links_by_target: dict[str, ExternalLinkV2] = {}
            wn_keys: set[str] = set()
            for ll in rs.lexlinks or ():
                if (ll.resource or "").lower() == "verbnet" and (ll.version or "").endswith("3.4"):
                    vn_links_by_target[ll.class_name] = ExternalLinkV2(
                        resource="verbnet",
                        target_id=ll.class_name,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=vn_role_maps.get(ll.class_name, {}),
                        source_detail=f"propbank_lexlink:{ll.src or 'native'}:conf={ll.confidence}",
                    )

            for cls_id, member in vn_by_pb.get(rs.id, ()):
                if cls_id not in vn_links_by_target:
                    vn_links_by_target[cls_id] = ExternalLinkV2(
                        resource="verbnet",
                        target_id=cls_id,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=vn_role_maps.get(cls_id, {}),
                        source_detail="verbnet3.4_propbank_mapping",
                    )
                for wm in member.wordnet_mappings or ():
                    if wm.sense_key:
                        wn_keys.add(wm.sense_key)
                for fm in member.framenet_mappings or ():
                    if fm.frame_name in fn_by_name and fm.frame_name not in fn_links_by_target:
                        touched_frames.add(fm.frame_name)
                        fn_links_by_target[fm.frame_name] = ExternalLinkV2(
                            resource="framenet",
                            target_id=fm.frame_name,
                            relation="unverified_native",
                            provenance="linguist_native",
                            role_map=fn_role_maps.get(fm.frame_name, {}),
                            source_detail=f"verbnet3.4_fn_mapping:{cls_id}",
                        )

            # Join WordNet sense keys -> SUMO via WordNetMappings30-verb.txt
            sumo_links_by_target: dict[str, ExternalLinkV2] = {}
            for sk in sorted(wn_keys):
                offset = sense_to_offset.get(sk)
                if not offset:
                    continue
                for sumo_term, rel in offset_to_sumo.get(offset, ()):
                    if sumo_term not in sumo_links_by_target or rel == "exactMatch":
                        sumo_links_by_target[sumo_term] = ExternalLinkV2(
                            resource="sumo",
                            target_id=sumo_term,
                            relation=rel,
                            provenance="linguist_native",
                            source_detail=f"sumo_wn30:{sk}->{offset}",
                        )

            gap_candidates: tuple[FrameCandidateV2, ...] = ()
            if not fn_links_by_target:
                gap_candidates = _rank_framenet_candidates(
                    lemma,
                    rs.name or "",
                    tuple(r.description for r in roles),
                    fn_index,
                )

            predicates.append(
                CanonicalPredicateV2(
                    predicate_id=pred_id,
                    propbank_id=rs.id,
                    lemma=lemma,
                    name=rs.name or "",
                    roles=tuple(roles),
                    framenet_links=tuple(fn_links_by_target.values()),
                    verbnet_links=tuple(vn_links_by_target.values()),
                    wordnet_keys=tuple(sorted(wn_keys)),
                    sumo_links=tuple(sumo_links_by_target.values()),
                    framenet_gap_candidates=gap_candidates,
                )
            )

    # Extract FrameNet specificity hierarchy edges for all touched frames
    hierarchy_edges_map: dict[tuple[str, str, str], HierarchyEdgeV2] = {}
    for frame_name in sorted(touched_frames):
        frame = fn_by_name.get(frame_name)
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

    return VerticalSlicePackV2(
        lemmas=lemmas,
        predicates=tuple(predicates),
        hierarchy_edges=tuple(hierarchy_edges_map.values()),
    )


def compile_full_pack(
    *,
    glazing_data_dir: Path,
    sumo_root: Path,
    verbs_only: bool = False,
    approved_sumo_terms: set[str] | None = None,
) -> VerticalSlicePackV2:
    """Compile the full PropBank 3.4 inventory + FrameNet 1.7 + VerbNet 3.4 + SUMO."""

    os.environ["GLAZING_DATA_DIR"] = str(glazing_data_dir)
    from glazing.framenet.loader import FrameNetLoader
    from glazing.propbank.loader import PropBankLoader
    from glazing.verbnet.loader import VerbNetLoader

    pb = PropBankLoader()
    fn = FrameNetLoader()
    vn = VerbNetLoader()
    sense_to_offset, offset_to_sumo = load_sumo_wordnet_verb_map(
        sumo_root, approved_sumo_terms=approved_sumo_terms
    )

    fn_by_name = {frame.name: frame for frame in fn.frames}
    fn_index: dict[str, tuple[str, tuple[str, ...], set[str], set[str]]] = {}
    for frame in fn.frames:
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

    vn_by_pb: dict[str, list[tuple[str, object]]] = {}

    def _walk_vn(cls_obj: object) -> None:
        cls_id = cls_obj.id  # type: ignore[attr-defined]
        for member in cls_obj.members:  # type: ignore[attr-defined]
            for pm in member.propbank_mappings or ():
                vn_by_pb.setdefault(pm.target_id, []).append((cls_id, member))
        for sub in cls_obj.subclasses or ():  # type: ignore[attr-defined]
            _walk_vn(sub)

    for cls_obj in vn.classes.values():
        _walk_vn(cls_obj)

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
            alias_list = getattr(rs.aliases, "alias", None) if rs.aliases is not None else None
            if alias_list is None and isinstance(rs.aliases, (list, tuple)):
                alias_list = rs.aliases
            aliases = tuple(
                sorted(
                    {
                        f"{getattr(a, 'text', '').strip()}:{getattr(a, 'pos', '').strip()}"
                        for a in (alias_list or ())
                        if getattr(a, "text", "").strip()
                    }
                )
            )
            if verbs_only and not any(a.endswith(":v") for a in aliases):
                continue
            seen_rs_ids.add(rs.id)
            added_for_lemma = True

            pred_id = f"lc:{rs.id}"
            used_local_names: set[str] = set()
            roles: list[CanonicalRoleV2] = []
            fn_role_maps: dict[str, dict[str, str]] = {}
            vn_role_maps: dict[str, dict[str, str]] = {}

            for role in rs.roles:
                arg_pos = f"ARG{role.n}"
                base_local = _slug(role.descr or arg_pos)
                local_name = base_local
                if local_name in used_local_names:
                    local_name = f"{base_local}_{str(role.n).lower()}"
                used_local_names.add(local_name)
                roledef_id = f"lc.roledef.{rs.id}.{local_name}"

                vn_r: list[str] = []
                fn_r: list[str] = []
                for rl in role.rolelinks or ():
                    res_l = (rl.resource or "").lower()
                    if res_l == "verbnet" and (rl.version or "").endswith("3.4"):
                        vn_r.append(f"{rl.class_name}:{rl.role}")
                        vn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name
                    elif res_l == "framenet":
                        fn_r.append(f"{rl.class_name}:{rl.role}")
                        fn_role_maps.setdefault(rl.class_name, {})[rl.role] = local_name

                roles.append(
                    CanonicalRoleV2(
                        role_definition_id=roledef_id,
                        arg_position=arg_pos,
                        local_name=local_name,
                        description=role.descr or "",
                        verbnet_roles=tuple(sorted(set(vn_r))),
                        framenet_roles=tuple(sorted(set(fn_r))),
                    )
                )

            fn_links_by_target: dict[str, ExternalLinkV2] = {}
            for ll in rs.lexlinks or ():
                if (ll.resource or "").lower() == "framenet" and ll.class_name in fn_by_name:
                    fn_links_by_target[ll.class_name] = ExternalLinkV2(
                        resource="framenet",
                        target_id=ll.class_name,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=fn_role_maps.get(ll.class_name, {}),
                        source_detail=f"propbank_lexlink:{ll.src or 'native'}:conf={ll.confidence}",
                    )

            vn_links_by_target: dict[str, ExternalLinkV2] = {}
            wn_keys: set[str] = set()
            for ll in rs.lexlinks or ():
                if (ll.resource or "").lower() == "verbnet" and (ll.version or "").endswith("3.4"):
                    vn_links_by_target[ll.class_name] = ExternalLinkV2(
                        resource="verbnet",
                        target_id=ll.class_name,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=vn_role_maps.get(ll.class_name, {}),
                        source_detail=f"propbank_lexlink:{ll.src or 'native'}:conf={ll.confidence}",
                    )

            for cls_id, member in vn_by_pb.get(rs.id, ()):
                if cls_id not in vn_links_by_target:
                    vn_links_by_target[cls_id] = ExternalLinkV2(
                        resource="verbnet",
                        target_id=cls_id,
                        relation="unverified_native",
                        provenance="linguist_native",
                        role_map=vn_role_maps.get(cls_id, {}),
                        source_detail="verbnet3.4_propbank_mapping",
                    )
                for wm in member.wordnet_mappings or ():
                    if wm.sense_key:
                        wn_keys.add(wm.sense_key)
                for fm in member.framenet_mappings or ():
                    if fm.frame_name in fn_by_name and fm.frame_name not in fn_links_by_target:
                        fn_links_by_target[fm.frame_name] = ExternalLinkV2(
                            resource="framenet",
                            target_id=fm.frame_name,
                            relation="unverified_native",
                            provenance="linguist_native",
                            role_map=fn_role_maps.get(fm.frame_name, {}),
                            source_detail=f"verbnet3.4_fn_mapping:{cls_id}",
                        )

            sumo_links_by_target: dict[str, ExternalLinkV2] = {}
            for sk in sorted(wn_keys):
                offset = sense_to_offset.get(sk)
                if not offset:
                    continue
                for sumo_term, rel in offset_to_sumo.get(offset, ()):
                    if sumo_term not in sumo_links_by_target or rel == "exactMatch":
                        sumo_links_by_target[sumo_term] = ExternalLinkV2(
                            resource="sumo",
                            target_id=sumo_term,
                            relation=rel,
                            provenance="linguist_native",
                            source_detail=f"sumo_wn30:{sk}->{offset}",
                        )

            gap_candidates: tuple[FrameCandidateV2, ...] = ()
            if not fn_links_by_target:
                gap_candidates = _rank_framenet_candidates(
                    lemma,
                    rs.name or "",
                    tuple(r.description for r in roles),
                    fn_index,
                )

            predicates.append(
                CanonicalPredicateV2(
                    predicate_id=pred_id,
                    propbank_id=rs.id,
                    lemma=lemma,
                    name=rs.name or "",
                    aliases=aliases,
                    roles=tuple(roles),
                    framenet_links=tuple(fn_links_by_target.values()),
                    verbnet_links=tuple(vn_links_by_target.values()),
                    wordnet_keys=tuple(sorted(wn_keys)),
                    sumo_links=tuple(sumo_links_by_target.values()),
                    framenet_gap_candidates=gap_candidates,
                )
            )
        if added_for_lemma:
            lemmas_seen.append(lemma)

    # Full FrameNet 1.7 specificity hierarchy
    hierarchy_edges_map: dict[tuple[str, str, str], HierarchyEdgeV2] = {}
    for frame in fn.frames:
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

    return VerticalSlicePackV2(
        lemmas=tuple(lemmas_seen),
        predicates=tuple(predicates),
        hierarchy_edges=tuple(hierarchy_edges_map.values()),
    )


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
