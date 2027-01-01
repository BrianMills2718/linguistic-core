---
description: Self-contained current-state review briefing for linguistic-core (v0.6.2 pure offline vocabulary pack, verified evidence, and known gaps)
status: current
---

# Review Brief: `linguistic-core` (`v0.6.2` / Pack `0.5.2`)

> Current-state, self-contained briefing for reviewers and returning collaborators. Edit in place (`git log` holds history).

## 1. Deliverable & Scope

- **What this is:** A pure offline predicate and persistent-state vocabulary pack (`linguistic_core@0.5.2`, package `v0.6.2`) derived from PropBank 3.4, FrameNet 1.7, VerbNet 3.4, WordNet 3.1, CC0 Wikidata, and ADR-0040-approved SUMO modules, plus deterministic SHA-256 verification and compiler tooling (`pydantic` + `PyYAML` only).
- **Primary consumer:** `onto-canon6` (consumes compiled packs, bundle/provenance contracts, and clean IEEE `sumo_merge_kif.json`).
- **Explicit boundary ([ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md)):** Zero live LLM/Jev extraction, pairwise claim comparison, entity resolution, or temporal parsing inside this repository.

## 2. Current Pack Coverage (`linguistic_core@0.5.2`)

- **9,435** PropBank 3.4 rolesets (`7,682` verbal, `1,753` non-verbal) and **24,353** predicate-local role definitions.
- **6,004 verified FrameNet links** with 3,777 complete maps, 2,139 partial maps, 86 empty maps and two predicates with no roles to map. The other 1,401 links comprise 1,349 rejections and 52 unresolved decisions.
- **6,613** VerbNet 3.4 links (`4,809` unique predicates) and **1,595** FrameNet specificity-hierarchy edges.
- **16,499 SUMO links** across all 9,435 predicates. The split is 3,087 native, 13,384 model-classified and 28 curated. Module checks establish permitted origin. Accuracy requires separate evidence.
- **138** persistent state relations (`35` CC0 Wikidata + `103` factual `Merge.kif` SUMO relations; `21` cross-linked via `28` links to `25` distinct PropBank predicates).

## 3. Verification

[Rebuild the pack](PACK_SCHEMA_V2.md#3-reproduce-pack-052-offline) and run the
[semantic checks](../evaluation/semantic_preservation/README.md). Both 0.5.1 and
0.5.2 pass all 19 development controls. Reversing role keys, link order and
hierarchy rows changes no results for 9,435 predicates. Of 11,821 paths,
982 retain alternative bindings and 899 meet the strict projection criteria.

The consistency check found ten conflicts among 181 complete comparisons
in 0.5.1 and zero among 169 in 0.5.2. Ten further comparisons have partial
evidence. Including approximate links reveals five differences in contextual
readings. The [annotation check](../evaluation/semantic_preservation/SOURCE_CHECK.md)
measures agreement with FrameNet on verbs outside this review.

## 4. Known vocabulary limits

- **FrameNet gaps**. 4,124 predicates lack a verified frame. Of 560 exact links, 70 omit a local role. The [ledger](../config/pack_052.json) records each decision. Review these cases with examples before inferring additional bindings.
- **State relations beyond `Merge.kif`:** `0.5.2` holds `138` state relations; additional approved SUMO modules remain deferred until a consumer requests them.
- Active open questions are tracked in [docs/planning/open-questions.json](planning/open-questions.json) and surfaced automatically in [docs/INDEX.md](INDEX.md).
