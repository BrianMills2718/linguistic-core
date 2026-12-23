# `linguistic-core` Documentation Index

Entry point for all technical guides, architecture decisions, diagrams, evaluation scoreboards, and historical design records in `linguistic-core` (`v0.5.1` package / `linguistic_core@0.5.0` pack, ADRs `0040`–`0048`).

---

## Core v2 Guides (Start Here)

| Document | What it covers |
| --- | --- |
| [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) | Plain-English overview of `linguistic_core@0.5.0`, `LinguisticCoreV2.roll_up()`, the Jev SUMO `Merge.kif` router, `MultiEventExtractor`, `EntityResolver`, graded bi-temporal `compare_graphs()`, milestones A–E, and open gaps. |
| [USAGE_AND_API.md](USAGE_AND_API.md) | Installation (wheel & checkout), CLI (`linguistic-core`), and Python API reference with exact signatures and runnable examples for `LinguisticCoreV2`, `JevSumoRouter`, `MultiEventExtractor`, and `compare_graphs()`. |
| [PACK_SCHEMA_V2.md](PACK_SCHEMA_V2.md) | Exact file schemas for `manifest.yaml` and the 5 JSONL files in `0.5.0`, provenance tags, `StateRelationV1` conventions, and the Jev build/rebuild pipeline. |
| [EVALUATION_SUMMARY.md](EVALUATION_SUMMARY.md) | Consolidated scoreboard, costs, and lessons learned across all 9 v2 evaluations (including Milestone C, wild multi-paragraph text, live Wikipedia articles, the 5-source UAP framing study, the ADR-0044/0045 resolver prototype, and the 20-doc multi-topic ADR-0046 hybrid retrieval eval). |
| [planning/IMPLEMENTATION_PLAN_V06.md](planning/IMPLEMENTATION_PLAN_V06.md) | Seven copy-pasteable 1-PR implementation packets (exact files, schemas, guardrails, acceptance tests, and commands) turning ADRs `0047`–`0048` into ready-to-execute work across Stages 1, 2, and 3. |
| [diagrams/architecture_v2_explorer.html](diagrams/architecture_v2_explorer.html) | Self-contained interactive visual explorer covering `linguistic_core@0.5.0`, the Jev SUMO router, `MultiEventExtractor`, and Milestones A–D (open directly in any desktop browser; blue/orange/grey colorblind-safe palette). |

---

## Architecture Decision Records (`docs/adr/`)

| ADR | Status | Decision |
| --- | --- | --- |
| [ADR-0040](adr/0040-sumo-module-licensing-publish-under-open-terms.md) | Accepted | SUMO module allowlist (46 approved modules) and GPL-compatible open publication terms. |
| [ADR-0041](adr/0041-jev-sumo-merge-kif-routing.md) | Accepted | Jev-only top-down routing over unmodified SUMO `Merge.kif` (and why raw embeddings / custom top-level domain redesign were set aside). |
| [ADR-0042](adr/0042-multi-event-decomposition-and-reification.md) | Accepted | Three-stage `MultiEventExtractor` separating LLM surface span decomposition from Jev canonical predicate/scope/role grounding and `RelationAssertionV1` projection. |
| [ADR-0043](adr/0043-deterministic-graph-comparison.md) | Accepted | Zero-LLM cross-passage `compare_assertions()` / `compare_graphs()` combining exact IDs, state cross-links, bounded `roll_up()`, FrameNet role alignment, `ScopeJudgmentV1`, and whole-token participant matching. |
| [ADR-0044](adr/0044-local-reference-grounding-and-quantified-comparison.md) | Accepted (Prototype) | Document-local reference grounding (`antecedent_text`), reversible SQLite entity resolution (`EntityResolver`) with constrained clustering and separate directed relations, and quantifier/concept-aware comparison (`ResolutionSnapshotV1`). |
| [ADR-0045](adr/0045-bitemporal-graded-comparison-and-syndication-dedup.md) | Accepted | Graphiti-style 4-timestamp bi-temporal intervals + `dateparser`, graded contradictions (`polarity_contradiction` vs. `overlap_tension` vs. `temporal_change`) with directed `subset`/`superset` rules, `datasketch` MinHash LSH syndication deduplication, and anti-bridge constrained clustering. |
| [ADR-0046](adr/0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md) | Accepted | Deduplicated name-weighted `entities_fts` BM25, optional `sqlite-vec` + `fastembed` (ONNX CPU) cosine KNN inside the same SQLite file (`linguistic-core[vector]`), and 3-channel event-first `generate_candidate_pairs()` (never auto-merges). |
| [ADR-0047](adr/0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md) | Accepted (Architecture & Roadmap) | Three-stage pipeline boundary (Pre-Extraction -> Immutable Extraction -> Revisable Post-Extraction Enrichment), alignment with FactBank / Generalized Quantifiers / ISO-TimeML / W3C ORG, Jev-preferred entity-matched fallback, and tracked open failure modes. |
| [ADR-0048](adr/0048-logical-eligibility-explicit-abstention-and-event-identity.md) | Accepted | Strict logical eligibility gates (all aligned roles must match, factual modality required, `temporal_status`, same-polarity disjoint-year `temporal_change`), explicit `undecidable` abstention & lossy `roll_up()` propagation, `propose_event_pairs()` separation, and compiler role-uniqueness enforcement (Issue #33). |

---

## Living Design Specification & Historical Lineage (`docs/design/`)

| Document | Purpose |
| --- | --- |
| [design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md) | Declared repository wiki equivalent: formal semantic contract, settled user rulings, v1 (`0.3.3`) construction lineage (`M1`–`M4`), and cross-project boundaries. |
| [design/DESIGN_LOG.md](design/DESIGN_LOG.md) | Reverse-chronological log of overturned claims, empirical discoveries, and milestone updates. |
