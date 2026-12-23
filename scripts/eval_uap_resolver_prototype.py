"""ADR-0044 Live Prototype Evaluation: Before vs. After Local Coref, Reversible Resolver & Quantifier Comparison.

Runs the updated `MultiEventExtractor` (with document-local `antecedent_text`, `reference_kind`,
`quantifier`, and `type_hints`) on the exact 5 verbatim public CC BY-SA Wikipedia excerpts from
`scripts/eval_uap_framing_contradictions.py`, then compares:

- **Arm A (Baseline):** deterministic `compare_graphs()` with `resolution=None`
- **Arm B (ADR-0044 Prototype):** SQLite `EntityResolver` (explicit text acronyms + local antecedents +
  Jev batched adjudication ONLY on candidate entity & generic/quantified concept pairs inside candidate
  event overlaps) -> frozen `ResolutionSnapshotV1` -> `compare_graphs(..., resolution=snapshot)`.
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from eval_uap_framing_contradictions import SOURCES

from linguistic_core import (
    EntityResolver,
    ExtractedGraphV1,
    JevEntityAdjudicator,
    JevSumoRouter,
    LinguisticCoreV2,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
    compare_graphs,
)
from linguistic_core.entity_resolver import _is_bare_pronoun, normalize_mention_text


def main() -> int:
    lc = LinguisticCoreV2.load_default(verify_hashes=True)
    router = JevSumoRouter.from_pack(lc)
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=6)

    print(f"Extracting {len(SOURCES)} UAP sources with ADR-0044 local-reference + quantifier metadata...", flush=True)
    t0 = time.perf_counter()
    graphs: dict[str, ExtractedGraphV1] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {src.slug: pool.submit(extractor.extract, src.text) for src in SOURCES}
        for src in SOURCES:
            graphs[src.slug] = futs[src.slug].result()
    extract_s = round(time.perf_counter() - t0, 2)
    extract_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)

    # Audit extracted metadata
    total_assertions = sum(len(g.assertions) for g in graphs.values())
    total_refs = 0
    bare_pronouns = 0
    resolved_pronouns = 0
    ref_kind_counts: dict[str, int] = {}
    quant_counts: dict[str, int] = {}
    for slug, g in graphs.items():
        for a in g.assertions:
            meta_by_key = {(m.role_definition_id, m.surface_text): m for m in a.argument_metadata}
            for b in a.bindings:
                if b.filler.filler_kind != "reference":
                    continue
                total_refs += 1
                surf = b.filler.filler_id
                m = meta_by_key.get((b.role_definition_id, surf))
                if m:
                    ref_kind_counts[m.reference_kind] = ref_kind_counts.get(m.reference_kind, 0) + 1
                    quant_counts[m.quantifier] = quant_counts.get(m.quantifier, 0) + 1
                if _is_bare_pronoun(surf):
                    bare_pronouns += 1
                    if m and m.antecedent_text:
                        resolved_pronouns += 1

    print(
        f"Extracted {total_assertions} assertions, {total_refs} refs, "
        f"{resolved_pronouns}/{bare_pronouns} bare pronouns resolved locally | "
        f"ref_kinds={ref_kind_counts} | quantifiers={quant_counts} | ${extract_cost:.5f} ({extract_s}s)"
    )

    # Arm A: Baseline (no resolution snapshot, strict token overlap >= 0.25)
    base_matches = base_contra = base_tension = base_temp = base_div = 0
    for sa, sb in itertools.combinations([s.slug for s in SOURCES], 2):
        cmp = compare_graphs(lc, graphs[sa], graphs[sb], require_participant_overlap=True, min_participant_overlap=0.25)
        base_matches += len(cmp.matches)
        base_contra += len(cmp.polarity_contradictions)
        base_tension += len(cmp.overlap_tensions)
        base_temp += len(cmp.temporal_changes)
        base_div += len(cmp.modality_divergences)

    # Arm B: ADR-0044 SQLite EntityResolver + candidate-event-driven Jev adjudication (decoupled from participant filter!)
    with EntityResolver(":memory:") as resolver:
        for src in SOURCES:
            resolver.ingest_graph(src.slug, graphs[src.slug], source_label=src.label)

        # Gather non-identical aligned role pairs from candidate event overlaps (require_participant_overlap=False)
        # Skip ultra-broad Statement/Communication speech-verb cross-products for concept adjudication
        ind_pairs: dict[tuple[str, str], tuple[str, str, str, str]] = {}
        concept_pairs: dict[tuple[str, str], tuple[str, str, str, str]] = {}
        prelim_snap = resolver.resolve()

        for sa, sb in itertools.combinations([s.slug for s in SOURCES], 2):
            ga, gb = graphs[sa], graphs[sb]
            by_a = {a.assertion_id: a for a in ga.assertions}
            by_b = {b.assertion_id: b for b in gb.assertions}
            cand = compare_graphs(
                lc, ga, gb, require_participant_overlap=False, resolution=prelim_snap, doc_a_id=sa, doc_b_id=sb
            )
            for item in [
                *cand.polarity_contradictions,
                *cand.overlap_tensions,
                *cand.temporal_changes,
                *cand.modality_divergences,
                *cand.matches,
            ]:
                if item.shared_frame in ("Statement", "Text_creation", "Communication"):
                    continue
                aa, ab = by_a[item.assertion_a_id], by_b[item.assertion_b_id]
                meta_a = {m.surface_text: m for m in aa.argument_metadata}
                meta_b = {m.surface_text: m for m in ab.argument_metadata}
                ctx_a = aa.route_result.sentence or ga.text[:200]
                ctx_b = ab.route_result.sentence or gb.text[:200]
                for r in item.aligned_roles:
                    if r.filler_match or r.filler_a.startswith("event:") or r.filler_b.startswith("event:"):
                        continue
                    fa = prelim_snap.resolve_local_text(r.filler_a, doc_id=sa)
                    fb = prelim_snap.resolve_local_text(r.filler_b, doc_id=sb)
                    if _is_bare_pronoun(fa) or _is_bare_pronoun(fb):
                        continue
                    na, nb = normalize_mention_text(fa), normalize_mention_text(fb)
                    if not na or not nb or na == nb:
                        continue
                    key = tuple(sorted((na, nb)))
                    rk_a = meta_a[r.filler_a].reference_kind if r.filler_a in meta_a else "unknown"
                    rk_b = meta_b[r.filler_b].reference_kind if r.filler_b in meta_b else "unknown"
                    if rk_a in ("generic", "quantified") or rk_b in ("generic", "quantified"):
                        concept_pairs.setdefault(key, (fa, ctx_a, fb, ctx_b))
                    else:
                        ind_pairs.setdefault(key, (fa, ctx_a, fb, ctx_b))

        adj = JevEntityAdjudicator(client=router.client)
        id_res, id_cost = adj.adjudicate_identity_pairs(list(ind_pairs.values()))
        con_res, con_cost = adj.adjudicate_concept_pairs(list(concept_pairs.values()))
        adj_cost = round(id_cost + con_cost, 6)

        for ta, tb, verdict, conf, part_dir in id_res:
            resolver.record_identity_decision(ta, tb, verdict, confidence=conf, method="jev_adjudicator")
            if part_dir == "a_part_of_b":
                resolver.record_entity_relation(ta, "lc.state:part_of", tb, evidence=f"jev_part_of:{conf:.2f}")
            elif part_dir == "b_part_of_a":
                resolver.record_entity_relation(tb, "lc.state:part_of", ta, evidence=f"jev_part_of:{conf:.2f}")
        for ta, tb, rel, conf in con_res:
            resolver.record_concept_relation(ta, tb, rel, confidence=conf, method="jev_concept_adjudicator")

        final_snap = resolver.resolve()

    print(
        f"\nAdjudicated {len(ind_pairs)} individual pairs (${id_cost:.5f}) + "
        f"{len(concept_pairs)} concept pairs (${con_cost:.5f}) = ${adj_cost:.5f} total"
    )
    print("  Identity verdicts:")
    for ta, tb, v, conf, part_dir in id_res:
        extra = f" + {part_dir.upper()}" if part_dir != "none" else ""
        print(f"    {ta!r} <-> {tb!r} => {v}{extra} ({conf:.2f})")
    print("  Concept relations:")
    for ta, tb, rel, conf in con_res:
        print(f"    {ta!r} <-> {tb!r} => {rel} ({conf:.2f})")

    # Re-run strict comparison with frozen ADR-0044/0045 snapshot
    res_matches: list[dict] = []
    res_contra: list[dict] = []
    res_tensions: list[dict] = []
    res_temp: list[dict] = []
    res_div: list[dict] = []
    for sa, sb in itertools.combinations([s.slug for s in SOURCES], 2):
        ga, gb = graphs[sa], graphs[sb]
        by_a = {a.assertion_id: a for a in ga.assertions}
        by_b = {b.assertion_id: b for b in gb.assertions}
        cmp = compare_graphs(
            lc,
            ga,
            gb,
            require_participant_overlap=True,
            min_participant_overlap=0.25,
            resolution=final_snap,
            doc_a_id=sa,
            doc_b_id=sb,
        )
        for bucket, items in (
            (res_matches, cmp.matches),
            (res_contra, cmp.polarity_contradictions),
            (res_tensions, cmp.overlap_tensions),
            (res_temp, cmp.temporal_changes),
            (res_div, cmp.modality_divergences),
        ):
            for it in items:
                bucket.append(
                    {
                        "doc_a": sa,
                        "doc_b": sb,
                        "span_a": by_a[it.assertion_a_id].target_span,
                        "span_b": by_b[it.assertion_b_id].target_span,
                        **it.model_dump(),
                    }
                )

    print("\n=== BEFORE vs. AFTER (Strict Participant-Anchored, overlap >= 0.25) ===")
    print(
        f"  Arm A (Baseline, resolution=None):    matches={base_matches}, contradictions={base_contra}, "
        f"overlap_tensions={base_tension}, temporal_changes={base_temp}, divergences={base_div}"
    )
    print(
        f"  Arm B (ADR-0044/0045 snapshot):       matches={len(res_matches)}, contradictions={len(res_contra)}, "
        f"overlap_tensions={len(res_tensions)}, temporal_changes={len(res_temp)}, divergences={len(res_div)}"
    )

    print("\n=== PROMOTED STRICT CONTRADICTIONS & OVERLAP TENSIONS (Arm B) ===")
    for label, bucket in (("STRICT CONTRADICTION", res_contra), ("OVERLAP TENSION", res_tensions)):
        for item in bucket:
            roles = "; ".join(
                f"{r['shared_role']}:{r['filler_a']}~{r['filler_b']}({r['match_relation']})" for r in item["aligned_roles"]
            )
            print(
                f"  [{label}] [{item['doc_a']}] {item['span_a']!r}({item['canonical_a']}) <-> "
                f"[{item['doc_b']}] {item['span_b']!r}({item['canonical_b']}) "
                f"| via={item['vocabulary_match_via']} | reason={item['reason']} | overlap={item['participant_overlap']} | {roles}"
            )

    print("\n=== PROMOTED MODALITY DIVERGENCES (Arm B) ===")
    for item in res_div:
        roles = "; ".join(f"{r['shared_role']}:{r['filler_a']}~{r['filler_b']}({r['filler_match']})" for r in item["aligned_roles"])
        print(
            f"  [{item['doc_a']}] {item['span_a']!r}({item['canonical_a']}) <-> "
            f"[{item['doc_b']}] {item['span_b']!r}({item['canonical_b']}) "
            f"| via={item['vocabulary_match_via']} | overlap={item['participant_overlap']} | {roles}"
        )

    # Save retained prototype report
    out_dir = _REPO_ROOT / "evaluation" / "uap_resolver_prototype"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "extract_cost_usd": extract_cost,
        "adjudicate_cost_usd": adj_cost,
        "total_cost_usd": round(extract_cost + adj_cost, 6),
        "extract_s": extract_s,
        "total_assertions": total_assertions,
        "total_refs": total_refs,
        "bare_pronouns": bare_pronouns,
        "resolved_pronouns": resolved_pronouns,
        "ref_kind_counts": ref_kind_counts,
        "quant_counts": quant_counts,
        "baseline_strict": {
            "matches": base_matches,
            "contradictions": base_contra,
            "overlap_tensions": base_tension,
            "temporal_changes": base_temp,
            "divergences": base_div,
        },
        "resolved_strict": {
            "matches": len(res_matches),
            "contradictions": len(res_contra),
            "overlap_tensions": len(res_tensions),
            "temporal_changes": len(res_temp),
            "divergences": len(res_div),
        },
        "independent_source_count": final_snap.independent_source_count,
        "identity_verdicts": [
            {"a": ta, "b": tb, "verdict": v, "confidence": round(c, 4), "part_of_direction": p}
            for ta, tb, v, c, p in id_res
        ],
        "concept_relations": [
            {"a": ta, "b": tb, "relation": r, "confidence": round(c, 4)}
            for ta, tb, r, c in con_res
        ],
        "part_of_edges": [e.model_dump() for e in final_snap.entity_relations],
        "promoted_contradictions": res_contra,
        "promoted_overlap_tensions": res_tensions,
        "promoted_temporal_changes": res_temp,
        "promoted_divergences": res_div,
        "promoted_matches": res_matches,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    md = [
        "# ADR-0044/0045 Prototype Evaluation: Local Coref, Reversible Resolver & Graded Bi-Temporal Comparison",
        "",
        f"- **Corpus:** Exact 5 verbatim CC BY-SA UAP excerpts from `evaluation/uap_framing_study/` (`{final_snap.independent_source_count}` independent syndication groups)",
        f"- **Cost:** `${extract_cost:.5f}` extraction + `${adj_cost:.5f}` Jev adjudication = **`${extract_cost + adj_cost:.5f}` total**",
        f"- **Local coreference:** `{resolved_pronouns} / {bare_pronouns}` bare pronouns resolved to verified in-passage antecedents",
        f"- **Reference kinds:** `{ref_kind_counts}` | **Quantifiers:** `{quant_counts}`",
        "",
        "## Before vs. After (`compare_graphs(require_participant_overlap=True, min_participant_overlap=0.25)`)",
        "",
        "| Arm | Anchored Matches | Strict Contradictions | Overlap Tensions | Temporal Changes | Divergences |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        f"| **Arm A — Baseline (`resolution=None`)** | `{base_matches}` | `{base_contra}` | `{base_tension}` | `{base_temp}` | `{base_div}` |",
        f"| **Arm B — ADR-0044/0045 Frozen Snapshot** | `{len(res_matches)}` | `{len(res_contra)}` | `{len(res_tensions)}` | `{len(res_temp)}` | `{len(res_div)}` |",
        "",
        "## Adjudicated Identity & Directed `PART_OF` Verdicts",
        "",
        "| Entity A | Entity B | Identity Verdict | Directed `lc.state:part_of` | Confidence |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for ta, tb, v, conf, p in id_res:
        md.append(f"| `{ta}` | `{tb}` | `{v}` | `{p}` | `{conf:.2f}` |")
    md += [
        "",
        "## Adjudicated Generic/Quantified Concept Relations",
        "",
        "| Concept A | Concept B | Relation | Confidence |",
        "| --- | --- | --- | ---: |",
    ]
    for ta, tb, r, conf in con_res:
        md.append(f"| `{ta}` | `{tb}` | `{r}` | `{conf:.2f}` |")
    md += [
        "",
        "## Promoted Strict Contradictions & Overlap Tensions (Arm B)",
        "",
        "| Grade | Source A | Source B | Span A -> B | Matched Via | Reason | Overlap | Aligned Roles |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- |",
    ]
    for grade, bucket in (("`polarity_contradiction`", res_contra), ("`overlap_tension`", res_tensions)):
        for it in bucket:
            roles = "; ".join(f"`{r['shared_role']}`: `{r['filler_a']}` ~ `{r['filler_b']}` ({r['match_relation']})" for r in it["aligned_roles"]) or "—"
            md.append(
                f"| {grade} | `{it['doc_a']}` | `{it['doc_b']}` | `{it['span_a']}` (`{it['canonical_a']}`) <-> `{it['span_b']}` (`{it['canonical_b']}`) | "
                f"`{it['vocabulary_match_via']}` | `{it['reason']}` | `{it['participant_overlap']:.2f}` | {roles} |"
            )
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
