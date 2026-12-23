"""Deterministic cross-passage assertion & graph comparison over `LinguisticCoreV2`.

Combines all four layers of `linguistic_core@0.5.0` with zero external model calls:
1. Exact canonical IDs and `StateRelationV1.related_predicate_ids` cross-links
2. Verified FrameNet direct frames and specificity-bounded `roll_up(max_target_fanout=100)`
3. Role-to-role alignment using the pack's `98.5%` verified FrameNet `role_map`s and transforms
4. Bundled `ScopeJudgmentV1` (`polarity`, `modality`, `aspect`) to distinguish
   `match`, `polarity_contradiction`, `modality_divergence`, and `distinct`.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict

from linguistic_core.multi_event_extractor import ExtractedAssertionV1, ExtractedGraphV1
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

if TYPE_CHECKING:
    from linguistic_core.entity_resolver import ResolutionSnapshotV1

ComparisonRelation = Literal[
    "match",
    "polarity_contradiction",
    "modality_divergence",
    "distinct",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AlignedRolePairV1(_Strict):
    shared_role: str
    filler_a: str
    filler_b: str
    filler_match: bool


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
    reason: str


class GraphComparisonV1(_Strict):
    matches: tuple[AssertionComparisonV1, ...] = ()
    polarity_contradictions: tuple[AssertionComparisonV1, ...] = ()
    modality_divergences: tuple[AssertionComparisonV1, ...] = ()


_STOP_TOKENS = frozenset({"a", "an", "the", "of", "in", "on", "at", "for", "to", "inc", "corp", "ltd", "llc"})
_PRONOUN_TOKENS = frozenset({"he", "him", "his", "she", "her", "hers", "it", "its", "they", "them", "their", "we", "us", "our"})


def _content_tokens(text: str) -> frozenset[str]:
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return frozenset(t for t in toks if t not in _STOP_TOKENS)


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
) -> str:
    if text.startswith("event:"):
        return text
    if resolution is not None:
        resolved = resolution.resolve_local_text(text, doc_id=doc_id)
        if resolved != text:
            return resolved
    return local_ants.get(text.strip().lower(), text)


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
    """Whole-token and optional ADR-0044 snapshot-backed entity/concept matching across graphs.

    Rejects:
    - unresolved bare pronouns on either side,
    - graph-local `event:<id>` string collisions (compares referenced child assertions instead),
    - homonym pairs explicitly separated into distinct entity clusters in `resolution`.
    """
    a_is_ev = a.startswith("event:")
    b_is_ev = b.startswith("event:")
    if a_is_ev or b_is_ev:
        if not (a_is_ev and b_is_ev and lc is not None and by_id_a and by_id_b):
            return False
        child_a = by_id_a.get(a.split(":", 1)[1])
        child_b = by_id_b.get(b.split(":", 1)[1])
        if child_a is None or child_b is None:
            return False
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
        if child_cmp.relation == "distinct":
            return False
        if _reference_fillers(child_a) or _reference_fillers(child_b):
            return child_cmp.participant_overlap > 0.0
        return True

    eff_a = _resolve_surface(a, local_ants_a or {}, resolution, doc_a_id)
    eff_b = _resolve_surface(b, local_ants_b or {}, resolution, doc_b_id)

    if resolution is not None:
        ea = resolution.resolve_entity_id(eff_a, doc_id=doc_a_id)
        eb = resolution.resolve_entity_id(eff_b, doc_id=doc_b_id)
        if ea is not None and eb is not None:
            # Honor frozen snapshot cluster splits (prevents re-merging separated homonyms or part-of pairs!)
            if ea == eb:
                return True
            return False
        crel = resolution.concept_relation(eff_a, eff_b)
        if crel in ("equivalent", "subset", "superset", "overlap"):
            return True
        if crel == "disjoint":
            return False

    ta, tb = _content_tokens(eff_a), _content_tokens(eff_b)
    if not ta or not tb:
        return False
    # Never let unresolved bare pronouns establish cross-document participant identity
    if ta <= _PRONOUN_TOKENS or tb <= _PRONOUN_TOKENS:
        return False
    return ta == tb or ta <= tb or tb <= ta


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
) -> dict[str, tuple[int, dict[str, set[str]]]]:
    """Return `frame_name -> (depth, {local_role_name: {frame_elements}})` for direct & rolled-up frames."""
    frames: dict[str, tuple[int, dict[str, set[str]]]] = {}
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
        inv: dict[str, set[str]] = frames.get(link.target_id, (0, {}))[1]
        for fe, local_name in link.role_map.items():
            inv.setdefault(local_name, set()).add(fe)
        frames[link.target_id] = (0, inv)

    # Depth 1..max_depth: bounded roll_up steps
    for step in lc.roll_up(
        pred.predicate_id,
        max_depth=max_depth,
        max_target_fanout=max_target_fanout,
        include_perspectives=include_perspectives,
        include_broader_links=include_broader_links,
    ):
        prev = frames.get(step.to_frame)
        step_map = {local: {fe} for local, fe in step.mapped_roles.items()}
        if prev is None or step.depth < prev[0]:
            frames[step.to_frame] = (step.depth, step_map)
        elif step.depth == prev[0]:
            for local, fe in step.mapped_roles.items():
                prev[1].setdefault(local, set()).add(fe)
    return frames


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
) -> tuple[AlignedRolePairV1, ...]:
    """Align bound fillers from `a` and `b` whenever both map to the same Frame Element."""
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

    aligned: list[AlignedRolePairV1] = []
    for fe_key in sorted(set(fe_a) & set(fe_b)):
        va = fe_a[fe_key][0]
        vb = fe_b[fe_key][0]
        aligned.append(
            AlignedRolePairV1(
                shared_role=fe_key,
                filler_a=va,
                filler_b=vb,
                filler_match=_fillers_match(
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
                    local_ants_a=la,
                    local_ants_b=lb,
                ),
            )
        )
    return tuple(aligned)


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
) -> tuple[AlignedRolePairV1, ...]:
    fa = _local_role_fillers(a)
    fb = _local_role_fillers(b)
    la = _local_antecedent_map(a)
    lb = _local_antecedent_map(b)
    aligned: list[AlignedRolePairV1] = []
    for role_name in sorted(set(fa) & set(fb)):
        va = fa[role_name][0]
        vb = fb[role_name][0]
        aligned.append(
            AlignedRolePairV1(
                shared_role=role_name,
                filler_a=va,
                filler_b=vb,
                filler_match=_fillers_match(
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
                    local_ants_a=la,
                    local_ants_b=lb,
                ),
            )
        )
    return tuple(aligned)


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

    # 1. Exact canonical ID match
    if a.canonical_id == b.canonical_id:
        vocab_via = f"exact_id:{a.canonical_id}"
        aligned_roles = _align_roles_exact(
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
            aligned_roles = _align_roles_exact(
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
                    aligned_roles = _align_roles_by_fe(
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

    overlap = (
        round(sum(1 for r in aligned_roles if r.filler_match) / len(aligned_roles), 4)
        if aligned_roles
        else _reference_overlap(a, b, resolution=resolution, doc_a_id=doc_a_id, doc_b_id=doc_b_id)
    )

    # Scope & quantifier comparison: polarity contradiction vs. commitment divergence vs. match
    pol_a = _effective_polarity(a)
    pol_b = _effective_polarity(b)
    if pol_a != pol_b:
        used_concept = bool(
            resolution
            and any(
                r.filler_match
                and resolution.concept_relation(
                    resolution.resolve_local_text(r.filler_a, doc_id=doc_a_id),
                    resolution.resolve_local_text(r.filler_b, doc_id=doc_b_id),
                )
                in ("equivalent", "subset", "superset", "overlap")
                for r in aligned_roles
            )
        )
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
            reason=reason,
        )

    a_actual = a.scope.modality == "actual" and a.scope.aspect != "prospective"
    b_actual = b.scope.modality == "actual" and b.scope.aspect != "prospective"
    if a_actual != b_actual:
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
        reason=vocab_via,
    )


def compare_graphs(
    lc: LinguisticCoreV2,
    graph_a: ExtractedGraphV1,
    graph_b: ExtractedGraphV1,
    *,
    require_participant_overlap: bool = False,
    min_participant_overlap: float = 0.5,
    max_depth: int = 2,
    max_target_fanout: int | None = 100,
    max_direct_fanout: int | None = 300,
    include_perspectives: bool = False,
    include_broader_links: bool = False,
    resolution: ResolutionSnapshotV1 | None = None,
    doc_a_id: str | None = None,
    doc_b_id: str | None = None,
) -> GraphComparisonV1:
    """Compare two independently extracted multi-event graphs into matches, contradictions, and divergences."""
    matches: list[AssertionComparisonV1] = []
    contradictions: list[AssertionComparisonV1] = []
    divergences: list[AssertionComparisonV1] = []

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
                resolution=resolution,
                doc_a_id=doc_a_id,
                doc_b_id=doc_b_id,
                _by_id_a=by_id_a,
                _by_id_b=by_id_b,
            )
            if cmp.relation == "distinct":
                continue
            if require_participant_overlap and cmp.participant_overlap < min_participant_overlap:
                continue
            if cmp.relation == "match":
                matches.append(cmp)
            elif cmp.relation == "polarity_contradiction":
                contradictions.append(cmp)
            elif cmp.relation == "modality_divergence":
                divergences.append(cmp)

    return GraphComparisonV1(
        matches=tuple(matches),
        polarity_contradictions=tuple(contradictions),
        modality_divergences=tuple(divergences),
    )
