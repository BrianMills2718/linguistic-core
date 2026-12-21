"""Evaluate linguistic_core@0.4.0 paraphrase invariance & hierarchy roll-up on the 66-pair key.

Compares three deterministic matching strategies over extracted events:
1. `exact_propbank`   — flat PropBank ID + scope + actor/target match (baseline; under-collapses)
2. `shared_framenet`  — shared verified FrameNet frame + scope + actor/target match
3. `hierarchy_rollup` — shared FrameNet frame OR common ancestor via `LinguisticCoreV2.roll_up()`
                        (depth <= 2) + scope + actor/target match
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.v2_query import LinguisticCoreV2


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExtractedEventV2(_Strict):
    propbank_id: str = Field(
        description="Selected PropBank roleset ID from the candidate list (e.g. 'buy.01'), or 'NONE'."
    )
    actor: str = Field(
        description="Normalized lowercase primary actor/agent/subject (e.g. 'acme', 'gunmen', 'ceo'), or ''."
    )
    target: str = Field(
        description="Normalized lowercase primary target/patient/object/recipient (e.g. 'beta', 'diplomat'), or ''."
    )
    polarity: Literal["affirmed", "negated"]
    modality: Literal["actual", "agreed", "planned", "possible", "attempted", "required"]
    aspect: Literal["completed", "ongoing", "prospective"]


_WORD_RE = re.compile(r"[a-z]{3,}")
_STOP = frozenset({"the", "and", "for", "with", "that", "this", "from", "into", "was", "were", "has", "had", "have", "its", "their", "his", "her"})


def _candidate_predicates(sentence: str, lc: LinguisticCoreV2, max_cands: int = 18) -> list[str]:
    words = [w for w in _WORD_RE.findall(sentence.lower()) if w not in _STOP]
    # Also include simple morphological stems (strip -ed, -ing, -s, -ion)
    probes: list[str] = []
    for w in words:
        probes.append(w)
        if w.endswith("ed") and len(w) > 4:
            probes.extend([w[:-2], w[:-1]])
        if w.endswith("ing") and len(w) > 5:
            probes.extend([w[:-3], w[:-3] + "e"])
        if w.endswith("s") and len(w) > 4:
            probes.append(w[:-1])
        if w.endswith("tion") and len(w) > 6:
            probes.extend([w[:-4] + "te", w[:-3] + "e"])

    seen: set[str] = set()
    out: list[str] = []
    for tok in probes:
        for pred in (*lc.find_by_lemma(tok), *lc.find_by_alias(tok)):
            if pred.propbank_id not in seen:
                seen.add(pred.propbank_id)
                fn_list = [l.target_id for l in pred.verified_framenet_links()][:2]
                out.append(f"{pred.propbank_id} ({pred.name}) [FN={','.join(fn_list) or 'none'}]")
                if len(out) >= max_cands:
                    return out
    return out


def _norm_ent(s: str) -> str:
    s = re.sub(r"\b(the|a|an|corp|corporation|inc|ltd|company)\b", " ", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _entities_match(a: ExtractedEventV2, b: ExtractedEventV2) -> bool:
    return _norm_ent(a.actor) == _norm_ent(b.actor) and _norm_ent(a.target) == _norm_ent(b.target)


def _scope_matches(a: ExtractedEventV2, b: ExtractedEventV2) -> bool:
    return a.polarity == b.polarity and a.modality == b.modality and a.aspect == b.aspect


def _frame_closure(propbank_id: str, lc: LinguisticCoreV2, max_depth: int) -> set[str]:
    pred = lc.get_predicate(propbank_id)
    if pred is None:
        return set()
    frames = {l.target_id for l in pred.verified_framenet_links()}
    if max_depth > 0:
        for step in lc.roll_up(pred.predicate_id, max_depth=max_depth):
            if step.to_frame not in {"Event", "State", "Activity", "Action"}:
                frames.add(step.to_frame)
    return frames


def _score(preds: list[bool], golds: list[bool]) -> dict[str, float | int]:
    tp = sum(p and g for p, g in zip(preds, golds))
    fp = sum(p and not g for p, g in zip(preds, golds))
    fn = sum(not p and g for p, g in zip(preds, golds))
    tn = sum(not p and not g for p, g in zip(preds, golds))
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return {
        "tp": tp,
        "fp_over_collapse": fp,
        "fn_under_collapse": fn,
        "tn": tn,
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.4.0",
    )
    parser.add_argument(
        "--key-path",
        type=Path,
        default=_REPO_ROOT / "evaluation" / "_archive" / "canonicalization" / "canonicalization_key.jsonl",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("out/paraphrase_eval_v2"))
    parser.add_argument("--model", default="openrouter/anthropic/claude-haiku-5.5")
    parser.add_argument("--max-workers", type=int, default=12)
    args = parser.parse_args(argv)

    from llm_client import call_llm_structured

    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    pairs = [json.loads(l) for l in args.key_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    run_id = int(time.time())

    def _extract_one(pair_id: str, side: str, sentence: str) -> tuple[ExtractedEventV2, float]:
        cands = _candidate_predicates(sentence, lc)
        prompt = (
            "Extract the primary event from this sentence into the canonical PropBank roleset.\n"
            f"Sentence: {sentence}\n\n"
            "Candidate PropBank rolesets from linguistic_core@0.4.0:\n"
            + ("\n".join(f"- {c}" for c in cands) if cands else "- (none found; use NONE)")
            + "\n\nRules:\n"
            "- Pick the most accurate PropBank roleset ID from the list (or 'NONE' if none fits).\n"
            "- Normalize passive voice and nominalizations so `actor` is the semantic agent/doer "
            "(e.g., in 'Beta was acquired by Acme' or 'Beta's acquisition by Acme', actor='acme', target='beta').\n"
            "- Distinguish modality carefully: 'agreed to acquire' -> modality='agreed', aspect='prospective'; "
            "'acquired' -> modality='actual', aspect='completed'."
        )
        ev, meta = call_llm_structured(
            args.model,
            [{"role": "user", "content": prompt}],
            ExtractedEventV2,
            fallback_models=[],
            reasoning_effort="none",
            task="linguistic_core_paraphrase_eval",
            trace_id=f"lc-para-{run_id}:{pair_id}:{side}",
            max_budget=0.5,
            model_justification="Paraphrase invariance and hierarchy roll-up benchmark on 66-pair key",
        )
        cost = getattr(meta, "cost", 0.0) or 0.0
        return ev, float(cost)

    jobs = [(p["id"], "a", p["a"]) for p in pairs] + [(p["id"], "b", p["b"]) for p in pairs]
    extracted: dict[tuple[str, str], ExtractedEventV2] = {}
    total_cost = 0.0
    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        futs = {(pid, side): pool.submit(_extract_one, pid, side, sent) for pid, side, sent in jobs}
        for key, fut in futs.items():
            ev, cost = fut.result()
            extracted[key] = ev
            total_cost += cost

    golds = [p["label"] == "same-object" for p in pairs]
    p_exact, p_fn, p_rollup = [], [], []
    details = []
    for p in pairs:
        ea = extracted[(p["id"], "a")]
        eb = extracted[(p["id"], "b")]
        base_ok = (
            ea.propbank_id != "NONE"
            and eb.propbank_id != "NONE"
            and _scope_matches(ea, eb)
            and _entities_match(ea, eb)
        )
        m_exact = base_ok and ea.propbank_id == eb.propbank_id
        fa0, fb0 = _frame_closure(ea.propbank_id, lc, 0), _frame_closure(eb.propbank_id, lc, 0)
        m_fn = base_ok and (ea.propbank_id == eb.propbank_id or bool(fa0 & fb0))
        fa2, fb2 = _frame_closure(ea.propbank_id, lc, 2), _frame_closure(eb.propbank_id, lc, 2)
        m_roll = base_ok and (ea.propbank_id == eb.propbank_id or bool(fa2 & fb2))
        p_exact.append(m_exact)
        p_fn.append(m_fn)
        p_rollup.append(m_roll)
        details.append(
            {
                "id": p["id"],
                "failure_mode": p["failure_mode"],
                "gold": p["label"],
                "a": p["a"],
                "b": p["b"],
                "ea": ea.model_dump(),
                "eb": eb.model_dump(),
                "shared_fn_0": sorted(fa0 & fb0),
                "shared_fn_rollup2": sorted(fa2 & fb2),
                "exact_propbank": m_exact,
                "shared_framenet": m_fn,
                "hierarchy_rollup": m_roll,
            }
        )

    scores = {
        "exact_propbank": _score(p_exact, golds),
        "shared_framenet": _score(p_fn, golds),
        "hierarchy_rollup": _score(p_rollup, golds),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "results.json").write_text(
        json.dumps({"model": args.model, "total_cost_usd": round(total_cost, 6), "scores": scores, "details": details}, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Linguistic Core 0.4.0 — 66-Pair Paraphrase & Hierarchy Roll-Up Eval",
        "",
        f"- Model: `{args.model}` | Total cost: `${total_cost:.4f}` | Pairs: `66` (29 `same-object`, 37 `different-object`)",
        "",
        "| Strategy | Precision | Recall | F1 | Under-Collapse (FN) | Over-Collapse (FP) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, s in scores.items():
        lines.append(
            f"| `{name}` | {s['precision']:.3f} | {s['recall']:.3f} | **{s['f1']:.3f}** | {s['fn_under_collapse']} | {s['fp_over_collapse']} |"
        )
    lines.extend(["", "## Cases rescued by FrameNet / `roll_up()` over exact PropBank", ""])
    for d in details:
        if d["gold"] == "same-object" and not d["exact_propbank"] and d["hierarchy_rollup"]:
            lines.append(
                f"- **{d['id']}** (`{d['failure_mode']}`): `{d['ea']['propbank_id']}` vs `{d['eb']['propbank_id']}` → shared `{d['shared_fn_rollup2']}`"
            )
    lines.extend(["", "## Over-collapse errors (FP) under `hierarchy_rollup`", ""])
    for d in details:
        if d["gold"] == "different-object" and d["hierarchy_rollup"]:
            lines.append(
                f"- **{d['id']}** (`{d['failure_mode']}`): `{d['a']}` vs `{d['b']}` → `{d['ea']['propbank_id']}` / `{d['eb']['propbank_id']}` shared `{d['shared_fn_rollup2']}`"
            )
    (args.out_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"cost": round(total_cost, 4), "scores": scores}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
