# ADR-0045: Bi-Temporal Time Bounds, Graded Contradictions, Syndication Deduplication, and Anti-Bridge Clustering

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0043](0043-deterministic-graph-comparison.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [evaluation/uap_resolver_prototype/REPORT.md](../../evaluation/uap_resolver_prototype/REPORT.md)

## Context

The initial [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md) prototype validated document-local pronoun grounding (`14 / 15`), reversible SQLite entity storage, and concept-relation matching on the 5-source UAP dataset (`evaluation/uap_resolver_prototype/REPORT.md`), but exposed four structural failure modes that must be closed before scaling to larger multi-source corpora:

1. **Over-promoted `overlap` contradictions & undirected `subset`/`superset` checks:** `compare_assertions()` previously treated all four non-disjoint `ConceptRelation` values (`equivalent`, `subset`, `superset`, `overlap`) as identical boolean matches, causing overlapping-but-compatible claims (`"conceal UFO programs"` vs. `"not hiding UAP technologies"`) to be labeled full `polarity_contradiction`s, and ignoring quantifier direction (`"recovered a flying disc"` vs. `"never recovered any UAP"` is strictly contradictory, whereas `"recovered a UAP"` vs. `"never recovered a flying disc"` is logically compatible).
2. **Time-window blindness:** Comparing `"Jane is CEO of Acme (2022)"` against `"Jane is not CEO of Acme (2025)"` without real-world validity bounds (`valid_at` / `invalid_at`) flags normal historical change as a contradiction. While Graphiti (`graphiti-core`) provides an effective four-timestamp bi-temporal model, adopting `graphiti-core` wholesale requires Neo4j or FalkorDB (SQLite is not supported as its graph store) and auto-invalidates older edges on newer statements—appropriate for single-user agent memory, but wrong for multi-source investigative corpora where a newer denial disputes rather than expires an earlier allegation.
3. **Syndicated repost amplification:** Multiple outlets republishing the same wire article with minor edits appear as independent confirmations unless near-duplicate documents are grouped into a single syndication story.
4. **Low-information bridge mentions:** In same-name clustering, a bare mention with zero identifying attributes (`"Alex Morgan"`) can chain two incompatible attributed clusters (`"Alex Morgan, surgeon"` and `"Alex Morgan, software engineer"`) if low-information mentions are merged eagerly before attributed conflicts are checked.

## Decision

Adopt lightweight, off-the-shelf pure-Python tools (`dateparser` and `datasketch`) alongside our existing SQLite store—without introducing Neo4j, PyTorch, or heavy vector services—and implement four structural upgrades:

1. **Graded contradiction taxonomy & directed `subset`/`superset` rules (`src/linguistic_core/graph_compare.py`):**
   - Extend `ComparisonRelation` with two explicit relations alongside `match`, `polarity_contradiction`, `modality_divergence`, and `distinct`:
     - **`overlap_tension`**: opposite polarity where at least one matched aligned role relies on `overlap` (`"UFO programs"` ~ `"UAP technologies"`) or the non-entailing `subset`/`superset` direction (broader affirmative vs. narrower denial, e.g., `"recovered a UAP"` vs. `"did not recover a flying disc"`). Both claims can simultaneously be true; surface side by side for human review rather than claiming logical impossibility.
     - **`temporal_change`**: opposite polarity where both assertions carry explicit real-world validity intervals that do not overlap (e.g., `2022` vs. `2025`).
   - Reserve strict **`polarity_contradiction`** for opposite polarity with compatible/overlapping time bounds where **every** matched aligned role is logically entailing (`entity_same`, `token`, `event`, `equivalent`, or narrow-affirmative `subset` vs. broad-denial `superset`).
   - Record the exact match basis (`match_relation`) on each `AlignedRolePairV1` and expose `overlap_tensions` and `temporal_changes` tuples on `GraphComparisonV1`.

2. **Graphiti-style four-timestamp bi-temporal schema + `dateparser` (`src/linguistic_core/temporal.py`, `src/linguistic_core/entity_resolver.py`):**
   - Adopt Graphiti's four-timestamp model (`valid_at`, `invalid_at` for real-world validity; `created_at`, `expired_at` for system ingestion/supersession) directly inside `EntityResolver`'s SQLite tables (`assertions`, `entity_relations`, `mention_properties`) plus `published_at` on `documents`.
   - Use off-the-shelf **`dateparser`** (`RELATIVE_BASE=published_at`) in `parse_temporal_interval()` to normalize explicit years, month-year dates, open-ended ranges (`since 2019`, `until 2023`, `from 2019 to 2022`), and relative expressions (`last year`, `yesterday`) into canonical ISO-8601 `TemporalIntervalV1` bounds.
   - **Multi-source preservation rule:** Unlike single-user agent memory, ingesting a newer contradicting source **never** auto-expires an older source's assertion (`expired_at` is reserved for explicit retraction/supersession of the same source record).

3. **Syndication deduplication via `datasketch` MinHash LSH (`src/linguistic_core/entity_resolver.py`):**
   - Index ingested documents with 5-word shingle `MinHash(num_perm=128)` and `MinHashLSH` (default Jaccard threshold `0.55`).
   - Assign matching near-duplicate reposts a shared `syndication_group_id` on `documents` and expose `syndication_groups` and `independent_source_count` on `ResolutionSnapshotV1` (rebuilding the LSH index from stored documents when reopening a persistent SQLite file).

4. **Anti-bridge constrained clustering (`src/linguistic_core/entity_resolver.py`):**
   - Evaluate attributed mentions before low-information (zero-attribute) mentions during `resolve()`.
   - When two same-name mentions in different documents both carry disjoint values for a disambiguating attribute (e.g., `lc.state:occupation` = `"surgeon"` vs. `"software engineer"`) with zero corroborating shared attributes and no explicit `same` verdict, block automatic merging and record the reason in `blocked_merges`.
   - When a low-information bare-name mention matches two or more incompatible same-name clusters, refuse to bridge it into either cluster (`ambiguous_bridge:<norm>`) so one vague mention can never chain distinct homonyms together.

## Planned Follow-On Phases

- **Phase 2 (Implemented in [ADR-0046](0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md)):** Optional `fastembed` + `sqlite-vec` candidate retrieval + name-weighted `entities_fts` BM25 + event-first entity candidate pairing inside the same SQLite file.
- **Phase 3 (Deferred optional NLP extra):** Optional local `ModernBERT-NLI` (ONNX) fallback for entity-matched claims with different framing (`"acquired"` <-> `"subsidiary of"`) and quantifier hedges (`"some"` vs. `"all"`), plus optional `maverick-coref` / `BookNLP` preprocessors for long multi-page reports and dialogue transcripts.

## Evidence

- Offline unit tests (`tests/packs/test_entity_resolver.py`, `8 passed`, full suite `207 passed, 8 skipped`): covers `overlap_tension` vs. strict `polarity_contradiction`, directed `subset`/`superset` polarity rules (narrow-YES vs. broad-NO = strict; broad-YES vs. narrow-NO = `overlap_tension`), `dateparser` bi-temporal normalization (`in 2022`, `since 2019`, `from 2019 to 2022`, `last year` relative to `published_at`) + `temporal_change` classification + multi-source non-expiration, `datasketch` MinHash LSH syndication deduplication across persistent SQLite restarts, and anti-bridge constrained clustering (preventing bare `"Alex Morgan"` from chaining `"surgeon"` and `"software engineer"` while allowing sequential non-overlapping employers).
- Live 5-source UAP re-evaluation (`evaluation/uap_resolver_prototype/REPORT.md`, `$0.06524` total [`0.065235` exact in `summary.json`] including `$0.00031` Jev adjudication, `5` independent syndication groups, `15/15` bare pronouns resolved locally, `0` false merges, directed `B_PART_OF_A` on both `'Roswell Army Air Field personnel' -> 'the U.S.'` (`0.99`) and `'the army' -> 'the U.S. government'` (`0.97`)): cleanly graded **`1` strict contradiction** (`conversations` vs. `speak with` on `Grusch`) and **`3` `overlap_tension`s** (`UFO programs` ~ `UAP technologies` via `overlap`, plus narrower-denial `extraterrestrial materials programs` vs. broader `UFO programs` via directed `subset`).

## Consequences

- `compare_graphs()` no longer overstates overlapping concept pairs (`"UFO programs"` vs. `"UAP technologies"`) as strict contradictions, and no longer mistakes historical changes (`2022` vs. `2025`) for contradictions.
- Core dependencies add only lightweight pure-Python `dateparser` and `datasketch` (zero Neo4j, zero PyTorch, zero external services); all storage remains in one SQLite file or `:memory:`.
- Downstream consumers can cleanly choose strict vs. investigative views at query time by reading `polarity_contradictions` alone vs. `polarity_contradictions + overlap_tensions`.
