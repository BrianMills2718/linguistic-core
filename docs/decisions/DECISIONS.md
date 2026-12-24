---
description: Living register of accepted linguistic-core decisions and ruled-out options (summarizing docs/adr/0040-0049)
status: current
---

# linguistic-core Decisions & Ruled-Out Options

Single living decisions register for `linguistic-core`. Full numbered Architecture Decision Records (`ADR-0040`–`ADR-0049`) remain preserved under `docs/adr/` so existing external links from `onto-canon6` and `vision` never break.

## Accepted Decisions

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
