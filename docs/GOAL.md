---
description: Forward-intent goal contract for linguistic-core (pure offline predicate vocabulary pack, compiler, and license-governed boundary)
status: current
---

# linguistic-core: Purpose, Scope, and Boundary

## Outcome & North Star

Deliver a broad, offline predicate and persistent-state vocabulary pack compiled from PropBank, FrameNet, VerbNet, WordNet, Wikidata, and ADR-0040 SUMO modules under clean GPL-3.0 / CC BY-SA licensing.

Source: Brian, 2026-12-23 ([ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md)) and [ADR-0040](adr/0040-sumo-module-licensing-publish-under-open-terms.md).

## Scope (`v0.6.2` / Pack `0.5.2`)

- **Compiled versioned vocabulary packs (`ontology_packs/linguistic_core/`):** SHA-256-verified JSONL packs (`0.5.2` current; `0.1.0`–`0.5.1` preserved for pinned consumers) plus bundled clean IEEE SUMO `data/sumo_merge_kif.json`.
- **Pure offline query & roll-up API (`src/linguistic_core/v2_query.py`, `packaged_assets.py`):** Zero-network, zero-API-key lookup and FrameNet roll-up with explicit role loss and SUMO lookup (`pydantic` and `PyYAML` dependencies only).
- **Compiler, provenance, and license verification (`glazing_compiler_v1.py`, `linguistic_bundle_v1.py`, `semantic_provenance.py`, `scripts/`):** Deterministic pack compilation, donor provenance preservation, and blocking `ADR-0040` SUMO allowlist enforcement.
- **Formal semantic contract:** Maintained in [docs/design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md) and [docs/ARCHITECTURE_V2.md](ARCHITECTURE_V2.md).

## Out of Scope

- **Live LLM/Jev extraction, claim comparison, entity resolution, vector databases, and temporal parsing:** Explicitly retired from this repository under [ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md); these belong in consuming applications (such as `onto-canon6`).
- **Application workflow semantics or live world-state truth:** Owned by downstream consumers, never by the vocabulary pack.
- **Grounded word meaning experiments (`experimental_grounding/`):** Separate deferred research track kept completely decoupled from `src/linguistic_core/`.
