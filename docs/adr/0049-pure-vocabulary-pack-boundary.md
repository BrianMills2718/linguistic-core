# ADR-0049: Pure Vocabulary Pack Boundary (Retire In-Repo Runtime Machinery)

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Brian Mills
- **Supersedes (runtime ownership):** ADRs `0041`, `0042`, `0043`, `0044`, `0045`, `0046`, `0047`, `0048` (preserved in `docs/adr/` and git commit `43e4e32` as historical record)

---

## Context

`linguistic-core` was split out of `onto-canon6` so the compiled SUMO / PropBank / FrameNet / VerbNet / WordNet / Wikidata predicate and state-relation vocabulary could be published, verified, and licensed independently under GPL-3.0 / CC BY-SA terms (`ADR-0040`).

During the `0.5.0` exploration cycle, five runtime modules accumulated inside `src/linguistic_core/`:
- `jev_sumo_router.py` (live OpenRouter Jev top-down SUMO router)
- `multi_event_extractor.py` (3-stage LLM + Jev event/role extractor and CLI)
- `graph_compare.py` (deterministic symbolic cross-passage claim comparator)
- `entity_resolver.py` (SQLite entity resolver, MinHash LSH, FTS5, optional `sqlite-vec`/`fastembed` hybrid retrieval)
- `temporal.py` (`dateparser`-based bi-temporal interval parser)

Two direct evidence checks on 2026-12-23 established that this runtime machinery does not belong in `linguistic-core`:

1. **Zero external consumers import the runtime modules.** A workspace-wide search across all repositories confirmed that `onto-canon6` (the sole consumer) imports only pure vocabulary-pack, bundle, and provenance modules (`packaged_assets`, `lineage_inspector`, `linguistic_bundle_v1`, `semantic_provenance`, `linguistic_crosswalk_v1`, `linguistic_runtime_view_v1`). Zero external Python files import `entity_resolver`, `graph_compare`, `jev_sumo_router`, `multi_event_extractor`, or `temporal`.
2. **Direct 1-call models decisively outperformed the custom extraction + symbolic comparison stack** on a 200-pair adversarial claim-comparison benchmark (10 balanced slices x 20 pairs) plus a stratified 30-pair live end-to-end subset:
   - **1-call `anthropic/claude-haiku-5.5` (zero extraction):** `98.5%` accuracy (`197/200`), contradiction F1 `0.975` (`3` FP, `0` FN), `$0.134` per 1,000 pairs.
   - **1-call Direct Jev (`~typesafe/jev-latest`, zero extraction):** `95.0%` accuracy (`190/200`), contradiction F1 `0.924` (`6` FP), `$0.0125` per 1,000 pairs.
   - **Gold-structured `graph_compare.py` (assuming 100% perfect extraction):** `76.5%` accuracy (`153/200`), contradiction F1 `0.647` (`11` FP).
   - **Live E2E `MultiEventExtractor` + `JevSumoRouter` + `graph_compare.py` (30-pair subset):** `80.0%` accuracy (`24/30`), contradiction F1 `0.667`, `$1.525` per 1,000 pairs (`122x` the cost of 1-call Jev and `11x` the cost of 1-call Haiku 5.5, while losing by `16.7` percentage points on the exact same 30 pairs).
   - **Local ONNX CPU DeBERTa-v3 NLI (`Xenova/nli-deberta-v3-base`, `model_quantized.onnx`):** `53.5%` accuracy (`107/200`), `59.2%` false-positive contradiction rate (`84/142`).

---

## Decision

1. **`linguistic-core` is strictly a pure, offline vocabulary pack and compiler/verification repository (`v0.6.0`).**
   - **In scope:** compiled versioned packs (`ontology_packs/linguistic_core/`), `LinguisticCoreV2` read/query/roll-up API (`v2_query.py`), schema & provenance contracts, clean IEEE `data/sumo_merge_kif.json` (`packaged_assets.py`), pack compilation/verification tooling, and `ADR-0040` license compliance gates.
   - **Out of scope:** live LLM/Jev extraction, pairwise claim comparison, entity resolution, vector databases, and temporal parsing. Any such machinery belongs in consuming applications (such as `onto-canon6`) or a separate runtime package.
2. **Retire the five runtime modules and their runtime-only dependencies from `linguistic-core`:**
   - Remove `entity_resolver.py`, `graph_compare.py`, `jev_sumo_router.py`, `multi_event_extractor.py`, `temporal.py`, `__main__.py`, their unit/eval suites, and the superseded `docs/planning/IMPLEMENTATION_PLAN_V06.md`.
   - Remove runtime-only dependencies (`datasketch`, `dateparser`, `fastembed`, `sqlite-vec`) and the `linguistic-core` CLI entry point from `pyproject.toml`, leaving only `pydantic` and `PyYAML` as core dependencies.
   - Enforce this boundary with a regression test in `tests/packs/test_v2_query.py`.
3. **Preserve history cleanly:** commit `43e4e32` on `main` retains the full tested v2 runtime snapshot (`219 passed, 8 skipped`) if any downstream repo later wishes to reference or port individual pieces.

---

## Consequences

- **Tiny, offline, license-clean wheel:** `linguistic-core` installs with only `pydantic` and `PyYAML`, makes zero network calls, requires zero API keys, and keeps its GPL-3.0 / CC BY-SA vocabulary boundary unambiguous.
- **No wasted `v0.6` symbolic engineering:** avoids investing in custom antonym tables, nested-clause scope propagation, and adjunct alignment rules that were shown to lose to a ~50-line direct Jev + Haiku classifier in consumers.
- **Zero breakage for `onto-canon6`:** all modules imported by `onto-canon6` remain intact and tested.
