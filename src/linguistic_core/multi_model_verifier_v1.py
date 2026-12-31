"""Two-model + optional 3rd tie-breaker audit and gap-fill verifier with JSONL checkpointing."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    ExternalLinkV2,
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
    rationale: str = Field(min_length=1, max_length=4000)


class GapFillJudgmentV1(_Strict):
    selected_frame: str = Field(
        description="Exact frame_name from the candidate list, or 'NONE' if no candidate fits."
    )
    relation: AuditRelation = Field(
        description="Relation from PropBank roleset to selected_frame (use incompatibleWith if NONE)."
    )
    rationale: str = Field(min_length=1, max_length=4000)


class AuditedLinkResultV1(_Strict):
    propbank_id: str
    frame_name: str
    source_detail: str
    model_a: str
    model_b: str
    model_c: str | None = None
    judgment_a: LinkAuditJudgmentV1
    judgment_b: LinkAuditJudgmentV1
    judgment_c: LinkAuditJudgmentV1 | None = None
    reconciled_relation: RelationKind
    provenance: LinkProvenance
    cost_usd: float = 0.0


class GapFillResultV1(_Strict):
    propbank_id: str
    model_a: str
    model_b: str
    model_c: str | None = None
    judgment_a: GapFillJudgmentV1
    judgment_b: GapFillJudgmentV1
    judgment_c: GapFillJudgmentV1 | None = None
    selected_frame: str | None
    reconciled_relation: RelationKind
    provenance: LinkProvenance
    cost_usd: float = 0.0


class VerificationSummaryV1(_Strict):
    model_a: str
    model_b: str
    model_c: str | None = None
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
    if "incompatibleWith" in (a.relation, b.relation):
        return "unverified_native", "two_model_disagreed"
    pair = {a.relation, b.relation}
    if pair == {"exactMatch", "closeMatch"}:
        return "closeMatch", "two_model_verified"
    if "narrowerThan" in pair and pair <= {"narrowerThan", "exactMatch", "closeMatch"}:
        return "narrowerThan", "two_model_verified"
    if "broaderThan" in pair and pair <= {"broaderThan", "exactMatch", "closeMatch"}:
        return "broaderThan", "two_model_verified"
    return "unverified_native", "two_model_disagreed"


def reconcile_three_audit_judgments(
    a: LinkAuditJudgmentV1, b: LinkAuditJudgmentV1, c: LinkAuditJudgmentV1
) -> tuple[RelationKind, LinkProvenance]:
    """Reconcile a 3rd tie-breaker judgment via symmetric 2-of-3 majority."""
    if (a.relation, b.relation, c.relation).count("incompatibleWith") >= 2:
        return "incompatibleWith", "rejected_by_majority"
    ac_rel, ac_prov = reconcile_audit_judgments(a, c)
    bc_rel, bc_prov = reconcile_audit_judgments(b, c)
    ac_ok, bc_ok = ac_prov == "two_model_verified", bc_prov == "two_model_verified"
    if ac_ok and bc_ok:
        return (ac_rel, "three_model_majority") if ac_rel == bc_rel else ("unverified_native", "three_model_disagreed")
    if ac_ok:
        return ac_rel, "three_model_majority"
    if bc_ok:
        return bc_rel, "three_model_majority"
    return "unverified_native", "three_model_disagreed"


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


def reconcile_three_gap_judgments(
    a: GapFillJudgmentV1, b: GapFillJudgmentV1, c: GapFillJudgmentV1, valid_candidates: set[str]
) -> tuple[str | None, RelationKind, LinkProvenance]:
    """Reconcile a 3rd tie-breaker gap-fill judgment via symmetric 2-of-3 frame majority."""
    if (a.selected_frame.strip(), b.selected_frame.strip(), c.selected_frame.strip()).count("NONE") >= 2:
        return None, "incompatibleWith", "unresolved"
    ac_frame, ac_rel, ac_prov = reconcile_gap_judgments(a, c, valid_candidates)
    bc_frame, bc_rel, bc_prov = reconcile_gap_judgments(b, c, valid_candidates)
    ac_ok = ac_frame is not None and ac_prov == "two_model_verified"
    bc_ok = bc_frame is not None and bc_prov == "two_model_verified"
    if ac_ok and bc_ok:
        if ac_frame == bc_frame and ac_rel == bc_rel:
            return ac_frame, ac_rel, "three_model_majority"
        return None, "unverified_native", "three_model_disagreed"
    if ac_ok:
        return ac_frame, ac_rel, "three_model_majority"
    if bc_ok:
        return bc_frame, bc_rel, "three_model_majority"
    return None, "unverified_native", "three_model_disagreed"


def _cost(meta: object) -> float:
    val = getattr(meta, "cost", None)
    if isinstance(val, (int, float)) and not isinstance(val, bool) and val >= 0:
        return float(val)
    return 0.0


def _load_audit_checkpoints(path: Path) -> dict[tuple[str, str], AuditedLinkResultV1]:
    if not path.is_file():
        return {}
    loaded: dict[tuple[str, str], AuditedLinkResultV1] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = AuditedLinkResultV1.model_validate_json(line)
            loaded[(item.propbank_id, item.frame_name)] = item
    return loaded


def _load_gap_checkpoints(path: Path) -> dict[str, GapFillResultV1]:
    if not path.is_file():
        return {}
    loaded: dict[str, GapFillResultV1] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = GapFillResultV1.model_validate_json(line)
            loaded[item.propbank_id] = item
    return loaded


def verify_vertical_slice(
    pack: VerticalSlicePackV2,
    frame_definitions: dict[str, tuple[str, tuple[str, ...]]],
    *,
    model_a: str = "openrouter/openai/gpt-6-luna",
    model_b: str = "openrouter/deepseek/deepseek-v4-flash",
    model_c: str | None = "openrouter/anthropic/claude-haiku-5.5",
    reasoning_effort: str = "none",
    reasoning_effort_c: str = "none",
    max_workers: int = 8,
    max_budget: float = 1.0,
    max_total_cost: float = 4.5,
    checkpoint_dir: Path | None = None,
    trace_prefix: str = "lc-v2-slice",
    progress_every: int = 250,
) -> tuple[VerticalSlicePackV2, VerificationSummaryV1]:
    """Run checkpointed 2+1 verification on native FrameNet links and unlinked gaps."""

    if model_a == model_b:
        raise ValueError("Two-model verification requires two distinct models")
    if model_c is not None and model_c in (model_a, model_b):
        raise ValueError("Tie-breaker model_c must be distinct from model_a and model_b")
    from llm_client import call_llm_structured

    audit_cp_path = checkpoint_dir / "audit_checkpoints.jsonl" if checkpoint_dir else None
    gap_cp_path = checkpoint_dir / "gap_checkpoints.jsonl" if checkpoint_dir else None
    if checkpoint_dir:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

    existing_audits = _load_audit_checkpoints(audit_cp_path) if audit_cp_path else {}
    existing_gaps = _load_gap_checkpoints(gap_cp_path) if gap_cp_path else {}

    lock = threading.Lock()
    state = {
        "spend": sum(r.cost_usd for r in existing_audits.values())
        + sum(r.cost_usd for r in existing_gaps.values()),
        "audits_done": len(existing_audits),
        "gaps_done": len(existing_gaps),
        "budget_hit": False,
    }
    run_id = int(time.time())

    audit_jobs = [
        (pred, link)
        for pred in pack.predicates
        for link in pred.framenet_links
        if (pred.propbank_id, link.target_id) not in existing_audits
    ]
    gap_jobs = [
        pred
        for pred in pack.predicates
        if not pred.framenet_links
        and pred.framenet_gap_candidates
        and pred.propbank_id not in existing_gaps
    ]
    total_audits = len(existing_audits) + len(audit_jobs)
    total_gaps = len(existing_gaps) + len(gap_jobs)

    def _audit_one(pred: CanonicalPredicateV2, link: ExternalLinkV2) -> AuditedLinkResultV1 | None:
        with lock:
            if state["spend"] >= max_total_cost:
                state["budget_hit"] = True
                return None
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
        jc: LinkAuditJudgmentV1 | None = None
        used_c: str | None = None
        if prov == "two_model_disagreed" and model_c is not None:
            jc, mc = call_llm_structured(
                model_c,
                messages,
                LinkAuditJudgmentV1,
                fallback_models=[],
                reasoning_effort=reasoning_effort_c,
                task="linguistic_core_audit_tiebreak",
                trace_id=f"{trace_prefix}-{run_id}:audit:{pred.propbank_id}:{link.target_id}:c",
                max_budget=max_budget,
                model_justification="Third independent model family tie-breaker for linguistic mapping disagreement",
            )
            used_c = model_c
            c += _cost(mc)
            rel, prov = reconcile_three_audit_judgments(ja, jb, jc)

        res = AuditedLinkResultV1(
            propbank_id=pred.propbank_id,
            frame_name=link.target_id,
            source_detail=link.source_detail,
            model_a=model_a,
            model_b=model_b,
            model_c=used_c,
            judgment_a=ja,
            judgment_b=jb,
            judgment_c=jc,
            reconciled_relation=rel,
            provenance=prov,
            cost_usd=round(c, 6),
        )
        with lock:
            state["spend"] += c
            state["audits_done"] += 1
            if audit_cp_path is not None:
                with audit_cp_path.open("a", encoding="utf-8") as fh:
                    fh.write(res.model_dump_json() + "\n")
                    fh.flush()
            if progress_every and state["audits_done"] % progress_every == 0:
                print(
                    f"[audit {state['audits_done']}/{total_audits}] spend=${state['spend']:.4f}",
                    flush=True,
                )
        return res

    def _gap_one(pred: CanonicalPredicateV2) -> GapFillResultV1 | None:
        with lock:
            if state["spend"] >= max_total_cost:
                state["budget_hit"] = True
                return None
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
        jc: GapFillJudgmentV1 | None = None
        used_c: str | None = None
        if prov == "two_model_disagreed" and model_c is not None:
            jc, mc = call_llm_structured(
                model_c,
                messages,
                GapFillJudgmentV1,
                fallback_models=[],
                reasoning_effort=reasoning_effort_c,
                task="linguistic_core_gap_fill_tiebreak",
                trace_id=f"{trace_prefix}-{run_id}:gap:{pred.propbank_id}:c",
                max_budget=max_budget,
                model_justification="Third independent model family tie-breaker for linguistic gap-fill disagreement",
            )
            used_c = model_c
            c += _cost(mc)
            chosen, rel, prov = reconcile_three_gap_judgments(ja, jb, jc, valid_names)

        res = GapFillResultV1(
            propbank_id=pred.propbank_id,
            model_a=model_a,
            model_b=model_b,
            model_c=used_c,
            judgment_a=ja,
            judgment_b=jb,
            judgment_c=jc,
            selected_frame=chosen,
            reconciled_relation=rel,
            provenance=prov,
            cost_usd=round(c, 6),
        )
        with lock:
            state["spend"] += c
            state["gaps_done"] += 1
            if gap_cp_path is not None:
                with gap_cp_path.open("a", encoding="utf-8") as fh:
                    fh.write(res.model_dump_json() + "\n")
                    fh.flush()
            if progress_every and state["gaps_done"] % progress_every == 0:
                print(
                    f"[gap {state['gaps_done']}/{total_gaps}] spend=${state['spend']:.4f}",
                    flush=True,
                )
        return res

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        audit_futures = [pool.submit(_audit_one, pred, link) for pred, link in audit_jobs]
        gap_futures = [pool.submit(_gap_one, pred) for pred in gap_jobs]
        for fut in audit_futures:
            res = fut.result()
            if res is not None:
                existing_audits[(res.propbank_id, res.frame_name)] = res
        for fut in gap_futures:
            res = fut.result()
            if res is not None:
                existing_gaps[res.propbank_id] = res

    if state["budget_hit"]:
        print(
            f"WARNING: stopped early at max_total_cost=${max_total_cost:.2f} "
            f"(audits={len(existing_audits)}/{total_audits}, gaps={len(existing_gaps)}/{total_gaps})",
            flush=True,
        )

    updated_predicates: list[CanonicalPredicateV2] = []
    for pred in pack.predicates:
        new_fn_links: list[ExternalLinkV2] = []
        for link in pred.framenet_links:
            res = existing_audits.get((pred.propbank_id, link.target_id))
            if res is None:
                new_fn_links.append(link)
            else:
                note = f"A={res.judgment_a.relation}; B={res.judgment_b.relation}"
                if res.judgment_c is not None:
                    note += f"; C={res.judgment_c.relation}"
                new_fn_links.append(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id=link.target_id,
                        relation=res.reconciled_relation,
                        provenance=res.provenance,
                        role_map=link.role_map,
                        source_detail=link.source_detail,
                        note=note,
                    )
                )
        if not pred.framenet_links:
            gap_res = existing_gaps.get(pred.propbank_id)
            if gap_res is not None and gap_res.selected_frame is not None:
                note = (
                    f"A={gap_res.judgment_a.selected_frame}({gap_res.judgment_a.relation}); "
                    f"B={gap_res.judgment_b.selected_frame}({gap_res.judgment_b.relation})"
                )
                if gap_res.judgment_c is not None:
                    note += f"; C={gap_res.judgment_c.selected_frame}({gap_res.judgment_c.relation})"
                new_fn_links.append(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id=gap_res.selected_frame,
                        relation=gap_res.reconciled_relation,
                        provenance=gap_res.provenance,
                        source_detail="multi_model_gap_fill",
                        note=note,
                    )
                )
        updated_predicates.append(
            pred.model_copy(update={"framenet_links": tuple(new_fn_links)})
        )

    all_audits = tuple(sorted(existing_audits.values(), key=lambda r: (r.propbank_id, r.frame_name)))
    all_gaps = tuple(sorted(existing_gaps.values(), key=lambda r: r.propbank_id))
    total_cost = sum(r.cost_usd for r in all_audits) + sum(r.cost_usd for r in all_gaps)
    updated_pack = pack.model_copy(update={"predicates": tuple(updated_predicates)})
    summary = VerificationSummaryV1(
        model_a=model_a,
        model_b=model_b,
        model_c=model_c,
        audited_native_links=all_audits,
        gap_fill_results=all_gaps,
        total_cost_usd=round(total_cost, 6),
    )
    return updated_pack, summary
