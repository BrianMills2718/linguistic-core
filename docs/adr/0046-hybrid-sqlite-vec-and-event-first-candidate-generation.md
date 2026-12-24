# ADR-0046: Hybrid BM25, Optional `sqlite-vec`/`fastembed` KNN, and Event-First Candidate Generation

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0047](0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md), [evaluation/multitopic_20doc/REPORT.md](../../evaluation/multitopic_20doc/REPORT.md)

## Context

[ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md) deferred vector embeddings until SQLite FTS5 BM25 + token normalization showed a measured retrieval deficit. We ran a 20-document real-world diagnostic (`evaluation/multitopic_20doc/REPORT.md`, 4 independent topics x 5 verbatim CC BY-SA Wikipedia excerpts: corporate ownership, leadership changes, homonyms/science, and UAP allegations; `208` assertions, `309` reference fillers, `33/34` bare pronouns including bare demonstratives resolved locally).

The Phase 1 baseline exposed two concrete retrieval deficits (`5 / 11` known alias probes hit; `45.5%`):

1. **Sentence-drowned BM25 & combined parenthetical acronyms:** Indexing raw `surface_text + context_snippet` together in `mentions_fts` allowed repeated context sentences to crowd out exact entity name matches (`"Samuel Harris Altman"` missed `"Sam Altman"`, and `"OpenAI Group PBC"` missed `"OpenAI"`). Additionally, a surface string like `"the National Basketball Association (NBA)"` normalized to `"national basketball association nba"`, which did not link back to `"NBA"` or `"National Basketball Association"`.
2. **Zero-word-overlap aliases:** Definite descriptions and code names with zero lexical overlap (`"AARO"` <-> `"the office"` / `"his office"`, `"a classified US government project"` <-> `"the top-secret Project Mogul"`) were unreachable by token/BM25 retrieval alone.

Meanwhile, the same 20-document diagnostic found only **1** cross-document assertion pair sharing `>= 2` resolved entities with unaligned predicates (`lc.state:chief_executive_officer` vs. `lc:lead.02`), showing that heavy PyTorch NLI models (Phase 3) remain premature for core.

## Decision

Add a first-class, 3-channel hybrid candidate generator (`EntityResolver.generate_candidate_pairs()`) inside the existing single SQLite store while keeping vector dependencies cleanly optional (`linguistic-core[vector]`):

1. **Deduplicated `entity_mentions` + name-weighted `entities_fts` BM25 (`src/linguistic_core/entity_resolver.py`):**
   - Store one deduplicated row per `(doc_id, normalized_text)` in `entity_mentions` and index `(display_text, normalized_text)` separately from sentence contexts in `entities_fts` (`search_entities_bm25()`).
   - Extend explicit parenthetical acronym linking so `f"{long_form} {short_form}"` links to both `short_form` and `long_form` (e.g., `"the National Basketball Association (NBA)"` <-> `"NBA"` <-> `"National Basketball Association"`).
   - Exclude bare demonstratives (`this`, `that`, `these`, `those`) alongside bare pronouns from entering identity clustering.

2. **Optional `sqlite-vec` + `fastembed` ONNX CPU vector KNN (`pyproject.toml` `[project.optional-dependencies].vector`):**
   - Keep core runtime free of vector/ONNX weights (`enable_vectors=False` by default).
   - When `EntityResolver(..., enable_vectors=True)` is enabled (or an offline `embed_fn` is passed for deterministic testing), load `sqlite-vec` into the exact same SQLite connection (`CREATE VIRTUAL TABLE mention_vectors USING vec0(embedding float[384] distance_metric=cosine)`) and embed each unique non-generic mention once as `"{display_text} | {context_snippet[:220]}"` using ONNX CPU `fastembed` (`BAAI/bge-small-en-v1.5`, zero PyTorch).

3. **Three-channel `generate_candidate_pairs()` (never auto-merges):**
   - Combines **`bm25_name`**, **`vector_knn`** (when enabled), and **`event_role`** (aligned non-matching role fillers from `compare_graphs(..., require_participant_overlap=False)`) into deduplicated `CandidatePairV1` items.
   - **Hard safety invariant:** Candidate generation **only proposes** pairs for `JevEntityAdjudicator` or human review; it never auto-merges on vector similarity alone, and every downstream merge still passes through ADR-0044/0045 constrained clustering, functional-property conflict blocking, and anti-bridge guards.

## Evidence

- Offline unit tests (`tests/packs/test_entity_resolver.py`, `11 passed`, full suite `210 passed, 8 skipped`): verifies name-weighted `search_entities_bm25()`, combined parenthetical acronym resolution, deterministic offline `sqlite-vec` cosine KNN zero-word-overlap retrieval (`"DoD"` <-> `"Pentagon"`) with zero auto-merge, and 3-channel `generate_candidate_pairs()`.
- Frozen 20-document multi-topic Wikipedia evaluation (`evaluation/multitopic_20doc/REPORT.md`, exact same frozen graphs across Phase 1 vs. Phase 2, `$0.13769` total including `$0.00215` Jev adjudication on `218` individual + `23` concept pairs):
  - **Known alias probe recall:** jumped from **`5 / 11` (`45.5%`) -> `9 / 11` (`81.8%` overall; `9 / 9` = `100%` of all extracted probe mentions)**, unlocking `Samuel Harris Altman <-> Sam Altman <-> Altman`, `OpenAI Group PBC <-> OpenAI`, and `NBA <-> National Basketball Association`.
  - **Zero-word-overlap merges unlocked:** `19 / 19` clean `SAME` merges (`0` false merges, including `'a classified US government project' <-> 'the top-secret Project Mogul'` and `'AARO' <-> 'the office' / 'his office'`), plus `59` directed `lc.state:part_of` edges keeping subsidiaries (`Meta AI`, `Reality Labs`, `FAIR`, `Instagram`, `WhatsApp`, `Facebook`) cleanly distinct from `Meta Platforms`.
  - **Real homonym safety:** `Michael Jeffrey Jordan` (NBA) and `Michael Irwin Jordan` (UC Berkeley ML) stayed **`different` (`merged=False`)** even with vector KNN active.

## Consequences

- `EntityResolver` closes both lexical partial-name and zero-word-overlap entity retrieval gaps inside a single SQLite file with zero PyTorch and zero external vector servers.
- Phase 3 (`ModernBERT-NLI` / `maverick-coref` / `BookNLP`) remains deferred as a future optional extra until larger corpora show frequent entity-matched, different-predicate framing gaps (only `1` pair observed across `208` assertions in the 20-document corpus).
