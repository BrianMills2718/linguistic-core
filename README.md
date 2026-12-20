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
builds the semantic contract, bounds source coverage, preserves donor meaning,
integrates explicit mappings, and compiles a coherent release. Stages 1–3
(executable semantic contract, finite first-release inventory, and
source-preserving donor compilation) are accepted; the active frontier is
**deliberate integration** (reviewed directional mappings, contextual role
transforms, and predicate-local role-definition serialization).
Downstream benchmark wins are not a prerequisite for building the foundation.
The roadmap declares and justifies its machine-checkable `durable_solo`
[planning path](docs/planning/PLANNING_PATH.json).

## What's here

- `docs/design/` — the living design (`SEMANTIC_PREDICATE_VOCABULARY.md`) and
  its decision log (`DESIGN_LOG.md`).
- `ontology_packs/linguistic_core/` — the versioned, compiled vocabulary
  pack (predicates, roles, entity types, hierarchy, constraints) as
  JSONL + a manifest per version.
- `src/linguistic_core/` — the compiler, donor-mapping crosswalk,
  semantic-construction contract, and two-independent-model-pass verification
  pipeline.
- `evaluation/` — active construction, inventory, and M4 integration evidence
  (superseded probes live under `evaluation/_archive/`).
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
  ([ontologyportal.org](https://www.ontologyportal.org/)).
- **PropBank** — the PropBank project.
- **FrameNet** — the FrameNet project, ICSI Berkeley.

## Status

`linguistic_core@0.3.3` is the current version: a relation-layer extension of
`0.3.2`, adding predicate relations, role correspondences, and symmetric role
pairs while inheriting its predicates, roles, and types. (`0.4.0-rc1` is a
non-default, fail-closed sparse runtime view with `default_activation: false`,
not an active release candidate.) These declarations do not yet implement the
full semantic contract in the construction roadmap. See the pack's own
`ontology_packs/linguistic_core/<version>/manifest.yaml` for exact provenance
per version.
