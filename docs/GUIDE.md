# `linguistic-core` Documentation Guide

Entry point for all technical guides, architecture decisions, evaluation history, and design records in `linguistic-core` (`v0.6.2` pure vocabulary pack / `linguistic_core@0.5.2` pack, ADRs `0040`–`0049`). For the auto-generated front door and Projection Flow Map, see [docs/INDEX.md](INDEX.md).

---

## Core v2 Guides (Start Here)

| Document | What it covers |
| --- | --- |
| [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) | Plain-English overview of `linguistic_core@0.5.2`, `LinguisticCoreV2.roll_up()`, clean IEEE `sumo_merge_kif.json`, and the `v0.6.0` pure vocabulary pack boundary (`ADR-0049`). |
| [USAGE_AND_API.md](USAGE_AND_API.md) | Installation (wheel & checkout) and offline Python API reference for `LinguisticCoreV2`, `StateRelationV1`, and `packaged_assets`. |
| [PACK_SCHEMA_V2.md](PACK_SCHEMA_V2.md) | Exact file schemas for `manifest.yaml` and the 5 JSONL files in `0.5.2`, provenance tags, state direction and the offline rebuild. |
| [Semantic preservation](../evaluation/semantic_preservation/README.md) | Regression controls, input order checks and exact links with missing roles. |
| [EVALUATION_SUMMARY.md](EVALUATION_SUMMARY.md) | Consolidated historical scoreboard across the v2 runtime exploration evaluations. |
| [diagrams/architecture_v2_explorer.html](diagrams/architecture_v2_explorer.html) | Historical interactive explorer for `linguistic_core@0.5.0` and the retired v2 runtime exploration. |

---

## Architecture Decision Records (`docs/adr/`)

| ADR | Status | Decision |
| --- | --- | --- |
| [ADR-0040](adr/0040-sumo-module-licensing-publish-under-open-terms.md) | Accepted | SUMO module allowlist (46 approved modules) and GPL-compatible open publication terms. |
| [ADR-0041](adr/0041-jev-sumo-merge-kif-routing.md) | Superseded (`ADR-0049`) | Jev-only top-down routing over unmodified SUMO `Merge.kif` (runtime moved out of `linguistic-core`). |
| [ADR-0042](adr/0042-multi-event-decomposition-and-reification.md) | Superseded (`ADR-0049`) | Three-stage `MultiEventExtractor` (runtime moved out of `linguistic-core`). |
| [ADR-0043](adr/0043-deterministic-graph-comparison.md) | Superseded (`ADR-0049`) | Zero-LLM cross-passage `compare_assertions()` / `compare_graphs()` (runtime moved out of `linguistic-core`). |
| [ADR-0044](adr/0044-local-reference-grounding-and-quantified-comparison.md) | Superseded (`ADR-0049`) | Document-local reference grounding and reversible SQLite `EntityResolver` (runtime moved out of `linguistic-core`). |
| [ADR-0045](adr/0045-bitemporal-graded-comparison-and-syndication-dedup.md) | Superseded (`ADR-0049`) | Bi-temporal intervals, graded contradictions, and MinHash LSH syndication dedup (runtime moved out of `linguistic-core`). |
| [ADR-0046](adr/0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md) | Superseded (`ADR-0049`) | Hybrid `sqlite-vec`/`fastembed` retrieval and 3-channel candidate generation (runtime moved out of `linguistic-core`). |
| [ADR-0047](adr/0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md) | Superseded (`ADR-0049`) | Three-stage pipeline boundary and standards alignment (runtime moved out of `linguistic-core`). |
| [ADR-0048](adr/0048-logical-eligibility-explicit-abstention-and-event-identity.md) | Superseded (`ADR-0049`) | Strict logical eligibility gates and explicit `undecidable` abstention (runtime moved out of `linguistic-core`; compiler role-uniqueness check retained). |
| [ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md) | **Accepted** | Pure offline vocabulary pack boundary (`v0.6.0`): retire in-repo LLM/Jev runtime, graph comparator, entity resolver, and temporal parser; keep only vocabulary packs, `LinguisticCoreV2`, clean IEEE `sumo_merge_kif.json`, and compiler/verification tooling (`pydantic` + `PyYAML` only). |

---

## Living Design Specification & Historical Lineage (`docs/design/`)

| Document | Purpose |
| --- | --- |
| [design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md) | Declared repository wiki equivalent: formal semantic contract, settled user rulings, v1 (`0.3.3`) construction lineage (`M1`–`M4`), and cross-project boundaries. |
| [design/DESIGN_LOG.md](design/DESIGN_LOG.md) | Reverse-chronological log of overturned claims, empirical discoveries, and milestone updates. |
