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

- [`docs/index.md`](docs/index.md) — full documentation index:
  - [`docs/ARCHITECTURE_V2.md`](docs/ARCHITECTURE_V2.md) — plain-English architecture & design guide (`0.5.0`).
  - [`docs/USAGE_AND_API.md`](docs/USAGE_AND_API.md) — wheel installation, `linguistic-core` CLI, and Python API reference.
  - [`docs/PACK_SCHEMA_V2.md`](docs/PACK_SCHEMA_V2.md) — exact JSONL pack schemas, provenance tags, and Jev build pipeline.
  - [`docs/EVALUATION_SUMMARY.md`](docs/EVALUATION_SUMMARY.md) — consolidated scoreboard across all 9 v2 evaluations.
  - [`docs/planning/IMPLEMENTATION_PLAN_V06.md`](docs/planning/IMPLEMENTATION_PLAN_V06.md) — concrete 7-packet 1-PR implementation plan for Stages 1–3 (`v0.6` roadmap).
  - [`docs/diagrams/architecture_v2_explorer.html`](docs/diagrams/architecture_v2_explorer.html) — interactive browser-viewable architecture diagram.
  - `docs/adr/` — accepted decisions (`ADR-0040` licensing, `ADR-0041` Jev SUMO routing, `ADR-0042` multi-event extraction, `ADR-0043` deterministic graph comparison, `ADR-0044` local reference grounding & quantified comparison, `ADR-0045` bi-temporal bounds, graded contradictions & syndication dedup, `ADR-0046` hybrid `sqlite-vec`/`fastembed` & event-first candidate generation, `ADR-0047` three-stage pipeline boundary, standards alignment & open failure modes, `ADR-0048` strict logical eligibility, explicit abstention & event identity).
  - `docs/design/` — the living design (`SEMANTIC_PREDICATE_VOCABULARY.md`) and chronological decision log (`DESIGN_LOG.md`).
- `ontology_packs/linguistic_core/` — versioned, SHA-256-verified compiled vocabulary packs (`0.1.0`–`0.5.0`).
- `src/linguistic_core/` — `LinguisticCoreV2` query/roll-up API, `JevSumoRouter` (`jev_sumo_router.py`), `MultiEventExtractor` (`multi_event_extractor.py`), deterministic graded `compare_graphs()` (`graph_compare.py`), bi-temporal `dateparser` helper (`temporal.py`), reversible SQLite `EntityResolver` with `datasketch` syndication dedup, anti-bridge clustering, and optional `sqlite-vec`/`fastembed` hybrid retrieval (`entity_resolver.py`, ADR-0044/0045/0046), pack compiler, and donor projection contracts.
- `evaluation/` — retained v1 construction and v2 evaluation evidence (`jev_sumo_full_v1/`, `pack_050_verification/`, `milestone_b_multi_event/`, `milestone_c_poc/`, `milestone_d_wild_text/`, `real_wikipedia_eval/`, `uap_framing_study/`, `uap_resolver_prototype/`, `multitopic_20doc/`).
- `experimental_grounding/` — separate, deferred grounded-word-meaning overview and probes (zero imports from `src/linguistic_core/`).
- `scripts/` — CLI scripts for compiling, aligning, verifying, and benchmarking the pack.
- `tests/` — standalone test suite (`215 passed, 8 skipped`).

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

### Quickstart (`LinguisticCoreV2` & `JevSumoRouter`)

```python
from linguistic_core import LinguisticCoreV2, JevSumoRouter, MultiEventExtractor, compare_graphs

lc = LinguisticCoreV2.load_default()                 # loads bundled 0.5.0 pack (wheel or checkout)
lc.find_by_frame("Getting", include_subframes=True)   # 68 predicates (acquire.01, buy.01, ...)
lc.find_by_alias("acquisition", pos="n")              # [acquire.01]
lc.roll_up("lc:buy.01", max_depth=2)                  # Commerce_buy -> Getting -> Event + role maps
lc.get_state_relation("P108")                         # lc.state:employer (SUMO: employs)
lc.get_state_relation("lc.state:spouse")              # SUMO Merge.kif factual state

# Self-contained Jev-only SUMO Merge.kif router (bundles polarity/modality/aspect in Call 1)
router = JevSumoRouter.from_pack(lc)                  # auto-loads bundled SUMO Merge.kif DB
res = router.route(
    "After Q3 budget cuts, Acme gave Jane the ax on Friday.",
    target="gave Jane the ax",
)  # -> fire.02 | scope=(affirmed, actual, completed)

# End-to-end multi-event extraction and deterministic cross-passage comparison
extractor = MultiEventExtractor(lc, router)
g1 = extractor.extract("Last quarter, Acme bought Beta.")
g2 = extractor.extract("Acme's acquisition of Beta closed in March.")
cmp = compare_graphs(lc, g1, g2)  # matches via rollup_frame:Getting with aligned roles & scope
```

Or run from the command line:

```bash
linguistic-core "Under antitrust pressure, Acme called off the merger with Beta."
# or: uv run python -m linguistic_core "Under antitrust pressure, Acme called off the merger with Beta."
```

### Jev-Only SUMO `Merge.kif` Top-Down Router (`jev_sumo_router.py`) & Multi-Event Extractor (`multi_event_extractor.py`)

`src/linguistic_core/jev_sumo_router.py` routes unseen sentences—or explicit
`(target, context)` spans for contextualized idioms and nested multi-event
reification—from SUMO `Entity` (`Process` / `Relation` / `Attribute`) down
unmodified SUMO `Merge.kif` subclasses using OpenRouter's Jev decision endpoint
(`POST /api/v1/decisions`, `~typesafe/jev-latest`), with zero keyword lookup
and zero embeddings:
- Bundles `top_kind` + `polarity` + `modality` + `aspect` in parallel in Call 1 (`6/6` on flagship scope contrasts; `7/7` on contextualized idioms and nested reification pairs in `evaluation/pack_050_verification/REPORT.md`).
- Full-scale 66-pair benchmark (`evaluation/jev_sumo_full_v1/REPORT.md`): **`0.851 F1`** (`0.909` precision, `2` FPs) on the clean 62-pair subset (`0.784 F1` full 66) combining pure Jev top-1 predicate routing (`$0.00019`–`$0.00041`/sentence) with `claude-haiku-5.5` role/entity/scope extraction (`$0.0299` total for 66 pairs).
- `src/linguistic_core/multi_event_extractor.py` (Milestone B, [ADR-0042](docs/adr/0042-multi-event-decomposition-and-reification.md)) wraps `JevSumoRouter` and `LinguisticCoreV2` with a pluggable surface mention decomposer and Jev role binder to extract validated multi-event / nested reification graphs directly from raw sentences or multi-sentence passages (`evaluation/milestone_b_multi_event/REPORT.md`).

Earlier packs (`0.1.0`–`0.4.0`) remain under `ontology_packs/linguistic_core/`
for backward compatibility with pinned consumers. See each pack's `manifest.yaml`
for exact provenance and SHA-256 hashes.
