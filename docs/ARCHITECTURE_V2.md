# Linguistic Core v2 (`0.5.0`) — Architecture, Routing, and Design Rationale

This document is the plain-English technical guide to the current `linguistic-core` v2 pack (`linguistic_core@0.5.0`), the Jev-only SUMO `Merge.kif` top-down router, and the design decisions behind them.

- For the project's broader historical goals, formal semantic contract, and v1 (`0.3.3`) construction lineage, see [docs/design/SEMANTIC_PREDICATE_VOCABULARY.md](design/SEMANTIC_PREDICATE_VOCABULARY.md).
- For chronological history of overturned claims and milestone updates, see [docs/design/DESIGN_LOG.md](design/DESIGN_LOG.md).
- For SUMO module licensing rules, see [docs/adr/0040-sumo-module-licensing-publish-under-open-terms.md](adr/0040-sumo-module-licensing-publish-under-open-terms.md).

---

## 1. Where everything lives in the repository

| Path | What is in it |
| --- | --- |
| `ontology_packs/linguistic_core/0.5.0/` | **Current compiled v2 vocabulary pack** (JSONL + SHA-256 `manifest.yaml`). Earlier versions (`0.1.0`–`0.4.0`) stay alongside it for pinned consumers. |
| `data/sumo_plus.db` | SQLite copy of SUMO's class hierarchy (`Merge.kif` + domain modules), relations, constraints, and FrameNet definitions. Raw upstream PropBank/FrameNet/VerbNet/WordNet downloads stay external to Git. |
| `src/linguistic_core/v2_query.py` | Read-only loader (`LinguisticCoreV2`), SHA-256 verification, lookup by ID/lemma/alias/frame/SUMO/state, and specificity-bounded `roll_up()`. |
| `src/linguistic_core/jev_sumo_router.py` | Jev-only top-down router over unmodified SUMO `Merge.kif` (`JevSumoRouter.from_pack()`), with bundled Call-1 scope and `(target, context)` span routing. |
| `src/linguistic_core/glazing_compiler_v1.py` | v2 pack compiler, ADR-0040 SUMO module allowlist (`load_approved_sumo_terms()`), and deterministic JSONL exporter. |
| `src/linguistic_core/state_relations_v1.py` | Persistent state-relation schema (`StateRelationV1`) and the 35 curated CC0 Wikidata starter relations. |
| `src/linguistic_core/relation_assertion_v1.py` | Formal objectification / reification contract (`RelationAssertionV1`, `FillerRefV1`) allowing one grouped event to fill a role inside another event. |
| `scripts/build_pack_050.py` | Deterministic `0.5.0` pack builder combining `0.4.0` + Jev SUMO links + Jev FrameNet role maps + filtered `Merge.kif` state relations. |
| `evaluation/` | Retained verification evidence (`jev_sumo_full_v1/`, `pack_050_verification/`, `semantic_construction/`, `propbank_examples/`, `m4_acquisition_mapping/`, `m4_role_definitions/`). |

---

## 2. What is inside `linguistic_core@0.5.0`

The pack is five deterministic JSONL files verified at load time against SHA-256 hashes in `manifest.yaml`:

1. **`predicates.jsonl` (`9,435` rows):** Every PropBank 3.4 roleset (`7,682` with verb `:v` aliases, `1,753` non-verbal—nouns, adjectives, numbers), with lemma, sense gloss, nominalization/POS aliases (`acquisition:n -> acquire.01`), and WordNet sense keys.
2. **`roles.jsonl` (`24,353` rows):** Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`, e.g., `lc.roledef.buy.01.buyer`) with PropBank argument position, description, and native VerbNet/FrameNet role links. Role identity is local to each predicate—argument numbers (`ARG0`, `ARG1`) are never treated as global equivalence across predicates.
3. **`external_links.jsonl` (`35,068` rows):** Typed, provenance-tagged links from each predicate to external resources:
   - **FrameNet 1.7 (`7,401` rows):** `6,024` multi-model-verified links across `5,316` predicates (`3,768` audited native + `2,256` gap-filled; `1,349` noisy native links explicitly marked `rejected_by_*` and excluded from queries). **`3,856 / 6,024` (`64.0%`) carry explicit `role_map` entries** (`1,662` native + `2,194` Jev-aligned gap role maps).
   - **SUMO (`21,054` rows — `9,435 / 9,435` = `100%` coverage):** `3,087` `linguist_native` WordNet-bridged links (`1,943` predicates) + `17,967` `jev_sumo_classified` multi-label `Merge.kif` links. Native and Jev links keep distinct `provenance` values and are 100% verified against the 46 ADR-0040-approved SUMO modules by automated test.
   - **VerbNet 3.4 (`6,613` rows across `4,809` predicates):** `linguist_native` links.
4. **`hierarchy_edges.jsonl` (`1,595` rows):** FrameNet specificity edges (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`) with exact Frame Element role transforms (`1,589 / 1,595` non-empty).
5. **`state_relations.jsonl` (`138` rows):** Persistent standing relations—`35` CC0 Wikidata properties (`employer`, `headquarters_location`, `owned_by`, `country_of_citizenship`, `chief_executive_officer`, ...) plus `103` Jev-filtered factual binary relations from SUMO `Merge.kif` (`spouse`, `inhabits`, `contains`, `connected`, `material`, `weight`, `believes`, `knows`, `wears`, `holdsObligation`, ...). Formal logic plumbing (`subclass`, `valence`, `trichotomizingOn`) and event case roles (`agent`, `patient`) are excluded.

---

## 3. Safe coarse-to-fine roll-up (`LinguisticCoreV2.roll_up()`)

`roll_up()` lets downstream systems compare near-synonymous or more-specific predicates (`buy.01` -> `Getting` <- `acquire.01`, `kill.01` & `murder.01` -> `Killing`) without silently collapsing opposites (`hire.01` vs `fire.02`) or violating directionality:

- **Directionality enforced by default:** `broaderThan` links (`384` verified links) are excluded from upward roll-up unless `include_broader_links=True`. Rejected links are never returned, even when `include_unverified=True`.
- **Inheritance separated from converse perspective:** `Inherits from` is walked by default; `Perspective on` (e.g., `Commerce_buy` and `Commerce_sell` both pointing to `Commerce_goods-transfer`) is opt-in via `include_perspectives=True`, preserving Brian's ruling that converse predicates stay distinct unless explicitly aligned.
- **Multi-FE role preservation:** When multiple FrameNet elements map to the same predicate-local role (e.g., `kill.01` maps both `Killer` and `Cause` to `killer`), `roll_up()` retains all of them through transforms instead of overwriting earlier keys.
- **Specificity cap (`max_target_fanout`), not a hardcoded frame stoplist:** Ultra-generic hub frames (`Transitive_action`: 1,412 predicates; `Intentionally_act`: 1,121; `Intentionally_affect`: 589—where `hire.01` and `fire.02` collide at depth 1) are suppressed by measured predicate fan-out (`max_target_fanout=100`) rather than an ad-hoc list of frame names.

---

## 4. Jev-only top-down routing over unmodified SUMO `Merge.kif`

### Why pure SUMO + Jev (and why we did not redesign SUMO or use raw embeddings)

1. **Why we kept unmodified SUMO `Merge.kif`:** Among our three expert hierarchies, FrameNet 1.7 has `363` disconnected roots (`281` standalone frames) and VerbNet 3.4 covers verbs only (`103` Levin classes). SUMO `Merge.kif` is the only unified, single-root ontology covering **events (`Process`: 226 nodes), persistent states (`Relation`), and qualities (`Attribute`: 54 nodes)**. Inventing custom top-level categories would be arbitrary; instead, we kept `Merge.kif` unmodified and solved both the original 79% unmapped gap and overlapping categories by attaching all `9,435` predicates **multi-label** (1–3 SUMO classes per predicate).
2. **Why Jev fits top-down routing:** TypeSafe AI's System One model Jev (hosted on OpenRouter at `POST /api/v1/decisions`, `~typesafe/jev-latest`) evaluates up to `255` discrete `choice` options—and multiple parallel questions over the same input—in a single non-autoregressive pass at `$0.042/1M` input tokens and `$0` output tokens (`~0.3s`/call).
3. **Why we put embeddings aside for now:** A direct test of raw sentence-to-dictionary embeddings (`openai/text-embedding-3-small`) on 12 idioms scored only `3/12` (`25%`), partly because proper nouns polluted vector similarity (`"Acme"` matched `accrete.01` and `ace.01`). Standalone Jev over unmodified SUMO beat both lexical lookup and raw embeddings cleanly while staying simpler (`0.851 F1`, `0.909` precision on the clean 62-pair key; `$0.00019`–`$0.00041`/sentence). A hybrid embedding + Jev approach remains an option later if standalone Jev hits a ceiling.

### How `JevSumoRouter.route()` works step by step

```mermaid
flowchart TD
    In["Input: context + optional target span"] --> C1["Call 1 (1 Jev pass): top_kind + polarity + modality + aspect"]
    C1 -->|"Relation (p >= 0.55)"| Rel["1 Jev choice over 138 state relations"]
    C1 -->|"Process or Attribute"| Walk["Top-k beam walk down SUMO Merge.kif (depth-1 beam=3, deeper beam=2)"]
    Walk -->|"Leaf pool <= 150"| Final["Final Jev choice over candidate PropBank cards (+ FrameNet gloss)"]
    Walk -->|"Dense leaf > 150"| Narrow["Zero-truncation narrowing: FrameNet sub-tier -> parallel chunked Jev tournament"]
    Narrow --> Final
    Rel --> Out["SumoRouteResultV1: selected_id + calibrated probs + scope + SUMO path trace"]
    Final --> Out
```

- **Bundled Call-1 scope:** Call 1 evaluates `top_kind`, `polarity` (`affirmed`/`negated`), `modality` (`actual`/`agreed`/`planned`/`possible`/`attempted`/`required`), and `aspect` (`completed`/`ongoing`/`prospective`) in parallel in one request (`6/6` on flagship scope contrasts in `evaluation/pack_050_verification/REPORT.md`).
- **Zero-truncation dense leaves:** Dense `Merge.kif` leaves (e.g., `Stating` = 785 predicates, `Managing` = 709) are never truncated alphabetically. `JevSumoRouter` narrows pools `> 150` via verified FrameNet frames first and parallel chunked Jev tournaments second.
- **Tiny-leaf parent fallback:** If a winning SUMO leaf has `< 5` predicates, the router includes its immediate SUMO parent's predicates so overly narrow leaves do not starve the final choice.

---

## 5. Context + target spans and multi-event reification

Bare isolated sentences can be genuinely ambiguous (`"Acme gave Jane the ax."` without context can literally mean handing over a tool), and single sentences often contain **multiple nested events** where one reified event fills a role inside another.

`JevSumoRouter.route(context, target=...)` therefore separates the **surrounding context** (used to resolve idioms and scope) from the **specific target mention** being classified:

- **Contextual disambiguation (`evaluation/pack_050_verification/REPORT.md`, `CI01`–`CI02`):**
  - `route("After Q3 budget cuts, Acme gave Jane the ax on Friday.", target="gave Jane the ax")` -> **`fire.02`**
  - `route("Before heading into the woods to chop firewood, Acme gave Jane the ax and a rope.", target="gave Jane the ax")` -> **`give.01`**
- **Multi-event reification (`CI04`–`CI07`):**
  - `"Under antitrust pressure, Acme called off the merger with Beta."` routes into **two linked assertions**:
    - `e1` (`target="the merger"`): `lc:merge.01` with `scope=(negated, planned, prospective)` (embedded/reified—not asserted as completed).
    - `e2` (`target="called off"`): `lc:abort.01` / `lc:cancel.01` with `ARG1` (`cancelled`) pointing to `e1` via `FillerRefV1(filler_kind="relation_assertion", filler_id="e1")`.
  - `"In a press release today, Acme announced the acquisition of Beta."` routes into:
    - `e1` (`target="the acquisition"`): `lc:acquire.01` (embedded content of the announcement).
    - `e2` (`target="announced"`): `lc:announce.01` with `ARG1` (`utterance`) pointing to `e1`.

---

## 6. Known gaps and open work

- **Multi-event decomposition wrapper (consumer/extraction layer):** `JevSumoRouter` routes one `(target, context)` mention at a time. Splitting a sentence into its constituent mentions and assembling linked `RelationAssertionV1` graphs (plus filling entity/value roles) is the next consumer-side step.
- **Unlinked FrameNet predicates:** `4,119 / 9,435` predicates (`~2,366` verbs + `~1,753` non-verbs) still have no verified FrameNet link, and `36` gap-filled links lacked Frame Elements in `0.4.0` for Jev role alignment.
- **State relations beyond `Merge.kif`:** `0.5.0` carries `138` persistent state relations (`35` Wikidata + `103` `Merge.kif`). The other 45 ADR-0040-approved SUMO modules contain `~800+` additional domain binary relations if broader domain state coverage is needed later.
- **Verb-expressed states vs. `Relation`:** Sentences using everyday verbs for states (`"Alice wears a blue wool coat"`, `"Alice believes the deal will close"`) naturally route to PropBank `wear.01` / `believe.01` (`Process`) rather than `lc.state:wears` / `lc.state:believes` (`Relation`). Cross-linking equivalent PropBank rolesets and `lc.state:*` relations is an explicit future cleanup item.
