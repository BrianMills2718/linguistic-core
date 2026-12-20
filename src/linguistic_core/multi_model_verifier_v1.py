"""Two-independent-model audit and gap-fill verifier for v2 vocabulary slices.

- Audits built-in linguist links (catching mixed senses like `acquire.01 -> Come_down_with`)
  by giving two different model families the full PropBank roleset + FrameNet definition.
- Fills unlinked PropBank -> FrameNet gaps from deterministic top-k candidates, accepting
  a link only when both independent models pick the same frame and compatible direction.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    ExternalLinkV2,
    FrameCandidateV2,
    LinkProvenance,
    RelationKind,
    VerticalSlicePackV2,
)


AuditRelation = Literal[
    "exactMatch",
    "closeMatch",
    "narrowerThan",
    "broaderThan",
    "incompatibleWith",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LinkAuditJudgmentV1(_Strict):
    relation: AuditRelation = Field(
        description=(
            "Semantic relation from the PropBank roleset to the FrameNet frame: "
            "exactMatch (same core event/participants), closeMatch (near-equivalent with minor nuance), "
            "narrowerThan (PropBank sense is a more specific subtype of the FrameNet frame), "
            "broaderThan (PropBank sense is more general than the FrameNet frame), "
            "or incompatibleWith (wrong sense or unrelated event)."
        )
    )
    rationale: str = Field(min_length=1, max_length=1200)


class GapFillJudgmentV1(_Strict):
    selected_frame: str = Field(
        description="Exact frame_name from the candidate list, or 'NONE' if no candidate fits."
    )
    relation: AuditRelation = Field(
        description="Relation from PropBank roleset to selected_frame (use incompatibleWith if NONE)."
    )
    rationale: str = Field(min_length=1, max_length=1200)


class AuditedLinkResultV1(_Strict):
    propbank_id: str
    frame_name: str
    source_detail: str
    model_a: str
    model_b: str
    judgment_a: LinkAuditJudgmentV1
    judgment_b: LinkAuditJudgmentV1
    reconciled_relation: RelationKind
    provenance: LinkProvenance
    cost_usd: float = 0.0


class GapFillResultV1(_Strict):
    propbank_id: str
    model_a: str
    model_b: str
    judgment_a: GapFillJudgmentV1
    judgment_b: GapFillJudgmentV1
    selected_frame: str | None
    reconciled_relation: RelationKind
    provenance: LinkProvenance
    cost_usd: float = 0.0


class VerificationSummaryV1(_Strict):
    model_a: str
    model_b: str
    audited_native_links: tuple[AuditedLinkResultV1, ...]
    gap_fill_results: tuple[GapFillResultV1, ...]
    total_cost_usd: float


def reconcile_audit_judgments(
    a: LinkAuditJudgmentV1, b: LinkAuditJudgmentV1
) -> tuple[RelationKind, LinkProvenance]:
    """Deterministically reconcile two independent audit judgments."""

    if a.relation == "incompatibleWith" and b.relation == "incompatibleWith":
        return "incompatibleWith", "rejected_by_two_models"
    if a.relation == b.relation:
        return a.relation, "two_model_verified"
    # If one says incompatible and the other says compatible -> disagreement
    if "incompatibleWith" in (a.relation, b.relation):
        return "unverified_native", "two_model_disagreed"
    # Both agree it is compatible (e.g. exactMatch vs closeMatch, or closeMatch vs narrowerThan)
    pair = {a.relation, b.relation}
    if pair == {"exactMatch", "closeMatch"}:
        return "closeMatch", "two_model_verified"
    if "narrowerThan" in pair and pair <= {"narrowerThan", "exactMatch", "closeMatch"}:
        return "narrowerThan", "two_model_verified"
    if "broaderThan" in pair and pair <= {"broaderThan", "exactMatch", "closeMatch"}:
        return "broaderThan", "two_model_verified"
    return "unverified_native", "two_model_disagreed"


def reconcile_gap_judgments(
    a: GapFillJudgmentV1,
    b: GapFillJudgmentV1,
    valid_candidates: set[str],
) -> tuple[str | None, RelationKind, LinkProvenance]:
    """Accept a gap-fill link only when both models choose the same valid frame."""

    fa = a.selected_frame.strip()
    fb = b.selected_frame.strip()
    if fa == "NONE" and fb == "NONE":
        return None, "incompatibleWith", "unresolved"
    if fa == fb and fa in valid_candidates:
        rel, prov = reconcile_audit_judgments(
            LinkAuditJudgmentV1(relation=a.relation, rationale=a.rationale),
            LinkAuditJudgmentV1(relation=b.relation, rationale=b.rationale),
        )
        if prov == "two_model_verified":
            return fa, rel, "two_model_verified"
        return fa, rel, "two_model_disagreed"
    return None, "unverified_native", "two_model_disagreed"


def _cost(meta: object) -> float:
    val = getattr(meta, "cost", None)
    if isinstance(val, (int, float)) and not isinstance(val, bool) and val >= 0:
        return float(val)
    return 0.0


def verify_vertical_slice(
    pack: VerticalSlicePackV2,
    frame_definitions: dict[str, tuple[str, tuple[str, ...]]],
    *,
    model_a: str = "openrouter/openai/gpt-6-luna",
    model_b: str = "openrouter/deepseek/deepseek-v4-flash",
    reasoning_effort: str = "none",
    max_workers: int = 8,
    max_budget: float = 1.0,
    trace_prefix: str = "lc-v2-slice",
) -> tuple[VerticalSlicePackV2, VerificationSummaryV1]:
    """Run two-model audit on native FrameNet links and two-model gap-fill on unlinked rolesets."""

    if model_a == model_b:
        raise ValueError("Two-model verification requires two distinct models")
    from llm_client import call_llm_structured

    run_id = int(time.time())

    def _audit_one(
        pred: CanonicalPredicateV2, link: ExternalLinkV2
    ) -> tuple[AuditedLinkResultV1, ExternalLinkV2]:
        roles_text = "; ".join(f"{r.arg_position}={r.description}" for r in pred.roles)
        defn, core_fes = frame_definitions.get(link.target_id, ("", ()))
        prompt = (
            "Audit whether this PropBank verb roleset matches this FrameNet 1.7 frame.\n"
            f"PropBank roleset: {pred.propbank_id} ({pred.name})\n"
            f"PropBank roles: {roles_text}\n"
            f"FrameNet frame: {link.target_id}\n"
            f"FrameNet definition: {defn}\n"
            f"FrameNet core elements: {', '.join(core_fes)}\n\n"
            "Be strict about sense mismatches (e.g., acquiring a disease vs. commercial acquisition). "
            "Classify the directed relation from PropBank -> FrameNet."
        )
        messages = [{"role": "user", "content": prompt}]
        ja, ma = call_llm_structured(
            model_a,
            messages,
            LinkAuditJudgmentV1,
            fallback_models=[],
            reasoning_effort=reasoning_effort,
            task="linguistic_core_audit",
            trace_id=f"{trace_prefix}-{run_id}:audit:{pred.propbank_id}:{link.target_id}:a",
            max_budget=max_budget,
        )
        jb, mb = call_llm_structured(
            model_b,
            messages,
            LinkAuditJudgmentV1,
            fallback_models=[],
            reasoning_effort=reasoning_effort,
            task="linguistic_core_audit",
            trace_id=f"{trace_prefix}-{run_id}:audit:{pred.propbank_id}:{link.target_id}:b",
            max_budget=max_budget,
            model_justification="Second independent model family for two-model verification of linguistic mappings",
        )
        rel, prov = reconcile_audit_judgments(ja, jb)
        c = _cost(ma) + _cost(mb)
        res = AuditedLinkResultV1(
            propbank_id=pred.propbank_id,
            frame_name=link.target_id,
            source_detail=link.source_detail,
            model_a=model_a,
            model_b=model_b,
            judgment_a=ja,
            judgment_b=jb,
            reconciled_relation=rel,
            provenance=prov,
            cost_usd=round(c, 6),
        )
        updated_link = ExternalLinkV2(
            resource="framenet",
            target_id=link.target_id,
            relation=rel,
            provenance=prov,
            role_map=link.role_map,
            source_detail=link.source_detail,
            note=f"A={ja.relation}; B={jb.relation}",
        )
        return res, updated_link

    def _gap_one(pred: CanonicalPredicateV2) -> tuple[GapFillResultV1, ExternalLinkV2 | None]:
        roles_text = "; ".join(f"{r.arg_position}={r.description}" for r in pred.roles)
        cand_lines = [
            f"- {c.frame_name}: {c.definition} [Core: {', '.join(c.core_elements)}]"
            for c in pred.framenet_gap_candidates
        ]
        prompt = (
            "Select the best matching FrameNet 1.7 frame for this PropBank roleset from the candidate list, "
            "or return 'NONE' if no candidate genuinely matches the sense.\n"
            f"PropBank roleset: {pred.propbank_id} ({pred.name})\n"
            f"PropBank roles: {roles_text}\n\n"
            "Candidate FrameNet frames:\n" + "\n".join(cand_lines)
        )
        messages = [{"role": "user", "content": prompt}]
        ja, ma = call_llm_structured(
            model_a,
            messages,
            GapFillJudgmentV1,
            fallback_models=[],
            reasoning_effort=reasoning_effort,
            task="linguistic_core_gap_fill",
            trace_id=f"{trace_prefix}-{run_id}:gap:{pred.propbank_id}:a",
            max_budget=max_budget,
        )
        jb, mb = call_llm_structured(
            model_b,
            messages,
            GapFillJudgmentV1,
            fallback_models=[],
            reasoning_effort=reasoning_effort,
            task="linguistic_core_gap_fill",
            trace_id=f"{trace_prefix}-{run_id}:gap:{pred.propbank_id}:b",
            max_budget=max_budget,
            model_justification="Second independent model family for two-model gap-fill of linguistic mappings",
        )
        valid_names = {c.frame_name for c in pred.framenet_gap_candidates}
        chosen, rel, prov = reconcile_gap_judgments(ja, jb, valid_names)
        c = _cost(ma) + _cost(mb)
        res = GapFillResultV1(
            propbank_id=pred.propbank_id,
            model_a=model_a,
            model_b=model_b,
            judgment_a=ja,
            judgment_b=jb,
            selected_frame=chosen,
            reconciled_relation=rel,
            provenance=prov,
            cost_usd=round(c, 6),
        )
        new_link = (
            ExternalLinkV2(
                resource="framenet",
                target_id=chosen,
                relation=rel,
                provenance=prov,
                source_detail="two_model_gap_fill",
                note=f"A={ja.selected_frame}({ja.relation}); B={jb.selected_frame}({jb.relation})",
            )
            if chosen is not None
            else None
        )
        return res, new_link

    audit_jobs = [
        (pred, link) for pred in pack.predicates for link in pred.framenet_links
    ]
    gap_jobs = [
        pred
        for pred in pack.predicates
        if not pred.framenet_links and pred.framenet_gap_candidates
    ]

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        audit_futures = [pool.submit(_audit_one, pred, link) for pred, link in audit_jobs]
        gap_futures = [pool.submit(_gap_one, pred) for pred in gap_jobs]
        audit_outputs = [f.result() for f in audit_futures]
        gap_outputs = [f.result() for f in gap_futures]

    links_by_pb: dict[str, list[ExternalLinkV2]] = {}
    audited_results: list[AuditedLinkResultV1] = []
    for res, updated_link in audit_outputs:
        audited_results.append(res)
        links_by_pb.setdefault(res.propbank_id, []).append(updated_link)

    gap_results: list[GapFillResultV1] = []
    for res, new_link in gap_outputs:
        gap_results.append(res)
        if new_link is not None:
            links_by_pb.setdefault(res.propbank_id, []).append(new_link)

    total_cost = sum(r.cost_usd for r in audited_results) + sum(r.cost_usd for r in gap_results)
    updated_predicates = tuple(
        pred.model_copy(update={"framenet_links": tuple(links_by_pb.get(pred.propbank_id, ()))})
        for pred in pack.predicates
    )
    updated_pack = pack.model_copy(update={"predicates": updated_predicates})
    summary = VerificationSummaryV1(
        model_a=model_a,
        model_b=model_b,
        audited_native_links=tuple(audited_results),
        gap_fill_results=tuple(gap_results),
        total_cost_usd=round(total_cost, 6),
    )
    return updated_pack, summary
