"""Milestone D (Phase 1): Wild-text multi-paragraph stress test for `MultiEventExtractor`.

Runs 6 realistic, messy, longer passages (Slack incident thread, SEC M&A filing,
two-paragraph investigative news with conflicting claims, clinical trial abstract,
regulatory compliance clause, and biographical Wikipedia-style summary) through
`MultiEventExtractor` on `linguistic_core@0.5.0` to expose real-world gaps in:
- predicate routing & missing FrameNet links
- nested event reification & scope (polarity/modality/aspect, especially deontic `required`)
- persistent states & verb-state cross-links
- role binding vs. `unmapped_modifiers`
- cross-paragraph unresolved pronouns
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.jev_sumo_router import JevSumoRouter
from linguistic_core.multi_event_extractor import (
    ExtractedGraphV1,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
)
from linguistic_core.v2_query import LinguisticCoreV2

_PRONOUNS = frozenset({"it", "its", "he", "him", "his", "she", "her", "hers", "they", "them", "their", "we", "us", "our"})

WILD_PASSAGES: tuple[tuple[str, str, str], ...] = (
    (
        "W01_slack_incident",
        "Messy Slack Engineering Incident Thread",
        "heads up — prod auth started throwing 502s around 2:15pm after the Redis config push. "
        "Maya rolled back the deploy at 2:22 and traffic recovered, tho we still haven't figured out "
        "why the healthcheck missed it. Dave said we should hold off on the v4 migration until "
        "postmortem is done, and Elena already pushed back on launching before Friday.",
    ),
    (
        "W02_sec_ma_filing",
        "Dense SEC / M&A Corporate Filing Paragraph",
        "Pursuant to the Amended Merger Agreement dated October 14, 2025, Apex Holdings agreed to "
        "acquire all outstanding shares of Northstar Logistics for $420 million in cash, subject to "
        "European Commission clearance. However, following an investigation into regional freight "
        "monopolies, regulators threatened to block the transaction. On January 9, 2026, Apex's board "
        "voted to walk away from the deal and paid an $18 million breakup fee to Northstar, which "
        "remains headquartered in Rotterdam.",
    ),
    (
        "W03_journalism_claims",
        "Two-Paragraph Investigative News (Conflicting Claims & Attribution)",
        "Three former engineers alleged in court filings on Monday that Veridian Corp knowingly "
        "shipped defective battery packs to European automakers throughout 2024. According to the "
        "complaint, internal safety tests had flagged overheating risks months earlier, yet executives "
        "buried the findings to hit quarterly targets.\n\n"
        "In a statement issued Tuesday morning, Veridian strongly denied the allegations and insisted "
        "that every unit met EU safety standards. The company also claimed that the plaintiffs had "
        "been terminated for poor performance rather than whistleblowing.",
    ),
    (
        "W04_clinical_abstract",
        "Clinical Trial Abstract (Passive Voice, Quantities, Negative Finding)",
        "In a double-blind trial involving 1,240 patients across twelve hospitals, daily administration "
        "of compound VX-9 reduced systolic blood pressure by an average of 9.4 mmHg over sixteen weeks "
        "compared with placebo. Although the drug was well tolerated by older adults, it did not "
        "significantly lower cholesterol levels, and researchers cautioned that long-term renal effects "
        "remain unknown.",
    ),
    (
        "W05_regulatory_clause",
        "Regulatory Compliance Clause (Deontic Obligations & Exceptions)",
        "Under Section 12(b), every licensed carrier must report any data breach affecting more than "
        "500 customers within 72 hours of discovery. Contractors shall not retain personal records "
        "after termination of the service agreement, except where retention is required by federal "
        "tax law. Small regional operators with fewer than twenty employees are exempt from the "
        "quarterly audit requirement.",
    ),
    (
        "W06_bio_states",
        "Biographical Wikipedia-Style Passage (Mixed States & Life Events)",
        "Born in Osaka in 1978, Kenji Sato studied aerospace engineering at Kyoto University before "
        "moving to Seattle in 2004. He founded Orbital Metrics in 2011 and served as its chief "
        "executive officer until stepping down in 2022. Sato is married to Dr. Hannah Lindqvist, "
        "owns a small vineyard in Oregon, and currently advises two clean-energy startups.",
    ),
)


def main() -> int:
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, _REPO_ROOT / "data" / "sumo_plus.db")
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=6)

    print(f"Running Milestone D wild-text stress test on {len(WILD_PASSAGES)} messy passages...", flush=True)
    t0 = time.perf_counter()
    results: dict[str, ExtractedGraphV1] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {wid: pool.submit(extractor.extract, text) for wid, _, text in WILD_PASSAGES}
        for wid, fut in futs.items():
            results[wid] = fut.result()
    wall_s = round(time.perf_counter() - t0, 2)

    total_cost = 0.0
    total_assertions = 0
    total_nested = 0
    total_states = 0
    total_cross_states = 0
    total_zero_bind = 0
    total_none = 0
    total_refs = 0
    total_pronouns = 0
    total_unmapped = 0
    unlinked_fn_preds: list[tuple[str, str, str]] = []

    md_lines = [
        "# Milestone D (Phase 1) — Wild Multi-Paragraph Stress Test Report",
        "",
        f"- **Pack:** `linguistic_core@{lc.version}` (`9,435` predicates, `5,932/6,024` FrameNet role maps, `138` states)",
        f"- **Pipeline:** `MultiEventExtractor` (`{decomposer.model}` Stage 1 + OpenRouter Jev `~typesafe/jev-latest` Stages 2–3)",
        "",
    ]

    summary_cases = []
    for wid, label, text in WILD_PASSAGES:
        g = results[wid]
        proj = g.to_structural_projection()
        total_cost += g.total_cost_usd
        total_assertions += len(g.assertions)
        nested_n = sum(1 for a in g.assertions for b in a.bindings if b.filler.filler_kind == "relation_assertion")
        total_nested += nested_n
        states_n = sum(1 for a in g.assertions if a.canonical_kind == "state_relation")
        total_states += states_n
        cross_n = sum(1 for a in g.assertions if a.related_state_ids)
        total_cross_states += cross_n
        zero_b = sum(1 for a in g.assertions if len(a.bindings) == 0)
        total_zero_bind += zero_b
        none_n = sum(1 for a in g.assertions if a.canonical_kind == "none")
        total_none += none_n

        print(f"\n=== {wid}: {label} ({len(g.assertions)} assertions, {nested_n} nested, ${g.total_cost_usd:.5f}, {g.latency_s:.2f}s) ===")
        md_lines.append(f"## {wid} — {label}")
        md_lines.append(f"> {text.replace(chr(10), ' ')}")
        md_lines.append("")
        md_lines.append("| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |")
        md_lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")

        a_rows = []
        for a in g.assertions:
            pred = lc.get_predicate(a.canonical_id)
            fn_linked = "state" if a.canonical_kind == "state_relation" else ("yes" if (pred and pred.verified_framenet_links()) else "NO_FN")
            if fn_linked == "NO_FN":
                unlinked_fn_preds.append((wid, a.target_span, a.canonical_id))
            for b in a.bindings:
                if b.filler.filler_kind == "reference":
                    total_refs += 1
                    if b.filler.filler_id.strip().lower() in _PRONOUNS:
                        total_pronouns += 1
            total_unmapped += len(a.unmapped_modifiers)

            scope_s = f"{a.scope.polarity}/{a.scope.modality}/{a.scope.aspect}"
            b_strs = [
                f"`{b.role_definition_id.split('.')[-1]}` -> "
                + (f"**`{b.filler.filler_id}`**" if b.filler.filler_kind == "relation_assertion" else f"`{b.filler.filler_id}`")
                for b in a.bindings
            ]
            u_strs = [f"`{u.text}` ({u.reason})" for u in a.unmapped_modifiers]
            cs_s = ", ".join(f"`{s}`" for s in a.related_state_ids) or "—"
            print(
                f"  [{a.assertion_id}] {a.target_span!r:28s} -> {a.canonical_id:24s} [{fn_linked:5s}] | "
                f"{scope_s:28s} | binds={b_strs} | cs={list(a.related_state_ids)} | unmap={u_strs}"
            )
            md_lines.append(
                f"| `{a.assertion_id}` | `{a.target_span}` | `{a.canonical_id}` | `{fn_linked}` | "
                f"`{scope_s}` | {'; '.join(b_strs) or '—'} | {cs_s} | {'; '.join(u_strs) or '—'} |"
            )
            a_rows.append(
                {
                    "id": a.assertion_id,
                    "span": a.target_span,
                    "canonical_id": a.canonical_id,
                    "kind": a.canonical_kind,
                    "fn_linked": fn_linked,
                    "scope": a.scope.model_dump(),
                    "related_state_ids": list(a.related_state_ids),
                    "bindings": [b.model_dump() for b in a.bindings],
                    "unmapped_modifiers": [u.model_dump() for u in a.unmapped_modifiers],
                }
            )
        md_lines.append("")
        md_lines.append(
            f"*Metrics:* `{len(g.assertions)}` assertions, `{nested_n}` nested links, `{len(proj.assertions)}` projected "
            f"`RelationAssertionV1` (`omitted={len(proj.omitted_assertion_ids)}`, `degraded_refs={proj.degraded_dangling_refs}`), "
            f"`${g.total_cost_usd:.5f}`, `{g.latency_s:.2f}s`."
        )
        md_lines.append("")
        summary_cases.append(
            {
                "id": wid,
                "label": label,
                "assertion_count": len(g.assertions),
                "nested_links": nested_n,
                "cost_usd": g.total_cost_usd,
                "latency_s": g.latency_s,
                "omitted_projection_ids": list(proj.omitted_assertion_ids),
                "degraded_refs": proj.degraded_dangling_refs,
                "assertions": a_rows,
            }
        )

    out_dir = _REPO_ROOT / "evaluation" / "milestone_d_wild_text"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "decomposer_model": decomposer.model,
        "passages": len(WILD_PASSAGES),
        "wall_s": wall_s,
        "total_cost_usd": round(total_cost, 6),
        "total_assertions": total_assertions,
        "total_nested_links": total_nested,
        "direct_state_assertions": total_states,
        "cross_linked_state_assertions": total_cross_states,
        "zero_binding_assertions": total_zero_bind,
        "none_assertions": total_none,
        "unlinked_framenet_predicates": unlinked_fn_preds,
        "bare_pronouns": total_pronouns,
        "total_entity_refs": total_refs,
        "total_unmapped_modifiers": total_unmapped,
        "cases": summary_cases,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    md_lines.insert(
        4,
        f"- **Totals across `{len(WILD_PASSAGES)}` messy passages (`{wall_s}s`, `${total_cost:.5f}`):** "
        f"`{total_assertions}` assertions, `{total_nested}` nested `relation_assertion` links, "
        f"`{total_states}` direct states + `{total_cross_states}` verb-state cross-links, "
        f"`{total_zero_bind}` zero-binding assertions, `{total_none}` `NONE` routes, "
        f"`{len(unlinked_fn_preds)}` predicates without a verified FrameNet link, "
        f"`{total_pronouns}/{total_refs}` bare pronouns, `{total_unmapped}` unmapped modifiers.",
    )
    (out_dir / "REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(
        f"\nSUMMARY ({len(WILD_PASSAGES)} wild passages, {wall_s}s, ${total_cost:.5f}): "
        f"assertions={total_assertions} | nested={total_nested} | states={total_states}+{total_cross_states}x | "
        f"zero_bind={total_zero_bind} | none={total_none} | no_fn={len(unlinked_fn_preds)} | "
        f"pronouns={total_pronouns}/{total_refs} | unmapped={total_unmapped}"
    )
    if unlinked_fn_preds:
        print("Predicates missing verified FrameNet link:", unlinked_fn_preds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
