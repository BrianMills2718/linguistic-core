---
description: Self-contained current-state review briefing for linguistic-core (v0.6.1 pure offline vocabulary pack, verified evidence, and known gaps)
status: current
---

# Review Brief: `linguistic-core` (`v0.6.1` / Pack `0.5.1`)

> Current-state, self-contained briefing for reviewers and returning collaborators. Edit in place (`git log` holds history).

## 1. Deliverable & Scope

- **What this is:** A pure offline predicate and persistent-state vocabulary pack (`linguistic_core@0.5.1`, package `v0.6.1`) derived from PropBank 3.4, FrameNet 1.7, VerbNet 3.4, WordNet 3.1, CC0 Wikidata, and ADR-0040-approved SUMO modules, plus deterministic SHA-256 verification and compiler tooling (`pydantic` + `PyYAML` only).
- **Primary consumer:** `onto-canon6` (consumes compiled packs, bundle/provenance contracts, and clean IEEE `sumo_merge_kif.json`).
- **Explicit boundary ([ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md)):** Zero live LLM/Jev extraction, pairwise claim comparison, entity resolution, or temporal parsing inside this repository.

## 2. Current Pack Coverage (`linguistic_core@0.5.1`)

- **9,435** PropBank 3.4 rolesets (`7,682` verbal, `1,753` non-verbal) and **24,353** predicate-local role definitions.
- **5,998 verified FrameNet links** with 3,677 complete maps, 2,231 partial maps and 90 empty maps (including two predicates without local roles). The other 1,403 links comprise 1,349 rejections and 54 unresolved decisions.
- **6,613** VerbNet 3.4 links (`4,809` unique predicates) and **1,595** FrameNet specificity-hierarchy edges.
- **16,499 SUMO links** across all 9,435 predicates. The split is 3,087 native, 13,384 model-classified and 28 curated. Module checks establish permitted origin. Accuracy requires separate evidence.
- **138** persistent state relations (`35` CC0 Wikidata + `103` factual `Merge.kif` SUMO relations; `21` cross-linked via `28` links to `25` distinct PropBank predicates).

## 3. Verification

[Rebuild the pack](PACK_SCHEMA_V2.md#3-reproduce-pack-051-offline) and run the
[semantic checks](../evaluation/semantic_preservation/README.md). Using the
same reader, the pinned 0.5.0 snapshot satisfies 14 of 19 regression controls
and 0.5.1 satisfies all 19. These cases were selected during development.

Reversing role keys, link order and hierarchy edges changed no results for
9,435 predicates. Of 11,807 default paths, 754 preserve multiple alternative
bindings and 936 pass the conservative structural projection filter.
A consumer still has to check context and scope.

## 4. Known vocabulary limits

- **FrameNet gaps**. 4,129 predicates have no verified link. Of 564 exact links, 158 omit at least one role. Review these omissions against the source frames before adding bindings.
- **State relations beyond `Merge.kif`:** `0.5.1` holds `138` state relations; additional approved SUMO modules remain deferred until a consumer requests them.
- Active open questions are tracked in [docs/planning/open-questions.json](planning/open-questions.json) and surfaced automatically in [docs/INDEX.md](INDEX.md).
