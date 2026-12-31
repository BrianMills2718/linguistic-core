"""Build Jev-verified cross-links from `0.5.0` persistent state relations (`lc.state:*`) to equivalent PropBank predicates.

Solves verb-expressed / adjective-expressed state equivalence (e.g., `lc.state:wears` <-> `lc:wear.01`,
`lc.state:believes` <-> `lc:believe.01`, `lc.state:inhabits` <-> `lc:inhabit.01`, `lc:live.01`,
`lc.state:employer` <-> `lc:employ.01`, `lc:work.01`) across all 138 state relations in a single
general data-driven pass — zero hardcoded per-verb lists.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from _build_lib.jev_sumo_router import OpenRouterJevClient
from linguistic_core.state_relations_v1 import StateRelationV1
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "with",
        "who",
        "which",
        "entity",
        "object",
        "person",
        "thing",
        "something",
        "someone",
        "relation",
        "state",
        "sumo",
        "merge",
        "kif",
    }
)


def _stem_variants(word: str) -> set[str]:
    w = word.lower().strip()
    out = {w}
    if len(w) > 3:
        if w.endswith("ies"):
            out.add(w[:-3] + "y")
        if w.endswith("es"):
            out.add(w[:-2])
            out.add(w[:-1])
        if w.endswith("s") and not w.endswith("ss"):
            out.add(w[:-1])
        if w.endswith("ed"):
            out.add(w[:-2])
            out.add(w[:-1])
        if w.endswith("ing") and len(w) > 5:
            out.add(w[:-3])
            out.add(w[:-3] + "e")
        if w.endswith("er") and len(w) > 4:
            out.add(w[:-2])
            out.add(w[:-1])
        if w.endswith("tion") and len(w) > 6:
            out.add(w[:-4] + "te")
            out.add(w[:-3])
    return {x for x in out if len(x) >= 3 and x not in _STOPWORDS}


def _tokens(text: str) -> list[str]:
    # Split camelCase + non-alpha
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return [t.lower() for t in re.findall(r"[A-Za-z]+", spaced) if len(t) >= 3]


def _wordnet_derivational_lemmas(term: str) -> set[str]:
    """Return derivationally related lemmas from NLTK WordNet when installed (empty set otherwise)."""
    try:
        from nltk.corpus import wordnet as wn  # type: ignore[import-not-found]
    except ImportError:
        return set()
    related: set[str] = set()
    try:
        for syn in wn.synsets(term):
            for lemma in syn.lemmas():
                for drv in lemma.derivationally_related_forms():
                    name = drv.name().lower().replace("_", " ")
                    if name and " " not in name and name not in _STOPWORDS:
                        related.add(name)
    except LookupError:
        return set()
    return related


def _extract_stem_terms(texts: Iterable[str]) -> set[str]:
    terms: set[str] = set()
    for src in texts:
        for tok in _tokens(src):
            if tok not in _STOPWORDS:
                terms |= _stem_variants(tok)
    return terms


def _record_candidate(scored: dict[str, tuple[int, PredicateRecordV2]], pred: PredicateRecordV2, score: int) -> None:
    prev = scored.get(pred.predicate_id)
    if prev is None or score > prev[0]:
        scored[pred.predicate_id] = (score, pred)


def _add_sumo_and_derivational_candidates(
    sr: StateRelationV1,
    lc: LinguisticCoreV2,
    primary_terms: set[str],
    scored: dict[str, tuple[int, PredicateRecordV2]],
    derivational_lookup: Callable[[str], Iterable[str]] | None,
) -> None:
    if sr.sumo_relation:
        for sumo_key in (sr.sumo_relation, sr.sumo_relation[:1].upper() + sr.sumo_relation[1:]):
            for pred in lc.find_by_sumo(sumo_key):
                _record_candidate(scored, pred, 9)
    if derivational_lookup is None:
        return
    for term in sorted(primary_terms):
        for derived in derivational_lookup(term):
            if derived not in _STOPWORDS:
                for pred in lc.find_by_lemma(derived):
                    _record_candidate(scored, pred, 7)


def _gather_candidates(
    sr: StateRelationV1,
    lc: LinguisticCoreV2,
    max_candidates: int = 24,
    *,
    derivational_lookup: Callable[[str], Iterable[str]] | None = _wordnet_derivational_lemmas,
) -> list[PredicateRecordV2]:
    """Gather candidate PropBank predicates via lexical cues, SUMO co-membership, and WordNet derivations."""
    primary_terms = _extract_stem_terms((sr.label, sr.sumo_relation or "", *sr.aliases))
    secondary_terms = _extract_stem_terms((sr.description,))
    scored: dict[str, tuple[int, PredicateRecordV2]] = {}

    for term in primary_terms:
        for pred in lc.find_by_lemma(term):
            _record_candidate(scored, pred, 10)
        for pred in lc.find_by_alias(term):
            _record_candidate(scored, pred, 8)
    _add_sumo_and_derivational_candidates(sr, lc, primary_terms, scored, derivational_lookup)
    for term in secondary_terms:
        for pred in lc.find_by_lemma(term):
            _record_candidate(scored, pred, 4)

    ordered = sorted(scored.values(), key=lambda x: (-x[0], x[1].propbank_id))
    return [p for _, p in ordered[:max_candidates]]


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=_REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0",
    )
    parser.add_argument(
        "--checkpoint-path",
        type=Path,
        default=Path("out/jev_state_pred_links/state_predicate_links.jsonl"),
    )
    parser.add_argument("--min-prob", type=float, default=0.65)
    parser.add_argument("--max-workers", type=int, default=32)
    parser.add_argument("--max-total-cost", type=float, default=0.25)
    return parser.parse_args(argv)


def _load_existing_checkpoints(checkpoint_path: Path) -> dict[str, dict[str, object]]:
    existing: dict[str, dict[str, object]] = {}
    if checkpoint_path.is_file():
        for line in checkpoint_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[str(row["relation_id"])] = row
    return existing


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    args.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    lc = LinguisticCoreV2.load(args.pack_dir, verify_hashes=True)
    client = OpenRouterJevClient()
    existing = _load_existing_checkpoints(args.checkpoint_path)

    jobs = [sr for sr in lc.state_relations if sr.relation_id not in existing]
    lock = threading.Lock()
    state = {
        "done": len(existing),
        "spend": sum(float(r.get("cost_usd", 0.0)) for r in existing.values()),
        "errors": 0,
        "budget_hit": False,
    }
    t0 = time.perf_counter()
    print(
        f"Cross-linking state_relations <-> PropBank predicates via Jev: "
        f"{len(existing)}/{len(lc.state_relations)} done, {len(jobs)} remaining",
        flush=True,
    )

    criteria = {
        "EQUIVALENT_STATE": (
            "YES — this PropBank roleset directly expresses the SAME persistent state/relationship at the SAME "
            "domain generality (e.g., employer <-> employ.01 / work.01, wears <-> wear.01, believes <-> believe.01, "
            "inhabits <-> inhabit.01, owned_by <-> own.01 / possess.01, contains <-> contain.01). "
            "Reject if the state relation is strictly narrower in domain than the general verb "
            "(for example, head.01 leads ANY organization, NOT specifically head_of_government; "
            "own.01 owns ANY thing, NOT specifically parent_organization)."
        ),
        "NOT_EQUIVALENT": (
            "NO — different sense, unrelated action, or domain-scope mismatch (one is strictly narrower than the other)."
        ),
    }

    def _link_one(sr: StateRelationV1) -> dict[str, object] | None:
        with lock:
            if state["spend"] >= args.max_total_cost:
                state["budget_hit"] = True
                return None
        cands = _gather_candidates(sr, lc)
        if not cands:
            rec = {
                "relation_id": sr.relation_id,
                "related_predicate_ids": [],
                "scores": {},
                "candidate_count": 0,
                "cost_usd": 0.0,
            }
            with lock:
                existing[sr.relation_id] = rec
                state["done"] += 1
                with args.checkpoint_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, sort_keys=True) + "\n")
            return rec

        state_text = (
            f"Persistent state relation: {sr.relation_id}\n"
            f"Label: {sr.label}\n"
            f"Description: {sr.description}\n"
            f"Subject role: {sr.subject_role} ({sr.subject_sumo_type}) | "
            f"Object role: {sr.object_role} ({sr.object_sumo_type})\n"
            f"Aliases: {', '.join(sr.aliases)}"
        )
        questions = {}
        for i, p in enumerate(cands):
            role_txt = "; ".join(f"{r.arg_position}={r.description}" for r in p.roles)
            questions[f"p_{i}"] = (
                f"Does PropBank predicate {p.propbank_id} ('{p.name}'; roles: {role_txt}) "
                f"directly express the same persistent state/relationship as '{sr.label}' ({sr.relation_id})?",
                criteria,
            )

        try:
            answers, cost_usd, _lat = client.choose_many(state=state_text, questions=questions)
        except Exception as exc:
            with lock:
                state["errors"] += 1
                print(f"ERROR on {sr.relation_id}: {exc}", flush=True)
            return None

        linked: list[str] = []
        scores: dict[str, float] = {}
        for i, p in enumerate(cands):
            ans = answers[f"p_{i}"]
            prob = float(ans.probabilities.get("EQUIVALENT_STATE", 0.0))
            if ans.choice == "EQUIVALENT_STATE" and prob >= args.min_prob:
                linked.append(p.predicate_id)
                scores[p.predicate_id] = round(prob, 4)

        rec = {
            "relation_id": sr.relation_id,
            "related_predicate_ids": sorted(linked),
            "scores": scores,
            "candidate_count": len(cands),
            "cost_usd": round(cost_usd, 6),
        }
        with lock:
            existing[sr.relation_id] = rec
            state["done"] += 1
            state["spend"] += cost_usd
            with args.checkpoint_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
        return rec

    if jobs:
        with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
            futs = [pool.submit(_link_one, sr) for sr in jobs]
            for fut in as_completed(futs):
                fut.result()

    linked_states = sum(1 for r in existing.values() if r["related_predicate_ids"])
    total_links = sum(len(r["related_predicate_ids"]) for r in existing.values())
    summary = {
        "total_states": len(existing),
        "states_with_predicate_links": linked_states,
        "total_cross_links": total_links,
        "errors": state["errors"],
        "budget_hit": state["budget_hit"],
        "total_cost_usd": round(state["spend"], 6),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (args.checkpoint_path.parent / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if state["errors"] == 0 and not state["budget_hit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
