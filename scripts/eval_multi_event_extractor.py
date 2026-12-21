"""Live end-to-end verification of Milestone B (`MultiEventExtractor`).

Runs raw sentences and multi-sentence passages through the full 3-stage pipeline:
  Stage 1: OpenRouterMentionDecomposer (`anthropic/claude-haiku-5.5`, surface spans + nesting)
  Stage 2: JevSumoRouter (`~typesafe/jev-latest`, SUMO Merge.kif routing + bundled scope)
  Stage 3: Jev canonical role-slot binding + graph validation + structural projection
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.jev_sumo_router import JevSumoRouter
from linguistic_core.multi_event_extractor import (
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
)
from linguistic_core.v2_query import LinguisticCoreV2

CASES: tuple[tuple[str, str, str], ...] = (
    (
        "ME01_multi_sentence_idiom_fire",
        "Multi-sentence idiom (firing context)",
        "Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax.",
    ),
    (
        "ME02_multi_sentence_idiom_give",
        "Multi-sentence idiom (literal woodcutting context)",
        "The cabin was running low on firewood before the storm. On Friday, Acme gave Jane the ax and a rope.",
    ),
    (
        "ME03_nested_cancel",
        "Nested cancellation (reified merger)",
        "Under antitrust pressure, Acme called off the merger with Beta.",
    ),
    (
        "ME04_nested_announce",
        "Nested announcement (reified acquisition)",
        "In a press release today, Acme announced the acquisition of Beta.",
    ),
    (
        "ME05_nested_denial",
        "Nested denial (reified acquisition)",
        "Acme denied that it acquired Beta.",
    ),
    (
        "ME06_multi_state_and_verb_state",
        "Multiple persistent states + verb-expressed state cross-link",
        "Alice works for Acme, which is headquartered in Austin, and she wears a blue wool coat.",
    ),
)


def main() -> int:
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, _REPO_ROOT / "data" / "sumo_plus.db")
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer)

    t0 = time.perf_counter()
    records = []
    md_lines = [
        "# Milestone B — End-to-End Multi-Event Extraction Verification",
        "",
        f"- **Pack:** `linguistic_core@{lc.version}` (`9,435` predicates, `138` state relations, `33` cross-linked states)",
        f"- **Stage 1 Decomposer:** `{decomposer.model}` (surface spans + nesting only; zero ontology IDs)",
        "- **Stage 2 Router + Stage 3 Role Binder:** OpenRouter Jev (`~typesafe/jev-latest`) over unmodified SUMO `Merge.kif`",
        "",
    ]

    total_cost = 0.0
    total_assertions = 0
    total_nested_links = 0

    for cid, label, text in CASES:
        graph = extractor.extract(text)
        proj = graph.to_structural_projection()
        total_cost += graph.total_cost_usd
        total_assertions += len(graph.assertions)
        nested_here = sum(
            1
            for a in graph.assertions
            for b in a.bindings
            if b.filler.filler_kind == "relation_assertion"
        )
        total_nested_links += nested_here

        print(f"\n=== {cid}: {label} (cost=${graph.total_cost_usd:.5f}, {graph.latency_s:.2f}s) ===")
        print(f"  Text: {text}")
        md_lines.append(f"## {label}")
        md_lines.append(f"> {text}")
        md_lines.append("")
        md_lines.append("| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |")
        md_lines.append("| --- | --- | --- | --- | --- | --- | --- |")

        assertion_dicts = []
        for a in graph.assertions:
            scope_str = f"{a.scope.polarity} / {a.scope.modality} / {a.scope.aspect}"
            bind_strs = [
                f"`{b.role_definition_id.split('.')[-1]}` -> "
                + (
                    f"**event `{b.filler.filler_id}`**"
                    if b.filler.filler_kind == "relation_assertion"
                    else f"`{b.filler.filler_id}`"
                )
                for b in a.bindings
            ]
            unmap_strs = [f"`{u.text}` ({u.reason})" for u in a.unmapped_modifiers]
            rel_states_str = ", ".join(f"`{s}`" for s in a.related_state_ids) or "—"
            print(
                f"  [{a.assertion_id}] '{a.target_span}' -> {a.canonical_id} ({a.top_kind}) | "
                f"scope=({scope_str}) | bindings={bind_strs} | states={list(a.related_state_ids)} | unmapped={unmap_strs}"
            )
            md_lines.append(
                f"| `{a.assertion_id}` | `{a.target_span}` | `{a.canonical_id}` | `{scope_str}` | "
                f"{'; '.join(bind_strs) or '—'} | {rel_states_str} | {'; '.join(unmap_strs) or '—'} |"
            )
            assertion_dicts.append(
                {
                    "assertion_id": a.assertion_id,
                    "target_span": a.target_span,
                    "canonical_id": a.canonical_id,
                    "canonical_kind": a.canonical_kind,
                    "top_kind": a.top_kind,
                    "scope": a.scope.model_dump(),
                    "related_state_ids": list(a.related_state_ids),
                    "bindings": [b.model_dump() for b in a.bindings],
                    "unmapped_modifiers": [u.model_dump() for u in a.unmapped_modifiers],
                }
            )

        md_lines.append("")
        md_lines.append(
            f"*Cost:* `${graph.total_cost_usd:.5f}` (`Stage 1: ${graph.decomposer_cost_usd:.5f}`, "
            f"`Jev Stages 2+3: ${graph.jev_cost_usd:.5f}`) · *Latency:* `{graph.latency_s:.2f}s` · "
            f"*Structural projection:* `{len(proj.assertions)}` `RelationAssertionV1` objects "
            f"(`omitted={len(proj.omitted_assertion_ids)}`, `degraded_refs={proj.degraded_dangling_refs}`)."
        )
        md_lines.append("")
        records.append(
            {
                "id": cid,
                "label": label,
                "text": text,
                "decomposer_cost_usd": graph.decomposer_cost_usd,
                "jev_cost_usd": graph.jev_cost_usd,
                "total_cost_usd": graph.total_cost_usd,
                "latency_s": graph.latency_s,
                "nested_links": nested_here,
                "projection_count": len(proj.assertions),
                "omitted_assertion_ids": list(proj.omitted_assertion_ids),
                "assertions": assertion_dicts,
            }
        )

    wall_s = round(time.perf_counter() - t0, 2)
    out_dir = _REPO_ROOT / "evaluation" / "milestone_b_multi_event"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "decomposer_model": decomposer.model,
        "cases_run": len(CASES),
        "total_assertions": total_assertions,
        "total_nested_links": total_nested_links,
        "total_cost_usd": round(total_cost, 6),
        "wall_s": wall_s,
        "cases": records,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    md_lines.insert(
        5,
        f"- **Totals across `{len(CASES)}` passages:** `{total_assertions}` extracted assertions, "
        f"`{total_nested_links}` nested `relation_assertion` links, `${total_cost:.5f}` total cost, `{wall_s}s` wall time.",
    )
    (out_dir / "REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(
        f"\nSUMMARY: {len(CASES)} passages | {total_assertions} assertions | "
        f"{total_nested_links} nested links | cost=${total_cost:.5f} | wall={wall_s}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
