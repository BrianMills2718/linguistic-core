# ADR-0047: Three-Stage Pipeline Boundary, Linguistic Standards Alignment, and Open Failure Modes

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), `IMPLEMENTATION_PLAN_V06.md` (retired per [ADR-0049](0049-pure-vocabulary-pack-boundary.md)), [ADR-0042](0042-multi-event-decomposition-and-reification.md), [ADR-0043](0043-deterministic-graph-comparison.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0046](0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md), [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md)

## Context

Across [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md)–[ADR-0046](0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md) and the 20-document multi-topic evaluation ([evaluation/multitopic_20doc/REPORT.md](../../evaluation/multitopic_20doc/REPORT.md)), the full claim-processing stack has grown beyond single-sentence predicate routing into document preparation, claim extraction, entity/concept resolution, and cross-document comparison. Without an explicit stage boundary, there is a risk of either:

- re-running expensive LLM extraction whenever entity links or comparison rules improve, or
- inventing custom ad-hoc labels for uncertainty, hedges, time, and organizational change instead of borrowing established linguistic and semantic standards.

## Decision

### 1. Explicit Three-Stage Pipeline Boundary

Organize all current and future processing into three strictly separated stages:

1. **Stage 1 — Pre-Extraction (Document Preparation):**
   - Runs before LLM event extraction.
   - *Implemented:* `datasketch` MinHash LSH near-duplicate syndication detection, sentence splitting & local context windows (`select_local_context()`), and parenthetical acronym detection (`extract_explicit_acronyms()`).
   - *Planned optional preprocessors:* deterministic direct-quote span detection (`"..."` -> enclosing speaker) and optional off-the-shelf long-document coreference (`maverick-coref` or `BookNLP` for 3,000+ word reports and dialogue transcripts) feeding spans directly into `antecedent_text`.

2. **Stage 2 — Extraction (Immutable Per-Document Observations):**
   - Runs **once per document** to emit immutable source-grounded observations stored in SQLite (`documents`, `assertions`, `mentions`, `mention_properties`).
   - *Implemented:* `MultiEventExtractor` + `JevSumoRouter` over `linguistic_core@0.5.0` (`9,435` predicates + `138` persistent states), nested `relation_assertion` links, bundled `ScopeJudgmentV1` (`polarity`, `modality`, `aspect`), document-local antecedents, `ReferenceKind`, `QuantifierKind`, soft SUMO `type_hints`, and `dateparser` real-world time bounds (`valid_at`, `invalid_at`).
   - *Invariant:* Stage 2 records are append-only observations; downstream entity merges, supersessions, or updated comparison policies never require re-extracting previously ingested documents.

3. **Stage 3 — Post-Extraction Enrichment & Comparison (Revisable Over Time):**
   - Operates strictly over stored SQLite observations and can be re-run or enriched as new documents arrive or comparison rules improve.
   - *Implemented:* Reversible `EntityResolver` (`identity_decisions` with supersession, directed `entity_relations`, `concept_decisions`), 3-channel hybrid candidate generation (`entities_fts` BM25 + optional `sqlite-vec`/`fastembed` cosine KNN + event-first `propose_event_pairs()` role pairing), Jev adjudication, anti-bridge constrained clustering, frozen `ResolutionSnapshotV1`, and deterministic strict 7-way `compare_graphs()` (`match`, `polarity_contradiction`, `overlap_tension`, `temporal_change`, `modality_divergence`, `undecidable`, `distinct`, with `temporal_status` and `mapping_lossy` audit fields per [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md)).
   - *Fallback model preference:* For narrow post-extraction judgments on entity-matched assertions whose predicates lack a dictionary cross-link (for example, `lc.state:chief_executive_officer` vs. `lc:lead.02`), **prefer Jev** (already integrated, stronger on multi-choice context-sensitive judgments, ~`$0.00001`/pair) over adding local PyTorch NLI weights; keep local `ModernBERT-NLI` strictly as an optional offline bulk-volume alternative.

### 2. Standards Alignment (Adopt Established Formalisms, Do Not Invent Custom Taxonomies)

Where future Stage 2/3 fields are added, align with four established formalisms rather than custom labels:

- **Factuality, hedges, and embedding propagation — FactBank (Saurí & Pustejovsky):** separate **Polarity** (`positive`, `negative`, `underspecified`) from **Epistemic Certainty** (`certain`, `probable`, `possible`, `underspecified`), and apply explicit propagation rules for negative/epistemic embedding predicates (`deny.01`, `refute.01`, `reject.01`, `fail.01`, `allege.01`, `doubt.01`).
- **Proportional quantifiers — Generalized Quantifier Scale:** extend `QuantifierKind` along the standard monotonic scale (`none` -> `few` -> `some`/`exists` -> `most` -> `all`) with exact mechanical compatibility/contradiction rules.
- **Temporal uncertainty — ISO-TimeML:** represent missing or ambiguous dates explicitly (`VAGUE` / `temporal_status="unknown"`) instead of guessing from an absent `published_at`.
- **Organizational hierarchy & transitions — W3C ORG (`org:Organization`, `org:OrganizationalUnit`, `org:hasSubOrganization`, `org:Membership`, `org:ChangeEvent`) + Wikidata (`P749`/`P355`/`P1365`/`P1366`):** keep `linguistic-core` domain-general while adopting explicit **evolution chains** (`renamed`, `evolved`, `merged`, `split`, `discontinued`) and first-class **`uncertainties`** arrays (as proven in sibling W3C-ORG-aligned `orgchart` modeling) so rebrands (`Oculus VR -> Reality Labs`) and uncertain dates are preserved without forced identity merges.

## Unresolved Failure Modes & Open Questions (Tracked Explicitly)

The following six concrete gaps remain open after ADR-0046 and are intentionally tracked here until solved or explicitly deferred:

1. **Direct-quote speaker boundaries & double negation:** `"I"` inside direct quotations is not yet constrained to the enclosing reporting verb's speaker, and nested negative verbs (`"denied that he failed to..."`) do not yet run FactBank polarity propagation.
2. **Long-document coreference (3,000+ words):** single-window extraction achieved `33/34` (`97.1%`) on short Wikipedia excerpts, but multi-page documents and transcripts still require an optional Stage 1 `maverick-coref` / `BookNLP` preprocessor.
3. **State-to-predicate dictionary gaps & `broaderThan` specificity:** only `21 / 138` persistent state relations carry `related_predicate_ids` cross-links (so `lc.state:chief_executive_officer` vs. `lc:lead.02` returned `distinct` in the 20-doc run), and `compare_graphs()` skips all `broaderThan` links even on tiny specific frames (`Change_of_leadership`, `16` predicates: `unseat.01` vs. `oust.01`).
4. **Explicit location/domain scope grading:** `temporal_status` (`"confirmed_overlap" | "disjoint" | "unknown"`) is now implemented in [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md), but geographic/domain scope (`"sells X in Europe"` vs. `"does not sell X in the US"`) is not yet distinguished as `scope_difference`.
5. **Finer epistemic/proportional hedges & Stage 1 buried entities:** proportional hedges (`some`, `most`, `few`, `partially`) and epistemic markers (`allegedly`, `unverified`) are not yet modeled via FactBank/Generalized Quantifiers, and entities embedded inside longer modifier phrases (`Oculus VR` inside `"formerly Facebook Reality Labs and Oculus VR"`) can be skipped by Stage 1.
6. **Part-vs-whole tensions & organizational evolution chains at comparison time:** `EntityResolver` stores `lc.state:part_of` to block false merges, but `compare_graphs()` does not yet surface part-vs-whole tensions (`"AARO hid records"` vs. `"DoD did not hide records"`), and `EntityResolver` does not yet store typed `renamed`/`merged`/`split` evolution chains.

## Settled Policy, Tradeoff Guardrails & Implementation Sequence

One settled temporal policy rule and four failure-mode couplings directly affect design order (fixing one naively can worsen another), so the following five guardrails and four-step sequence are settled before further code changes:

### Settled Policy & Coupled Failure-Mode Guardrails
1. **Undated conflicting claims (implemented in [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md)):** Keep undated opposite-polarity pairs in `polarity_contradiction` rather than dropping or hiding them, and attach an explicit `temporal_status: "confirmed_overlap" | "disjoint" | "unknown"` field so strict callers can filter to confirmed same-time conflicts without losing real disputes in undated prose.
2. **Predicate recall vs. false-match noise:** Allow `broaderThan` links only on small, specific frames (`fanout <= 20`, unlocking `Change_of_leadership` `16` predicates: `unseat.01` <-> `oust.01` while still blocking `Text_creation` `26` and `Cause_change_of_position_on_a_scale` `45`), require domain-scope equivalence when expanding `related_predicate_ids` across the remaining `117` state relations (verified against the 66-pair and 20-doc benchmarks), and gate any Stage 3 Jev fallback on `>= 2` matched resolved entities.
3. **Long-document coreference vs. quote-speaker corruption:** Deterministic direct-quote speaker guardrails (`"I"`/`"me"`/`"my"` inside quotes restricted to the enclosing speaker) **must** land before integrating an optional `maverick-coref` / `BookNLP` preprocessor.
4. **`part_of` tensions vs. strict contradiction precision:** Surface `part_of` conflicts only in a separate `part_whole_tension` bucket, never promoted into strict `polarity_contradiction`.
5. **Richer semantics vs. decomposer prompt overload:** Do not pile FactBank certainty, finer hedges, location scope, and quote attribution onto `MultiEventExtractor`'s single JSON decomposer prompt (inside Pipeline Stage 2). Keep quote/location/double-negation/evolution rules deterministic in Python (Stages 1 and 3) and bundle FactBank epistemic certainty into Jev's existing Call 1 (Stage 2, zero extra API calls).

### Agreed Four-Step Implementation Order
1. **Step 1 — Remaining deterministic Stage 1/3 guardrails (zero decomposer prompt bloat, zero new dependencies; `temporal_status` already landed in [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md)):** location-scope `scope_difference`, direct-quote speaker guardrails + FactBank negative-embedding propagation (`deny.01`/`reject.01`/`fail.01`), `broaderThan` specificity threshold (`fanout <= 20`), separate `part_whole_tension`, and W3C-ORG-aligned `evolution_chain` transitions (`renamed`/`merged`/`split`/`evolved`) in `EntityResolver`.
2. **Step 2 — Verified dictionary cross-link pass:** Expand `related_predicate_ids` across the remaining `117` state relations via Jev (closing gaps like `lc.state:chief_executive_officer` <-> `lc:lead.02`), verifying `0` added false positives on the 66-pair and 20-doc benchmarks.
3. **Step 3 — Stage 2 Jev FactBank certainty + Generalized Quantifier scale:** Bundle FactBank epistemic certainty (`certain`/`probable`/`possible`/`underspecified`) into Jev Call 1 and extend deterministic quantifier rules (`none`/`few`/`some`/`most`/`all`) in `graph_compare.py`.
4. **Step 4 — Optional Stage 1 long-document preprocessor (`maverick-coref` / `BookNLP`):** Add only after Step 1 quote guardrails are active, verified on 3,000+ word reports and dialogue transcripts.

## Consequences

- Architectural intent, stage boundaries, external standards alignment, and known open failure modes are recorded in version control rather than living only in chat history.
- Future work can tackle each open item cleanly inside its proper stage (Stage 1 pre-extraction, Stage 2 pack/extractor schema, or Stage 3 SQLite enrichment) without destabilizing earlier stages.
