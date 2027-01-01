---
description: Living register of accepted linguistic-core decisions and ruled-out options (summarizing docs/adr/0040-0049)
status: current
---

# linguistic-core Decisions & Ruled-Out Options

Single living decisions register for `linguistic-core`. Full numbered Architecture Decision Records (`ADR-0040`–`ADR-0049`) remain preserved under `docs/adr/` so existing external links from `onto-canon6` and `vision` never break.

## Accepted Decisions

### 2027-01-01 — Preserve all FrameNet role targets and qualify contextual matches

- Keep the source roles and 0.5.1 snapshot intact. Use the [review ledger](../../config/pack_052.json) for effective link changes. Each review records an agent decision, and the original votes remain available.
- A source element can have multiple targets on one edge. Keep those alternatives together and exclude ambiguous paths from strict projection.
- Compare complete paths separately from partial evidence. Use close matches for readings that require context, including stopping motion versus ceasing an activity. The [checks](../../evaluation/semantic_preservation/README.md) cover both populations.

### 2027-01-01 — Preserve mapping alternatives and freeze vocabulary snapshots

- Source: user-directed semantic audit follow-up. See [rebuild procedure](../PACK_SCHEMA_V2.md) and [regression controls](../../evaluation/semantic_preservation/README.md).
- Keep the merged #86 pack as the input to a separate 0.5.1 correction. Preserve the original labels and replay native FrameNet decisions. Serialize SUMO direction. Protect previous versions with independent release digests.
- Use full role targets and retain each distinct route to an ancestor. Restrict strict projection to complete, unambiguous, verified inheritance paths. Approximate matches remain useful for retrieval.
- Superseding the December 30 mapping interpretation, `[` expresses a complement and `@` denotes instance membership. Keep negative evidence out of the positive index. Allow abstention on unsupported model routes.

### 2027-01-01 — Fix SUMO tree-routing forced-descent bug (`STAY_AT_PARENT`) and rebuild clean `0.5.0` SUMO index

- Status: accepted
- Governs: scripts/_build_lib/jev_sumo_router.py, scripts/build_jev_sumo_index.py, ontology_packs/linguistic_core/0.5.0/external_links.jsonl, ontology_packs/linguistic_core/0.5.0/manifest.yaml
- Source: Brian, 2027-01-01 (resolving open question `Q3` under a `$2.50` OpenRouter spend cap)

1. **Root-cause `STAY_AT_PARENT` (`"__STAY__"`) routing:** In `scripts/_build_lib/jev_sumo_router.py`, offer an explicit `"__STAY__"` option at every non-root internal node of `SumoMergeHierarchy` (eliminating forced descent through single-child nodes such as `NaturalProcess -> GeologicalProcess`, `TherapeuticProcess -> Surgery`, `SurfaceChange -> Coloring`, `Combining -> ChemicalSynthesis`, `Attaching -> Grabbing`, and narrow phase-change hubs such as `StateChange -> Melting/Freezing`). When Jev selects `"__STAY__"` or `stay_p >= top_child_p`, descent stops and the general parent class is emitted directly.
2. **Native provenance isolation & fail-fast credit guard:** Filter `native_merge` in `map_predicate_to_sumo` strictly to `l.provenance == "linguist_native"` so re-indexing an existing pack never re-injects stale `jev_sumo_classified` links; stop `build_jev_sumo_index.py` immediately on HTTP 402 credit exhaustion.
3. **Full `0.5.0` SUMO rebuild:** Rebuilt all `9,435/9,435` predicates (`$0.9905` full rebuild; `$0.9931` including 10-predicate pilot + 5 positive controls), preserving all `3,087` `linguist_native`, `27` `curated_override`, and non-SUMO links and 100% ADR-0040 approved terms. Polluted classes dropped from `GeologicalProcess` `581 -> 27`, `Melting` `432 -> 7`, `Coloring` `322 -> 64`, `Surgery` `313 -> 26`, `ColorAttribute` `251 -> 24`, `Freezing` `233 -> 6`, `ChemicalSynthesis` `262 -> 26`, and `Grabbing` `572 -> 7` (`0` Jev).

### 2026-12-30 — Eliminate brittle build/compiler patches and restore reproducible `0.5.0` builds

- Status: accepted
- Governs: scripts/, src/linguistic_core/glazing_compiler_v1.py, src/linguistic_core/multi_model_verifier_v1.py, src/linguistic_core/state_relations_v1.py, config/sumo_link_curations_v1.yaml
- Source: Brian, 2026-12-30: "we need to do an extneive review of all the lingusitic core related stuff for anywhere esle we are using brittle fixes instead of generalizes olutions to root problems/fialrue modes ... docuemtn all these diecsions and open quesiton then proced with everythgin high condience in the backgorund"

1. **Reproducible offline build tooling (`scripts/_build_lib/`):** Relocate build-only Jev/SUMO router types (`PredicateSumoMappingV1`, `OpenRouterJevClient`, `SumoMergeHierarchy`) out of the retired runtime path (`linguistic_core.jev_sumo_router`, removed under ADR-0049) into `scripts/_build_lib/` so all 5 `0.5.0` build scripts import and execute cleanly while preserving the pure-vocabulary runtime package boundary.
2. **Honest provenance & add/remove curations:** Add `curated_override` to `LinkProvenance` (never stamp manual edits as `jev_sumo_classified`) and support removing bogus upstream SUMO links as well as adding missing ones.
3. **Complete WordNet→SUMO & FrameNet compilation:** Load all POS WordNet→SUMO mapping files (`verb`, `noun`, `adj`, `adv`) and all SUMO mapping operators (`=`, `+`, `[`, `@`), parameterize VerbNet version matching (no hardcoded `.endswith("3.4")`), deduplicate `compile_vertical_slice` and `compile_full_pack`, and preserve multi-valued FrameNet FE mappings.
4. **General morphological & schema mechanisms:** Replace hand-rolled suffix stripping (`endswith("t")` for `weight -> weigh`) in `build_state_predicate_links.py` with WordNet derivational links + SUMO co-membership and enforce `--max-total-cost`; add explicit argument-orientation (`sumo_relation_inverse`) to `StateRelationV1` so `part_of` and `has_part` do not emit inverted SUMO triples; fix order-dependent tie-breaker bias in `multi_model_verifier_v1.py`; walk `type_hierarchy` to the nearest approved SUMO ancestor instead of silently collapsing to `"Entity"` in `build_pack_050.py`.

### 2026-12-23 — Adopt AES Lockstep (`profile: lean`) for automated navigation, docs checks, and module boundary enforcement

- Status: accepted
- Governs: lockstep.yaml, docs/INDEX.md, docs/architecture/model.c4, docs/architecture/arc42.md
- Source: Brian, 2026-12-23: "ok go" (brownfield Stage 1 + Stage 2 onboarding of `linguistic-core` using AES canonical `8a467970`)

1. Adopt Lockstep `profile: lean` with `generated_wiki: true`, `file_index: true`, `session_start: {specs: false}`, and `checks.docs: block` so `docs/INDEX.md` (with live Projection Flow Map) and `docs/generated/files.md` stay current automatically without forcing a big-bang refactor of existing Python modules.
2. Rename lowercase `docs/index.md` to `docs/GUIDE.md` so `docs/INDEX.md` never collides on case-insensitive Windows/macOS filesystems.
3. Enforce clean acyclic internal module boundaries via `docs/architecture/model.c4` → `.importlinter` while preserving existing `docs/adr/`, `docs/design/`, `evaluation/`, and `experimental_grounding/` folders under `document_homes:`.

### 2026-12-23 — Pure vocabulary pack boundary (`v0.6.0`, ADR-0049)

- Status: accepted
- Governs: pyproject.toml, src/linguistic_core/, docs/ARCHITECTURE_V2.md
- Source: Brian, 2026-12-23 ([ADR-0049](../adr/0049-pure-vocabulary-pack-boundary.md))

1. Keep `linguistic-core` strictly an offline vocabulary pack, clean IEEE `sumo_merge_kif.json`, and compiler/verification repository (`pydantic` and `PyYAML` core dependencies only).
2. Retire the five v2 runtime exploration modules (`entity_resolver.py`, `graph_compare.py`, `jev_sumo_router.py`, `multi_event_extractor.py`, `temporal.py`) and runtime-only dependencies from `main` (preserved at git commit `43e4e32`), enforcing the boundary via regression test in `tests/packs/test_v2_query.py`. (`multi_model_verifier_v1.py` remains strictly maintainer-only offline verification tooling — never imported by `linguistic_core.__init__` and not wired to any private dependency in public `pyproject.toml`.)

### 2026-09-04 — SUMO module licensing and open publication terms (`ADR-0040`)

- Status: accepted
- Governs: LICENSE, src/linguistic_core/glazing_compiler_v1.py, ontology_packs/linguistic_core/
- Source: Brian, 2026-09-04 ([ADR-0040](../adr/0040-sumo-module-licensing-publish-under-open-terms.md))

1. Permit only SUMO terms positively sourced from the 46 ADR-0040-approved modules (`Merge.kif` + 44 originally approved modules + `FOAFmap.kif`), enforced by blocking verification tests.
2. Publish the combined vocabulary pack under GPL-3.0-compatible open terms; any proprietary downstream product remains a separate layer that does not redistribute copyleft pack content.

## Ruled Out (Do Not Re-Propose Without New Evidence)

| Option | Why Ruled Out | Date | Source / Evidence |
| --- | --- | --- | --- |
| Hosting live LLM/Jev extraction, graph comparison, entity resolution, or temporal parsing inside `linguistic-core` (superseded ADRs `0041`–`0048`) | Zero external consumers imported those modules, and direct 1-call models (`98.5%` Haiku 5.5, `95.0%` Direct Jev) beat the custom E2E symbolic pipeline (`80.0%`, `122x` cost) on the 200-pair adversarial benchmark | 2026-12-23 | [ADR-0049](../adr/0049-pure-vocabulary-pack-boundary.md); git `43e4e32` |
| Treating unverified or rejected FrameNet/SUMO mappings identically to audited native mappings | Noisy native links (`1,349` rejected) and `broaderThan` edges corrupt coarse roll-up; provenance tags and explicit rejection filters stay mandatory | 2026-12-23 | [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md) |
| Distributing unapproved SUMO modules or stripping GPL/CC BY-SA provenance | Violates upstream SUMO and PropBank license terms; blocking ADR-0040 allowlist check enforces compliance | 2026-09-04 | [ADR-0040](../adr/0040-sumo-module-licensing-publish-under-open-terms.md) |
| Masking upstream SUMO router misclassifications with additive-only hand-curated verb lists stamped as `jev_sumo_classified` | Leaves bogus classes intact (`Surgery` had `313` predicates including `handle.01`/`address.02`; `GeologicalProcess` had `581` including `remain.01`) and falsifies provenance | 2026-12-30 | Brittle-fix audit (2026-12-30) |
| Hand-rolled English suffix chopping (`endswith("t")` for `weight -> weigh`) and hardcoded VerbNet `"3.4"` version filters | Misses irregular derivations (`birth -> bear`, `death -> die`), generates noisy stems, and silently drops alignments on resource upgrades | 2026-12-30 | Brittle-fix audit (2026-12-30) |
