# Usage & Python API Reference (`linguistic-core` `main` / `v0.5.1` release)

Practical guide to installing `linguistic-core`, running the CLI, and calling the v2 Python components (`LinguisticCoreV2`, `JevSumoRouter`, `MultiEventExtractor`, `compare_graphs`, `EntityResolver`, and `temporal`).

---

## 1. Installation & Environment

### From the published `v0.5.1` wheel (pack `0.5.0`, router, extractor, 4-way `compare_graphs`)

```bash
uv pip install https://github.com/BrianMills2718/linguistic-core/releases/download/v0.5.1/linguistic_core-0.5.1-py3-none-any.whl
```

The published `v0.5.1` wheel bundles `ontology_packs/linguistic_core/0.5.0/` (plus `0.1.0`–`0.4.0`) and `data/sumo_plus.db` with only `pydantic>=2.8.0` and `PyYAML>=6.0.1` (Python `>=3.11`).

### From `main` (local checkout — includes ADRs `0044`–`0048`: `EntityResolver`, `temporal`, strict 7-way `compare_graphs`, `propose_event_pairs`)

```bash
uv sync --extra dev
# Optional ONNX CPU vector candidate retrieval (sqlite-vec + fastembed, zero PyTorch):
uv sync --extra dev --extra vector
uv run python -m pytest -q
```

Runtime dependencies on `main` are `pydantic>=2.8.0`, `PyYAML>=6.0.1`, `dateparser>=1.5.1`, and `datasketch>=2.1.0` (Python `>=3.11`), plus optional `[vector]` (`sqlite-vec>=0.1.9`, `fastembed>=0.10.0`). Both `ontology_packs/linguistic_core/0.5.0/` (plus `0.1.0`–`0.4.0`) and `data/sumo_plus.db` remain bundled.

### API key for live Jev / Decomposer calls

- Offline query & comparison (`LinguisticCoreV2`, `compare_assertions`, `compare_graphs`, `propose_event_pairs`) require **zero API keys** and make **zero network calls**.
- Live routing (`JevSumoRouter`) and extraction (`MultiEventExtractor`) read `OPENROUTER_API_KEY` from the environment or `~/.secrets/api_keys.env` (`load_openrouter_api_key()`).

---

## 2. Command-Line Interface (`linguistic-core`)

Extract a multi-event/state semantic graph from any sentence or multi-sentence passage:

```bash
linguistic-core "Under antitrust pressure, Acme called off the merger with Beta."
# Or inside a checkout:
uv run python -m linguistic_core "Under antitrust pressure, Acme called off the merger with Beta."
```

Options:
- `--json`: emit the full `ExtractedGraphV1` JSON (including `scope`, `bindings`, `unmapped_modifiers`, `related_state_ids`, and `route_result`).
- `--model <openrouter-model>`: override the Stage 1 surface mention decomposer model (default: `anthropic/claude-haiku-5.5`).
- `--pack-dir <path>` / `--sumo-db <path>`: override the bundled `0.5.0` pack or SUMO SQLite database paths.

---

## 3. Read-Only Vocabulary Query & Roll-Up (`LinguisticCoreV2`)

Module: `src/linguistic_core/v2_query.py`

```python
from linguistic_core import LinguisticCoreV2

lc = LinguisticCoreV2.load_default()           # loads bundled 0.5.0 pack + verifies SHA-256 hashes
# Or explicit path:
# lc = LinguisticCoreV2.load(Path("ontology_packs/linguistic_core/0.5.0"), verify_hashes=True)
```

### Key methods

| Method | Signature / Behavior |
| --- | --- |
| `get_predicate(id)` | Accepts `"lc:acquire.01"` or `"acquire.01"`. Returns `PredicateRecordV2 \| None`. |
| `find_by_lemma(lemma)` | All rolesets for a lemma (e.g., `"fire"` -> `fire.01`..`fire.05`). |
| `find_by_alias(alias, *, pos=None)` | Lookup by lexical/nominal alias (e.g., `find_by_alias("acquisition", pos="n")` -> `[acquire.01]`). |
| `find_by_frame(frame, *, include_subframes=False, include_perspectives=False, include_unverified=False, max_depth=4)` | Reverse lookup by FrameNet frame. Rejected links (`1,349`) are never returned even if `include_unverified=True`. |
| `find_by_sumo(sumo_class)` | Reverse lookup by SUMO `Merge.kif` class (e.g., `"Firing"`, `"Buying"`). |
| `get_state_relation(key)` | Lookup by canonical ID (`"lc.state:employer"`) or Wikidata ID (`"P108"`). |
| `find_state_relations_for_predicate(predicate_id)` | Returns persistent state relations cross-linked to a PropBank predicate (e.g., `"lc:wear.01"` -> `(lc.state:wears,)`). |
| `frame_predicate_count(frame, *, include_subframes=True, include_perspectives=False, max_depth=4)` | Counts distinct verified predicates reachable under `frame` (used by `max_target_fanout`). |
| `roll_up(predicate_id, *, max_depth=3, include_unverified=False, include_perspectives=False, include_broader_links=False, max_target_fanout=None)` | Walks FrameNet `Inherits from` edges upward, composing `role_map` + `role_transforms` and returning `tuple[RollUpStepV2, ...]` with `mapped_roles`, `dropped_roles`, and `lossy`. Pass `max_target_fanout=100` for paraphrase matching to block broad parent frames (`Intentionally_affect`: `725`, `Intentionally_act`: `1,406`, `Transitive_action`: `1,718`). |

---

## 4. Top-Down SUMO `Merge.kif` Router (`JevSumoRouter`)

Module: `src/linguistic_core/jev_sumo_router.py`

```python
from linguistic_core import LinguisticCoreV2, JevSumoRouter

lc = LinguisticCoreV2.load_default()
router = JevSumoRouter.from_pack(lc)  # auto-loads bundled data/sumo_plus.db

res = router.route(
    "After Q3 budget cuts, Acme gave Jane the ax on Friday.",
    target="gave Jane the ax",
)
print(res.selected_id)  # "fire.02"
print(res.scope)        # ScopeJudgmentV1(polarity='affirmed', modality='actual', aspect='completed', ...)
```

### Signature & key parameters

```python
router.route(
    sentence: str,
    *,
    target: str | None = None,
    context: str | None = None,
    beam_width: int = 2,
    depth1_beam_width: int = 3,
    min_branch_prob: float = 0.12,
    relative_threshold: float = 0.30,
    max_depth: int = 4,
    max_leaf_predicates: int = 25,
    min_leaf_fallback: int = 5,
    max_final_candidates: int = 150,
) -> SumoRouteResultV1
```

- Pass surrounding context as `sentence` alongside `target="..."` (or pass both `context=` and `target=`). Multi-sentence strings are supported directly.
- `SumoRouteResultV1` returns `selected_id`, `selected_probs` (raw model probabilities), `top_kind`, `scope: ScopeJudgmentV1`, `winning_sumo_leaves`, `candidate_ids`, `jev_calls`, `latency_s`, and `cost_usd`.

---

## 5. Multi-Event Extraction Wrapper (`MultiEventExtractor`)

Module: `src/linguistic_core/multi_event_extractor.py`

```python
from linguistic_core import LinguisticCoreV2, JevSumoRouter, MultiEventExtractor

lc = LinguisticCoreV2.load_default()
router = JevSumoRouter.from_pack(lc)
extractor = MultiEventExtractor(
    lc,
    router,
    context_prev_sentences=1,   # focused [prev_sentence, target_sentence] window on long passages
    context_next_sentences=0,
    min_role_prob=0.45,
    max_workers=6,
)

graph = extractor.extract("Under antitrust pressure, Acme called off the merger with Beta.")
for a in graph.assertions:
    print(a.assertion_id, a.target_span, "->", a.canonical_id, a.scope.polarity, a.bindings)

# Optional lossy structural projection onto native RelationAssertionV1 / FillerRefV1
proj = graph.to_structural_projection()
assert proj.scope_dropped is True  # callers needing truth/scope status read graph.assertions
```

- Pass a custom `decomposer=my_fn` (`Callable[[str], DecompositionResultV1]`) for offline tests or alternative Stage 1 parsers.
- Helper functions `split_sentences(text)` and `select_local_context(text, target_span, *, prev_sentences=1, next_sentences=0, hint_texts=())` are also exported from `linguistic_core`.

---

## 6. Deterministic Cross-Passage Comparison (`compare_assertions`, `compare_graphs`, `propose_event_pairs`)

Module: `src/linguistic_core/graph_compare.py`

```python
from linguistic_core import compare_graphs, propose_event_pairs

cmp = compare_graphs(
    lc,
    graph_a,
    graph_b,
    require_participant_overlap=True,   # default True (ADR-0048); use propose_event_pairs() for pre-resolution retrieval
    min_participant_overlap=0.5,
    max_depth=2,
    max_target_fanout=100,
    max_direct_fanout=300,
    include_perspectives=False,
    include_broader_links=False,
    resolution=snapshot,        # optional frozen ResolutionSnapshotV1 (ADR-0044/0045)
    doc_a_id="doc_a",
    doc_b_id="doc_b",
)
print("Matches:", cmp.matches)
print("Strict polarity contradictions:", cmp.polarity_contradictions)
print("Overlap tensions:", cmp.overlap_tensions)
print("Temporal changes:", cmp.temporal_changes)
print("Modality divergences:", cmp.modality_divergences)
print("Undecidable (abstained):", cmp.undecidable)

# Pre-resolution candidate retrieval (all vocabulary-compatible pairs before entity filtering):
candidates = propose_event_pairs(lc, graph_a, graph_b)
```

Each `AssertionComparisonV1` reports:
- `relation`: `"match"` | `"polarity_contradiction"` | `"overlap_tension"` | `"temporal_change"` | `"modality_divergence"` | `"undecidable"` | `"distinct"`
- `vocabulary_match_via`: `"exact_id:..."` | `"cross_linked_state:..."` | `"shared_framenet:..."` | `"rollup_frame:..."` | `"none"`
- `aligned_roles`: tuple of `AlignedRolePairV1(shared_role, filler_a, filler_b, filler_match, match_relation)` aligned via FrameNet `role_map` + `role_transforms`
- `temporal_status`: `"confirmed_overlap"` | `"disjoint"` | `"unknown"`
- `mapping_lossy` / `dropped_roles` / `unmatched_roles`: machine-readable audit fields showing any FrameNet roll-up role loss or disagreed arguments.
- `participant_overlap`: `0.0` to `1.0` computed with whole-token matching (bare pronouns never match named entities).

---

## 7. Reversible SQLite Entity Resolver & Bi-Temporal Helpers (`EntityResolver`, `temporal` — on `main`, post-`v0.5.1`)

Modules: `src/linguistic_core/entity_resolver.py`, `src/linguistic_core/temporal.py` (see [ADR-0044](adr/0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045](adr/0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0046](adr/0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md))

```python
from linguistic_core import EntityResolver, parse_temporal_interval, intervals_overlap

with EntityResolver("corpus.sqlite", enable_vectors=True) as resolver:  # or ":memory:" (enable_vectors=False by default)
    resolver.ingest_graph("doc_a", graph_a, published_at="2023-08-01")
    resolver.ingest_graph("doc_b", graph_b, published_at="2024-03-08")
    candidates = resolver.generate_candidate_pairs(graphs={"doc_a": graph_a, "doc_b": graph_b}, lc=lc)
    resolver.record_concept_relation("UFO programs", "UAP technologies", "overlap", confidence=0.83)
    snapshot = resolver.resolve()  # frozen ResolutionSnapshotV1 with independent_source_count & intervals
```
