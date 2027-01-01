"""Build the full linguistic_core v2 pack (PropBank 3.4 + FrameNet 1.7 + VerbNet 3.4 + WordNet + SUMO)."""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib import require_staging_directory
from linguistic_core.glazing_compiler_v1 import (
    compile_full_pack,
    export_v2_pack,
    load_approved_sumo_terms,
)
from linguistic_core.multi_model_verifier_v1 import verify_vertical_slice
from linguistic_core.state_relations_v1 import CANONICAL_STATE_RELATIONS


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
    parser.add_argument("--work-dir", type=Path, default=Path("out/full_v2"))
    parser.add_argument("--export-pack-dir", type=Path, default=None)
    parser.add_argument("--version", default="0.4.0")
    parser.add_argument("--verbs-only", action="store_true")
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--model-a", default="openrouter/openai/gpt-6-luna")
    parser.add_argument("--model-b", default="openrouter/deepseek/deepseek-v4-flash")
    parser.add_argument("--model-c", default="openrouter/anthropic/claude-haiku-5.5")
    parser.add_argument("--max-workers", type=int, default=16)
    parser.add_argument("--max-total-cost", type=float, default=4.5)
    args = parser.parse_args(argv)
    if args.export_pack_dir is not None:
        require_staging_directory(args.export_pack_dir)

    approved_sumo_terms = load_approved_sumo_terms(
        _REPO_ROOT / "data" / "sumo_plus.db",
        _REPO_ROOT / "docs" / "runs" / "artifacts" / "plan0147_sumo_module_publication_v2.json",
    )
    pack = compile_full_pack(
        glazing_data_dir=args.glazing_data_dir,
        sumo_root=args.sumo_root,
        verbs_only=args.verbs_only,
        approved_sumo_terms=approved_sumo_terms,
    )
    args.work_dir.mkdir(parents=True, exist_ok=True)
    n_pred = len(pack.predicates)
    n_with_fn = sum(bool(p.framenet_links) for p in pack.predicates)
    n_fn_links = sum(len(p.framenet_links) for p in pack.predicates)
    n_vn = sum(bool(p.verbnet_links) for p in pack.predicates)
    n_sumo = sum(bool(p.sumo_links) for p in pack.predicates)
    n_gaps = sum(not p.framenet_links and bool(p.framenet_gap_candidates) for p in pack.predicates)
    print(
        f"Compiled full pack: {n_pred} rolesets ({len(pack.lemmas)} lemmas) | "
        f"FN={n_with_fn} ({n_fn_links} links), VN={n_vn}, SUMO={n_sumo}, "
        f"FN_gaps={n_gaps}, hierarchy_edges={len(pack.hierarchy_edges)}",
        flush=True,
    )

    final_pack = pack
    if not args.no_llm:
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
        final_pack, summary = verify_vertical_slice(
            pack,
            frame_defs,
            model_a=args.model_a,
            model_b=args.model_b,
            model_c=args.model_c or None,
            max_workers=args.max_workers,
            max_budget=args.max_total_cost,
            max_total_cost=args.max_total_cost,
            checkpoint_dir=args.work_dir / "checkpoints",
            trace_prefix="lc-v2-full",
            progress_every=250,
        )
        audit_counts = Counter(r.provenance for r in summary.audited_native_links)
        gap_counts = Counter(r.provenance for r in summary.gap_fill_results)
        report = [
            f"# Linguistic Core {args.version} Full Build Report",
            "",
            f"- Models: `{summary.model_a}`, `{summary.model_b}`, tie-breaker=`{summary.model_c}`",
            f"- Rolesets compiled: **{n_pred}** ({len(pack.lemmas)} lemmas)",
            f"- Native coverage before LLM: FrameNet={n_with_fn}/{n_pred} ({n_fn_links} links), VerbNet={n_vn}/{n_pred}, SUMO={n_sumo}/{n_pred}",
            f"- FrameNet specificity-hierarchy edges: **{len(pack.hierarchy_edges)}**",
            f"- **Native FrameNet audit ({len(summary.audited_native_links)}):** {dict(audit_counts)}",
            f"- **FrameNet gap-fill ({len(summary.gap_fill_results)}):** {dict(gap_counts)}",
            f"- **Total LLM cost:** `${summary.total_cost_usd:.4f}`",
        ]
        (args.work_dir / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
        print(
            f"Done! Audit={dict(audit_counts)} | Gaps={dict(gap_counts)} | cost=${summary.total_cost_usd:.4f}",
            flush=True,
        )

    if args.export_pack_dir is not None:
        hashes = export_v2_pack(
            final_pack,
            args.export_pack_dir,
            version=args.version,
            state_relations=CANONICAL_STATE_RELATIONS,
        )
        print(f"Exported v2 pack to {args.export_pack_dir} ({len(hashes)} JSONL files + manifest.yaml)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
