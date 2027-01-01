# Design log

## 2027-01-01 — FrameNet role consistency for pack `0.5.2` (candidate)

Package candidate `0.6.2` defaults to `0.5.2`. The [offline builder](../../scripts/build_pack_052.py)
starts from `0.5.1` at [PR #87](https://github.com/BrianMills2718/linguistic-core/pull/87).
Earlier snapshots remain pinned.

- The [agent review](../../config/pack_052.json) recorded 285 decisions,
  including all 158 incomplete exact links. In 25 `Attaching` maps the
  object attached was assigned to `Connector`. It now fills `Item`,
  leaving `Connector` for what holds it in place.
- Four new links and two previously unresolved links gained curated
  `narrowerThan` mappings. This added five predicates with verified links.
- The compiler preserves 70 one-to-many role correspondences from
  FrameNet 1.7 across 63 hierarchy edges. A single stored target could
  previously hide the ambiguity.
- The [path audit](../../evaluation/semantic_preservation/consistency.py) found
  ten conflicting role comparisons across six predicates in `0.5.1`. Three
  involved direct and single-step paths. For `escape.01`, the inherited route
  treated the escapee as a vehicle. The correction assigns the participant
  to `Escapee` and the place left behind to `Undesirable_location`.
- The review classified 17 links as `closeMatch`. The motion and activity
  senses of `stop.01` remain available as approximate retrieval matches.
  Their different readings no longer license a strict projection.
- The [source comparison](../../evaluation/semantic_preservation/source_check.py)
  uses the pinned FrameNet archive and excludes the review set. Its counts
  describe frame and role overlap. Independent semantic evaluation remains open.

## 2027-01-01 — Offline semantic corrections for pack `0.5.1` (candidate)

Package candidate `0.6.1` defaults to pack `0.5.1`. The [builder](../../scripts/build_pack_051.py)
starts from the `0.5.0` snapshot at [PR #86](https://github.com/BrianMills2718/linguistic-core/pull/86).
That snapshot already includes the SUMO rebuild with a stop-at-parent option.
The correction reuses those results offline. No earlier pack changes.

- Restored argument reversal for seven Wikidata properties. Replaying native
  FrameNet votes changed 26 majority approvals to unresolved disagreements.
  [Recorded additions](../../config/pack_051.yaml) supply borrower and lender
  bindings and a curated `appendectomy.01 → Surgery` link.
- The reader preserves alternative role targets and routes. Strict projection
  excludes approximate matches and paths that lose or merge participants.
  The WordNet compiler distinguishes instance membership from specialization
  and excludes complement tags from positive links.
- The [benchmark](../../evaluation/semantic_preservation/README.md) passed
  14 of 19 controls on the pinned input and 19 of 19 on the candidate under
  the same reader. The five changed outcomes cover the surgery link, both
  loan directions, `P108` and `P527`. Human review remains pending.

## 2026-12-23 — Pure vocabulary pack boundary (`v0.6.0`, ADR-0049)

- **Consumer import audit & 5-arm build-vs-adopt benchmark:** Verified that zero external repositories import `entity_resolver`, `graph_compare`, `jev_sumo_router`, `multi_event_extractor`, or `temporal` (`onto-canon6` imports only vocabulary-pack, bundle, and provenance modules). Across a 200-pair adversarial claim-comparison benchmark (10 slices x 20 pairs) plus a 30-pair live end-to-end subset, 1-call `anthropic/claude-haiku-5.5` (`98.5%`, F1 `0.975`, `$0.134`/1k pairs) and 1-call Direct Jev (`95.0%`, F1 `0.924`, `$0.0125`/1k pairs) decisively outperformed both gold-structured `graph_compare.py` (`76.5%`, F1 `0.647`) and live E2E `MultiEventExtractor + graph_compare.py` (`80.0%` on 30 pairs at `$1.525`/1k pairs — `122x` the cost of 1-call Jev).
- **ADR-0049 (`v0.6.0`):** Retired the five in-repo runtime modules (`entity_resolver.py`, `graph_compare.py`, `jev_sumo_router.py`, `multi_event_extractor.py`, `temporal.py`, `__main__.py`), their runtime test/eval suites, `docs/planning/IMPLEMENTATION_PLAN_V06.md`, and runtime-only dependencies (`datasketch`, `dateparser`, `fastembed`, `sqlite-vec`). `linguistic-core` is now strictly a pure offline vocabulary pack and compiler/verification repo (`pydantic` and `PyYAML` only), enforced by a blocking test in `tests/packs/test_v2_query.py`. Full v2 runtime history remains preserved at commit `43e4e32`.

## 2026-12-23 — Local reference grounding, reversible SQLite `EntityResolver`, bi-temporal graded comparison, hybrid `sqlite-vec` retrieval, 3-stage boundary, and strict logical eligibility (ADRs `0044`–`0048`)

- **ADR-0044 (PR #60, `evaluation/uap_resolver_prototype/`):** Separated four distinct participant-matching problems (document-local antecedents with verbatim/possessive guardrails, reversible SQLite cross-document entity identity with supersession & functional-property conflict blocking, directed `lc.state:part_of` relations, and generic/quantified concept relations) with a frozen read-only `ResolutionSnapshotV1` hook into `compare_graphs()`.
- **ADR-0045 (PR #61, `src/linguistic_core/temporal.py`, `graph_compare.py`, `entity_resolver.py`):** Replaced binary concept contradiction promotion with graded six-way comparison (`polarity_contradiction` vs. `overlap_tension` vs. `temporal_change`, enforcing directed `subset`/`superset` polarity), added Graphiti-style 4-timestamp bi-temporal bounds (`valid_at`, `invalid_at`, `created_at`, `expired_at`) + pure-Python `dateparser` (preserving competing multi-source assertions without auto-expiring older sources), added `datasketch` MinHash LSH syndication deduplication, and added anti-bridge constrained clustering. Re-running the 5-source UAP benchmark (`$0.06524`) resolved `15/15` bare pronouns locally and cleanly graded `1` strict contradiction (`conversations` vs. `speak with` on `Grusch`) separately from `3` compatible `overlap_tension`s (`UFO programs` ~ `UAP technologies` and narrower-denial extraterrestrial reverse-engineering programs vs. broader UFO programs).
- **ADR-0046 (PR #62, `evaluation/multitopic_20doc/`):** Ran a 20-document verbatim CC BY-SA Wikipedia diagnostic across 4 domains (`208` assertions, `309` refs, `$0.13769` total). Phase 1 hit `5/11` alias probes due to sentence-drowned BM25, combined parenthetical acronyms, and zero-word-overlap aliases. Adding deduplicated name-weighted `entities_fts` BM25, combined parenthetical acronym linking, bare demonstrative filtering, optional ONNX CPU `sqlite-vec` + `fastembed` cosine KNN (`linguistic-core[vector]`, zero PyTorch), and unified 3-channel `generate_candidate_pairs()` (never auto-merges) raised alias probe recall to **`9/11`** (`9/9 = 100%` of extracted probes), unlocked `19/19` clean `SAME` merges (`0` false merges) and `59` directed `part_of` edges, and kept real homonyms (`Michael Jeffrey Jordan` NBA vs. `Michael Irwin Jordan` ML) cleanly split (`False`). Only `1` entity-matched different-predicate pair (`lc.state:chief_executive_officer` vs. `lc:lead.02`) appeared across `208` assertions, confirming heavy PyTorch NLI remains premature.
- **ADR-0047 (PR #63 + reconciliation):** Formalized the three-stage pipeline boundary (Pre-Extraction -> Immutable Extraction -> Revisable Post-Extraction Enrichment), standards alignment (FactBank, Generalized Quantifiers, ISO-TimeML, W3C ORG + evolution chains & explicit uncertainties), Jev-preferred entity-matched fallback, the 6 tracked open failure modes, coupled-tradeoff guardrails (including settled `temporal_status="confirmed_overlap" | "unknown"` on undated contradictions and keeping `MultiEventExtractor`'s decomposer prompt lean), and the agreed 4-step implementation sequence.
- **ADR-0048 (Semantic Correctness & Logical Eligibility, Issue #33):** Closed the P0 logical eligibility defect caught by external review (`"Alice is awake"` vs. `"Bob is not awake"` previously passed `participant_overlap=0.5` as `polarity_contradiction`). `compare_assertions()` now requires full aligned-role agreement (`Alice != Bob` -> `distinct`), actual non-prospective modality on both sides for strict factual contradictions (`possible/negated` -> `modality_divergence`), disjoint-time checks on same-polarity pairs (`2020` vs. `2025` -> `temporal_change`), explicit `undecidable` abstention on unresolved pronouns / zero bound arguments / lossy FrameNet `roll_up()` dropping a bound role (`buy.01 -> Getting` dropping `price_paid`), and machine-readable `temporal_status` (`confirmed_overlap` / `disjoint` / `unknown`). Separated pre-resolution candidate retrieval into `propose_event_pairs()`, defaulted `compare_graphs()` to `require_participant_overlap=True`, added duplicate role validation to `export_v2_pack()`, verified `24,353` unique roles in `0.5.0` (including `lc:be.01` `topic`/`comment` and `lc:down.03` dual `ARG4` `axis`/`anchor`), and added an offline adversarial minimal-pair suite (`tests/packs/test_semantic_correctness_adversarial.py`).

## 2026-12-21 — Standalone `0.5.0` wheel verification & live Wikipedia cross-document evaluation (`evaluation/real_wikipedia_eval/`)

- **Real public-document evaluation (`scripts/eval_real_wikipedia_docs.py`):** ran `MultiEventExtractor` + `compare_graphs()` on 6 live English Wikipedia summaries (`52` assertions, `4` nested links, `0` `NONE` routes, `$0.03347`, `18.42s`).
- **Caught and fixed a real-text substring bug in `graph_compare.py`:** `"He"` in `Satya_Nadella` had matched `"The company"` in `Microsoft` via character substring (`"he"` in `"the"`). Switching `_fillers_match()` to whole-token containment (excluding bare pronouns from matching named entities) eliminated the false match while preserving the true `WhatsApp <-> Meta_Platforms` `lc.state:owned_by` cross-document match (`overlap=1.0`, both `WhatsApp` and `Meta` aligned).
- **Standalone wheel packaging (`pyproject.toml`, `packaged_assets.py`):** bundled `data/sumo_plus.db` into the wheel alongside `ontology_packs/linguistic_core`, added `LinguisticCoreV2.load_default()`, made `JevSumoRouter.from_pack(lc)` auto-resolve the bundled DB, and added the `linguistic-core` console script. Verified `linguistic_core-0.5.0-py3-none-any.whl` (`12.70 MB`) installs cleanly into a fresh isolated venv outside the repo (`WHEEL_OK: 0.5.0 9435 138 226`).

## 2026-12-21 — Local sentence-window context, lazy public API, and CLI (`select_local_context`, `python -m linguistic_core`)

Followed up on the Milestone D wild-text edge cases by inspecting primary traces directly:
- **Verified `lc.state:holds_right` was not swapped:** SUMO `Merge.kif` defines `holdsRight(Formula, CognitiveAgent)`, which Jev followed accurately.
- **Confirmed `fail.01` (`0.92`) and `overlook.01` (`0.80`) on focused context:** passing a full 4-sentence Slack thread had diluted `"missed"` into `detect.01`, whereas a focused 2-sentence window routed cleanly to `overlook.01`.
- **Added `select_local_context()` + `split_sentences()` (`multi_event_extractor.py`):** passes `[prev_sentence, target_sentence]` on long multi-paragraph passages while leaving 1–2 sentence passages untouched (`W01` `"missed"` -> `lc:overlook.01`, `W05` `"exempt"` -> `lc:optional.01` -> `lc:audit.01`).
- **Added lazy PEP 562 `src/linguistic_core/__init__.py` and `__main__.py`:** enables `from linguistic_core import LinguisticCoreV2, JevSumoRouter, MultiEventExtractor` and `python -m linguistic_core "<text>"` cleanly with zero import warnings.

## 2026-12-21 — Milestone D (Phase 1) wild-text stress test & 3 systemic fixes (`evaluation/milestone_d_wild_text/`)

Stress-tested `MultiEventExtractor` on 6 realistic messy multi-paragraph passages (Slack engineering incident thread, dense SEC M&A filing, two-paragraph investigative news with conflicting claims, clinical trial abstract, regulatory compliance clause, and biographical Wikipedia-style passage) and fixed three systemic root causes exposed by full-trace inspection:

1. **Dense-leaf target-span focus bug (`jev_sumo_router.py`):** `_narrow_large_pool()` previously asked Jev for `"the main action in this sentence"` even when `target` was set, causing embedded spans (`"v4 migration"`, `"hit quarterly targets"`) to bleed into outer verbs (`defer.01`, `miss.02`). Passing `focus_phrase` into both FrameNet narrowing and chunked tournament rounds fixed both (`v4 migration -> overhaul.01`, `hit -> achieve.01`) and is now covered by a regression test in `test_jev_sumo_router.py`.
2. **Chained control verbs & modal auxiliaries (`multi_event_extractor.py`):** Tightened Stage 1's prompt to split control verb chains (`agreed to acquire -> agree.01 + acquire.01`, `threatened to block -> threaten.01 + block.01`, `voted to walk away -> vote.01 + bail_out.01`), keep modal auxiliaries (`must report -> report.01` with `modality=required`) in scope, and keep `target_span` concise.
3. **State-predicate domain-scope specialization (`build_state_predicate_links.py`):** Tightened `EQUIVALENT_STATE` to reject narrow-domain false equivalences (`head.01` != `head_of_government`, `own.01` != `parent_organization`), cleaning `0.5.0` state cross-links from `33 -> 21` high-precision state relations (`28` links).
4. **Re-verified live (`evaluation/milestone_d_wild_text/REPORT.md`):** `60` assertions, `21` nested `relation_assertion` links, `0` `NONE` routes, `49/53` (`92.5%`) extracted predicates already FrameNet-linked, `$0.02756` total across all 6 long passages (`18.38s`).

## 2026-12-21 — Milestone C multi-sentence PoC benchmark complete (`evaluation/milestone_c_poc/`)

Evaluated `MultiEventExtractor` + `JevSumoRouter` + `LinguisticCoreV2.roll_up(max_target_fanout=100)` independently across `32` unique multi-sentence passages (`scripts/eval_milestone_c_poc.py`, `29.15s` wall time, `$0.06211` total):

- **Prior-sentence idiom disambiguation (`9/10` strict, `10/10` semantic):** all 5 contrasting pairs flipped meaning cleanly from Sentence 1 (`fire.02` vs `give.01`; `fire.02` vs `release.01`; `abort.01` vs `unplug.01`; `backpedal.01` vs `depart.01`; `resign.01` vs `descend.01`).
- **Multi-sentence nested events & scope:** `6/6` structural `relation_assertion` links (`e_outer -> e_inner`) and `6/6` outer+embedded scope matches across cancellation, denial, announcement, agreement, failed attempt, and epistemic suggestion.
- **Persistent states & cross-links:** `8/8` target states matched (`6` direct + `2` via `related_predicate_ids` cross-links for `wear.01` and `believe.01`).
- **Independent cross-passage matching vs. hard negatives:** `8/8` (`F1 = 1.000`, `0` false positives across opposites, polarity flip, modality flip, and idiom-vs-literal contrast).
- **Bare unresolved pronouns:** `1 / 140` (`0.7%`).
- **Also probed pure Jev `noul` multi-label discovery** (scratch probe, `$0.00239`): confirmed `typesafe/jev-1.16` accepts only `noul`/`predicate`/`choice`/`score`/`box` (no `extract_text`), and pure `noul` over SUMO suffered synonym explosion (`50` predicates firing on one passage) and missed embedded `merge.01`/`deny.01`, confirming per-span `choice` (Milestone B) as the stronger core event architecture while noting `noul` over the `138` states catches implicit modifiers (`"wool coat"` -> `lc.state:material`).

## 2026-12-21 — Milestones A & B landed: `98.5%` FrameNet role maps, state-predicate cross-links, and `MultiEventExtractor` (ADR-0041, ADR-0042)

Completed Milestones A and B of the `0.5.0` v2 proof-of-concept roadmap:

- **Milestone A (`0.5.0` polish, PR #48):**
  - Extended `scripts/build_jev_framenet_role_maps.py` to align the `2,093` native verified FrameNet links that lacked a `role_map` (`+2,076` aligned in `19.8s`, `$0.054` incremental spend, `0` errors) -> **`5,932 / 6,024` (`98.5%`)** of verified FrameNet links now carry explicit `role_map` entries.
  - Fixed Call-1 polarity double-negation in `_POLARITY_CRITERIA` (`jev_sumo_router.py`) by separating outer-predicate occurrence from embedded argument negation (`"called off"` -> `abort.01` now `affirmed`, `"the merger"` stays `negated`; generalized cleanly to `"denied"` -> `affirmed` / `"acquired"` -> `negated`).
  - Added `StateRelationV1.related_predicate_ids` + `LinguisticCoreV2.find_state_relations_for_predicate()` and ran Jev verification across all `138` state relations (`scripts/build_state_predicate_links.py`, `1.22s`, `$0.0069`, `0` errors), cross-linking `33` state relations to `52` equivalent PropBank predicates (`lc.state:wears <-> lc:wear.01`, `lc.state:believes <-> lc:believe.01`, `lc.state:employer <-> lc:employ.01, lc:work.01`).
- **Milestone B (`src/linguistic_core/multi_event_extractor.py`):**
  - Built the three-stage `MultiEventExtractor` (Stage 1 pluggable LLM surface mention/nesting decomposer -> Stage 2 parallel `JevSumoRouter` with full passage context -> Stage 3 Jev canonical role-slot binding + graph acyclicity validation + lossy `StructuralProjectionV1` onto `RelationAssertionV1` / `FillerRefV1`).
  - Live 6-passage verification (`evaluation/milestone_b_multi_event/REPORT.md`, `$0.00867` total) produced `16` assertions and `4` nested `relation_assertion` links across multi-sentence context idioms (`fire.02` vs. `give.01`), nested cancellation (`abort.01 -> merge.01`), announcement (`announce.01 -> acquire.01`), denial (`naysay.01 -> acquire.01`), and mixed states (`lc.state:employer`, `lc.state:headquarters_location`, `lc:wear.01` -> `lc.state:wears`).
- **Durable docs:** Added [ADR-0041](../adr/0041-jev-sumo-merge-kif-routing.md), [ADR-0042](../adr/0042-multi-event-decomposition-and-reification.md), and the standalone visual diagram explorer [docs/diagrams/architecture_v2_explorer.html](../diagrams/architecture_v2_explorer.html).

## 2026-12-21 — `linguistic_core@0.5.0` shipped with bundled Jev scope, `(target, context)` routing, `138` state relations, and `+2,194` FrameNet role maps

Three parallel upgrades landed and were packaged into `linguistic_core@0.5.0`
(retaining `0.4.0` untouched for backward compatibility):

- **Router upgrade (`jev_sumo_router.py`):** added `OpenRouterJevClient.choose_many()`
  so Call 1 evaluates `top_kind`, `polarity`, `modality`, and `aspect` in parallel
  in one single GPU pass; added explicit `(target, context)` span routing so Jev
  disambiguates idioms from real surrounding context and routes multi-event
  reification pairs (`"called off"` -> `abort.01`, `"the merger"` -> `merge.01`;
  `"announced"` -> `announce.01`, `"the acquisition"` -> `acquire.01`); added
  `JevSumoRouter.from_pack()` to load self-contained directly from `0.5.0`.
- **Expanded persistent state relations (`35` -> `138`):** Jev classified all
  `204` remaining `Merge.kif` binary relations (`$0.0027`, `0` errors), dropping
  `74` formal logic/math plumbing relations and `25` event case roles, and adding
  `103` factual `Merge.kif` state relations (`spouse`, `inhabits`, `contains`,
  `connected`, `material`, `weight`, `believes`, `knows`, etc.) alongside the
  `35` CC0 Wikidata state relations.
- **FrameNet gap-fill role alignment (`1,662` -> `3,856` verified links with `role_map`):**
  Jev `choose_many()` aligned all `2,218` gap-filled links whose FrameNet elements
  were present in `0.4.0` in `6.92s` (`$0.0596`, `0` errors), producing `2,194`
  non-empty role maps (`4,776` role-to-role alignments; 15/15 random spot-check
  clean).
- **100% SUMO `Merge.kif` pack coverage (`9,435 / 9,435`):** fixed `load_approved_sumo_terms()`
  to also recognize classes declared in `type_hierarchy` for approved modules
  (fixing `Stating`, `Killing`, and `ReligiousProcess` whose `types.source` in
  `sumo_plus.db` had been overwritten by later modules), and packaged all
  `+17,967` `jev_sumo_classified` links alongside the `3,087` `linguist_native`
  links in `0.5.0` (100% ADR-0040 verified by blocking test).
- **Live `0.5.0` verification (`evaluation/pack_050_verification/REPORT.md`):**
  `2.03s` wall time (`$0.010`), `6/6` bundled Call-1 scope, `7/7` contextualized
  idioms and nested reification pairs (`"gave Jane the ax"` -> `fire.02` in layoff
  context vs `give.01` in firewood context), `5/8` direct `Relation` hits across
  `138` state relations (with the 3 verb-expressed ones routing cleanly to
  `wear.01`, `believe.01`, `heavy.01`).

## 2026-12-21 — Earlier SUMO top-down routing rejection overturned by live Jev `Merge.kif` evaluation

The 2026-12-20 entry below rejected top-down SUMO `Process` routing based on
structural inspection before testing Jev live. Direct testing overturned that
position:

- **Jev on OpenRouter works directly for SUMO walking:** OpenRouter hosts
  TypeSafe AI's System One Jev model at `POST /api/v1/decisions`
  (`~typesafe/jev-latest`, up to 255 discrete options per `choice` call,
  `$0.042/1M` input tokens, `$0` output tokens).
- **Zero ontology redesign required:** keeping SUMO `Merge.kif` unmodified
  (`226` `Process` nodes + `54` `Attribute` nodes + `Relation`) and attaching
  all `9,435` `0.4.0` predicates multi-label via Jev (`scripts/build_jev_sumo_index.py`,
  `8,151` `Process` + `1,284` `Attribute` across `231` classes, `0` errors,
  `$0.5928` total) eliminated the 79% unmapped gap while preserving SUMO's
  expert-authored upper ontology.
- **Zero-truncation dense leaves:** `src/linguistic_core/jev_sumo_router.py`
  narrows dense SUMO leaves (`> 150` predicates) via verified FrameNet frames
  first and parallel chunked Jev tournaments second, so no predicate is dropped
  alphabetically.
- **Measured full-scale results (`evaluation/jev_sumo_full_v1/REPORT.md`):**
  pure Jev top-1 selection over all `9,435` predicates scored **`0.851 F1`**
  (`0.909` precision, `2` FPs, `5` FNs) on the clean 62-pair canonicalization
  subset (`0.784 F1` on all 66 pairs) in `0.76s`–`0.9s`/sentence (`$0.00019`–`$0.00041`/sentence),
  beating the repaired lexical baseline (`0.840 F1`, `4` FPs) with zero keyword
  lookup and zero embeddings. Persistent state routing (`Entity -> Relation`)
  scored `6/6` (`100%`) in 2 calls. Full-scale idiom routing (`6/12` verified
  exact top-1, `7/12` strict top-3) exposed remaining error classes: literal-verb
  traps (`gave ... the ax` -> `give.01`), embedded-noun traps (`called off the
  merger` -> `close.03`), and subtle PropBank sense competition (`discharge.101`
  vs `dismiss.01`).

## 2026-12-20 — `0.4.0` v2 pack audited, ADR-0040 enforced, query/Windows bugs fixed

An independent audit of `linguistic_core@0.4.0` (`76a6560`) caught four concrete
defects before downstream work began:

- **ADR-0040 SUMO licensing enforcement:** `glazing_compiler_v1.py` imported
  `WordNetMappings30-verb.txt` without checking `plan0147_sumo_module_publication_v2.json`,
  emitting 282 SUMO links from 4 no-license modules (`ArabicCulture.kif`,
  `Facebook.kif`, `MilitaryProcesses.kif`, `Weather.kif`) plus 61 links to terms
  whose module provenance was unverified in `sumo_plus.db`. `state_relations.jsonl`
  also cited excluded `SocialRole` (`ArabicCulture.kif`) and non-existent SUMO
  names (`Agent`, `later`, `published`, `subOrganization`). Added
  `load_approved_sumo_terms()` filtering to the compiler, cleaned `0.4.0` to
  3,087 positively approved SUMO links (1,943 unique predicates) and 35 valid
  approved-SUMO state relations, wired `state_relations` into `export_v2_pack()`,
  and added a blocking test over the installed `0.4.0` pack. Verified VerbNet
  3.4's permissive attribution license (CU Boulder / UPenn) and added VerbNet
  and WordNet attribution to `README.md`.
- **`LinguisticCoreV2` query/roll-up fixes:** fixed multi-FE-to-local-role
  overwrite during `roll_up()` (affected 741 verified links), stopped
  `include_unverified=True` from returning explicitly rejected links, excluded
  `broaderThan` links from upward `roll_up()` by default, separated `Inherits from`
  from opt-in `Perspective on` edges, and added `frame_predicate_count()` /
  `max_target_fanout` so callers suppress ultra-generic hubs (`Intentionally_affect`,
  `Intentionally_act`, `Transitive_action`) by measured specificity rather than
  a hardcoded frame stoplist.
- **SUMO `Process` top-down routing assessed and rejected as a retrieval tree:**
  direct measurement of `data/sumo_plus.db` showed `Merge.kif`'s `Process`
  subgraph is a 226-node, 35-multi-parent DAG with 7 overlapping top children
  (`DualObjectProcess`, `SingleAgentProcess`, `IntentionalProcess`, etc.), and
  the 46-module subgraph is a 1,303-node, 245-multi-parent DAG with branching
  up to 40, while 78%+ of `0.4.0` predicates have zero SUMO links. Diagnosis of
  the 66-pair benchmark also showed 10 of 15 missed matches came from a missing
  irregular-verb lemmatizer (`bought`, `said`, `gave`, `rose`, `left`) and a
  `len(w) > 4` bug dropping `sued` — not from nominalizations (which already
  matched via `0.4.0` aliases).
- **Native Windows portability and doc reconciliation:** added `pythonpath = ["."]`
  to `pyproject.toml`, fixed POSIX-only `Makefile` and Windows backslash path
  drift in M4 report generation, skipped the two symlink-creation tests cleanly
  on Windows `WinError 1314`, and reconciled `README.md` and
  `SEMANTIC_PREDICATE_VOCABULARY.md` (fixing 7 broken relative links and stale
  counts).

## 2026-09-21 — Candidate applications restored to the design

The design's use-case section had been reduced to one paragraph when the design
moved here from `linguistic-vocabulary-research` (retired 2026-09-06). A
comparison on 2026-09-21 found the earlier discussion's application list —
framing detection, gold-standard evaluation against PropBank and FrameNet,
cross-lingual comparison, obligation typing, agent interoperability, and the
grouped list of normalization, interface, reasoning and generation uses — had
not been carried over. It is restored under "Candidate applications" in
`SEMANTIC_PREDICATE_VOCABULARY.md`, labelled as proposed uses that have not been
measured against this object. External facts in that text (for example that
PropBank and FrameNet exist for other languages) were carried over from the
earlier discussion and not re-verified.

The same comparison found other sections of the retired plan much shorter here:
licensing, the Wikidata-scoped-to-states argument, and the canonicalization
evidence. Those were not restored, since some of the trimming may have followed
the 2026-09-06 review that corrected nine claims. The full earlier text remains
readable in the archived `BrianMills2718/linguistic-vocabulary-research`
repository at commit `37da967` (`PLAN.md`, `LOG.md`).

## 2026-09-13 — Loss-aware projections are executable, not just declared

The consumer-profile projection contract now executes against grouped relation
assertions. A projected view retains selected role fillers and carries a loss
receipt containing each omitted role plus the actual fillers omitted from the
source assertion. The API marks lossy outputs non-equivalent and refuses a
canonical round-trip equivalence request for them.

Two deterministic analytic receipts are retained. The semantic-binding binary
view keeps the represented element, binding kind, and referent while naming the
omitted observation model, scope, uncertainty, and provenance. The compact
interpretation-license table keeps method result, scope, and claim type while
naming the omitted nested inference/semantic/model/assumption/design/provenance
basis. Tests compare both retained receipts to fresh execution so view drift is
visible.

This completes the current consumer stress-test arc from typed local roles, to
consumer-owned relation schemas, to objectification, to versioned profiles, to
loss-aware views. The next construction step returns to LC's own M4 acquisition
mapping and adds predicate-local role-definition identity to its existing
directional role transforms without changing the published pack.


## 2026-09-13 — Analytic construction frozen as a versioned consumer profile

The successful eleven-schema Evidence → Action fixture is now pinned by a
consumer-profile contract rather than left as an unversioned test artifact.
`analytic:evidence_to_action@0.1.0` declares its namespace owner, exact relation
and assertion grammar versions, exact bundle digest, exact schema set, and top
feedback assertion. This makes the dependency direction inspectable without
publishing analytic workflow concepts as Linguistic Core vocabulary.

Two view contracts make the projection principle concrete. The binary
semantic-binding view omits observation model, scope, uncertainty, and
provenance; the compact interpretation-license table omits the nested semantic
binding, models, assumptions, design conditions, and provenance. Validation
requires every source role to be selected or explicitly omitted and forbids an
n-ary relation from declaring a binary projection lossless.

The next slice executes those projection contracts and emits explicit loss
receipts. The canonical object remains the grouped relation assertion; generated
graph/table views are downstream and cannot silently become equivalent source
semantics. No published pack or consumer runtime changed in this slice.


## 2026-09-13 — Full Evidence → Action consumer profile composes in the grammar

The analytic stress test now covers eleven consumer-owned relation schemas:
representation projection and transformation, semantic binding, observation
and world-model profiles, analytic methodology, inference, interpretation
license, decision-method application, action realization, and feedback update.
The retained construction fixture contains twelve grouped assertions and fifteen
nested relation fillers.

Starting from feedback, the nested assertion graph reaches every schema type. A
fitted causal model also retains one identifier while serving three roles: the
inference output, the interpretation license's method result, and the input
representation for a downstream transformation. That construction demonstrates
why result and representation are roles an object may play rather than mutually
exclusive top-level classes.

No new core primitive or `lc:` analytic vocabulary was required. The next
boundary is packaging/versioning: freeze this as a consumer profile contract and
define declared lossy projections from grouped relation assertions to simpler
graph/table views without confusing those views with the canonical semantics.
No published Linguistic Core pack or consumer runtime changes in this slice.


## 2026-09-13 — InterpretationLicense fits the generic relation grammar

The first direct analytic consumer stress test required no new Linguistic Core
primitive. `analytic:semantic_binding` is represented as a grouped relation
assertion, and `analytic:interpretation_license` references that assertion while
also grouping a method result, world/observation model references, assumptions,
design conditions, provenance, scope, and licensed claim type.

The validator preserves the semantic-binding grouping, requires provenance,
enforces single-world-model cardinality, and rejects replacing the nested
semantic binding with a plain reference. This is construction evidence that the
same role-typed/objectification grammar can carry at least one load-bearing
Evidence → Action relation without absorbing analytic workflow vocabulary into
`lc:`.

The next slice expands this from one relation to the compact canonical analytic
relation set and validates one type-level Evidence → Action composition,
including a result that may itself become a representation for downstream work.
No published pack or consumer runtime changes in this slice.


## 2026-09-13 — Relation assertions can fill roles without binary flattening

The consumer-owned relation-schema probe left one fact-oriented requirement
unimplemented: a grouped relation could be described as a schema but could not
yet participate as a first-class filler in another relation. The new bounded
construction adds identity-bearing relation assertions, explicit role bindings,
and filler references that distinguish ordinary references from nested relation
assertions.

The World Substrate probe objectifies one `ws:semantic_binding` assertion and
binds it to the `semantic_binding` role of `ws:causal_event`. The validator
requires the nested assertion to exist, to have the relation schema declared by
the outer role's filler type, and to satisfy the inner/outer role cardinalities.
A plain reference in that role fails visibly, so a binary edge cannot silently
replace the grouped proposition.

This remains a representation contract only. World Substrate owns its causal
mechanics and event authority; Linguistic Core supplies the reusable grammar.
The next consumer stress test is the analytic architecture, beginning with an
`analytic:interpretation_license` relation that composes method results, semantic
bindings, models, assumptions, provenance, and licensed claim type. No published
pack or consumer runtime changed in this slice.


## 2026-09-13 — Relation grammar generalized to consumer-owned schemas

The merged predicate-local role-definition probe exposed a boundary the design
had not yet made executable: its first contract hard-coded `lc:` predicate and
`lc.roledef.*` ownership. That is sufficient for Linguistic Core predicates but
not for the stated goal of letting downstream systems express their own schemas
in the same role-typed language.

A bounded World Substrate stress test now represents `ws:semantic_binding` as a
consumer-owned relation schema with seven explicit local roles, cardinalities,
and filler types. None of those application-local roles is falsely promoted to
a global LC thematic role, while the `sense` filler can still cite an LC type.
The `mechanic` role remains World Substrate-owned consequence authority: the
grammar describes that participant position but supplies no effects, scheduling,
write authority, or commit semantics.

This settles the ownership rule: Linguistic Core owns the reusable relation
grammar and its published `lc:` vocabulary; consumers may own namespaced
relation schemas expressed in that grammar. The next construction pressure point
is objectification / relation-as-role-filler so grouped propositions can compose
without binary flattening. No published pack or consumer runtime changes in this
LC slice.


History of updates to `SEMANTIC_PREDICATE_VOCABULARY.md`, which never contains this log
— see the living-document convention this repo follows. Entries before
2026-09-06 were written when the design lived in
`linguistic-vocabulary-research/PLAN.md`.

## 2026-09-12 — Predicate-local role definitions reconciled with World Substrate

A cross-repository design review started from a practical question: whether the
analytic/world-model architecture should be expressed inside Linguistic Core,
and whether doing so required a new relation language. Reading the actual
Linguistic Core fact-oriented brief and living design showed that the load-bearing
answer was already here: typed n-ary facts, objectification, stable role
identity, proposition/occurrence/assertion separation, and loss-aware projection
were existing design commitments rather than a foreign architecture.

The review therefore **did not create a second hyper-relational metamodel**.
Instead it settled one missing distinction in the current representation
contract: a reusable semantic **role concept** and a predicate/fact-type-local
**role definition** are not the same object. A local role definition owns its
local identity/name, player/filler restrictions, cardinality and constraint
participation, and may ground to a reusable LC role concept such as agent,
theme, recipient, source, or goal. Two local roles may ground to one reusable
concept without becoming the same argument position; repeated player types and
argument ordinals do not determine role identity.

World Substrate supplied the concrete consumer stress test. Its implemented
`SemanticBinding` already cites pinned LC predicate senses and reusable role ids,
then keeps specialization, causal classification, represented bearer, selected
mechanic, and interpretation limits downstream. Its `unheat` action is
intentionally left unbound when the pinned LC extraction lacks an adequate
reviewed sense instead of minting a local `lc:` term. This supports a richer LC
role/relation contract while independently corroborating the accepted boundary
that LC meaning does not install persistence, quantities, effects, scheduling,
write authority, or commit semantics.

M1-M3 remain accepted. The review did not discover evidence that invalidates
their construction results. M4 remains the execution frontier, but its role
transform work now explicitly includes an additive predicate-local
role-definition record shape. The construction target is to prove that shape on
the acquisition family plus one existing World Substrate semantic binding before
changing a published pack or consumer contract.

This update changes documentation/design only. No donor selection, published
pack, consumer runtime, World Substrate mechanic, deployment, release, or
publication changed.

## 2026-09-09 — M3 PropBank examples retained

M3 closes the finite inventory's sole selected `not_yet_retained` field. The
existing source-native PropBank projection now preserves each example's exact
decoded sentence, source label, relation location and text, ordered argument
types/spans/text, optional AMR, and optional note. Unknown example attributes or
children fail visibly instead of being discarded.

The authentic run verified all 7,566 files at exact commit `c66e0cc` and tree
`d1e1ef0`, applied the two already-declared syntax repairs, retained 23,434
examples and 56,914 example arguments, and emitted a loadable projection with
content digest `e2628942`. Its stable `buy.01` record preserves buyer, item, and
seller annotations. The inventory now reports zero selected fields awaiting
retention.

The real source exposed one case with an empty argument annotation and one with
an empty relation annotation. Rejected: treating these as malformed or silently
dropping them. Their declared types and spans remain meaningful, so M3 preserves
the exact empty text while retaining strict structural checks around it.

Only the compact reconciliation receipt is committed; raw source files and the
complete generated projection remain external. No published pack, NomBank
scope, consumer, publication, release, deployment, or cross-repository contract
changed. M4 deliberate integration is now dependency-ready.

## 2026-09-09 — M2 finite first-release inventory accepted

M2 fixes the first-release denominator in an executable manifest: exact pinned
PropBank 3.4, FrameNet 1.7, and approved SUMO v2 components; 37 included fields;
five explicitly deferred candidates; and all 80 cells of the ten-construction by
eight-domain coverage matrix. Source identities, target pack identity, rights
evidence, component counts, evidence hashes, and selected-source references now
fail visibly on drift. The retained JSON and Markdown reports keep publication
status `not_authorized`.

One initial field claim was rejected during model reconciliation: FrameNet's
current projection retains semantic types on frame elements, not frames. The
inventory therefore excludes `frame.semantic_types` and retains only
`frame_elements.semantic_types`. PropBank examples are the sole selected field
marked `not_yet_retained`, which makes them the narrow first M3 slice.

NomBank remains authorized only as a possible internal input and is not selected
or pinned. No donor bytes were broadly ingested; no published pack, restricted
source, consumer, release, deployment, or cross-repository contract changed.

## 2026-09-09 — M1 executable semantic contract accepted

M1 now executes rather than describing the acquisition-family semantics. A
strict typed contract separates predicate, proposition, occurrence, assertion,
and support identities; carries polarity, modality, aspect, temporal scope,
attribution, and quantification; and requires directional mappings, named
conditions, explicit role transforms, and a loss classification.

The retained construction report records 11 passing assertions against the
exact declared closure `linguistic_core@0.3.0 -> 0.3.1 -> 0.3.2 -> 0.3.3`.
It permits purchase-to-acquisition only as a conditioned lossy projection and
visibly rejects the reverse strengthening, buyer/seller reversal, scope
mismatch, repeated-occurrence collapse, support-record collapse, and absent
predicate mappings. The existing reachability checker now loads that same
closure and no longer treats `broaderThan` or `narrowerThan` as equality.

No published pack, donor inventory, consumer, application benchmark,
restricted source, deployment, or release changed. M2 is now the next
dependency-ready milestone, but was not started in this M1 lane.

## 2026-09-09 — Company Planning execution roadmap

The construction-first design was expanded into the durable solo roadmap that
the next implementation session can execute. The goal and five construction
stages did not change. Added: the inspectable outcome and non-claim, present
technical/review/observation state, backward dependency chain, capability-owner
seams, epistemic milestone horizon, execution and design frontiers, explicit
active-slice containment, uncertainty dispositions, human gates, and
continue/scale/change/reset controls.

The first missing boundary is the executable semantic contract. Therefore M1,
not bulk donor ingestion, is the sole execution frontier: it must produce a
retained human-readable acquisition construction report against one exact
0.3.3 closure and reject a reversed buyer/seller mapping. M2 may shape the
inventory fields next; later donor campaigns, integration, release, and
consumer profiles remain conditional on observed earlier outputs.

This records no application-uplift admission gate. `onto-canon6` remains a
reused package-load evidence seam, not a runtime-change dependency. NomBank
remains eligible for an internal profile but unselected, and publication of
internal-only material remains a human gate. No code, pack, consumer, source
selection, publication, or release state changed.

## 2026-09-09 — Company Planning durable-solo conformance

Brian clarified that personal, single-owner work is a lighter Company Planning
route rather than an exemption from its enforceable contracts. The living design
remains the only roadmap and now carries the required structural frontmatter and
headings, an explicit actor and continuity consumer, maturity boundary, active
slice, canonical acquisition probe, exact next action, and decision surface.

The selected path is `durable_solo`: one contributor, reversible work, known
boundary, and continuity across sessions. A separate hash-bound
`PlanningPathDecisionV1` records the structured facts for the Company Planning
validator. No work graph, packet-per-slice, duplicate status tracker, or second
roadmap was added. The route must be reassessed when a slice introduces actual
coordination, shared-contract mutation, migration, registry participation, or
consequential external action.

This is planning conformance, not implementation evidence for the semantic
contract. No pack or consumer behavior changed.

## 2026-09-09 — Construction-first roadmap and meaning-preserving integration

Brian requested an update after reviewing the plan. The goal remains a broad,
rich, application-independent semantic foundation, valuable as an object in its
own right. Rejected: requiring a downstream application benchmark win before
building that prerequisite. Construction assertions remain necessary to show
that the artifact implements its declared semantics; application comparisons
remain downstream feedback, not admission gates.

The living design is reconciled around five stages: semantic contract, finite
source/coverage boundary, source-preserving import, explicit integration, and
exact-version compilation with construction evidence. The immediate next slice
is the mapping/scope contract and repair of its existing validation route, not
broad ingestion or a consumer rewrite. Exact donor pins remain an explicit stage
2 deliverable, not invented selections. Coverage now includes both linguistic
constructions and conceptual domains.

Rejected: treating closeMatch and broader/narrower relations as undirected
equality. Existing reachability and paraphrase scripts use that interpretation
and glob across versions/candidates. Their historical results are retained but
cannot certify the revised semantics. Role-position agreement generates a
mapping candidate, not semantic equivalence. Proposition content, assertion
support, and event occurrence identity are separated; residual prose remains
allowed under Brian's earlier ruling without being promoted to formal meaning.

The canonical-layer/source-preservation decision is no longer reopened as a
merge-versus-preserve question. Coreference stays upstream. The vocabulary does
not install a world model, effect execution, or application reasoning.

Brian explicitly permitted internal NomBank use without deciding to adopt it.
The plan therefore records an eligible internal candidate, not mandatory
ingestion or permission to redistribute. Existing public-artifact terms remain
unchanged; rewriting descriptions is not assumed to remove donor obligations.

The older full design, including its detailed cross-project source inventory,
is preserved at [the pre-reconciliation revision](https://github.com/BrianMills2718/linguistic-core/blob/f99d97a42b48a0ed58283b8673dd6698e751a067/docs/design/SEMANTIC_PREDICATE_VOCABULARY.md).
Its superseded roadmap and unqualified measurements are historical, not current
authority. Stable failure-mode IDs, user rulings, source links, unresolved work,
and raw run records are retained. The old quality preregistration is explicitly
historical rather than silently rewritten. README now points directly to the
construction roadmap and identifies the existing 0.3.3 pack.

This update changes documentation only. It does not implement the semantic
contract, repair scoring, ingest donors, run model evaluations, alter released
pack data, or claim downstream capability. Recovery uses the linked Git revision;
no source/run artifacts were deleted.

## 2026-09-08 — The relation layer ships as 0.3.3; the consumer contract was the blocker

The 16 predicate relations, 51 role correspondences and 17 symmetric role pairs
sat in `_candidates/` because publishing them would have been a release nothing
could read: onto-canon6's pack `content` block was a **closed nine-key list**
whose resolver iterated only those keys, so any other key a manifest declared
was silently ignored — file never opened, nothing raised.

That contract now carries three optional sections (onto-canon6 PR #375, plan
0214). Optional, not required, so every already-published pack loads unchanged;
declared-but-missing is an error, so the silent-ignore failure cannot recur.
Three authoring rules run over the composed closure at load: the relation must
be one of the nine known names, nothing may relate to itself, and every
predicate and role id must exist in the effective vocabulary.

Rejected: reusing `hierarchy_edges` with new `edge_type` values, which needed
no code change at all — `_load_type_parents` filters on `subtype_of`, so other
edge types are ignored by type inference. Rejected because that section's
validation *also* only inspects `subtype_of` rows, so relations placed there
would have been referentially unchecked, and correspondences and symmetry do
not fit a `(child, parent, type)` triple. Explicit sections fail visibly.

`0.3.3` is released. All 84 rows load and validate against the full
5,995-predicate / 908-role closure from the pack's real published location.
The validation is not vacuous: repointing one relation at an undefined
predicate fails the same load.

This closes VF-04 and supersedes the design's claim that "there are no
predicate-to-predicate relation edges at all". Reachability is not correctness
— two of the sixteen relations were false and were corrected before release,
and whether the 51 correspondences reduce under-collapse is still unmeasured.
Nothing yet *reasons* over these rows; they load, validate and compose.

## 2026-09-08 — The vocabulary wired to a consumer; a stated consequence disproven

First measurement of whether changing the pack changes what a running system
does, rather than how the pack scores against its own key. onto-canon6's
extractor, real OpenRouter, minimal pair, three runs per condition, on a
throwaway pack version composed from a scratch root — nothing published.

The design had said the missing `ARGM-NEG` role makes "did not acquire" and
"acquired" produce identical structures. It does not. On the published pack the
negated sentence produces **zero assertions**, 3 of 3, no error, no partial
object — the extractor records that a meaning existed and emits nothing bound to
it. The failure is silence, not a wrong object, which makes it invisible to
exactly the review a wrong object would survive. Adding the role makes the two
sentences differ in 2 of 3 runs. The affirmative never spuriously gained a
negation role, 6 of 6.

Corrected in three places in the design plus VF-03, and VF-03 linked to VF-14
(empty extraction) as cause to symptom — VF-14's first identified driver.

Two things found on the way that were not the point. **Seven of the eleven
proposed modifier roles already ship** — five under identical ids, and
`ARGM-TMP`/`ARGM-LOC` as `lc.role.time`/`lc.role.location`; loading all eleven
fails composition with an identity conflict. The real gap is four roles, and the
candidates README now says so. And onto-canon6's `max_predicates_in_prompt`
narrows the prompt but not the response schema, so the default
`predicate_variants` mode cannot run against a 5,995-predicate pack at all.

Also recorded: declaring a role buys representability, not a canonical form.
The pack has a `role_expected_value_kind` constraint type and **no published
version uses it even once**. Declaring one for `negation` collapses
`value_kind` to `boolean` in 3 of 3 successful runs, but `normalized` still
alternates between JSON `true` and the string `"true"`, so the two extractions
still differ. The constraint reaches the tag, not the value. The same runs
returned value fillers carrying a meaningless `entity_type`
(`lc:sumo_type.BeliefGroup`) that nothing rejected.

Artifacts: `evaluation/consumer_wiring/` — probe, results, full run log, the
throwaway pack, and the config overlay needed to reproduce.

## 2026-09-06 — A cold review; nine claims corrected, one contradiction flagged

A reviewer with no context read the design and traced its load-bearing numbers
and absence claims to their sources. Nine were wrong. Each was re-verified
directly before being corrected here, rather than accepted on the reviewer's
word.

**The extraction-quality number was wrong in the flattering direction, twice.**
The design cited mean precision 0.42 as the figure every use case inherits, and
said it passed because the floors were low. The source marks 0.42 superseded,
reports 0.349, and records that the gate *tripped* by 0.001 and the floor was
then moved from 0.35 to 0.30 by the same agent whose change tripped it — a
self-recalibration that source flags for review. The run was rescored from FAIL
to PASS under the new floor. Corrected to 0.349 against a moved floor.

**The pack is no longer event-only.** The 4,658-event/11-state split described
`0.3.0`. Since then `0.3.1` added 265 predicates and `0.3.2` added 1,061;
`lc:citizen`, `lc:birthplace` and `lc:birthdate` all ship. Three of the four
examples given as returning zero hits are present. The Wikidata section extends
a populated family rather than founding an empty one, which weakens nothing in
that argument but changes what it is arguing for.

**The mapping-confidence band was a summary, not a measurement.** Stated as 0.7
to 0.95; measured over the 2,262 rows it is 0.1 to 1.0, with 311 below the
stated floor. The quoted field names were the upstream SQLite columns, not the
pack's.

**Two absence claims failed, the class this repository's own rules name as most
failure-prone.** "Not referenced by any product entrypoint" dropped a qualifier
that onto-canon6 carries deliberately and that its own subtree records having
been wrong about before; `__init__.py` re-exports 30 of those modules. "Its
SQLite column has no third case" implied a schema constraint that does not
exist — there is no `CHECK` on `filler_kind` at all. The second correction
strengthens the conclusion it was supporting: a guarantee living only in
application code is harder to widen than one constraint, not easier.

Also corrected: PropBank counts to 4,666 and 11,880; the SemLink exclusion,
which one shipped row contradicts; and the compendium's "every path was
verified", which invited reading it as every number verified.

**Flagged rather than resolved:** the document states the object is a canonical
layer and not a merge, and that semantic-foundry holds the same position — then
states in its open questions that it assumes a single merged object and that
semantic-foundry holds the opposite. Both cannot be true. Which way it resolves
is a design decision, and it propagates: the licensing conclusion is stated
about "a merged artifact", and a canonical layer carrying no verbatim source
text may not inherit ShareAlike at all.

**Left for the next revision**, named here so they are not lost: the port
surface is given as "8 modules and ~7,080 lines" without enumerating the eight;
the design's preferred next step (an evaluation that produces a number) is
already built in this repo as a preregistration whose harness reports
`blocked_missing_activation_inputs` against an empty `0.4.0-rc1` candidate, and
the design does not mention it; and the reviewer's strongest objection is that
propositions-as-role-fillers may not require widening the filler kind at all,
since onto-canon6 already treats assertions as first-class and a stance edge
onto an assertion node would need no new kind. That objection, if right,
invalidates the effort estimate the disposition question rests on.

## 2026-09-08 — The founding premise is measured; role alignment is the gap

Paraphrase invariance had never been scored. It can be now, and the answer is two
numbers that must not be averaged.

**Over-collapse 1 of 35, 3%** — the direction that fabricates, and the one worth
keeping. Capturing polarity and modality alongside the predicate is what controls
it; a scorer asking only for a predicate measured 69%.

**Under-collapse 17 of 22, and it decomposes.** ~4 entity-name variants, outside
the object's boundary by the coreference ruling. ~5 identical fillers under
different role ids. ~4 harness failing its own role constraint. **~4 the real
finding: the pack's role vocabularies diverge between predicates it declares
related** — `kill` has killer/victim, `murder` has cause/instrument/victim.
Declaring that two predicates correspond does nothing if nothing says which of
their roles do. That is VF-09 with a consequence, and it is the next thing to
build.

Getting there required closing two schema gaps first, because a scorer run before
them would have attributed the representation's limits to the extractor.
Fifteen predicate relations closed the under-collapse gap; eleven modifier roles
and a verb-inflection value type closed the over-collapse gap. Both are
candidates, not pack versions — consumers pin versions and neither has earned a
release.

**Three audits ran against this work and each found something the previous had
missed.** Two of fifteen authored relations were disqualifying: one related
resignation to physical motion, the other put a lawsuit in the defendant's slot.
Three of thirteen `MEASURED` taxonomy rows were wrong, all from relaying
subagent numbers without re-deriving them. Two of my own checks disagreed and
exposed a bug in both — each took an arbitrary first element from a multi-valued
field. A provenance rule now says a row is `MEASURED` only when whoever wrote it
derived the number from a durable artifact.

Also corrected: PropBank's `ARGM` tags are not in its frame files at all — zero
occurrences across 3,323 — and live in the annotated corpus as offsets into the
LDC treebank. The inventory is universal and documented, so declaring it needs no
instance data; an earlier revision called this a recovery of dropped donor data,
which it is not. Aspect is not an `ARGM` tag but a field in PropBank's
five-character inflection encoding.

## 2026-09-06 — The fact-oriented hypergraph brief, reconciled

`FACT_ORIENTED_HYPERGRAPH_COMPILER_BRIEF.md` had been referenced but never read
against the specification. Reading it settles one thing and adds four.

**It corroborates the load-bearing commitment independently.** Its §8 asks "when
do I treat a relationship instance as an object that may itself play roles" —
objectification, which is "a proposition can fill a role" reached from a
different direction, by someone designing a schema compiler rather than an
extraction IR. It argues for it as an early feature, not a late one. Two
independent derivations of the same commitment is the strongest evidence this
design has for it.

**Four things folded in rather than listed.** Facts are set-like by default
(§5.3), so one role tuple is one fact unless an occurrence is given identity,
and populations must never drift quietly from sets to bags — added to the
primitives and, because it collides with extracted assertions being asserted
repeatedly by different sources, as an open question in its own right.
Identity is conceptual rather than incidental (§9): every element needs a stable
internal identifier distinct from its display name, so a rename is not an
identity change; this design had been conflating the two. Three different things
get called a constraint (§11) — domain constraints, model-shape lint, and
per-target enforcement status — and that third vocabulary is what the
village-asserted-as-citizen case actually needed: the constraint was
`REPRESENTED_NOT_ENFORCED`, which is a more useful thing to report than "type
constraints work" or "type constraints don't." Folded into the symbolic-side
section. Readings (§10), a human-readable template per predicate, added to the
primitives as a review surface. Roles carry identity independent of ordinal and
player type (§14), which is exactly where a naive hyperedge-of-vertex-types
representation fails.

**Scope difference recorded rather than glossed.** The brief designs a compiler
whose populations are database rows; this is an IR for extracted meaning whose
populations are assertions with provenance. §5's kernel transfers; §17–§25 on
target mapping, round-tripping and the authoring DSL do not.

## 2026-09-05 — The July semantics ran once; the barrier is the promotion core

Audited whether `operational_semantics_v1.py` was ever run. It was, on
2026-07-24, and every number below was verified directly against the provider
traces rather than taken on report.

95 calls, **$4.28**, 80 parseable responses, 823 semantic objects over real
Slack work-status messages. Of **2,335 arguments, 6 pointed at another semantic
object**, all six work-item composition rather than the strong claim-about-claim
case. `contradicts` and `supersedes` never fired.

**Recorded with the caveat the audit did not make:** that corpus is event-shaped
standup text, which is not where propositional arguments would appear. The run
tested the feature where it would not be needed, so 6/2,335 is weak evidence
against it rather than a settled negative.

It was never scored — no precision, recall or agreement anywhere, every relevant
capability box unchecked, no artifact-table row. Its one human review found a
safety failure and rejected the result, and the plan declared it not an
acceptance gate the same day. On the identical document the production
`entity | value` route produced 4 accepted assertions for under a cent.

**The decision-relevant finding is corpus-independent.** The barrier is not the
extraction schema, which is a day's work. It is the governed core: the promoted
filler kind is typed `entity | value`, the store raises on a third value, the
SQLite column has no third case, assertion identity has no branch for a
proposition-valued role, and no adapter exists from the semantic bundle into
candidates or promotion at all. That is a rewrite of the promotion path across
8 modules and ~7,080 lines, not a port.

Also recorded: the only surviving output of that lane is in the observability
database. `var/plan0168/` is gitignored and gone, so every committed run record
cites artifact paths that no longer resolve — a durable record pointing at a
disposable one.

## 2026-09-05 — The claim half was already built in July

The open decision — can a proposition fill a role — turned out to have been made
already. `document_map/operational_semantics_v1.py` types a semantic object as
event, state or proposition and an argument target as entity, semantic object or
literal, plus polarity, modality, temporal scope and a supports/contradicts
relation vocabulary. It has never been wired to the production path, which still
allows only entity, value or unknown as filler kinds. The subtree is marked
retained research and frozen since August.

Two positions settled, both Brian's:

- **The IR permits, the profile restricts.** Propositions-as-arguments is a
  property of the representation, not an obligation on every pack. This removes
  most of the apparent cost, since only use cases needing claims about claims
  pay the query and extraction complexity.
- **Proposition identity is the design, not a tax.** If the object's core value
  is that different phrasings of one meaning get one representation, then
  propositional identity is that value applied to propositions. It is also
  unavoidable: separate machinery for claims would still have to decide when two
  claims are the same in order to aggregate or contradict them.

The open question narrowed accordingly, from a design choice to a disposition:
does the July work become production, get reimplemented, or stay where it is.
The prerequisite is establishing whether it was ever run against real text.

## 2026-09-05 — Wikidata brought back in; use cases consolidated

**Corrected, not hedged: excluding general-purpose knowledge graphs was wrong,
for two successive bad reasons.** First "broadens domain scope," then a shape
mismatch. Shapes differing is an argument for scoping each to what it does well,
not for discarding one. A Wikidata property *is* a state relation, which is one
of the two halves this specification already names. The evidence was already in
hand: nineteen CC0 properties standardized into the pack format bind 5/5 on real
prose. The earlier 47% P-code ceiling is consistent with this rather than
against it — that attempt asked property codes to carry narrative events, which
they cannot. The rule is now scope: property-style vocabulary for states,
verb-sense resources for events, crosswalk between them. ConceptNet stays out on
its own merits, not by association, and has not been re-examined.

**Use cases consolidated.** Earlier passes kept re-deriving a narrow subset.
The full set is now recorded, grouped by what each needs from the object:
normalization, interface, reasoning and state, and generation and evaluation.
The grouping surfaces something the list did not: most are normalization or
interface uses, so the object's value concentrates in being an interface, with
the reasoning applications downstream rather than alongside.

## 2026-09-05 — First draft of what the representation contains

Adds the specification section the plan had been circling without ever writing.
Two commitments recorded as settled: the object is a canonical layer with
resources attached by versioned mapping objects rather than a merge, and a
proposition can fill a role. The second is what makes one mechanism serve both
event-shaped and claim-shaped text, and it means the speech-act frames the
resources already carry do the claim work rather than needing a parallel
vocabulary.

Ten primitives tabled. Three requirements recorded that are easy to get wrong:
gradable terms must stay terms rather than being coerced to invented numbers,
kind-level claims must not flatten into universals, and the three uncertainty
numbers must stay separate.

One distinction clarified after Brian pushed back: ambiguity is handled and is
not a gap, since multiple hypotheses with explicit uncertainty cover it and
where a human cannot resolve it neither can anything else. Vagueness is
different and is a schema requirement rather than a representation limit.

Open questions gained proposition identity and the coherence-instrumentation
answer. Both connect to downstream graph-maintenance workflows that track
proposition identity, binary/n-ary composition, and failure-mode prevention
across repeated extraction runs; per-run gap detection exists in downstream
consumers while cross-run aggregation remains open.

## 2026-09-05 — Licensing checked; two resources removed from the architecture

The open licensing question is closed against primary sources. Two of the seven
resources turned out to be unredistributable, and both were load-bearing.

**SemLink has no license.** It was layer 3, the crosswalk the whole integration
depends on. Replaced by two licensed substitutes: PropBank's own rolelink
elements (CC BY-SA 4.0, 39,810 VerbNet and 11,314 FrameNet links) and VerbNet
3.4's inline mapping attributes (permissive, no copyleft, lower FrameNet
coverage). The architecture survives; layer 3 changes shape.

**NomBank has no license**, and its propositions are token offsets into the LDC
Treebank besides. Dropped. The nominal-predicate gap reverts to an open sourcing
question.

**The paid-product goal is now constrained rather than open.** PropBank's
ShareAlike and SUMO's GPL modules independently prevent a proprietary merged
artifact. The Goal section is corrected: the vocabulary is an open object and
the product is a separate layer above it, matching ADR-0040 decision 7.

**One claim in the previous version was too generous.** The PropBank-to-FrameNet
correspondence was described as "not verified against an established
cross-mapping." Inspecting the data shows every row carries
`mapping_source: llm:gemini/gemini-2.5-flash` with a confidence between 0.7 and
0.95. It is a model's guess with a score, and the plan now says so.

Also recorded: a new licensing section with the full table; the finding that
VerbNet's license ships with neither its tarball nor its repository; FrameNet's
grant being perpetual and irrevocable despite a dead host; two live residuals
(CC BY 3.0 to GPL compatibility, and whether ShareAlike reaches derived
mappings, which ADR-0040 declined to answer for SUMO); two unchecked corners
named rather than closed; and two owed fixes on the public `linguistic-core`
repo.

## 2026-09-05 — Re-derived after a long design session

Substantial rewrite, not an append. What changed:

**Goal restated.** The object is now framed as a semantic interlingua — an
intermediate representation converting arbitrary language into typed canonical
events, entities, roles and relations — with the historical resources as
scaffolding rather than the product. Its defining properties (fixed, formal,
human-authored, application-independent) are stated explicitly.

**New section: what richness actually buys.** Separates *fixed* from *rich* and
argues most claimed value is fixedness. Names the three things breadth
specifically buys plus multi-level representation as unique to the full stack.

**New section: use cases.** Five that need breadth, four that don't, and the
pattern that breadth earns out wherever the task is comparison across sources,
languages, time or schemes. Notes that framing detection is already Brian's F1
fixture rather than a new idea.

**New section: canonicalization is the hard part.** Records the Wikidata P-code
inventory — five approaches, 47% ceiling, abandoned February 2026 for a
vocabulary-fit rather than retrieval reason — plus the caution that several of
those documents are titled as successes their bodies do not support.

**Corrected: the exclusion of general-purpose knowledge graphs.** The prior
stated reason (broadens domain scope) is replaced by the measured one
(property-centric versus verb-centric mismatch), and the real counterexample is
recorded: nineteen CC0 Wikidata properties closed the state-relation gap. The
position becomes separation-and-crosswalk rather than exclusion.

**New section: what the symbolic side can and cannot check.** Records that type
constraints ran and failed to catch a village asserted as a citizen, because the
subject type was deliberately widened to avoid hard-failing correct candidates.

**New section: the neurosymbolic question.** Records both tests — positive past
~300 synthetic items, null at two real documents — as scale-dependent and
unresolved, and names the feedback loop as the design never built.

**Open questions expanded.** Added the merged-versus-federated fork raised by
Semantic Foundry's independent existence, with the reading that Brian's own
vision documents may already resolve it by layer; and "which use case first."
Retained the licensing and implementation-location questions unchanged.

## 2026-09-07 — Renamed to resolve a naming collision

`SEMANTIC_INTERLINGUA.md` renamed to `SEMANTIC_PREDICATE_VOCABULARY.md` (H1
retitled to match). An unrelated GitHub repository,
`brianmills-spec/semantic-interlingua`, a neurosymbolic world-model /
semantic-compiler project, was using the same name; it was renamed the same
day to `requirement-to-runtime-semantic-compiler`. This document was never
that project — it is the SUMO/PropBank/FrameNet predicate and relation
vocabulary described throughout this log — but the shared name made the two
easy to conflate, including in `~/code/vision/wiki` pages that cite this
document. No content changed beyond the title and a disambiguation note at
the top; `CLAUDE.md`, `README.md`, and this log's own self-reference were
updated to the new filename.

## 2026-09-04 — Initial synthesis

Repo created. `PLAN.md` established with: the goal (broadest/richest
standalone integration of pre-LLM linguistic research, valued as an object in
its own right, separate from any downstream consumer); the current state of
`linguistic-core` (SUMO 45/66 modules, PropBank/FrameNet at ID-join level
only); the checked gaps (unverified PropBank↔FrameNet correspondence, no
thematic-role backbone, no nominal-predicate coverage, no WordNet layer,
SUMO's own WordNet mapping not imported); the proposed five-layer
architecture (WordNet → VerbNet → SemLink → PropBank/FrameNet/NomBank →
SUMO); and three open questions (licensing checks still needed for
VerbNet/NomBank/SemLink/WordNet, no decision yet on where implementation
would land, and whether donors beyond these four are worth considering).