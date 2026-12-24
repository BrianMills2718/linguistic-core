---
description: Self-contained current-state review briefing for linguistic-core (v0.6.0 pure offline vocabulary pack, verified evidence, and known gaps)
status: current
---

# Review Brief: `linguistic-core` (`v0.6.0` / Pack `0.5.0`)

> Current-state, self-contained briefing for reviewers and returning collaborators. Edit in place (`git log` holds history).

## 1. Deliverable & Scope

- **What this is:** A pure offline predicate and persistent-state vocabulary pack (`linguistic_core@0.5.0`, package `v0.6.0`) derived from PropBank 3.4, FrameNet 1.7, VerbNet 3.4, WordNet 3.1, CC0 Wikidata, and ADR-0040-approved SUMO modules, plus deterministic SHA-256 verification and compiler tooling (`pydantic` + `PyYAML` only).
- **Primary consumer:** `onto-canon6` (consumes compiled packs, bundle/provenance contracts, and clean IEEE `sumo_merge_kif.json`).
- **Explicit boundary ([ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md)):** Zero live LLM/Jev extraction, pairwise claim comparison, entity resolution, or temporal parsing inside this repository.

## 2. Current Pack Coverage (`linguistic_core@0.5.0`)

- **9,435** PropBank 3.4 rolesets (`7,682` verbal, `1,753` non-verbal) and **24,353** predicate-local role definitions.
- **6,024** multi-model-verified FrameNet 1.7 links (`5,932` / `98.5%` carrying explicit role maps; `1,349` noisy native links explicitly rejected).
- **6,613** VerbNet 3.4 links (`4,809` unique predicates) and **1,595** FrameNet specificity-hierarchy edges.
- **100% SUMO coverage (`9,435 / 9,435`):** `3,087` `linguist_native` WordNet-bridged links + `17,967` `jev_sumo_classified` multi-label `Merge.kif` links, 100% verified against the 46 ADR-0040-approved SUMO modules.
- **138** persistent state relations (`35` CC0 Wikidata + `103` factual `Merge.kif` SUMO relations; `21` cross-linked via `28` links to `25` distinct PropBank predicates).

## 3. Mechanically Verified Evidence (2026-12-23, native Windows)

- **Test suite:** `uv run --extra dev pytest -q` → **`185 passed, 8 skipped`** (`0` failures).
- **AES Lockstep (`profile: lean`, `checks.docs: block`):**
  - `lockstep check docs`: `0` findings (required `docs/`, clean `docs/architecture/` & `docs/decisions/`, zero `wiki/`, zero broken relative Markdown links).
  - `lockstep check arch check`: `0` broken module import contracts against [docs/architecture/model.c4](architecture/model.c4).
  - `lockstep check project --check`: `0` stale generated files ([docs/INDEX.md](INDEX.md), [docs/generated/files.md](generated/files.md)).
  - `lockstep check layout`: `allow` (`0` misplaced Markdown files).

## 4. Known Vocabulary Limits & Active Open Questions

- **Unlinked FrameNet predicates:** `4,119 / 9,435` predicates (`3,091` verbs + `1,028` non-verbal) do not yet have a verified FrameNet link, and `92` verified links still lack a `role_map`.
- **State relations beyond `Merge.kif`:** `0.5.0` holds `138` state relations; additional approved SUMO modules remain deferred until a consumer requests them.
- Active open questions are tracked in [docs/planning/open-questions.json](planning/open-questions.json) and surfaced automatically in [docs/INDEX.md](INDEX.md).
