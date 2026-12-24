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

- **[`docs/INDEX.md`](docs/INDEX.md)** — auto-generated plain-English routing front door (goal, architecture & visual module diagram, decisions, open questions, Projection Flow Map, and link to [`docs/generated/files.md`](docs/generated/files.md)).
- **`docs/ARCHITECTURE_V2.md`** — concise plain-English guide to the current
  `linguistic_core@0.5.0` pack layout, `LinguisticCoreV2` roll-up rules, the
  Jev-only SUMO `Merge.kif` top-down router, `(target, context)` multi-event
  reification, and why key design choices were made.
- **`docs/design/SEMANTIC_PREDICATE_VOCABULARY.md`** — the living design and
  formal semantic contract: what this vocabulary is, what is settled, what is
  open, and where every piece of cited evidence lives. Read before proposing
  contract changes. `docs/design/DESIGN_LOG.md` records chronological updates.

The [construction roadmap](docs/design/SEMANTIC_PREDICATE_VOCABULARY.md#critical-path)
builds the semantic contract, preserves donor meaning, integrates explicit
mappings, and compiles versioned releases. Earlier v1 packs (`0.1.0`–`0.3.3`)
remain pinned for existing consumers (`onto-canon6`) and M1/M3/M4 construction
probes; `linguistic_core@0.5.0` is the current `linguistic-core-v2` release
(`0.4.0` remains alongside it for backward compatibility), adding 100% Jev
multi-label SUMO `Merge.kif` coverage, Jev-aligned FrameNet gap role maps,
and `138` persistent state relations (`35` CC0 Wikidata + `103` factual `Merge.kif`).
Downstream benchmark wins are not a prerequisite for building the foundation.

## What's here

- [`docs/GUIDE.md`](docs/GUIDE.md) — full technical reading guide (v2 pack guides, schema, evaluation history, and ADRs `0040`–`0049`):
  - [`docs/architecture/arc42.md`](docs/architecture/arc42.md) & [`docs/architecture/model.c4`](docs/architecture/model.c4) — arc42 architecture overview and enforceable module boundary diagram.
  - [`docs/decisions/DECISIONS.md`](docs/decisions/DECISIONS.md) — single living register of active decisions and ruled-out options.
  - [`docs/REVIEW_BRIEF.md`](docs/REVIEW_BRIEF.md) — current-state review briefing and verified test evidence.
  - [`docs/ARCHITECTURE_V2.md`](docs/ARCHITECTURE_V2.md) — plain-English architecture & design guide (`0.5.0`).
  - [`docs/USAGE_AND_API.md`](docs/USAGE_AND_API.md) — wheel installation and offline Python API reference.
  - [`docs/PACK_SCHEMA_V2.md`](docs/PACK_SCHEMA_V2.md) — exact JSONL pack schemas, provenance tags, and pack build pipeline.
  - [`docs/adr/0049-pure-vocabulary-pack-boundary.md`](docs/adr/0049-pure-vocabulary-pack-boundary.md) — `v0.6.0` pure vocabulary pack boundary (retiring in-repo LLM extraction, graph comparison, and entity resolution machinery).
  - [`docs/EVALUATION_SUMMARY.md`](docs/EVALUATION_SUMMARY.md) — consolidated historical evaluation scoreboard.
  - `docs/adr/` — accepted decisions (`ADR-0040` licensing, `ADR-0049` pure vocabulary pack boundary; historical runtime exploration ADRs `0041`–`0048` superseded per `ADR-0049`).
  - `docs/design/` — the living design (`SEMANTIC_PREDICATE_VOCABULARY.md`) and chronological decision log (`DESIGN_LOG.md`).
- `ontology_packs/linguistic_core/` — versioned, SHA-256-verified compiled vocabulary packs (`0.1.0`–`0.5.0`).
- `src/linguistic_core/` — pure offline `LinguisticCoreV2` query/roll-up API (`v2_query.py`), clean IEEE SUMO `Merge.kif` asset loader (`packaged_assets.py`), pack compiler, bundle/provenance inspectors, and donor projection contracts (core dependencies: `pydantic` and `PyYAML` only).
- `evaluation/` — retained v1 construction and v2 evaluation evidence (`jev_sumo_full_v1/`, `pack_050_verification/`, `milestone_b_multi_event/`, `milestone_c_poc/`, `milestone_d_wild_text/`, `real_wikipedia_eval/`, `uap_framing_study/`, `uap_resolver_prototype/`, `multitopic_20doc/`).
- `experimental_grounding/` — separate, deferred grounded-word-meaning overview and probes (zero imports from `src/linguistic_core/`).
- `scripts/` — CLI scripts for compiling, aligning, verifying, and benchmarking the pack.
- `tests/` — standalone test suite (`184 passed, 8 skipped`).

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

`linguistic_core@0.5.0` is the current v2 release (`linguistic-core-v2` schema),
compiled from **PropBank 3.4**, **FrameNet 1.7**, **VerbNet 3.4**, **WordNet 3.1**
(via `glazing`), **CC0 Wikidata**, and **ADR-0040-approved SUMO** (`Merge.kif` + `WordNetMappings`):
- **9,435 PropBank rolesets** (`7,682` with verb aliases, `1,753` non-verbal) and **24,353 predicate-local role definitions**
- **6,024 multi-model-verified FrameNet links** across `5,316` unique predicates (`3,768` audited native + `2,256` filled gaps; `1,349` noisy native links explicitly rejected; **`5,932 / 6,024` (`98.5%`) carry role maps**, including `+4,270` Jev-aligned role maps)
- **6,613 VerbNet 3.4 links** (`4,809` unique predicates)
- **100% SUMO coverage (`9,435 / 9,435` predicates):** `3,087` `linguist_native` WordNet-bridged links (`1,943` predicates) + `17,967` `jev_sumo_classified` multi-label `Merge.kif` links (kept visibly distinct by provenance; 100% ADR-0040 verified)
- **1,595 FrameNet specificity-hierarchy edges** (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with role-to-role transforms
- **138 persistent state relations** (`state_relations.jsonl`: `35` CC0 Wikidata + `103` Jev-filtered factual `Merge.kif` SUMO relations covering kinship, mental attitudes, containment, physical measurements, and organizational states; `21` cross-linked via `28` links to `25` distinct PropBank predicates via `related_predicate_ids`)

### Quickstart (`LinguisticCoreV2`)

```python
from linguistic_core import LinguisticCoreV2, installed_sumo_hierarchy_path

lc = LinguisticCoreV2.load_default()                 # loads bundled 0.5.0 pack offline (wheel or checkout)
lc.find_by_frame("Getting", include_subframes=True)   # 68 predicates (acquire.01, buy.01, ...)
lc.find_by_alias("acquisition", pos="n")              # [acquire.01]
lc.roll_up("lc:buy.01", max_depth=2)                  # Commerce_buy -> Getting -> Event + role maps
lc.get_state_relation("P108")                         # lc.state:employer (SUMO: employs)
lc.get_state_relation("lc.state:spouse")              # SUMO Merge.kif factual state
merge_kif_json = installed_sumo_hierarchy_path()      # clean IEEE SUMO Merge.kif hierarchy JSON
```

> **Note (`ADR-0049`):** `linguistic-core` (`v0.6.0`) is strictly a pure offline vocabulary pack and compiler/verification repository. Live extraction, entity resolution, and pairwise claim comparison live in consuming applications (such as `onto-canon6`); the earlier v2 runtime exploration snapshot remains preserved in git history at commit `43e4e32`.

Earlier packs (`0.1.0`–`0.4.0`) remain under `ontology_packs/linguistic_core/`
for backward compatibility with pinned consumers. See each pack's `manifest.yaml`
for exact provenance and SHA-256 hashes.
