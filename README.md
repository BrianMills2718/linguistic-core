# linguistic-core

> **Global navigation:** use the [Vision knowledge index](https://github.com/BrianMills2718/vision/blob/main/wiki/index.md) as the canonical cross-repo entry point. This README remains the local entry point for this repository’s implementation, design, and evidence.

A broad, honestly-sourced predicate/relation vocabulary derived from
[SUMO](https://www.ontologyportal.org/) (the Suggested Upper Merged
Ontology), [PropBank](https://propbank.github.io/), and
[FrameNet](https://framenet.icsi.berkeley.edu/), with a governed pipeline for
compiling, verifying, and extending it.

*(A separate, deferred experimental research track on grounded word meaning lives
under [`experimental_grounding/`](experimental_grounding/GROUNDED_WORD_MEANING.md);
it is decoupled from `src/linguistic_core/` and does not alter the published
vocabulary packs.)*

This started as a component pack inside
[onto-canon6](https://github.com/BrianMills2718/onto-canon6)'s
governed-assertion middleware and was split into its own repository (see
[ADR-0040](docs/adr/0040-sumo-module-licensing-publish-under-open-terms.md)
and Plan #205 in onto-canon6) so it could be published, licensed, and
released independently of that platform.

**Cross-repo role.** This repository owns the stable, publishable predicate/relation
vocabulary and its governed source mappings. It does **not** own application
workflow semantics, runtime effects, provider discovery, or live world-state
truth. Linguistic Core and Semantic Foundry now share the same core preservation
principle — a canonical layer with versioned source mappings, not one giant
collapsed source ontology — while retaining different responsibilities.

For the cross-project authority matrix and lineage dispositions, see the
[ontology/semantic cluster architecture](https://github.com/BrianMills2718/vision/blob/main/wiki/synthesis/ontology-semantic-cluster-current-architecture-2026-09-07.md).
The earlier dated baseline is historical.

## Start here

**`docs/design/SEMANTIC_PREDICATE_VOCABULARY.md`** is the living design: what this
vocabulary is, what it is becoming, what is settled, what is still open, and —
in its closing compendium — where every piece of cited evidence lives, including
the parts that live in other repositories. Read it before proposing any change
to the pack's shape. `docs/design/DESIGN_LOG.md` records what changed in it and
why.

The [construction roadmap](docs/design/SEMANTIC_PREDICATE_VOCABULARY.md#critical-path)
builds the semantic contract, preserves donor meaning, integrates explicit
mappings, and compiles versioned releases. Earlier v1 packs (`0.1.0`–`0.3.3`)
remain pinned for existing consumers (`onto-canon6`) and M1/M3/M4 construction
probes; `linguistic_core@0.4.0` introduces the `linguistic-core-v2` pack layout
with predicate-local roles, multi-model-verified FrameNet links, FrameNet
hierarchy edges, ADR-0040-filtered SUMO links, and CC0 Wikidata state relations.
Downstream benchmark wins are not a prerequisite for building the foundation.
The roadmap declares and justifies its machine-checkable `durable_solo`
[planning path](docs/planning/PLANNING_PATH.json).

## What's here

- `docs/design/` — the living design (`SEMANTIC_PREDICATE_VOCABULARY.md`) and
  its decision log (`DESIGN_LOG.md`).
- `ontology_packs/linguistic_core/` — the versioned, compiled vocabulary
  pack (predicates, roles, entity types, hierarchy, constraints) as
  JSONL + a manifest per version.
- `src/linguistic_core/` — the pack compiler, source projection loaders
  (PropBank, FrameNet, SUMO), semantic-construction contract, role/relation
  contracts, `LinguisticCoreV2` query API, and the Jev-only SUMO `Merge.kif`
  top-down router (`jev_sumo_router.py`).
- `evaluation/` — active construction, M4 integration, and full-scale Jev SUMO
  routing evidence (`evaluation/jev_sumo_full_v1/`; superseded probes live
  under `evaluation/_archive/`).
- `experimental_grounding/` — separate, deferred grounded-word-meaning overview
  and probes (zero imports from `src/linguistic_core/`).
- `scripts/` — CLI entry points for compiling, auditing, and verifying
  the pack against its donor sources (historical derivation scripts live under
  `scripts/_archive/`).
- `tests/` — the pack's own standalone test suite (schema/compiler
  correctness; does not depend on onto-canon6's runtime).
- `docs/adr/0040-...` — the licensing decision this pack's publication
  terms rely on.

## Licensing and attribution

Published under GPL-compatible open terms per
[ADR-0040](docs/adr/0040-sumo-module-licensing-publish-under-open-terms.md),
which records the real, module-by-module SUMO license basis (46 of 66 SUMO
modules approved after the 2026-09-04 `FOAFmap.kif` addendum: `Merge.kif` + 44
modules in the original decision + `FOAFmap.kif`, which contributes zero
relation rows to `0.3.2`). See `LICENSE` for the exact terms.

This work derives from and is grateful to:

- **SUMO** (Suggested Upper Merged Ontology) — Adam Pease / Articulate
  Software and its many module contributors
  ([ontologyportal.org](https://www.ontologyportal.org/)). Only terms positively
  sourced from the 46 ADR-0040-approved modules are permitted in published packs.
- **PropBank** — the PropBank project (CC BY-SA 4.0).
- **FrameNet** — the FrameNet project, ICSI Berkeley (CC BY 3.0).
- **VerbNet 3.4** — University of Colorado Boulder / University of Pennsylvania
  ([verbs.colorado.edu](https://verbs.colorado.edu/)); distributed under its
  permissive attribution license (provided as-is, without warranty).
- **WordNet 3.1** — Princeton University
  ([wordnet.princeton.edu](https://wordnet.princeton.edu/)); distributed under
  the Princeton WordNet permissive license (provided as-is, without warranty).
- **Wikidata** — Wikimedia Foundation (CC0 1.0) for the 35 state-relation
  property definitions.

## Status

`linguistic_core@0.4.0` is the current v2 release (`linguistic-core-v2` schema),
compiled from **PropBank 3.4**, **FrameNet 1.7**, **VerbNet 3.4**, **WordNet 3.1**
(via `glazing`), and **ADR-0040-approved SUMO** `WordNetMappings`:
- **9,435 PropBank rolesets** (`7,682` with verb aliases, `1,753` non-verbal) and **24,353 predicate-local role definitions**
- **6,024 multi-model-verified FrameNet links** across `5,316` unique predicates (`3,768` audited native + `2,256` filled gaps; `1,349` noisy native links explicitly rejected; `1,662` verified links currently carry role maps)
- **6,613 VerbNet 3.4 links** (`4,809` unique predicates) and **3,087 ADR-0040-approved SUMO links** (`1,943` unique predicates)
- **1,595 FrameNet specificity-hierarchy edges** (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with role-to-role transforms
- **35 CC0 Wikidata + ADR-0040-approved SUMO persistent state relations** (`state_relations.jsonl`: employer, headquarters, citizenship, ownership, parent/subsidiary, part-whole, leadership, biographical/org dates)

### Quickstart (`LinguisticCoreV2`)

```python
from pathlib import Path
from linguistic_core.v2_query import LinguisticCoreV2

lc = LinguisticCoreV2.load(Path("ontology_packs/linguistic_core/0.4.0"))
lc.find_by_frame("Getting", include_subframes=True)   # 68 predicates (acquire.01, buy.01, ...)
lc.find_by_alias("acquisition", pos="n")              # [acquire.01]
lc.roll_up("lc:buy.01", max_depth=2)                  # Commerce_buy -> Getting -> Transfer + role maps
lc.get_state_relation("P108")                         # lc.state:employer (SUMO: employs)
```

### Jev-Only SUMO `Merge.kif` Top-Down Router (`jev_sumo_router.py`)

`src/linguistic_core/jev_sumo_router.py` routes unseen sentences (including idioms,
nominalizations, and persistent states) from SUMO `Entity` (`Process` / `Relation`
/ `Attribute`) down unmodified SUMO `Merge.kif` subclasses using OpenRouter's
Jev decision endpoint (`POST /api/v1/decisions`, `~typesafe/jev-latest`), with
zero keyword lookup and zero embeddings:
- Full `9,435`-predicate multi-label `Merge.kif` index built via `scripts/build_jev_sumo_index.py` (`8,151` `Process`, `1,284` `Attribute`, `231` SUMO classes, `0` errors, `$0.59` total).
- Full-scale benchmark (`evaluation/jev_sumo_full_v1/REPORT.md`): **`0.851 F1`** (`0.909` precision, `2` FPs) on the clean 62-pair canonicalization subset (`0.784 F1` on all 66 pairs) using **pure Jev top-1** predicate selection (`0.76s` avg latency, `$0.00019`–`$0.00041`/sentence), plus **`6/6` (`100%`)** on persistent state relations.

Earlier v1 packs (`0.1.0`–`0.3.3`) remain under `ontology_packs/linguistic_core/`
for backward compatibility with pinned consumers. See each pack's `manifest.yaml`
for exact provenance and SHA-256 hashes.
