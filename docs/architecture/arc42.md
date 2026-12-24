---
description: Standard arc42 architecture overview for linguistic-core (v0.6.0 pure offline vocabulary pack) with auto-projected module boundary diagram
status: current
---

# linguistic-core Architecture (arc42)

This is the single arc42 architecture summary for `linguistic-core` (`v0.6.0` package / `linguistic_core@0.5.0` vocabulary pack). Detailed pack layout, exact JSONL schemas, and the formal semantic contract stay in their dedicated owning documents:
- [docs/ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md) — plain-English technical guide for `0.5.0` and `LinguisticCoreV2.roll_up()`.
- [docs/PACK_SCHEMA_V2.md](../PACK_SCHEMA_V2.md) — exact JSONL and `manifest.yaml` schemas.
- [docs/design/SEMANTIC_PREDICATE_VOCABULARY.md](../design/SEMANTIC_PREDICATE_VOCABULARY.md) — formal semantic contract and v1 (`0.3.3`) lineage.

## 1. Introduction and Goals

Own a broad, honestly-sourced, offline predicate and persistent-state vocabulary pack compiled from PropBank 3.4, FrameNet 1.7, VerbNet 3.4, WordNet 3.1, CC0 Wikidata, and ADR-0040-approved SUMO modules. See [docs/GOAL.md](../GOAL.md).

## 2. Constraints

- **Licensing (`ADR-0040`):** Only terms positively sourced from the 46 approved SUMO modules may enter published packs; combined packs distribute under GPL-3.0-compatible open terms (`LICENSE`).
- **Pure offline wheel (`ADR-0049`):** Core package dependencies are strictly `pydantic` and `PyYAML`; zero network calls, zero API keys, and zero live LLM/extractor/comparator runtime code inside `src/linguistic_core/`.
- **Provenance integrity:** Native linguist mappings (`linguist_native`) and automated multi-label classifications (`jev_sumo_classified`) stay visibly separated by provenance tag, and rejected native links are never silently returned.

## 3. Context and Scope

- **In scope:** Compiled versioned packs (`ontology_packs/linguistic_core/0.1.0`–`0.5.0`), clean IEEE `data/sumo_merge_kif.json`, offline `LinguisticCoreV2` loader/roll-up API, bundle/provenance inspectors, and offline compilation/verification scripts (`scripts/`).
- **Out of scope:** Live claim extraction, pairwise claim comparison, entity resolution, vector retrieval, and temporal parsing (retired to git history `43e4e32` per [ADR-0049](../adr/0049-pure-vocabulary-pack-boundary.md)); `experimental_grounding/` remains a decoupled deferred research track with zero imports from `src/linguistic_core/`.
- **Primary consumer:** `onto-canon6` consumes this package as a pinned external dependency.

## 4. Solution Strategy

Compile donor resources into five deterministic, SHA-256-verified JSONL files (`predicates.jsonl`, `roles.jsonl`, `external_links.jsonl`, `hierarchy_edges.jsonl`, `state_relations.jsonl`) loaded offline by `LinguisticCoreV2`. Enforce directionality (`broaderThan` excluded by default), separate FrameNet `Inherits from` from `Perspective on`, and report lossy role drops explicitly in `RollUpStepV2`.

## 5. Building Block View

Enforceable module import boundaries for all 22 modules in `src/linguistic_core/` live in [model.c4](model.c4). Running `lockstep check arch gen` turns `model.c4` into `.importlinter` and refreshes the visual Mermaid diagram below:

<!-- lockstep arch-diagram -->

*Generated from [model.c4](model.c4) by `lockstep check arch gen`; edit `model.c4`, not this block.*

```mermaid
flowchart TD
    lc_assets["Packaged assets (linguistic_core.packaged_assets)"]
    lc_bundle["Bundle & lineage (linguistic_core.linguistic_bundle_v1)"]
    lc_compiler["Pack compiler (linguistic_core.glazing_compiler_v1)"]
    lc_cons_prof["Consumer profile (linguistic_core.consumer_profile_v1)"]
    lc_consumer["Consumer projections (linguistic_core.consumer_projection_v1)"]
    lc_contracts["Shared contracts (linguistic_core.contracts)"]
    lc_fn_proj["FrameNet projection (linguistic_core.framenet_projection_v1)"]
    lc_m4_acq["M4 acquisition mapping (linguistic_core.m4_acquisition_mapping_v1)"]
    lc_provenance["Semantic provenance (linguistic_core.semantic_provenance)"]
    lc_query["Offline v2 query API (linguistic_core.v2_query)"]
    lc_rel_assert["Relation assertions (linguistic_core.relation_assertion_v1)"]
    lc_role_lookup["Role slots lookup (linguistic_core.role_slots_lookup)"]
    lc_roles["Role definitions (linguistic_core.role_definition_v1)"]
    lc_sem_const["Semantic construction (linguistic_core.semantic_construction_v1)"]
    lc_sources["Donor sources (linguistic_core.linguistic_sources_v1)"]
    lc_src_audit["Source audit (linguistic_core.linguistic_source_audit_v1)"]
    lc_src_cov["Source coverage (linguistic_core.linguistic_source_coverage_v1)"]
    lc_src_proj["Source projection (linguistic_core.linguistic_source_projection_v1)"]
    lc_states["State relations (linguistic_core.state_relations_v1)"]
    lc_sumo_proj["SUMO projection (linguistic_core.sumo_projection_v1)"]
    lc_sumo_pub["SUMO publication (linguistic_core.sumo_publication_v1)"]
    lc_verifier["Multi-model verifier (linguistic_core.multi_model_verifier_v1)"]
    lc_bundle -->|"locates packaged assets"| lc_assets
    lc_bundle -->|"uses shared contracts"| lc_contracts
    lc_bundle -->|"reads FrameNet projection"| lc_fn_proj
    lc_bundle -->|"verifies donor provenance"| lc_provenance
    lc_bundle -->|"reads donor source metadata"| lc_sources
    lc_bundle -->|"reads SUMO publication metadata"| lc_sumo_pub
    lc_cons_prof -->|"profiles relation assertions"| lc_rel_assert
    lc_cons_prof -->|"uses role definitions"| lc_roles
    lc_consumer -->|"reads consumer profile"| lc_cons_prof
    lc_consumer -->|"projects relation assertions"| lc_rel_assert
    lc_consumer -->|"projects predicate-local roles"| lc_roles
    lc_fn_proj -->|"reads FrameNet donor metadata"| lc_sources
    lc_m4_acq -->|"maps acquisition constructions"| lc_sem_const
    lc_query -->|"locates bundled packs and Merge.kif"| lc_assets
    lc_query -->|"uses compiled pack schemas"| lc_compiler
    lc_query -->|"loads state-relation models"| lc_states
    lc_rel_assert -->|"binds predicate-local roles"| lc_roles
    lc_sem_const -->|"uses shared contracts"| lc_contracts
    lc_src_audit -->|"audits FrameNet projection"| lc_fn_proj
    lc_src_audit -->|"reads donor source rules"| lc_sources
    lc_src_cov -->|"measures FrameNet coverage"| lc_fn_proj
    lc_src_cov -->|"reads donor sources"| lc_sources
    lc_src_cov -->|"measures source projection coverage"| lc_src_proj
    lc_src_cov -->|"measures SUMO coverage"| lc_sumo_proj
    lc_src_proj -->|"reads donor sources"| lc_sources
    lc_src_proj -->|"uses source audit results"| lc_src_audit
    lc_sumo_proj -->|"reads SUMO donor metadata"| lc_sources
    lc_sumo_pub -->|"publishes approved SUMO projection"| lc_sumo_proj
    lc_verifier -->|"verifies compiled pack mappings"| lc_compiler
```

<!-- /lockstep arch-diagram -->

Foundation modules (`contracts`, `packaged_assets`, `glazing_compiler_v1`, `state_relations_v1`, `linguistic_sources_v1`, `role_definition_v1`) have zero internal dependencies on higher-level query, bundle, or consumer projection modules.

## 6. Runtime View

1. **Offline load (`LinguisticCoreV2.load_default()`):** `packaged_assets.py` locates the bundled `0.5.0` pack (wheel or checkout), verifies SHA-256 hashes from `manifest.yaml`, and builds in-memory lookup indexes.
2. **Query & roll-up (`v2_query.py`):** Callers query by predicate ID, lemma/POS alias, FrameNet frame, SUMO class, or state relation ID, and traverse upward via `roll_up()` with explicit `max_target_fanout` and role-drop reporting.
3. **Offline compilation (`scripts/`):** `scripts/export_clean_sumo_merge.py` exports the clean IEEE `sumo_merge_kif.json`; the `0.5.0` Jev enrichment/assembly scripts (`build_jev_*.py`, `build_merge_state_relations.py`, `build_state_predicate_links.py`, `build_pack_050.py`) are preserved as `43e4e32`-era offline build scripts (requiring the historical `jev_sumo_router` snapshot at commit `43e4e32` to re-run from scratch).

## 7. Deployment View

Distributed as a standard Python wheel (`pyproject.toml`, `hatchling`, Python 3.11+) embedding `ontology_packs/linguistic_core/`, `linguistic_trace_adjuncts/linguistic_core/`, and `data/sumo_merge_kif.json`.

## 8. Architecture Decisions & Known Limits

- Settled choices and ruled-out runtime options are consolidated in [docs/decisions/DECISIONS.md](../decisions/DECISIONS.md) (with full numbered ADRs preserved under `docs/adr/`).
- Current verified test counts and known vocabulary gaps live in [docs/REVIEW_BRIEF.md](../REVIEW_BRIEF.md) and [docs/planning/open-questions.json](../planning/open-questions.json).
