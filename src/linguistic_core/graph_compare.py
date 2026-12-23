"""Deterministic cross-passage assertion & graph comparison over `LinguisticCoreV2`.

Combines all four layers of `linguistic_core@0.5.0` with zero external model calls:
1. Exact canonical IDs and `StateRelationV1.related_predicate_ids` cross-links
2. Verified FrameNet direct frames and specificity-bounded `roll_up(max_target_fanout=100)`
3. Role-to-role alignment using the pack's `98.5%` verified FrameNet `role_map`s and transforms
4. Bundled `ScopeJudgmentV1` (`polarity`, `modality`, `aspect`) + bi-temporal bounds, graded
   quantifier rules, strict logical eligibility, and explicit abstention (ADRs `0045` & `0048`)
   to distinguish `match`, `polarity_contradiction`, `overlap_tension`, `temporal_change`,
   `modality_divergence`, `undecidable`, and `distinct` (with pre-resolution candidate retrieval
   separated into `propose_event_pairs()`).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict

from linguistic_core.multi_event_extractor import ExtractedAssertionV1, ExtractedGraphV1
from linguistic_core.temporal import extract_assertion_interval, intervals_overlap
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

if TYPE_CHECKING:
    from linguistic_core.entity_resolver import ResolutionSnapshotV1

ComparisonRelation = Literal[
    "match",
    "polarity_contradiction",
    "overlap_tension",
    "temporal_change",
    "modality_divergence",
    "related",
    "undecidable",
    "distinct",
]
TemporalStatus = Literal["confirmed_overlap", "disjoint", "unknown"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AlignedRolePairV1(_Strict):
    shared_role: str
    filler_a: str
    filler_b: str
    filler_match: bool
    match_relation: str = "none"


class AssertionComparisonV1(_Strict):
    assertion_a_id: str
    assertion_b_id: str
    canonical_a: str
    canonical_b: str
    relation: ComparisonRelation
    vocabulary_match_via: str
    shared_frame: str | None = None
    aligned_roles: tuple[AlignedRolePairV1, ...] = ()
    participant_overlap: float = 0.0
    temporal_status: TemporalStatus = "unknown"
    mapping_lossy: bool = False
    dropped_roles: tuple[str, ...] = ()
    unmatched_roles: tuple[str, ...] = ()
    reason: str


class GraphComparisonV1(_Strict):
    matches: tuple[AssertionComparisonV1, ...] = ()
    polarity_contradictions: tuple[AssertionComparisonV1, ...] = ()
    overlap_tensions: tuple[AssertionComparisonV1, ...] = ()
    temporal_changes: tuple[AssertionComparisonV1, ...] = ()
    modality_divergences: tuple[AssertionComparisonV1, ...] = ()
    related: tuple[AssertionComparisonV1, ...] = ()
    undecidable: tuple[AssertionComparisonV1, ...] = ()


_SYMMETRIC_STATE_RELATIONS = frozenset(
    {
        "lc.state:spouse",
        "lc.state:sibling",
        "lc.state:connected",
        "lc.state:acquaintance",
        "lc.state:adjacent_to",
        "lc.state:meets_spatially",
    }
)


_STOP_TOKENS = frozenset({"a", "an", "the", "of", "in", "on", "at", "for", "to", "inc", "corp", "ltd", "llc"})
_PRONOUN_TOKENS = frozenset(
    {
        "i", "me", "my", "he", "him", "his", "she", "her", "hers",
        "it", "its", "they", "them", "their", "we", "us", "our",
        "this", "that", "these", "those",
    }
)


def _content_tokens(text: str) -> frozenset[str]:
    toks = re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)
    return frozenset(t for t in toks if t not in _STOP_TOKENS)


def _is_unresolved_pronoun(
    text: str,
    local_ants: dict[str, str],
    resolution: ResolutionSnapshotV1 | None,
    doc_id: str | None,
) -> bool:
    if text.startswith("event:"):
        return False
    eff = _resolve_surface(text, local_ants, resolution, doc_id)
    toks = _content_tokens(eff)
    return bool(toks) and toks <= _PRONOUN_TOKENS


def _effective_polarity(a: ExtractedAssertionV1) -> Literal["affirmed", "negated"]:
    """Combine scope polarity with explicit ADR-0044 `quantifier='none'` without double-negating."""
    if a.scope.polarity == "negated":
        return "negated"
    if any(m.quantifier == "none" for m in a.argument_metadata):
        return "negated"
    return "affirmed"


def _local_antecedent_map(a: ExtractedAssertionV1) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in a.argument_metadata:
        if m.antecedent_text:
            out[m.surface_text.strip().lower()] = m.antecedent_text
    return out


def _resolve_surface(
    text: str,
    local_ants: dict[str, str],
    resolution: ResolutionSnapshotV1 | None,
    doc_id: str | None,
    assertion_id: str | None = None,
) -> str:
    if text.startswith("event:"):
        return text
    # Assertion-local argument_metadata takes precedence over doc-wide fallback so multi-speaker
    # documents with repeated pronouns ("he" -> Grusch in e1, "he" -> Kirkpatrick in e2) never collide.
    direct = local_ants.get(text.strip().lower())
    if direct:
        return direct
    if resolution is not None:
        resolved = resolution.resolve_local_text(text, doc_id=doc_id, assertion_id=assertion_id)
        if resolved != text:
            return resolved
    return text


def _classify_filler_match(
    a: str,
    b: str,
    *,
    lc: LinguisticCoreV2 | None = None,
    by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    by_id_b: dict[str, ExtractedAssertionV1] | None = None,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
    local_ants_a: dict[str, str] | None = None,
    local_ants_b: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Return `(matched, match_relation)` for two role fillers across graphs.

    `match_relation` is one of `"entity_same"`, `"equivalent"`, `"subset"`, `"superset"`,
    `"overlap"`, `"token"`, `"event"`, or `"none"`.
    """
    a_is_ev = a.startswith("event:")
    b_is_ev = b.startswith("event:")
    if a_is_ev or b_is_ev:
        if not (a_is_ev and b_is_ev and lc is not None and by_id_a and by_id_b):
            return False, "none"
        child_a = by_id_a.get(a.split(":", 1)[1])
        child_b = by_id_b.get(b.split(":", 1)[1])
        if child_a is None or child_b is None:
            return False, "none"
        child_cmp = compare_assertions(
            lc,
            child_a,
            child_b,
            max_depth=max_depth,
            max_target_fanout=max_target_fanout,
            max_direct_fanout=max_direct_fanout,
            include_perspectives=include_perspectives,
            include_broader_links=include_broader_links,
            resolution=resolution,
            doc_a_id=doc_a_id,
            doc_b_id=doc_b_id,
        )
        if child_cmp.relation != "match":
            return False, "none"
        if _reference_fillers(child_a) or _reference_fillers(child_b):
            return (True, "event") if child_cmp.participant_overlap > 0.0 else (False, "none")
        return True, "event"

    eff_a = _resolve_surface(a, local_ants_a or {}, resolution, doc_a_id)
    eff_b = _resolve_surface(b, local_ants_b or {}, resolution, doc_b_id)

    if resolution is not None:
        ea = resolution.resolve_entity_id(eff_a, doc_id=doc_a_id)
        eb = resolution.resolve_entity_id(eff_b, doc_id=doc_b_id)
        if ea is not None and eb is not None:
            # Honor frozen snapshot cluster splits (prevents re-merging separated homonyms or part-of pairs!)
            if ea == eb:
                return True, "entity_same"
            return False, "none"
        crel = resolution.concept_relation(eff_a, eff_b)
        if crel in ("equivalent", "subset", "superset", "overlap"):
            return True, crel
        if crel == "disjoint":
            return False, "none"

    ta, tb = _content_tokens(eff_a), _content_tokens(eff_b)
    if not ta or not tb:
        return False, "none"
    # Never let unresolved bare pronouns establish cross-document participant identity
    if ta <= _PRONOUN_TOKENS or tb <= _PRONOUN_TOKENS:
        return False, "none"
    if ta == tb:
        return True, "token"
    return False, "none"


def _fillers_match(
    a: str,
    b: str,
    *,
    lc: LinguisticCoreV2 | None = None,
    by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    by_id_b: dict[str, ExtractedAssertionV1] | None = None,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
    local_ants_a: dict[str, str] | None = None,
    local_ants_b: dict[str, str] | None = None,
) -> bool:
    """Boolean wrapper over `_classify_filler_match()`."""
    return _classify_filler_match(
        a,
        b,
        lc=lc,
        by_id_a=by_id_a,
        by_id_b=by_id_b,
        max_depth=max_depth,
        max_target_fanout=max_target_fanout,
        max_direct_fanout=max_direct_fanout,
        include_perspectives=include_perspectives,
        include_broader_links=include_broader_links,
        resolution=resolution,
        doc_a_id=doc_a_id,
        doc_b_id=doc_b_id,
        local_ants_a=local_ants_a,
        local_ants_b=local_ants_b,
    )[0]


def _role_is_strictly_entailing(
    match_relation: str,
    pol_a: Literal["affirmed", "negated"],
    pol_b: Literal["affirmed", "negated"],
) -> bool:
    """ADR-0045: Return True only if a matched role logically entails a strict contradiction when pol_a != pol_b.

    - `entity_same`, `token`, `event`, `equivalent`: always entailing.
    - `subset` (A narrower than B): entailing ONLY when A is affirmed and B is negated
      (narrower affirmative contradicts broader denial).
    - `superset` (A broader than B): entailing ONLY when A is negated and B is affirmed
      (broader denial contradicts narrower affirmative).
    - `overlap`: never strictly entailing (both claims can be true simultaneously -> `overlap_tension`).
    """
    if match_relation in ("entity_same", "token", "event", "equivalent"):
        return True
    if match_relation == "subset":
        return pol_a == "affirmed" and pol_b == "negated"
    if match_relation == "superset":
        return pol_a == "negated" and pol_b == "affirmed"
    return False


def _local_role_fillers(a: ExtractedAssertionV1) -> dict[str, list[str]]:
    """Map local role name (last dot segment of role_definition_id) -> surface/event fillers."""
    out: dict[str, list[str]] = {}
    for b in a.bindings:
        local = b.role_definition_id.rsplit(".", 1)[-1]
        val = f"event:{b.filler.filler_id}" if b.filler.filler_kind == "relation_assertion" else b.filler.filler_id
        out.setdefault(local, []).append(val)
    return out


def _reference_fillers(a: ExtractedAssertionV1) -> list[str]:
    return [b.filler.filler_id for b in a.bindings if b.filler.filler_kind == "reference"]


def _reference_overlap(
    a: ExtractedAssertionV1,
    b: ExtractedAssertionV1,
    *,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> float:
    ra = _reference_fillers(a)
    rb = _reference_fillers(b)
    if not ra or not rb:
        return 0.0
    la = _local_antecedent_map(a)
    lb = _local_antecedent_map(b)
    hits = sum(
        1
        for fa in ra
        if any(
            _fillers_match(
                fa,
                fb,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                local_ants_a=la,
                local_ants_b=lb,
            )
            for fb in rb
        )
    )
    denom = max(len(ra), len(rb))
    return round(hits / denom, 4) if denom else 0.0


def _frame_role_maps_for_predicate(
    lc: LinguisticCoreV2,
    pred: PredicateRecordV2,
    *,
    max_depth: int,
    max_target_fanout: int | None,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool,
    include_broader_links: bool = False,
) -> dict[str, tuple[int, dict[str, set[str]], frozenset[str]]]:
    """Return `frame_name -> (depth, {local_role_name: {frame_elements}}, dropped_local_roles)`."""
    frames: dict[str, tuple[int, dict[str, set[str]], frozenset[str]]] = {}
    # Depth 0: direct verified FrameNet links (honoring broaderThan and max_direct_fanout)
    for link in pred.verified_framenet_links():
        if not include_broader_links and link.relation == "broaderThan":
            continue
        if max_direct_fanout is not None:
            fanout = lc.frame_predicate_count(
                link.target_id,
                include_subframes=True,
                include_perspectives=include_perspectives,
            )
            if fanout > max_direct_fanout:
                continue
        # link.role_map stores {FE -> local_name}; invert to {local_name -> {FE, ...}} preserving all FEs
        inv: dict[str, set[str]] = frames.get(link.target_id, (0, {}, frozenset()))[1]
        for fe, local_name in link.role_map.items():
            inv.setdefault(local_name, set()).add(fe)
        all_local = frozenset(r.local_name for r in pred.roles)
        depth0_dropped = all_local - set(inv)
        frames[link.target_id] = (0, inv, depth0_dropped)

    # Depth 1..max_depth: bounded roll_up steps (preserving `dropped_roles` for ADR-0048 loss propagation!)
    for step in lc.roll_up(
        pred.predicate_id,
        max_depth=max_depth,
        max_target_fanout=max_target_fanout,
        include_perspectives=include_perspectives,
        include_broader_links=include_broader_links,
    ):
        prev = frames.get(step.to_frame)
        step_map = {local: {fe} for local, fe in step.mapped_roles.items()}
        step_dropped = frozenset(step.dropped_roles)
        if prev is None or step.depth < prev[0]:
            frames[step.to_frame] = (step.depth, step_map, step_dropped)
        elif step.depth == prev[0]:
            for local, fe in step.mapped_roles.items():
                prev[1].setdefault(local, set()).add(fe)
            frames[step.to_frame] = (prev[0], prev[1], prev[2] & step_dropped)
    return frames


def _match_filler_lists(
    vals_a: list[str],
    vals_b: list[str],
    *,
    lc: LinguisticCoreV2 | None = None,
    by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    by_id_b: dict[str, ExtractedAssertionV1] | None = None,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
    local_ants_a: dict[str, str] | None = None,
    local_ants_b: dict[str, str] | None = None,
) -> tuple[bool, str, str, str]:
    """Compare all fillers bound to a role (order-independent, never truncating after index 0)."""
    if len(vals_a) == 1 and len(vals_b) == 1:
        matched, mrel = _classify_filler_match(
            vals_a[0],
            vals_b[0],
            lc=lc,
            by_id_a=by_id_a,
            by_id_b=by_id_b,
            max_depth=max_depth,
            max_target_fanout=max_target_fanout,
            max_direct_fanout=max_direct_fanout,
            include_perspectives=include_perspectives,
            include_broader_links=include_broader_links,
            resolution=resolution,
            doc_a_id=doc_a_id,
            doc_b_id=doc_b_id,
            local_ants_a=local_ants_a,
            local_ants_b=local_ants_b,
        )
        return matched, mrel, vals_a[0], vals_b[0]

    disp_a = " & ".join(vals_a)
    disp_b = " & ".join(vals_b)
    if len(vals_a) != len(vals_b):
        return False, "none", disp_a, disp_b

    # Bijective order-independent matching across all fillers on this role
    used_b: set[int] = set()
    rels: list[str] = []
    for va in vals_a:
        found_idx: int | None = None
        found_rel = "none"
        for j, vb in enumerate(vals_b):
            if j in used_b:
                continue
            ok, mrel = _classify_filler_match(
                va,
                vb,
                lc=lc,
                by_id_a=by_id_a,
                by_id_b=by_id_b,
                max_depth=max_depth,
                max_target_fanout=max_target_fanout,
                max_direct_fanout=max_direct_fanout,
                include_perspectives=include_perspectives,
                include_broader_links=include_broader_links,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                local_ants_a=local_ants_a,
                local_ants_b=local_ants_b,
            )
            if ok:
                found_idx = j
                found_rel = mrel
                break
        if found_idx is None:
            return False, "none", disp_a, disp_b
        used_b.add(found_idx)
        rels.append(found_rel)
    # Weakest match relation governs (e.g. if any element matched only via overlap)
    if "overlap" in rels:
        combined_rel = "overlap"
    elif "subset" in rels:
        combined_rel = "subset"
    elif "superset" in rels:
        combined_rel = "superset"
    else:
        combined_rel = rels[0] if rels else "none"
    return True, combined_rel, disp_a, disp_b


def _align_roles_by_fe(
    a: ExtractedAssertionV1,
    b: ExtractedAssertionV1,
    map_a: dict[str, set[str]],
    map_b: dict[str, set[str]],
    *,
    lc: LinguisticCoreV2 | None = None,
    by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    by_id_b: dict[str, ExtractedAssertionV1] | None = None,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> tuple[tuple[AlignedRolePairV1, ...], tuple[str, ...]]:
    """Align bound fillers from `a` and `b` whenever both map to the same Frame Element, reporting asymmetric roles."""
    fillers_a = _local_role_fillers(a)
    fillers_b = _local_role_fillers(b)
    la = _local_antecedent_map(a)
    lb = _local_antecedent_map(b)
    fe_a: dict[str, list[str]] = {}
    for local, vals in fillers_a.items():
        for fe in sorted(map_a.get(local, ())):
            fe_a.setdefault(fe.lower(), []).extend(vals)
    fe_b: dict[str, list[str]] = {}
    for local, vals in fillers_b.items():
        for fe in sorted(map_b.get(local, ())):
            fe_b.setdefault(fe.lower(), []).extend(vals)

    shared_keys = sorted(set(fe_a) & set(fe_b))
    aligned: list[AlignedRolePairV1] = []
    for fe_key in shared_keys:
        matched, mrel, disp_a, disp_b = _match_filler_lists(
            fe_a[fe_key],
            fe_b[fe_key],
            lc=lc,
            by_id_a=by_id_a,
            by_id_b=by_id_b,
            max_depth=max_depth,
            max_target_fanout=max_target_fanout,
            max_direct_fanout=max_direct_fanout,
            include_perspectives=include_perspectives,
            include_broader_links=include_broader_links,
            resolution=resolution,
            doc_a_id=doc_a_id,
            doc_b_id=doc_b_id,
            local_ants_a=la,
            local_ants_b=lb,
        )
        aligned.append(
            AlignedRolePairV1(
                shared_role=fe_key,
                filler_a=disp_a,
                filler_b=disp_b,
                filler_match=matched,
                match_relation=mrel,
            )
        )

    # Track bound FEs present on only one side (excluding secondary FEs of already-aligned local roles)
    covered_a = {local for local in fillers_a if any(fe.lower() in shared_keys for fe in map_a.get(local, ()))}
    covered_b = {local for local in fillers_b if any(fe.lower() in shared_keys for fe in map_b.get(local, ()))}
    asym_a = sorted(f"a:{local}" for local in set(fillers_a) - covered_a if map_a.get(local))
    asym_b = sorted(f"b:{local}" for local in set(fillers_b) - covered_b if map_b.get(local))
    return tuple(aligned), tuple(asym_a + asym_b)


def _align_roles_exact(
    a: ExtractedAssertionV1,
    b: ExtractedAssertionV1,
    *,
    lc: LinguisticCoreV2 | None = None,
    by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    by_id_b: dict[str, ExtractedAssertionV1] | None = None,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> tuple[tuple[AlignedRolePairV1, ...], tuple[str, ...]]:
    fa = _local_role_fillers(a)
    fb = _local_role_fillers(b)
    la = _local_antecedent_map(a)
    lb = _local_antecedent_map(b)

    def _run_pairs(pair_specs: list[tuple[str, list[str], list[str]]]) -> tuple[AlignedRolePairV1, ...]:
        out: list[AlignedRolePairV1] = []
        for role_name, vals_a, vals_b in pair_specs:
            matched, mrel, disp_a, disp_b = _match_filler_lists(
                vals_a,
                vals_b,
                lc=lc,
                by_id_a=by_id_a,
                by_id_b=by_id_b,
                max_depth=max_depth,
                max_target_fanout=max_target_fanout,
                max_direct_fanout=max_direct_fanout,
                include_perspectives=include_perspectives,
                include_broader_links=include_broader_links,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                local_ants_a=la,
                local_ants_b=lb,
            )
            out.append(
                AlignedRolePairV1(
                    shared_role=role_name,
                    filler_a=disp_a,
                    filler_b=disp_b,
                    filler_match=matched,
                    match_relation=mrel,
                )
            )
        return tuple(out)

    direct_specs = [(rn, fa[rn], fb[rn]) for rn in sorted(set(fa) & set(fb))]
    aligned = _run_pairs(direct_specs)

    # Support explicitly symmetric binary state relations (e.g. spouse(Alice, Bob) == spouse(Bob, Alice))
    if (
        a.canonical_kind == "state_relation"
        and a.canonical_id == b.canonical_id
        and a.canonical_id in _SYMMETRIC_STATE_RELATIONS
        and set(fa) == {"subject", "object"}
        and set(fb) == {"subject", "object"}
        and not all(r.filler_match for r in aligned)
    ):
        swapped = _run_pairs([("subject", fa["subject"], fb["object"]), ("object", fa["object"], fb["subject"])])
        if sum(1 for r in swapped if r.filler_match) > sum(1 for r in aligned if r.filler_match):
            aligned = swapped

    asym = tuple(
        sorted(f"a:{r}" for r in set(fa) - set(fb)) + sorted(f"b:{r}" for r in set(fb) - set(fa))
    )
    return aligned, asym


def compare_assertions(
    lc: LinguisticCoreV2,
    a: ExtractedAssertionV1,
    b: ExtractedAssertionV1,
    *,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    allow_unreviewed_frame_equivalence: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
    _by_id_a: dict[str, ExtractedAssertionV1] | None = None,
    _by_id_b: dict[str, ExtractedAssertionV1] | None = None,
) -> AssertionComparisonV1:
    """Compare two extracted assertions across vocabulary, roles, scope, and optional resolution snapshot."""
    if a.canonical_kind == "none" or b.canonical_kind == "none":
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="distinct",
            vocabulary_match_via="none",
            reason="unrouted_assertion",
        )

    vocab_via = "none"
    shared_frame: str | None = None
    aligned_roles: tuple[AlignedRolePairV1, ...] = ()
    asymmetric_roles: tuple[str, ...] = ()
    dropped_roles: tuple[str, ...] = ()

    # 1. Exact canonical ID match
    if a.canonical_id == b.canonical_id:
        vocab_via = f"exact_id:{a.canonical_id}"
        aligned_roles, asymmetric_roles = _align_roles_exact(
            a,
            b,
            lc=lc,
            by_id_a=_by_id_a,
            by_id_b=_by_id_b,
            max_depth=max_depth,
            max_target_fanout=max_target_fanout,
            max_direct_fanout=max_direct_fanout,
            include_perspectives=include_perspectives,
            include_broader_links=include_broader_links,
            resolution=resolution,
            doc_a_id=doc_a_id,
            doc_b_id=doc_b_id,
        )
    else:
        # 2. Cross-linked persistent state relation match (e.g. lc.state:employer <-> lc:employ.01)
        states_a = ({a.canonical_id} if a.canonical_kind == "state_relation" else set()) | set(a.related_state_ids)
        states_b = ({b.canonical_id} if b.canonical_kind == "state_relation" else set()) | set(b.related_state_ids)
        shared_states = sorted(states_a & states_b)
        if shared_states:
            vocab_via = f"cross_linked_state:{shared_states[0]}"
            aligned_roles, asymmetric_roles = _align_roles_exact(
                a,
                b,
                lc=lc,
                by_id_a=_by_id_a,
                by_id_b=_by_id_b,
                max_depth=max_depth,
                max_target_fanout=max_target_fanout,
                max_direct_fanout=max_direct_fanout,
                include_perspectives=include_perspectives,
                include_broader_links=include_broader_links,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
            )
        else:
            # 3. Direct verified FrameNet or bounded roll_up(max_target_fanout)
            pred_a = lc.get_predicate(a.canonical_id)
            pred_b = lc.get_predicate(b.canonical_id)
            if pred_a is not None and pred_b is not None:
                fa = _frame_role_maps_for_predicate(
                    lc,
                    pred_a,
                    max_depth=max_depth,
                    max_target_fanout=max_target_fanout,
                    max_direct_fanout=max_direct_fanout,
                    include_perspectives=include_perspectives,
                    include_broader_links=include_broader_links,
                )
                fb = _frame_role_maps_for_predicate(
                    lc,
                    pred_b,
                    max_depth=max_depth,
                    max_target_fanout=max_target_fanout,
                    max_direct_fanout=max_direct_fanout,
                    include_perspectives=include_perspectives,
                    include_broader_links=include_broader_links,
                )
                common = sorted(set(fa) & set(fb))
                if common:
                    # Pick most specific shared frame (smallest fanout, then smallest combined depth)
                    best = min(
                        common,
                        key=lambda fn: (
                            lc.frame_predicate_count(fn, include_subframes=True, include_perspectives=include_perspectives),
                            fa[fn][0] + fb[fn][0],
                            fn,
                        ),
                    )
                    shared_frame = best
                    is_direct = fa[best][0] == 0 and fb[best][0] == 0
                    vocab_via = f"shared_framenet:{best}" if is_direct else f"rollup_frame:{best}"
                    aligned_roles, asymmetric_roles = _align_roles_by_fe(
                        a,
                        b,
                        fa[best][1],
                        fb[best][1],
                        lc=lc,
                        by_id_a=_by_id_a,
                        by_id_b=_by_id_b,
                        max_depth=max_depth,
                        max_target_fanout=max_target_fanout,
                        max_direct_fanout=max_direct_fanout,
                        include_perspectives=include_perspectives,
                        include_broader_links=include_broader_links,
                        resolution=resolution,
                        doc_a_id=doc_a_id,
                        doc_b_id=doc_b_id,
                    )
                    # Track bound roles dropped by a lossy FrameNet mapping or roll-up (ADR-0048)
                    bound_a = set(_local_role_fillers(a))
                    bound_b = set(_local_role_fillers(b))
                    dropped_a = sorted(r for r in (bound_a & fa[best][2]) if r not in fa[best][1])
                    dropped_b = sorted(r for r in (bound_b & fb[best][2]) if r not in fb[best][1])
                    dropped_roles = tuple(
                        [*(f"a:{r}" for r in dropped_a), *(f"b:{r}" for r in dropped_b)]
                    )

    if vocab_via == "none":
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="distinct",
            vocabulary_match_via="none",
            reason="no_semantic_overlap",
        )

    mapping_lossy = bool(dropped_roles)
    overlap = (
        round(sum(1 for r in aligned_roles if r.filler_match) / len(aligned_roles), 4)
        if aligned_roles
        else _reference_overlap(a, b, resolution=resolution, doc_a_id=doc_a_id, doc_b_id=doc_b_id)
    )
    unmatched = [r for r in aligned_roles if not r.filler_match]
    unmatched_labels = tuple(f"{r.shared_role}:{r.filler_a}!={r.filler_b}" for r in unmatched)

    # ADR-0048 Logical Eligibility Gate 1: Argument agreement & explicit abstention
    la = _local_antecedent_map(a)
    lb = _local_antecedent_map(b)

    if unmatched:
        unresolved_only = all(
            _is_unresolved_pronoun(r.filler_a, la, resolution, doc_a_id)
            or _is_unresolved_pronoun(r.filler_b, lb, resolution, doc_b_id)
            for r in unmatched
        )
        if unresolved_only:
            return AssertionComparisonV1(
                assertion_a_id=a.assertion_id,
                assertion_b_id=b.assertion_id,
                canonical_a=a.canonical_id,
                canonical_b=b.canonical_id,
                relation="undecidable",
                vocabulary_match_via=vocab_via,
                shared_frame=shared_frame,
                aligned_roles=aligned_roles,
                participant_overlap=overlap,
                mapping_lossy=mapping_lossy,
                dropped_roles=dropped_roles,
                unmatched_roles=unmatched_labels,
                reason=f"unresolved_argument({','.join(unmatched_labels)})",
            )
        # Disagreed concrete arguments (e.g. Alice != Bob) NEVER yield match or polarity_contradiction!
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="distinct",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            mapping_lossy=mapping_lossy,
            dropped_roles=dropped_roles,
            unmatched_roles=unmatched_labels,
            reason=f"argument_mismatch({','.join(unmatched_labels)})",
        )

    # ADR-0048 Logical Eligibility Gate 2: Lossy roll-up or direct frame mapping dropped a bound argument -> abstain
    if mapping_lossy:
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="undecidable",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            mapping_lossy=True,
            dropped_roles=dropped_roles,
            reason=f"lossy_rollup_dropped_roles({','.join(dropped_roles)})",
        )

    # Logical Eligibility Gate 2b: Asymmetric bound role (bound on only one side, e.g. missing object/interlocutor) -> abstain
    if asymmetric_roles:
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="undecidable",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            dropped_roles=asymmetric_roles,
            reason=f"asymmetric_unbound_roles({','.join(asymmetric_roles)})",
        )

    # ADR-0048 Logical Eligibility Gate 3: Zero aligned roles -> cannot certify strict match/contradiction
    if not aligned_roles:
        if not a.bindings and not b.bindings:
            return AssertionComparisonV1(
                assertion_a_id=a.assertion_id,
                assertion_b_id=b.assertion_id,
                canonical_a=a.canonical_id,
                canonical_b=b.canonical_id,
                relation="undecidable",
                vocabulary_match_via=vocab_via,
                shared_frame=shared_frame,
                aligned_roles=(),
                participant_overlap=0.0,
                reason="no_bound_arguments",
            )
        ra = _reference_fillers(a)
        rb = _reference_fillers(b)
        has_unresolved = any(_is_unresolved_pronoun(x, la, resolution, doc_a_id) for x in ra) or any(
            _is_unresolved_pronoun(x, lb, resolution, doc_b_id) for x in rb
        )
        if overlap == 0.0 and ra and rb and not has_unresolved:
            return AssertionComparisonV1(
                assertion_a_id=a.assertion_id,
                assertion_b_id=b.assertion_id,
                canonical_a=a.canonical_id,
                canonical_b=b.canonical_id,
                relation="distinct",
                vocabulary_match_via=vocab_via,
                shared_frame=shared_frame,
                aligned_roles=(),
                participant_overlap=0.0,
                reason="no_aligned_participants",
            )
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="undecidable",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=(),
            participant_overlap=overlap,
            reason="no_aligned_roles",
        )

    # ADR-0048 Logical Eligibility Gate 4: Bi-temporal interval status (for BOTH opposite AND same polarity!)
    iv_a = (
        resolution.get_assertion_interval(doc_a_id, a.assertion_id)
        if resolution is not None
        else None
    ) or extract_assertion_interval(a)
    iv_b = (
        resolution.get_assertion_interval(doc_b_id, b.assertion_id)
        if resolution is not None
        else None
    ) or extract_assertion_interval(b)
    both_bounded = bool(iv_a and iv_a.is_bounded() and iv_b and iv_b.is_bounded())
    if both_bounded and not intervals_overlap(iv_a, iv_b):
        span_a = f"{iv_a.valid_at or '..'}..{iv_a.invalid_at or '..'}" if iv_a else ".."
        span_b = f"{iv_b.valid_at or '..'}..{iv_b.invalid_at or '..'}" if iv_b else ".."
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="temporal_change",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            temporal_status="disjoint",
            reason=f"non_overlapping_time({span_a} vs {span_b})",
        )
    temporal_status: TemporalStatus = "confirmed_overlap" if both_bounded else "unknown"

    # Logical Eligibility Gate 4b: Unreviewed shared FrameNet frames group topics INCLUDING opposites
    # (increase vs decrease, win vs lose, love vs hate, buy vs steal). Never certify strict `match`
    # or `polarity_contradiction` from an unreviewed shared frame unless the caller explicitly opts in.
    if not allow_unreviewed_frame_equivalence and vocab_via.startswith(("shared_framenet:", "rollup_frame:")):
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="related",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            temporal_status=temporal_status,
            reason=f"unreviewed_frame_relation({vocab_via})",
        )

    # ADR-0048 Logical Eligibility Gate 5: Modality & polarity rules
    pol_a = _effective_polarity(a)
    pol_b = _effective_polarity(b)
    a_actual = a.scope.modality == "actual" and a.scope.aspect != "prospective"
    b_actual = b.scope.modality == "actual" and b.scope.aspect != "prospective"

    if pol_a != pol_b:
        # Strict factual contradiction requires BOTH sides to be actual non-prospective assertions!
        if not (a_actual and b_actual):
            return AssertionComparisonV1(
                assertion_a_id=a.assertion_id,
                assertion_b_id=b.assertion_id,
                canonical_a=a.canonical_id,
                canonical_b=b.canonical_id,
                relation="modality_divergence",
                vocabulary_match_via=vocab_via,
                shared_frame=shared_frame,
                aligned_roles=aligned_roles,
                participant_overlap=overlap,
                temporal_status=temporal_status,
                reason=(
                    f"non_actual_polarity_contrast("
                    f"{pol_a}/{a.scope.modality}/{a.scope.aspect}!={pol_b}/{b.scope.modality}/{b.scope.aspect})"
                ),
            )

        matched_rels: list[str] = [r.match_relation for r in aligned_roles if r.filler_match]
        non_entailing = [
            mrel for mrel in matched_rels if not _role_is_strictly_entailing(mrel, pol_a, pol_b)
        ]
        if non_entailing:
            return AssertionComparisonV1(
                assertion_a_id=a.assertion_id,
                assertion_b_id=b.assertion_id,
                canonical_a=a.canonical_id,
                canonical_b=b.canonical_id,
                relation="overlap_tension",
                vocabulary_match_via=vocab_via,
                shared_frame=shared_frame,
                aligned_roles=aligned_roles,
                participant_overlap=overlap,
                temporal_status=temporal_status,
                reason=f"overlap_tension({','.join(sorted(set(non_entailing)))}:{pol_a}!={pol_b})",
            )

        used_concept = any(mrel in ("equivalent", "subset", "superset") for mrel in matched_rels)
        reason = (
            f"quantifier_contradiction({pol_a}!={pol_b})"
            if used_concept or (pol_a != a.scope.polarity or pol_b != b.scope.polarity)
            else f"polarity_mismatch({pol_a}!={pol_b})"
        )
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="polarity_contradiction",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            temporal_status=temporal_status,
            reason=reason,
        )

    if a_actual != b_actual or (not a_actual and not b_actual and a.scope.modality != b.scope.modality):
        return AssertionComparisonV1(
            assertion_a_id=a.assertion_id,
            assertion_b_id=b.assertion_id,
            canonical_a=a.canonical_id,
            canonical_b=b.canonical_id,
            relation="modality_divergence",
            vocabulary_match_via=vocab_via,
            shared_frame=shared_frame,
            aligned_roles=aligned_roles,
            participant_overlap=overlap,
            temporal_status=temporal_status,
            reason=f"modality_aspect_mismatch({a.scope.modality}/{a.scope.aspect}!={b.scope.modality}/{b.scope.aspect})",
        )

    return AssertionComparisonV1(
        assertion_a_id=a.assertion_id,
        assertion_b_id=b.assertion_id,
        canonical_a=a.canonical_id,
        canonical_b=b.canonical_id,
        relation="match",
        vocabulary_match_via=vocab_via,
        shared_frame=shared_frame,
        aligned_roles=aligned_roles,
        participant_overlap=overlap,
        temporal_status=temporal_status,
        reason=vocab_via,
    )


def propose_event_pairs(
    lc: LinguisticCoreV2,
    graph_a: ExtractedGraphV1,
    graph_b: ExtractedGraphV1,
    *,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> tuple[AssertionComparisonV1, ...]:
    """Candidate retrieval ONLY (ADR-0048): return every vocabulary-compatible assertion pair before entity filtering.

    Explicitly separates candidate generation (similarity/vocabulary overlap for `EntityResolver`)
    from strict logical comparison (`compare_graphs()`). Includes pairs with mismatched or unresolved
    participants (`vocabulary_match_via != "none"`) so unresolved entity mentions can be surfaced for adjudication.
    """
    by_id_a = {a.assertion_id: a for a in graph_a.assertions}
    by_id_b = {b.assertion_id: b for b in graph_b.assertions}
    out: list[AssertionComparisonV1] = []
    for a in graph_a.assertions:
        for b in graph_b.assertions:
            cmp = compare_assertions(
                lc,
                a,
                b,
                max_depth=max_depth,
                max_target_fanout=max_target_fanout,
                max_direct_fanout=max_direct_fanout,
                include_perspectives=include_perspectives,
                include_broader_links=include_broader_links,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                _by_id_a=by_id_a,
                _by_id_b=by_id_b,
            )
            if cmp.vocabulary_match_via != "none":
                out.append(cmp)
    return tuple(out)


def compare_graphs(
    lc: LinguisticCoreV2,
    graph_a: ExtractedGraphV1,
    graph_b: ExtractedGraphV1,
    *,
    require_participant_overlap: bool = True,
    min_participant_overlap: float = 0.5,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    allow_unreviewed_frame_equivalence: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> GraphComparisonV1:
    """Compare two independently extracted multi-event graphs under strict logical eligibility rules."""
    matches: list[AssertionComparisonV1] = []
    contradictions: list[AssertionComparisonV1] = []
    tensions: list[AssertionComparisonV1] = []
    temporal_changes: list[AssertionComparisonV1] = []
    divergences: list[AssertionComparisonV1] = []
    related: list[AssertionComparisonV1] = []
    undecidable: list[AssertionComparisonV1] = []

    by_id_a = {a.assertion_id: a for a in graph_a.assertions}
    by_id_b = {b.assertion_id: b for b in graph_b.assertions}

    for a in graph_a.assertions:
        for b in graph_b.assertions:
            cmp = compare_assertions(
                lc,
                a,
                b,
                max_depth=max_depth,
                max_target_fanout=max_target_fanout,
                max_direct_fanout=max_direct_fanout,
                include_perspectives=include_perspectives,
                include_broader_links=include_broader_links,
                allow_unreviewed_frame_equivalence=allow_unreviewed_frame_equivalence,
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                _by_id_a=by_id_a,
                _by_id_b=by_id_b,
            )
            if cmp.relation == "distinct":
                continue
            if cmp.relation == "undecidable":
                undecidable.append(cmp)
                continue
            if require_participant_overlap and cmp.participant_overlap < min_participant_overlap:
                continue
            if cmp.relation == "match":
                matches.append(cmp)
            elif cmp.relation == "polarity_contradiction":
                contradictions.append(cmp)
            elif cmp.relation == "overlap_tension":
                tensions.append(cmp)
            elif cmp.relation == "temporal_change":
                temporal_changes.append(cmp)
            elif cmp.relation == "modality_divergence":
                divergences.append(cmp)
            elif cmp.relation == "related":
                related.append(cmp)

    return GraphComparisonV1(
        matches=tuple(matches),
        polarity_contradictions=tuple(contradictions),
        overlap_tensions=tuple(tensions),
        temporal_changes=tuple(temporal_changes),
        modality_divergences=tuple(divergences),
        related=tuple(related),
        undecidable=tuple(undecidable),
    )
