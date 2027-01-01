# linguistic-core

> **Navigation:** Start at [`docs/INDEX.md`](docs/INDEX.md) (auto-generated routing front door) or [`docs/GUIDE.md`](docs/GUIDE.md). *(Internal cross-repo context for the author's private workspace lives in the private `BrianMills2718/vision` repository.)*

A broad, honestly-sourced predicate/relation vocabulary derived from
[SUMO](https://www.ontologyportal.org/) (the Suggested Upper Merged
Ontology), [PropBank](https://propbank.github.io/), and
[FrameNet](https://framenet.icsi.berkeley.edu/), with a governed pipeline for
compiling, verifying, and extending it.

*(A separate, deferred experimental research track on grounded word meaning lives
under [`experimental_grounding/`](experimental_grounding/GROUNDED_WORD_MEANING.md);
it is decoupled from `src/linguistic_core/` and does not alter the published
vocabulary packs.)*

This started as a component pack inside the private `onto-canon6`
governed-assertion middleware and was split into its own public repository (see
[ADR-0040](docs/adr/0040-sumo-module-licensing-publish-under-open-terms.md))
so it could be published, licensed, and released independently of that platform.

**Cross-repo role.** This repository owns the stable, publishable predicate/relation
vocabulary and its governed source mappings. It does **not** own application
workflow semantics, runtime effects, provider discovery, or live world-state
truth. Linguistic Core and Semantic Foundry share the same core preservation
principle — a canonical layer with versioned source mappings, not one giant
collapsed source ontology — while retaining different responsibilities.

## Start here

- **[`docs/INDEX.md`](docs/INDEX.md)** — auto-generated plain-English routing front door (goal, architecture & visual module diagram, decisions, open questions, Projection Flow Map, and link to [`docs/generated/files.md`](docs/generated/files.md)).
- **`docs/ARCHITECTURE_V2.md`** — concise plain-English guide to the current
  `linguistic_core@0.5.2` pack layout, `LinguisticCoreV2.roll_up()` rules,
  clean IEEE `sumo_merge_kif.json`, and the `v0.6.0` pure vocabulary pack boundary (`ADR-0049`).
- **`docs/design/SEMANTIC_PREDICATE_VOCABULARY.md`** — the living design and
  formal semantic contract: what this vocabulary is, what is settled, what is
  open, and where every piece of cited evidence lives. Read before proposing
  contract changes. `docs/design/DESIGN_LOG.md` records chronological updates.

The [construction roadmap](docs/design/SEMANTIC_PREDICATE_VOCABULARY.md#critical-path)
builds the semantic contract, preserves donor meaning, integrates explicit
mappings, and compiles versioned releases. Earlier v1 packs (`0.1.0`–`0.3.3`)
remain pinned for existing consumers (`onto-canon6`) and M1/M3/M4 construction
probes. Package `0.6.2` defaults to pack `0.5.2`. The reader preserves all
targets when a FrameNet role has multiple parents. The [review ledger](config/pack_052.json)
records the evidence for each corrected or deliberately unfilled mapping.
Use the [offline checks](evaluation/semantic_preservation/README.md) to compare
paths and reproduce the counts. Earlier packs remain selectable by version.

## What's here

- [`docs/GUIDE.md`](docs/GUIDE.md) — full technical reading guide (v2 pack guides, schema, evaluation history, and ADRs `0040`–`0049`):
  - [`docs/architecture/arc42.md`](docs/architecture/arc42.md) & [`docs/architecture/model.c4`](docs/architecture/model.c4) — arc42 architecture overview and enforceable module boundary diagram.
  - [`docs/decisions/DECISIONS.md`](docs/decisions/DECISIONS.md) — single living register of active decisions and ruled-out options.
  - [`docs/REVIEW_BRIEF.md`](docs/REVIEW_BRIEF.md) — current-state review briefing and verified test evidence.
  - [`docs/ARCHITECTURE_V2.md`](docs/ARCHITECTURE_V2.md) — plain-English architecture & design guide (`0.5.2`).
  - [`docs/USAGE_AND_API.md`](docs/USAGE_AND_API.md) — wheel installation and offline Python API reference.
  - [`docs/PACK_SCHEMA_V2.md`](docs/PACK_SCHEMA_V2.md) — exact JSONL pack schemas, provenance tags, and pack build pipeline.
  - [`docs/adr/0049-pure-vocabulary-pack-boundary.md`](docs/adr/0049-pure-vocabulary-pack-boundary.md) — `v0.6.0` pure vocabulary pack boundary (retiring in-repo LLM extraction, graph comparison, and entity resolution machinery).
  - [`docs/EVALUATION_SUMMARY.md`](docs/EVALUATION_SUMMARY.md) — consolidated historical evaluation scoreboard.
  - `docs/adr/` — accepted decisions (`ADR-0040` licensing, `ADR-0049` pure vocabulary pack boundary; historical runtime exploration ADRs `0041`–`0048` superseded per `ADR-0049`).
  - `docs/design/` — the living design (`SEMANTIC_PREDICATE_VOCABULARY.md`) and chronological decision log (`DESIGN_LOG.md`).
- `ontology_packs/linguistic_core/` — versioned, SHA-256-verified compiled vocabulary packs (`0.1.0`–`0.5.2`).
- `src/linguistic_core/` — pure offline `LinguisticCoreV2` query/roll-up API (`v2_query.py`), clean IEEE SUMO `Merge.kif` asset loader (`packaged_assets.py`), pack compiler, bundle/provenance inspectors, and donor projection contracts (core dependencies: `pydantic` and `PyYAML` only).
- `evaluation/` — retained v1 construction and v2 evaluation evidence (`jev_sumo_full_v1/`, `pack_050_verification/`, `milestone_b_multi_event/`, `milestone_c_poc/`, `milestone_d_wild_text/`, `real_wikipedia_eval/`, `uap_framing_study/`, `uap_resolver_prototype/`, `multitopic_20doc/`).
- `experimental_grounding/` — separate, deferred grounded-word-meaning overview and probes (zero imports from `src/linguistic_core/`).
- `scripts/` — CLI scripts for compiling, aligning, verifying, and benchmarking the pack.
- `tests/` — standalone test suite, including byte-for-byte rebuild and semantic checks.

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

`linguistic_core@0.5.2` is the default v2 pack (`linguistic-core-v2` schema),
compiled from **PropBank 3.4**, **FrameNet 1.7**, **VerbNet 3.4**, **WordNet 3.1**
(via `glazing`), **CC0 Wikidata**, and **ADR-0040-approved SUMO** (`Merge.kif` + `WordNetMappings`):
- **9,435 PropBank rolesets** (`7,682` with verb aliases, `1,753` non-verbal) and **24,353 predicate-local role definitions**
- **6,004 verified FrameNet links** across 5,311 predicates. Of these links, 3,777 map every local role, 2,139 map some, 86 map none despite having roles, and 2 have no local roles. Another 1,349 links were rejected and 52 remain unresolved.
- **6,613 VerbNet 3.4 links** (`4,809` unique predicates)
- **All 9,435 predicates have at least one SUMO link.** The 16,499 links comprise 3,087 WordNet links, 13,384 model classifications and 28 curated links. Coverage measures the presence of a link. Accuracy requires separate evaluation.
- **1,595 FrameNet specificity-hierarchy edges** (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with role-to-role transforms
- **138 persistent state relations** (`state_relations.jsonl`: `35` CC0 Wikidata + `103` Jev-filtered factual `Merge.kif` SUMO relations covering kinship, mental attitudes, containment, physical measurements, and organizational states; `21` cross-linked via `28` links to `25` distinct PropBank predicates via `related_predicate_ids`)

### Quickstart (`LinguisticCoreV2`)

```python
from linguistic_core import LinguisticCoreV2, installed_sumo_hierarchy_path

lc = LinguisticCoreV2.load_default()                 # loads bundled 0.5.2 pack offline (wheel or checkout)
lc.find_by_frame("Getting", include_subframes=True)   # 68 predicates (acquire.01, buy.01, ...)
lc.find_by_alias("acquisition", pos="n")              # [acquire.01]
lc.roll_up("lc:buy.01", max_depth=2)                  # Commerce_buy -> Getting -> Event + role maps
lc.get_state_relation("P108").sumo_relation_inverse   # True, employs(employer, employee)
lc.get_state_relation("lc.state:spouse")              # SUMO Merge.kif factual state
lc.roll_up("lend.01", strict_projection=True)          # require a complete, unambiguous mapping
merge_kif_json = installed_sumo_hierarchy_path()      # clean IEEE SUMO Merge.kif hierarchy JSON
```

> **Note (`ADR-0049`):** `linguistic-core` (`v0.6.2`) is strictly a pure offline vocabulary pack and compiler/verification repository. Live extraction, entity resolution, and pairwise claim comparison live in consuming applications (such as `onto-canon6`); the earlier v2 runtime exploration snapshot remains preserved in git history at commit `43e4e32`.

Earlier packs (`0.1.0`–`0.5.1`) remain under `ontology_packs/linguistic_core/`
for backward compatibility with pinned consumers. See each pack's `manifest.yaml`
for exact provenance and SHA-256 hashes.
