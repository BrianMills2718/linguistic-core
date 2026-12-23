# Linguistic Core v2 (`0.5.0`) — Architecture, Routing, and Design Rationale

This document is the plain-English technical guide to the current `linguistic-core` v2 pack (`linguistic_core@0.5.0`), the Jev-only SUMO `Merge.kif` top-down router, and the design decisions behind them.

- For the project's broader goals, formal semantic contract, and v1 (`0.3.3`) construction lineage, see [docs/design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md).
- For chronological history of overturned claims and milestone updates, see [docs/design/DESIGN_LOG.md](design/DESIGN_LOG.md).
- For SUMO module licensing rules, see [docs/adr/0040-sumo-module-licensing-publish-under-open-terms.md](adr/0040-sumo-module-licensing-publish-under-open-terms.md). **Licensing reminder:** although individual rows carry `CC0-1.0` (Wikidata) or `IEEE-SUMO` (`Merge.kif`) source tags, the combined `0.5.0` pack derives from PropBank (`CC BY-SA 4.0`) and GPL SUMO modules and must be distributed under GPL-compatible open terms per ADR-0040.
- For the full documentation index, API reference, pack schema, and consolidated evaluation scoreboard, see [docs/index.md](index.md), [USAGE_AND_API.md](USAGE_AND_API.md), [PACK_SCHEMA_V2.md](PACK_SCHEMA_V2.md), and [EVALUATION_SUMMARY.md](EVALUATION_SUMMARY.md).
- For architectural decisions behind the v2 stack, see [ADR-0041 (Jev-only SUMO `Merge.kif` routing)](adr/0041-jev-sumo-merge-kif-routing.md), [ADR-0042 (Three-stage multi-event extraction & reification)](adr/0042-multi-event-decomposition-and-reification.md), [ADR-0043 (Deterministic cross-passage graph comparison)](adr/0043-deterministic-graph-comparison.md), [ADR-0044 (Local reference grounding & reversible entity resolution)](adr/0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045 (Bi-temporal bounds, graded contradictions & syndication dedup)](adr/0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0046 (Hybrid `sqlite-vec`/`fastembed` & event-first candidate generation)](adr/0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md), [ADR-0047 (Three-stage pipeline boundary, standards alignment & open failure modes)](adr/0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md), and [ADR-0048 (Strict logical eligibility, explicit abstention & event identity)](adr/0048-logical-eligibility-explicit-abstention-and-event-identity.md).
- For an interactive browser-viewable visual diagram explorer, open [docs/diagrams/architecture_v2_explorer.html](diagrams/architecture_v2_explorer.html).

---

## 1. Where everything lives in the repository

| Path | What is in it |
| --- | --- |
| `ontology_packs/linguistic_core/0.5.0/` | **Current compiled v2 vocabulary pack** (five JSONL files + SHA-256 `manifest.yaml`). Earlier versions (`0.1.0`–`0.4.0`) and `_candidates/` remain alongside it for pinned consumers. |
| `data/sumo_plus.db` | SQLite copy of SUMO's class hierarchy (`Merge.kif` + domain modules), relations, constraints, and FrameNet 1.7 frame definitions. Raw upstream PropBank, FrameNet, VerbNet, and WordNet downloads stay external to Git. |
| `src/linguistic_core/v2_query.py` | Read-only loader (`LinguisticCoreV2`), SHA-256 file verification, lookup by ID/lemma/alias/frame/SUMO/state, and `roll_up()`. |
| `src/linguistic_core/jev_sumo_router.py` | Jev-only top-down router over unmodified SUMO `Merge.kif` (`JevSumoRouter.from_pack()`), with bundled Call-1 scope classification and `(target, context)` span routing. |
| `src/linguistic_core/__init__.py` & `__main__.py` | Lazy-loaded public v2 Python API (`from linguistic_core import LinguisticCoreV2, JevSumoRouter, MultiEventExtractor`) and CLI entrypoint (`python -m linguistic_core "<text>"`). |
| `src/linguistic_core/multi_event_extractor.py` | Milestone B/D three-stage extraction wrapper (`MultiEventExtractor`) with local sentence-window context (`select_local_context()`), decomposing raw sentences or multi-paragraph passages into mentions + nesting pointers, routing each span via `JevSumoRouter`, binding canonical role slots via Jev, validating graph acyclicity, and projecting onto `RelationAssertionV1` / `FillerRefV1`. |
| `src/linguistic_core/graph_compare.py` | Deterministic zero-LLM cross-passage comparison (`compare_assertions`, `compare_graphs`) and separate candidate retrieval (`propose_event_pairs`) combining exact IDs, `related_predicate_ids` state cross-links, FrameNet `role_map` role alignment, bounded `roll_up(max_target_fanout=100)` with `lossy`/`dropped_roles` propagation, `ScopeJudgmentV1`, bi-temporal intervals (`temporal_status`), and optional frozen `ResolutionSnapshotV1` to classify `match`, `polarity_contradiction`, `overlap_tension`, `temporal_change`, `modality_divergence`, `undecidable`, and `distinct` (ADRs `0043`–`0048`). |
| `src/linguistic_core/entity_resolver.py` | Reversible SQLite entity, directed-relation (`lc.state:part_of`), and generic/quantified concept resolver (`EntityResolver`, `JevEntityAdjudicator`, `ResolutionSnapshotV1`) with `datasketch` MinHash LSH syndication dedup, anti-bridge constrained clustering, name-weighted `entities_fts` BM25, optional ONNX CPU `sqlite-vec`/`fastembed` KNN (`[vector]`), and 3-channel `generate_candidate_pairs()` (ADRs `0044`–`0046`). |
| `src/linguistic_core/temporal.py` | Pure-Python `dateparser`-backed bi-temporal interval normalizer (`TemporalIntervalV1`, `parse_temporal_interval()`, `intervals_overlap()`) normalizing explicit years, ranges, and relative dates anchored to `published_at` (ADR-0045). |
| `src/linguistic_core/glazing_compiler_v1.py` | v2 pack compiler, ADR-0040 SUMO module allowlist (`load_approved_sumo_terms()`), and deterministic JSONL exporter. |
| `src/linguistic_core/state_relations_v1.py` | Persistent state-relation schema (`StateRelationV1`) and the 35 curated CC0 Wikidata starter relations. |
| `src/linguistic_core/relation_assertion_v1.py` | Candidate M4 validation contract (`RelationAssertionV1`, `FillerRefV1`) for treating one grouped event as an object that fills a role inside another event (reification / objectification). Not yet wired into `JevSumoRouter` or `0.5.0` pack serialization. |
| `scripts/build_pack_050.py` | `0.5.0` pack builder combining `0.4.0` with four Jev-generated JSONL files (`predicate_sumo_map_full.jsonl`, `gap_role_maps.jsonl`, `merge_state_relations.jsonl`, `state_predicate_links.jsonl`). Note: those four intermediate Jev checkpoint files live in gitignored `out/`, so rebuilding `0.5.0` from a fresh clone requires re-running the Jev build scripts unless the checkpoints are archived separately. |
| `evaluation/` | Retained verification evidence (`jev_sumo_full_v1/`, `pack_050_verification/`, `milestone_b_multi_event/`, `milestone_c_poc/`, `milestone_d_wild_text/`, `real_wikipedia_eval/`, `uap_framing_study/`, `uap_resolver_prototype/`, `multitopic_20doc/`, `semantic_construction/`, `propbank_examples/`, `m4_acquisition_mapping/`, `m4_role_definitions/`). |

---

## 2. What is inside `linguistic_core@0.5.0`

The pack consists of five deterministic JSONL files verified at load time against SHA-256 hashes in `manifest.yaml`:

1. **`predicates.jsonl` (`9,435` rows):** Every PropBank 3.4 roleset—`7,682` with a verb (`:v`) alias and `1,753` non-verbal rolesets (adjectives, nouns, numbers, adverbs, and prepositions)—with lemma, sense gloss, part-of-speech / noun-form aliases (for example, `acquisition:n -> acquire.01`), and WordNet sense keys.
2. **`roles.jsonl` (`24,353` rows):** Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`, for example `lc.roledef.buy.01.buyer`) with PropBank argument slot (`ARG0`, `ARG1`, ...), description, and native VerbNet/FrameNet role links. Role identity is local to each predicate: numbered argument slots are never treated as equivalent across different predicates.
3. **`external_links.jsonl` (`35,068` rows):** Typed, provenance-tagged links from each predicate to external resources:
   - **FrameNet 1.7 (`7,401` rows):** `6,024` multi-model-verified links across `5,316` predicates (`3,768` audited native + `2,256` gap-filled), `1,349` noisy native links explicitly marked `rejected_by_*`, and `28` `three_model_disagreed` links. **`5,932 / 6,024` (`98.5%`) verified links carry explicit `role_map` entries** (`1,662` native + `4,270` Jev-aligned across both gap-filled and native verified links).
   - **SUMO (`21,054` rows — `9,435 / 9,435` = `100%` coverage):** `3,087` `linguist_native` WordNet-bridged links (`1,943` predicates) plus `17,967` `jev_sumo_classified` multi-category `Merge.kif` links (`150` unique `jev_sumo_classified` classes; `426` unique SUMO classes overall in `0.5.0`). Native and Jev links carry separate `provenance` values. Because Jev links stack onto native links, predicates carry `1` to `10` combined SUMO links (`118` predicates added `0` new Jev links because their Jev-chosen classes already existed as native links). Every SUMO term in `0.5.0` (both `external_links.jsonl` and `state_relations.jsonl`) is verified by automated test against the 46 ADR-0040-approved SUMO modules.
   - **VerbNet 3.4 (`6,613` rows across `4,809` predicates):** `linguist_native` links spanning `102` numeric top-level verb classes (`580` full subclass IDs).
4. **`hierarchy_edges.jsonl` (`1,595` rows):** FrameNet frame-to-frame edges (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with Frame Element role transforms (`1,589 / 1,595` non-empty).
5. **`state_relations.jsonl` (`138` rows):** Persistent standing relations—`35` CC0 Wikidata properties (`lc.state:employer`, `lc.state:headquarters_location`, `lc.state:owned_by`, `lc.state:country_of_citizenship`, `lc.state:chief_executive_officer`, ...) plus `103` Jev-filtered factual binary relations from SUMO `Merge.kif` (`lc.state:spouse`, `lc.state:inhabits`, `lc.state:contains`, `lc.state:connected`, `lc.state:material`, `lc.state:weight`, `lc.state:believes`, `lc.state:knows`, `lc.state:wears`, `lc.state:holds_obligation`, ...). Formal logic and math relations (`subclass`, `valence`, `trichotomizingOn`) and event case roles (`agent`, `patient`) were excluded from the `Merge.kif` Jev-filtered pass (3 of the 35 Wikidata starter relations—`founded_by`, `operator`, `performer`—still reference `sumo_relation="agent"`). **`21` state relations carry Jev-verified `related_predicate_ids`** (`28` total cross-links, for example `lc.state:wears <-> lc:wear.01`, `lc.state:believes <-> lc:believe.01`, `lc.state:employer <-> lc:employ.01, lc:work.01`), queryable via `lc.find_state_relations_for_predicate()`.

---

## 3. Safe coarse-to-fine comparison (`LinguisticCoreV2.roll_up()`)

`LinguisticCoreV2` lets downstream systems compare related predicates across FrameNet frames—for example, `find_by_frame("Getting", include_subframes=True)` unites `buy.01` (which rolls up from `Commerce_buy` to `Getting`) with `acquire.01` (mapped directly to `Getting`), while `kill.01` and `murder.01` share `Killing` directly—without silently collapsing opposites (`hire.01` vs. `fire.02`) or violating mapping direction:

- **Directionality enforced by default:** `broaderThan` links (`384` verified links) are excluded from upward `roll_up()` unless `include_broader_links=True`. Rejected links (`1,349` rows) are never returned, even when `include_unverified=True` (which adds only the `28` `three_model_disagreed` links).
- **Inheritance separated from converse perspective:** `Inherits from` is walked by default. `Perspective on` (for example, `Commerce_buy` and `Commerce_sell` both pointing to `Commerce_goods-transfer`) is opt-in via `include_perspectives=True`, preserving Brian's ruling that converse predicates stay distinct unless explicitly aligned.
- **Multiple Frame Elements per local role:** When multiple FrameNet Frame Elements map to the same predicate-local role (for example, `kill.01` maps both lowercase `cause` and `killer` to `killer`), `roll_up()` keeps all of them internally while composing transform steps so one does not erase another before checking `role_transforms`. The returned `RollUpStepV2.mapped_roles` dictionary records the first surviving super-frame element per local role.
- **Specificity cap (`max_target_fanout`), not a hardcoded frame stoplist:** Overly broad parent frames—measured at `frame_predicate_count()`'s default `max_depth=4` as `Transitive_action` (`1,718` predicates), `Intentionally_act` (`1,406`), and `Intentionally_affect` (`725`)—can collapse unrelated or opposite actions (`hire.01` and `fire.02` collide at depth 1 on `Intentionally_affect` and at depth 2 on `Intentionally_act` and `Transitive_action`). `roll_up()` defaults to `max_target_fanout=None`; callers performing paraphrase matching pass an explicit cap such as `max_target_fanout=100` to suppress overly broad parent frames by measured size rather than a hardcoded stoplist.

---

## 4. Jev-only top-down routing over unmodified SUMO `Merge.kif`

### Why unmodified SUMO `Merge.kif` + Jev (and why we set embeddings aside for now)

1. **Why we kept unmodified SUMO `Merge.kif`:** Among our three expert-authored hierarchies, FrameNet 1.7 in `data/sumo_plus.db` has `480` roots (`398` standalone frames under `Inheritance` across `1,221` frames), and VerbNet 3.4 covers verbs only (`102` numeric top-level classes). SUMO `Merge.kif` is the only unified, single-root ontology covering **events (`Process`: `226` nodes), persistent states (`Relation`), and qualities (`Attribute`: `54` nodes)**. Inventing custom top-level domains would be arbitrary; instead, we kept `Merge.kif` unmodified and solved both the original 79% unmapped gap and overlapping categories by attaching each predicate to 1–3 Jev-classified SUMO classes (so an action like `buy.01` can appear under every branch where it belongs).
2. **Why Jev fits top-down routing:** TypeSafe AI's Jev decision model (hosted on OpenRouter at `POST /api/v1/decisions`, `~typesafe/jev-latest`) evaluates up to `255` discrete `choice` options—and multiple parallel questions over the same text—in a single forward pass without generating prose tokens. Published pricing as of 2026-12-21 is `$0.042/1M` input tokens and `$0` output tokens; measured per-call latency in `evaluation/jev_sumo_full_v1/summary.json` was `~0.10–0.15s` typical (`0.27s` mean including a `1.93s` outlier).
3. **Why we put embeddings aside for now:** In an unretained exploratory check of raw sentence-to-dictionary embeddings (`openai/text-embedding-3-small`) on 12 idioms, recall was `3/12` (`25%`), partly because proper nouns distorted vector similarity (`"Acme"` matched `accrete.01` and `ace.01`). By contrast, on the clean 62-pair canonicalization benchmark (`evaluation/jev_sumo_full_v1/REPORT.md`), **pure Jev top-1 predicate routing over unmodified SUMO `Merge.kif`** (`$0.00019`–`$0.00041`/sentence for Jev routing), paired with `claude-haiku-5.5` for role/entity/scope extraction (`$0.0299` total for 66 pairs), scored **`0.851 F1` (`0.909` precision, `2` false positives)**—beating the lexical baseline without keyword lookup or embeddings. A hybrid embedding + Jev approach remains an option later if standalone Jev hits a ceiling.

### How `JevSumoRouter.route()` works step by step

```mermaid
flowchart TD
    In["Input: sentence + optional target and context"] --> C1["Call 1 (1 Jev pass): top_kind + polarity + modality + aspect"]
    C1 -->|"Relation (p >= 0.55, <= 250 states)"| Rel["1 Jev choice over 138 state relations"]
    C1 -->|"Process or Attribute (adds states if 0.20 <= p < 0.55)"| Walk["Top-k multi-branch walk down SUMO Merge.kif (depth-1 width=3, deeper width=2)"]
    Walk -->|"Leaf pool <= 150"| Final["Final Jev choice over candidate PropBank cards (+ FrameNet frame names)"]
    Walk -->|"Dense leaf > 150"| Narrow["No-truncation narrowing: FrameNet frame choice -> parallel chunked Jev rounds"]
    Narrow --> Final
    Rel --> Out["SumoRouteResultV1: selected_id + raw model probabilities + scope + SUMO path trace"]
    Final --> Out
```

- **Bundled Call-1 scope:** Call 1 evaluates `top_kind`, `polarity` (`affirmed`/`negated`), `modality` (`actual`/`agreed`/`planned`/`possible`/`attempted`/`required`), and `aspect` (`completed`/`ongoing`/`prospective`) in parallel in one request (`6/6` on flagship scope contrasts in [evaluation/pack_050_verification/REPORT.md](../evaluation/pack_050_verification/REPORT.md)).
- **No alphabetical truncation on dense leaves:** Dense `Merge.kif` leaves (for example, `Stating` has `785` direct predicates, `Managing` has `709`) are never cut off alphabetically. Whenever winning leaves collect `> 150` predicates, `JevSumoRouter` narrows by verified FrameNet frames first and splits any remaining large set into parallel chunks of `<= 150` scored by Jev so every predicate is evaluated.
- **Tiny-leaf parent fallback:** If a winning SUMO leaf has `< 5` predicates, the router adds its immediate SUMO parent's predicates so overly narrow leaves do not leave the final choice with too few options.

---

## 5. Context + target spans and multi-event reification

Bare isolated sentences can be genuinely ambiguous (`"Acme gave Jane the ax."` without context can literally mean handing over a tool), and single sentences often contain **multiple nested events** where one event acts as an object filling a slot inside another event (reification / objectification).

`JevSumoRouter.route(sentence, *, target=None, context=None, ...)` therefore lets callers pass the **surrounding context** (either as the first `sentence` argument alongside `target="..."`, or via both `context=` and `target=`) so Jev uses the full context to resolve idioms while classifying specifically the `target` mention:

- **Contextual disambiguation ([evaluation/pack_050_verification/REPORT.md](../evaluation/pack_050_verification/REPORT.md)):**
  - `router.route("After Q3 budget cuts, Acme gave Jane the ax on Friday.", target="gave Jane the ax")` -> **`fire.02`**
  - `router.route("Before heading into the woods to chop firewood, Acme gave Jane the ax and a rope.", target="gave Jane the ax")` -> **`give.01`**
- **Automated multi-event extraction (`MultiEventExtractor`, Milestone B):** `src/linguistic_core/multi_event_extractor.py` automates splitting raw sentences or multi-sentence passages into nested event/state graphs in three stages:
  ```mermaid
  flowchart LR
      T["Raw sentence or passage"] --> S1["Stage 1 (LLM Decomposer): surface spans + participants + ref_mention_id (zero ontology IDs)"]
      S1 --> S2["Stage 2 (Parallel JevSumoRouter): canonical lc:* / lc.state:* + bundled scope + cross-linked states"]
      S2 --> S3["Stage 3 (Jev Role Binder): bind arguments to predicate/state role_definition_id + UNMAPPED_MODIFIER"]
      S3 --> G["Validated ExtractedGraphV1 + lossy StructuralProjectionV1 (RelationAssertionV1 / FillerRefV1)"]
  ```
- **Verified live end-to-end results ([evaluation/milestone_b_multi_event/REPORT.md](../evaluation/milestone_b_multi_event/REPORT.md), `6` passages, `$0.00867` total):**
  - Multi-sentence idiom disambiguation: `"Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax."` -> `e4: lc:fire.02` (`employer=Acme`, `ex_employee=Jane`) plus nested `e2: lc:order.01 -> e3: lc:furlough.01`; contrasted with firewood context -> `e3: lc:give.01`.
  - Nested cancellation: `"Under antitrust pressure, Acme called off the merger with Beta."` -> `e1: lc:abort.01` (`affirmed / actual / completed`, `entity_aborted -> event e2`) + `e2: lc:merge.01` (`negated / planned / prospective`).
  - Nested announcement: `"In a press release today, Acme announced the acquisition of Beta."` -> `e2: lc:announce.01` (`utterance -> event e1`) + `e1: lc:acquire.01`.
  - Nested denial: `"Acme denied that it acquired Beta."` -> `e2: lc:naysay.01` (`affirmed`, `entity_position_opposed -> event e1`) + `e1: lc:acquire.01` (`negated`).
  - Multi-state + verb-state cross-link: `"Alice works for Acme, which is headquartered in Austin, and she wears a blue wool coat."` -> `lc.state:employer`, `lc.state:headquarters_location`, and `lc:wear.01` with `related_state_ids=["lc.state:wears"]`.

---

## 6. v2 Proof-of-Concept Milestones and Known Gaps

| Milestone | Status | Scope |
| --- | --- | --- |
| **Milestone A — Quick `0.5.0` polish** | **Done** | Align remaining native verified FrameNet `role_map` entries (`5,932 / 6,024` = `98.5%`), fix Call-1 double-negation on inherently negative outer verbs (`called off` -> `affirmed`), and add domain-scoped Jev-verified `related_predicate_ids` cross-links (`21` state relations <-> `28` PropBank predicates). |
| **Milestone B — Multi-event decomposition & extraction wrapper** | **Done** | Implemented `MultiEventExtractor` (`src/linguistic_core/multi_event_extractor.py`) splitting raw sentences/passages into mentions, routing via `JevSumoRouter`, binding canonical roles via Jev, validating acyclicity, and projecting onto `RelationAssertionV1` / `FillerRefV1`. Verified live on 6 passages (`evaluation/milestone_b_multi_event/REPORT.md`). |
| **Milestone C — End-to-end PoC evaluation on multi-sentence passages** | **Done** | Scored `32` unique multi-sentence passages independently (`evaluation/milestone_c_poc/REPORT.md`, `29.15s`, `$0.06211` total): `9/10` strict (`10/10` semantic; `backpedal.01` on `"walked away from the deal"`) on 5 contrasting prior-sentence idiom pairs, `6/6` nested `relation_assertion` links, `6/6` outer+embedded scope, `8/8` states (direct + cross-linked), `8/8` (`F1=1.000`) cross-passage matching vs. hard negatives, `1/140` (`0.7%`) bare pronouns. |
| **Milestone D — Wild-text stress test & targeted fixes** | **Done** | Stress-tested 6 messy multi-paragraph passages (`evaluation/milestone_d_wild_text/REPORT.md`: Slack incident, SEC filing, 2-paragraph news, clinical abstract, regulatory clause, biography; `58` assertions, `16` nested links, `0` `NONE` routes, `$0.03260`). Fixed 4 systemic gaps caught on messy text: `_narrow_large_pool()` preserves `focus_phrase` on dense leaves, Stage 1 splits chained control verbs and keeps modals in scope, `build_state_predicate_links.py` rejects domain-scope specialization mismatches (`21` cross-linked states / `28` links), and `select_local_context()` passes a focused `[prev_sentence, target_sentence]` window on long multi-paragraph passages (fixing `"the healthcheck missed it" -> lc:overlook.01`). Added public `__init__.py` exports and `python -m linguistic_core` CLI. |
| **Milestone E — Local grounding, reversible SQLite resolver, bi-temporal graded comparison, hybrid retrieval & strict logical eligibility (ADRs `0044`–`0048`)** | **Done** | Added verified in-passage local coreference + referentiality/quantifier metadata, reversible SQLite `EntityResolver` with supersession, directed `lc.state:part_of`, Graphiti-style 4-timestamp bi-temporal bounds + `dateparser`, `datasketch` syndication dedup, anti-bridge clustering, strict 7-way `compare_graphs()` (`polarity_contradiction` vs. `overlap_tension` vs. `temporal_change` vs. `undecidable` abstention with `temporal_status` and `mapping_lossy` propagation), separate `propose_event_pairs()` candidate retrieval, compiler role-uniqueness enforcement (Issue #33), and optional `sqlite-vec`/`fastembed` + `entities_fts` 3-channel `generate_candidate_pairs()`. Verified on the 5-source UAP benchmark (`evaluation/uap_resolver_prototype/REPORT.md`, `15/15` local pronouns, `1` strict contradiction + `3` `overlap_tension`s), 20-doc 4-topic Wikipedia diagnostic (`evaluation/multitopic_20doc/REPORT.md`, alias probe recall `5/11 -> 9/11` [`9/9` extracted], `19/19` clean `SAME` merges, `0` false merges, real homonyms split), and offline adversarial minimal-pair suite (`tests/packs/test_semantic_correctness_adversarial.py`). |

### Remaining known gaps & settled roadmap
- **Pipeline-level open failure modes & 4-step sequence:** See [ADR-0047](adr/0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md), [ADR-0048](adr/0048-logical-eligibility-explicit-abstention-and-event-identity.md), and [IMPLEMENTATION_PLAN_V06.md](planning/IMPLEMENTATION_PLAN_V06.md) for the three-stage boundary (Pre-Extraction -> Immutable Extraction -> Revisable Post-Extraction Enrichment), standards alignment (FactBank, Generalized Quantifiers, ISO-TimeML, W3C ORG), coupled-tradeoff guardrails, and the 7 copy-pasteable work packets covering direct quotes/double-negation, location-scope `scope_difference`, `broaderThan` specificity (`fanout <= 20`), `part_whole_tension` + `evolution_chain`, expanding state-to-predicate cross-links (`21 / 138` currently linked), Jev Call-1 FactBank certainty, blind minimal-pair benchmarking, and optional long-document coreference.
- **Unlinked FrameNet predicates and remaining `92` empty role maps:** `4,119 / 9,435` predicates (`3,091` verbs + `1,028` non-verbal) still have no verified FrameNet link (on the 6 messy real-world passages, `49 / 53` = `92.5%` of extracted predicates already had verified FrameNet links; only `malfunction.01`, `undo.01`, `overlook.01`, and `bail_out.01` lacked one), and `92` verified links still lack a `role_map`.
- **State relations beyond `Merge.kif`:** `0.5.0` carries `138` persistent state relations (`35` Wikidata + `103` `Merge.kif`; `21` cross-linked to `28` PropBank predicates). The other 45 ADR-0040-approved SUMO modules contain `806` additional non-function binary relations (`993` total `arity=2`) if needed for specialized domains later.
- **Attribute-expressed states:** Numeric-measure adjective routes like `"The steel bridge weighs 500 tons."` -> `heavy.01` are not yet cross-linked to `lc.state:weight`.
