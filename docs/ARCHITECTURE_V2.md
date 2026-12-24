# Linguistic Core v2 (`v0.6.0` / Pack `0.5.0`) — Architecture and Design Rationale

This document is the plain-English technical guide to the `linguistic-core` pure offline vocabulary pack (`v0.6.0` package / `linguistic_core@0.5.0` pack) and the design decisions behind it.

- For the `v0.6.0` pure vocabulary pack boundary (retiring in-repo LLM/Jev routing, multi-event extraction, graph comparison, and entity resolution), see [ADR-0049](adr/0049-pure-vocabulary-pack-boundary.md).
- For SUMO module licensing rules, see [ADR-0040](adr/0040-sumo-module-licensing-publish-under-open-terms.md). **Licensing reminder:** although individual rows carry `CC0-1.0` (Wikidata) or `IEEE-SUMO` (`Merge.kif`) source tags, the combined `0.5.0` pack derives from PropBank (`CC BY-SA 4.0`) and GPL SUMO modules and must be distributed under GPL-3.0-compatible open terms per ADR-0040.
- For the project's broader goals, formal semantic contract, and v1 (`0.3.3`) construction lineage, see [docs/design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md) and [docs/design/DESIGN_LOG.md](design/DESIGN_LOG.md).
- For the auto-generated routing index, reading guide, Python API reference, pack schema, and historical evaluation records, see [docs/INDEX.md](INDEX.md), [docs/GUIDE.md](GUIDE.md), [USAGE_AND_API.md](USAGE_AND_API.md), [PACK_SCHEMA_V2.md](PACK_SCHEMA_V2.md), and [EVALUATION_SUMMARY.md](EVALUATION_SUMMARY.md).

---

## 1. Where everything lives in the repository

| Path | What is in it |
| --- | --- |
| `ontology_packs/linguistic_core/0.5.0/` | **Current compiled v2 vocabulary pack** (five JSONL files + SHA-256 `manifest.yaml`). Earlier versions (`0.1.0`–`0.4.0`) and `_candidates/` remain alongside it for pinned consumers. |
| `data/sumo_merge_kif.json` | Pure IEEE-licensed SUMO `Merge.kif` class hierarchy (`690` nodes, `671` descriptions, `162 KB`), bundled in the wheel via `installed_sumo_hierarchy_path()`. |
| `data/sumo_plus.db` | Development-only SQLite reference database of ADR-0040-approved SUMO modules and FrameNet 1.7 frame definitions (excluded from the published wheel). |
| `src/linguistic_core/__init__.py` | Lazy-loaded public v2 Python API (`LinguisticCoreV2`, `PredicateRecordV2`, `RollUpStepV2`, `StateRelationV1`, `installed_pack_root`, `installed_sumo_hierarchy_path`). |
| `src/linguistic_core/v2_query.py` | Read-only offline loader (`LinguisticCoreV2`), SHA-256 file verification, lookup by ID/lemma/alias/frame/SUMO/state, and `roll_up()`. |
| `src/linguistic_core/packaged_assets.py` | Locates the bundled `ontology_packs/linguistic_core/` root and `data/sumo_merge_kif.json` inside either a wheel install or a repo checkout. |
| `src/linguistic_core/glazing_compiler_v1.py` | v2 pack compiler, ADR-0040 SUMO module allowlist (`load_approved_sumo_terms()`), role-uniqueness validation, and deterministic JSONL exporter. |
| `src/linguistic_core/state_relations_v1.py` | Persistent state-relation schema (`StateRelationV1`) and the 35 curated CC0 Wikidata starter relations. |
| `src/linguistic_core/relation_assertion_v1.py` | Candidate M4 reification schema (`RelationAssertionV1`, `FillerRefV1`) for structured role/event assertions. |
| `src/linguistic_core/linguistic_bundle_v1.py` & `semantic_provenance.py` | Bundle inspection, lineage verification, and donor provenance contracts consumed by downstream platforms. |
| `scripts/export_clean_sumo_merge.py` & `scripts/build_pack_050.py` | Clean IEEE SUMO export script; `build_pack_050.py` and the `build_jev_*` scripts are `43e4e32`-era offline build scripts (requiring the retired `jev_sumo_router` snapshot at `43e4e32` to re-run). |
| `evaluation/` | Retained historical construction and runtime exploration evidence (the earlier v2 runtime modules themselves are preserved in git history at commit `43e4e32`). |

---

## 2. What is inside `linguistic_core@0.5.0`

The pack consists of five deterministic JSONL files verified at load time against SHA-256 hashes in `manifest.yaml`:

1. **`predicates.jsonl` (`9,435` rows):** Every PropBank 3.4 roleset—`7,682` with a verb (`:v`) alias and `1,753` non-verbal rolesets (adjectives, nouns, numbers, adverbs, and prepositions)—with lemma, sense gloss, part-of-speech / noun-form aliases (for example, `acquisition:n -> acquire.01`), and WordNet sense keys.
2. **`roles.jsonl` (`24,353` rows):** Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`, for example `lc.roledef.buy.01.buyer`) with PropBank argument slot (`ARG0`, `ARG1`, ...), description, and native VerbNet/FrameNet role links. Role identity is local to each predicate: numbered argument slots are never treated as equivalent across different predicates.
3. **`external_links.jsonl` (`35,068` rows):** Typed, provenance-tagged links from each predicate to external resources:
   - **FrameNet 1.7 (`7,401` rows):** `6,024` multi-model-verified links across `5,316` predicates (`3,768` audited native + `2,256` gap-filled), `1,349` noisy native links explicitly marked `rejected_by_*`, and `28` `three_model_disagreed` links. **`5,932 / 6,024` (`98.5%`) verified links carry explicit `role_map` entries** (`1,662` native + `4,270` Jev-aligned).
   - **SUMO (`21,054` rows — `9,435 / 9,435` = `100%` coverage):** `3,087` `linguist_native` WordNet-bridged links (`1,943` predicates) plus `17,967` `jev_sumo_classified` multi-category `Merge.kif` links (`150` unique `jev_sumo_classified` classes; `426` unique SUMO classes overall in `0.5.0`). Native and Jev links carry separate `provenance` values, and every SUMO term is verified by blocking test against the 46 ADR-0040-approved SUMO modules.
   - **VerbNet 3.4 (`6,613` rows across `4,809` predicates):** `linguist_native` links spanning `102` numeric top-level verb classes (`580` full subclass IDs).
4. **`hierarchy_edges.jsonl` (`1,595` rows):** FrameNet frame-to-frame edges (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with Frame Element role transforms (`1,589 / 1,595` non-empty).
5. **`state_relations.jsonl` (`138` rows):** Persistent standing relations—`35` CC0 Wikidata properties (`lc.state:employer`, `lc.state:headquarters_location`, `lc.state:owned_by`, `lc.state:country_of_citizenship`, `lc.state:chief_executive_officer`, ...) plus `103` factual binary relations from SUMO `Merge.kif` (`lc.state:spouse`, `lc.state:inhabits`, `lc.state:contains`, `lc.state:connected`, `lc.state:material`, `lc.state:weight`, `lc.state:believes`, `lc.state:knows`, `lc.state:wears`, `lc.state:holds_obligation`, ...). `21` state relations carry verified `related_predicate_ids` (`28` total cross-links), queryable via `lc.find_state_relations_for_predicate()`.

---

## 3. Safe coarse-to-fine traversal (`LinguisticCoreV2.roll_up()`)

`LinguisticCoreV2` lets downstream systems query and roll up predicates across FrameNet frames without silently collapsing opposites (`hire.01` vs. `fire.02`) or violating mapping direction:

- **Directionality enforced by default:** `broaderThan` links (`384` verified links) are excluded from upward `roll_up()` unless `include_broader_links=True`. Rejected links (`1,349` rows) are never returned, even when `include_unverified=True` (which adds only the `28` `three_model_disagreed` links).
- **Inheritance separated from converse perspective:** `Inherits from` is walked by default. `Perspective on` (for example, `Commerce_buy` and `Commerce_sell` both pointing to `Commerce_goods-transfer`) is opt-in via `include_perspectives=True`.
- **Lossy role-drop tracking:** Each `RollUpStepV2` reports `mapped_roles`, `dropped_roles`, and `lossy` so callers can detect when walking up to a broader frame drops a predicate's bound role.
- **Specificity cap (`max_target_fanout`), not a hardcoded frame stoplist:** Overly broad parent frames (`Transitive_action`: `1,718` predicates; `Intentionally_act`: `1,406`; `Intentionally_affect`: `725`) can collapse unrelated or opposite actions. Callers performing coarse grouping can pass an explicit cap such as `max_target_fanout=100`.

---

## 4. Boundary and Known Vocabulary Gaps

- **Runtime boundary (`ADR-0049`):** `linguistic-core` owns only the offline vocabulary pack, clean IEEE `Merge.kif` JSON, and compilation/verification tooling (`pydantic` + `PyYAML` only). Live LLM/Jev extraction, pairwise claim comparison, entity resolution, and temporal parsing live in consuming applications.
- **Unlinked FrameNet predicates:** `4,119 / 9,435` predicates (`3,091` verbs + `1,028` non-verbal) do not yet have a verified FrameNet link, and `92` verified links still lack a `role_map`.
- **State relations beyond `Merge.kif`:** `0.5.0` carries `138` persistent state relations (`35` Wikidata + `103` `Merge.kif`; `21` cross-linked via `28` links to `25` distinct PropBank predicates). Additional approved SUMO modules can be added if a downstream consumer needs them.
