"""Compile and optionally two-model-verify a v2 vertical slice on top of `glazing` + SUMO."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.glazing_compiler_v1 import compile_vertical_slice
from linguistic_core.multi_model_verifier_v1 import verify_vertical_slice

DEFAULT_LEMMAS = (
    # Acquisition & commercial transfer
    "buy",
    "acquire",
    "purchase",
    "sell",
    "obtain",
    "pay",
    "rent",
    "borrow",
    "lend",
    "steal",
    # General transfer
    "give",
    "receive",
    "send",
    "transfer",
    "donate",
    "grant",
    "deliver",
    # Communication & stance
    "say",
    "tell",
    "ask",
    "claim",
    "argue",
    "promise",
    "refuse",
    "agree",
    "announce",
    "report",
    "explain",
    "warn",
    "deny",
)


def _strip_markup(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text).strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--glazing-data-dir",
        type=Path,
        default=Path(os.environ.get("GLAZING_DATA_DIR", str(Path.home() / ".local/share/glazing"))),
    )
    parser.add_argument(
        "--sumo-root",
        type=Path,
        default=Path(os.environ.get("SUMO_ROOT", "data/sumo")),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("out/vertical_slice_v1"),
    )
    parser.add_argument("--no-llm", action="store_true", help="Compile deterministic slice only.")
    parser.add_argument("--model-a", default="openrouter/openai/gpt-6-luna")
    parser.add_argument("--model-b", default="openrouter/deepseek/deepseek-v4-flash")
    parser.add_argument("--max-budget", type=float, default=1.0)
    args = parser.parse_args(argv)

    pack = compile_vertical_slice(
        DEFAULT_LEMMAS,
        glazing_data_dir=args.glazing_data_dir,
        sumo_root=args.sumo_root,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "slice_deterministic.json").write_text(
        pack.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    n_pred = len(pack.predicates)
    n_with_fn = sum(bool(p.framenet_links) for p in pack.predicates)
    n_with_vn = sum(bool(p.verbnet_links) for p in pack.predicates)
    n_with_sumo = sum(bool(p.sumo_links) for p in pack.predicates)
    n_fn_links = sum(len(p.framenet_links) for p in pack.predicates)
    n_gaps = sum(not p.framenet_links and bool(p.framenet_gap_candidates) for p in pack.predicates)
    print(
        f"Compiled {n_pred} rolesets across {len(DEFAULT_LEMMAS)} lemmas: "
        f"FN={n_with_fn} ({n_fn_links} links), VN={n_with_vn}, SUMO={n_with_sumo}, "
        f"FN_gaps={n_gaps}, hierarchy_edges={len(pack.hierarchy_edges)}"
    )

    if args.no_llm:
        return 0

    os.environ["GLAZING_DATA_DIR"] = str(args.glazing_data_dir)
    from glazing.framenet.loader import FrameNetLoader

    fn = FrameNetLoader()
    frame_defs = {
        f.name: (
            _strip_markup(f.definition.plain_text if f.definition else "")[:400],
            tuple(fe.name for fe in f.frame_elements if getattr(fe, "core_type", "") == "Core"),
        )
        for f in fn.frames
    }
    verified_pack, summary = verify_vertical_slice(
        pack,
        frame_defs,
        model_a=args.model_a,
        model_b=args.model_b,
        max_budget=args.max_budget,
    )
    (args.out_dir / "slice_verified.json").write_text(
        verified_pack.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "verification_summary.json").write_text(
        summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    # Render concise Markdown report
    audit_verified = sum(r.provenance == "two_model_verified" for r in summary.audited_native_links)
    audit_rejected = sum(r.provenance == "rejected_by_two_models" for r in summary.audited_native_links)
    audit_disagreed = sum(r.provenance == "two_model_disagreed" for r in summary.audited_native_links)
    gap_filled = sum(r.provenance == "two_model_verified" for r in summary.gap_fill_results)
    gap_none = sum(r.provenance == "unresolved" for r in summary.gap_fill_results)
    gap_disagreed = sum(r.provenance == "two_model_disagreed" for r in summary.gap_fill_results)

    lines = [
        "# Linguistic Core v2 Vertical Slice — Verification Report",
        "",
        f"- Models: `{summary.model_a}` vs `{summary.model_b}`",
        f"- Rolesets compiled: **{n_pred}** across {len(DEFAULT_LEMMAS)} lemmas",
        f"- Native coverage before LLM: FrameNet={n_with_fn}/{n_pred} ({n_fn_links} links), VerbNet={n_with_vn}/{n_pred}, SUMO={n_with_sumo}/{n_pred}",
        f"- FrameNet specificity-hierarchy edges extracted (with role transforms): **{len(pack.hierarchy_edges)}**",
        f"- **Native FrameNet link audit ({len(summary.audited_native_links)} links):** {audit_verified} verified, {audit_rejected} rejected by both models, {audit_disagreed} disagreed",
        f"- **FrameNet gap-fill ({len(summary.gap_fill_results)} unlinked rolesets):** {gap_filled} filled with two-model agreement, {gap_none} confirmed none, {gap_disagreed} disagreed",
        f"- **Total LLM cost:** `${summary.total_cost_usd:.4f}`",
        "",
        "## Native links rejected or disagreed (caught by two-model audit)",
        "",
    ]
    for r in summary.audited_native_links:
        if r.provenance != "two_model_verified":
            lines.append(
                f"- `{r.propbank_id}` → `{r.frame_name}` (**{r.provenance}**): "
                f"A=`{r.judgment_a.relation}` ({r.judgment_a.rationale[:120]}) | "
                f"B=`{r.judgment_b.relation}` ({r.judgment_b.rationale[:120]})"
            )
    lines.extend(["", "## Gap-fills accepted by both models", ""])
    for r in summary.gap_fill_results:
        if r.provenance == "two_model_verified":
            lines.append(
                f"- `{r.propbank_id}` → `{r.selected_frame}` (`{r.reconciled_relation}`)"
            )
    (args.out_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"Verified! Audit: {audit_verified} ok / {audit_rejected} rejected / {audit_disagreed} disagreed | "
        f"Gaps: {gap_filled} filled / {gap_none} none / {gap_disagreed} disagreed | cost=${summary.total_cost_usd:.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
