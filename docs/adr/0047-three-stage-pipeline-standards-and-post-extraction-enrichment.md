# ADR-0047: Three-Stage Pipeline Boundary, Linguistic Standards Alignment, and Open Failure Modes

- **Status:** Accepted (Architecture & Roadmap)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0042](0042-multi-event-decomposition-and-reification.md), [ADR-0043](0043-deterministic-graph-comparison.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0046](0046-hybrid-sqlite-vec-and-event-first-candidate-generation.md)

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
   - *Implemented:* Reversible `EntityResolver` (`identity_decisions` with supersession, directed `entity_relations`, `concept_decisions`), 3-channel hybrid candidate generation (`entities_fts` BM25 + optional `sqlite-vec`/`fastembed` cosine KNN + event-first role pairing), Jev adjudication, anti-bridge constrained clustering, frozen `ResolutionSnapshotV1`, and deterministic graded `compare_graphs()` (`match`, `polarity_contradiction`, `overlap_tension`, `temporal_change`, `modality_divergence`, `distinct`).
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
3. **State-to-predicate dictionary gaps & `broaderThan` specificity:** only `21 / 138` persistent state relations carry `related_predicate_ids` cross-links (so `lc.state:chief_executive_officer` vs. `lc:lead.02` returned `distinct` in the 20-doc run), and `compare_graphs()` skips all `broaderThan` links even on tiny specific frames (`Change_of_leadership`, `16` verbs: `unseat.01` vs. `oust.01`).
4. **Explicit temporal/location uncertainty grading:** when one or both claims lack a date or location (`"Jane is CEO"` vs. `"Jane is not CEO"` with no dates; `"sells X in Europe"` vs. `"does not sell X in the US"`), `compare_graphs()` does not yet distinguish `unanchored_conflict` (`temporal_status="unknown"`) or `scope_difference` from a verified same-time/same-scope `polarity_contradiction`.
5. **Finer epistemic/proportional hedges & Stage 1 buried entities:** proportional hedges (`some`, `most`, `few`, `partially`) and epistemic markers (`allegedly`, `unverified`) are not yet modeled via FactBank/Generalized Quantifiers, and entities embedded inside longer modifier phrases (`Oculus VR` inside `"formerly Facebook Reality Labs and Oculus VR"`) can be skipped by Stage 1.
6. **Part-vs-whole tensions & organizational evolution chains at comparison time:** `EntityResolver` stores `lc.state:part_of` to block false merges, but `compare_graphs()` does not yet surface part-vs-whole tensions (`"AARO hid records"` vs. `"DoD did not hide records"`), and `EntityResolver` does not yet store typed `renamed`/`merged`/`split` evolution chains.

## Consequences

- Architectural intent, stage boundaries, external standards alignment, and known open failure modes are recorded in version control rather than living only in chat history.
- Future work can tackle each open item cleanly inside its proper stage (Stage 1 pre-extraction, Stage 2 pack/extractor schema, or Stage 3 SQLite enrichment) without destabilizing earlier stages.
