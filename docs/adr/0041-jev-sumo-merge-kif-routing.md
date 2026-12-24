# ADR-0041: Jev-Only Top-Down Routing Over Unmodified SUMO `Merge.kif`

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-21
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0040](0040-sumo-module-licensing-publish-under-open-terms.md), [evaluation/jev_sumo_full_v1/REPORT.md](../../evaluation/jev_sumo_full_v1/REPORT.md)

## Context

In `linguistic_core@0.4.0`, the paraphrase evaluation script (`scripts/eval_paraphrase_rollup_v2.py`) built candidate menus via keyword/stem lookup. That approach missed idioms (`"Acme let Jane go"`, `"Acme gave Jane the ax"`) and noun-form events (`"Acme's acquisition of Beta"`).

Three candidate replacements were considered:
1. **Raw sentence-to-dictionary embeddings** (`openai/text-embedding-3-small`).
2. **A custom 25–40 top-level domain ontology** designed from scratch for top-down routing.
3. **Unmodified SUMO `Merge.kif` top-down routing via TypeSafe AI's Jev decision model** (`POST https://openrouter.ai/api/v1/decisions`, `~typesafe/jev-latest`), solving SUMO's original 79% unmapped gap (`7,492 / 9,435` predicates) and overlapping categories via multi-label placement (`1–3` Jev-classified `Merge.kif` classes per predicate).

## Decision

Adopt **Jev-only top-down routing over unmodified SUMO `Merge.kif`** (`src/linguistic_core/jev_sumo_router.py`), with zero keyword lookup and zero embeddings in the core router:

1. **Keep SUMO `Merge.kif` unmodified:** Among our three expert-authored hierarchies, FrameNet 1.7 has `480` roots (`398` standalone under `Inheritance`) and VerbNet 3.4 covers verbs only (`102` top-level classes). `Merge.kif` is the only single-root hierarchy covering events (`Process`: `226` nodes), persistent states (`Relation`: `138` relations in `0.5.0`), and qualities (`Attribute`: `54` nodes).
2. **Solve overlap and coverage via multi-label indexing:** Attach every PropBank roleset to `1–3` Jev-classified `Merge.kif` classes (`scripts/build_jev_sumo_index.py`, `$0.5928` once for all `9,435` predicates, `0` errors), keeping `jev_sumo_classified` provenance separate from `linguist_native` WordNet-bridged links.
3. **Never truncate dense leaves alphabetically:** When winning SUMO leaves collect `> 150` predicates (e.g., `Stating`: `785`, `Managing`: `709`), narrow via verified FrameNet frames first and parallel chunked Jev rounds (`<= 150` per round) second.
4. **Bundle Call-1 scope in parallel:** Evaluate `top_kind` + `polarity` + `modality` + `aspect` in one Jev `choose_many()` pass.
5. **Keep raw embeddings out of the repository for now:** Revisit a hybrid embedding + Jev stage only if standalone Jev hits a measured ceiling on larger benchmarks.

## Evidence

- Unretained exploratory check of raw sentence embeddings (`openai/text-embedding-3-small`) on 12 idioms scored `3/12` (`25%`); proper nouns distorted similarity (`"Acme"` matched `accrete.01` and `ace.01`).
- Full-scale 66-pair benchmark (`evaluation/jev_sumo_full_v1/REPORT.md`): pure Jev top-1 predicate routing (`$0.00019`–`$0.00041`/sentence) paired with `claude-haiku-5.5` role/entity/scope extraction (`$0.0299` total) scored **`0.851 F1`** (`0.909` precision, `2` false positives) on the clean 62-pair subset, beating the lexical baseline without keyword lookup or embeddings.

## Consequences

- `linguistic_core@0.5.0` achieves `9,435 / 9,435` (`100%`) ADR-0040-verified SUMO routing reachability.
- `JevSumoRouter.from_pack()` loads self-contained from `0.5.0` + `data/sumo_plus.db`.
- All embedding prototype files were removed to keep the repository clean.
