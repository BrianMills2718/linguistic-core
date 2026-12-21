"""Track 1: Real-world unscripted public-document evaluation on live Wikipedia articles.

Fetches 6 real CC BY-SA Wikipedia summaries (Microsoft, Activision Blizzard,
Acquisition of Activision Blizzard by Microsoft, Satya Nadella, WhatsApp, Meta Platforms),
runs `MultiEventExtractor` independently on each article, and runs `compare_graphs()`
across related article pairs to measure real-world cross-document matching, role
alignment, and unscripted failure modes.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core import (
    ExtractedGraphV1,
    JevSumoRouter,
    LinguisticCoreV2,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
    compare_graphs,
)

WIKI_PAGES: tuple[str, ...] = (
    "Acquisition_of_Activision_Blizzard_by_Microsoft",
    "Activision_Blizzard",
    "Microsoft",
    "Satya_Nadella",
    "WhatsApp",
    "Meta_Platforms",
)

COMPARE_PAIRS: tuple[tuple[str, str], ...] = (
    ("WhatsApp", "Meta_Platforms"),
    ("Acquisition_of_Activision_Blizzard_by_Microsoft", "Microsoft"),
    ("Acquisition_of_Activision_Blizzard_by_Microsoft", "Activision_Blizzard"),
    ("Satya_Nadella", "Microsoft"),
)


def _fetch_wikipedia_summary(title: str) -> tuple[str, str]:
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
    req = urllib.request.Request(url, headers={"User-Agent": "linguistic-core-eval/0.5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data.get("title") or title), str(data.get("extract") or "").strip()


def main() -> int:
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, _REPO_ROOT / "data" / "sumo_plus.db")
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=6)

    docs: dict[str, tuple[str, str]] = {}
    for slug in WIKI_PAGES:
        docs[slug] = _fetch_wikipedia_summary(slug)

    print(f"Extracting {len(docs)} real Wikipedia summaries...", flush=True)
    t0 = time.perf_counter()
    graphs: dict[str, ExtractedGraphV1] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {slug: pool.submit(extractor.extract, text) for slug, (_title, text) in docs.items()}
        for slug, fut in futs.items():
            graphs[slug] = fut.result()
    wall_s = round(time.perf_counter() - t0, 2)

    total_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)
    total_assertions = sum(len(g.assertions) for g in graphs.values())
    total_nested = sum(
        1 for g in graphs.values() for a in g.assertions for b in a.bindings if b.filler.filler_kind == "relation_assertion"
    )
    total_states = sum(1 for g in graphs.values() for a in g.assertions if a.canonical_kind == "state_relation")
    total_none = sum(1 for g in graphs.values() for a in g.assertions if a.canonical_kind == "none")

    md = [
        "# Real Public-Document Evaluation (Live Wikipedia Articles)",
        "",
        f"- **Source:** Live English Wikipedia REST summaries (CC BY-SA 4.0) across `{len(WIKI_PAGES)}` real unscripted articles",
        f"- **Pack & Pipeline:** `linguistic_core@{lc.version}` + `MultiEventExtractor` (`{decomposer.model}` + OpenRouter Jev `~typesafe/jev-latest`) + `compare_graphs()`",
        f"- **Totals:** `{total_assertions}` assertions, `{total_nested}` nested links, `{total_states}` direct states, `{total_none}` `NONE` routes, **`${total_cost:.5f}` total** (`{wall_s}s` wall time)",
        "",
    ]

    summary_docs = []
    for slug in WIKI_PAGES:
        title, text = docs[slug]
        g = graphs[slug]
        print(f"\n=== {title} ({len(g.assertions)} assertions, ${g.total_cost_usd:.5f}, {g.latency_s:.2f}s) ===")
        md.append(f"## {title}")
        md.append(f"> {text}")
        md.append("")
        md.append("| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |")
        md.append("| --- | --- | --- | --- | --- | --- | --- |")
        rows = []
        for a in g.assertions:
            scope_s = f"{a.scope.polarity}/{a.scope.modality}/{a.scope.aspect}"
            b_strs = [
                f"`{b.role_definition_id.split('.')[-1]}` -> "
                + (f"**`{b.filler.filler_id}`**" if b.filler.filler_kind == "relation_assertion" else f"`{b.filler.filler_id}`")
                for b in a.bindings
            ]
            u_strs = [f"`{u.text}`" for u in a.unmapped_modifiers]
            cs_s = ", ".join(f"`{s}`" for s in a.related_state_ids) or "—"
            print(f"  [{a.assertion_id}] {a.target_span!r:26s} -> {a.canonical_id:28s} | {scope_s:26s} | {b_strs}")
            md.append(
                f"| `{a.assertion_id}` | `{a.target_span}` | `{a.canonical_id}` | `{scope_s}` | "
                f"{'; '.join(b_strs) or '—'} | {cs_s} | {'; '.join(u_strs) or '—'} |"
            )
            rows.append(
                {
                    "id": a.assertion_id,
                    "span": a.target_span,
                    "canonical_id": a.canonical_id,
                    "kind": a.canonical_kind,
                    "scope": a.scope.model_dump(),
                    "related_state_ids": list(a.related_state_ids),
                    "bindings": [b.model_dump() for b in a.bindings],
                    "unmapped": [u.model_dump() for u in a.unmapped_modifiers],
                }
            )
        md.append("")
        summary_docs.append(
            {
                "slug": slug,
                "title": title,
                "char_count": len(text),
                "assertion_count": len(g.assertions),
                "cost_usd": g.total_cost_usd,
                "latency_s": g.latency_s,
                "assertions": rows,
            }
        )

    md.append("## Cross-Document Comparison (`compare_graphs(require_participant_overlap=True)`)")
    md.append("")
    md.append("| Doc A | Doc B | Relation | Assertion A -> B | Matched Via | Participant Overlap | Aligned Roles |")
    md.append("| --- | --- | --- | --- | --- | ---: | --- |")
    print("\n=== Cross-Document Comparison (`compare_graphs`, require_participant_overlap=True) ===")
    pair_summaries = []
    for sa, sb in COMPARE_PAIRS:
        cmp = compare_graphs(lc, graphs[sa], graphs[sb], require_participant_overlap=True, min_participant_overlap=0.25)
        all_hits = [*cmp.matches, *cmp.polarity_contradictions, *cmp.modality_divergences]
        print(f"  {sa} <-> {sb}: matches={len(cmp.matches)}, contradictions={len(cmp.polarity_contradictions)}, divergences={len(cmp.modality_divergences)}")
        for h in all_hits:
            ar = "; ".join(f"`{r.shared_role}`: `{r.filler_a}` ~ `{r.filler_b}`" for r in h.aligned_roles) or "—"
            print(f"    [{h.relation}] {h.canonical_a}({h.assertion_a_id}) <-> {h.canonical_b}({h.assertion_b_id}) via {h.vocabulary_match_via} (overlap={h.participant_overlap})")
            md.append(
                f"| `{sa}` | `{sb}` | `{h.relation}` | `{h.canonical_a}` (`{h.assertion_a_id}`) <-> `{h.canonical_b}` (`{h.assertion_b_id}`) | "
                f"`{h.vocabulary_match_via}` | `{h.participant_overlap:.2f}` | {ar} |"
            )
        pair_summaries.append(
            {
                "doc_a": sa,
                "doc_b": sb,
                "matches": [m.model_dump() for m in cmp.matches],
                "polarity_contradictions": [m.model_dump() for m in cmp.polarity_contradictions],
                "modality_divergences": [m.model_dump() for m in cmp.modality_divergences],
            }
        )

    out_dir = _REPO_ROOT / "evaluation" / "real_wikipedia_eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "decomposer_model": decomposer.model,
        "docs_run": len(docs),
        "wall_s": wall_s,
        "total_cost_usd": total_cost,
        "total_assertions": total_assertions,
        "total_nested_links": total_nested,
        "total_states": total_states,
        "total_none": total_none,
        "docs": summary_docs,
        "comparisons": pair_summaries,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nSUMMARY: {len(docs)} real Wikipedia docs | {total_assertions} assertions | {total_nested} nested | ${total_cost:.5f} | {wall_s}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
