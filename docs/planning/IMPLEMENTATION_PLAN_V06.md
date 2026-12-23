# Implementation Plan (`v0.6` Roadmap): Copy-Pasteable Work Packets

This document turns the architecture decisions in [ADR-0047](../adr/0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md) and [ADR-0048](../adr/0048-logical-eligibility-explicit-abstention-and-event-identity.md) into **seven small, independent, 1-PR work packets** across Stages 1, 2, and 3. Each packet is written so any coding agent can execute it safely without guessing file locations, schemas, edge cases, or acceptance tests.

---

## Mandatory Rules for Every Executing Agent (Read Before Editing)

1. **One packet = one feature branch = one PR.** Never combine unrelated packets in a single PR.
2. **Native Windows test command:** Always run tests with:
   ```powershell
   uv run python -m pytest -q
   ```
   Do **not** run `.venv\Scripts\pytest.exe` directly (Windows Application Control blocks unsigned venv launcher `.exe` shims).
3. **Strict Pydantic backward compatibility:** Models in `src/linguistic_core/` use `ConfigDict(extra="forbid", frozen=True)`. Every new field added to an existing model (`AssertionComparisonV1`, `GraphComparisonV1`, `ScopeJudgmentV1`, `ResolutionSnapshotV1`, `ExtractedAssertionV1`) **must** have a safe default so existing callers and serialized JSON continue to validate cleanly.
4. **Hard architectural invariants (never violate):**
   - **Never overload `MultiEventExtractor`'s JSON decomposer prompt** (inside Pipeline Stage 2) with FactBank certainty, quote-boundary logic, location-scope logic, or organizational transitions. Keep deterministic rules in Python (Stages 1 & 3) and bundle FactBank certainty into Jev's existing Call 1 (`JevSumoRouter`).
   - **Never auto-merge entities on vector similarity alone** (`EntityResolver` candidate generation only proposes pairs).
   - **Never promote `overlap`, `part_of`, or non-actual modality into strict `polarity_contradiction`.**
   - **Never mutate published pack files in `ontology_packs/linguistic_core/0.1.0`–`0.5.0`** (historical packs are SHA-256-locked and immutable; pack changes require a new version directory + `manifest.yaml`).
   - **Never commit secrets, API keys, local machine paths (`C:\Users\...`, `/home/...`), or real personal names** in synthetic tests or docs (use neutral placeholders: `Alice`, `Bob`, `Alex Morgan`, `Sam Rivera`, `Acme`, `Beta`).
5. **Standard finish gate for every packet:**
   - Targeted new tests pass (`uv run python -m pytest <test_file> -v`).
   - Full test suite passes (`uv run python -m pytest -q`; current baseline on `main`: `215 passed, 8 skipped`).
   - Update relevant docs/ADRs (`docs/index.md`, `docs/USAGE_AND_API.md`, `docs/adr/0047-*.md`, `docs/design/DESIGN_LOG.md`, `README.md` test count).
   - Run an independent Publish Checker check (zero secrets, zero local paths, zero PII, zero broken relative markdown links, exact numerical parity) before pushing and opening the PR.

---

## Packet Dependency Order

```mermaid
flowchart LR
    P1["Packet 1: Quote guardrails + FactBank double-negation"] --> P7["Packet 7: Optional long-doc coref adapter"]
    P2["Packet 2: Location scope + specific broaderThan"] --> P6["Packet 6: Blind single-variable benchmark"]
    P3["Packet 3: part_whole_tension + evolution_chain"] --> P6
    P1 --> P6
    P4["Packet 4: Expand state-to-verb cross-links (0.5.1 pack)"] --> P6
    P5["Packet 5: Jev Call-1 certainty + Generalized Quantifiers"] --> P6
```

Packets **1, 2, and 3** are pure Python (zero LLM spend, zero new dependencies) and can be executed in any order. **Packet 7 MUST wait for Packet 1** so quote-speaker guardrails exist before long-document coreference runs.

---

## Packet 1 — Direct-Quote Speaker Guardrails & FactBank Negative-Embedding Propagation

- **Stage:** Stage 1 (Pre-Extraction) + Stage 3 (Comparison)
- **External dependencies:** None (pure Python) | **LLM API spend:** `$0`
- **Goal:** Prevent first-person pronouns inside direct quotes (`"I saw the craft," Alex Morgan said`) from binding to the wrong person, and propagate FactBank negative-embedding predicates (`deny.01`, `refute.01`, `reject.01`, `disprove.01`, `fail.01`, `naysay.01`) onto nested child assertions without double-negating.

### Files to Create / Edit
1. **Create `src/linguistic_core/quote_spans.py`:**
   - `QuoteSpanV1(start: int, end: int, text: str, speaker_hint: str | None = None)`
   - `find_quote_spans(passage_text: str) -> tuple[QuoteSpanV1, ...]`: detect straight (`"..."`) and curly (`“...”`) quotation spans deterministically.
   - `is_inside_quote(passage_text: str, span_text: str) -> QuoteSpanV1 | None`: locate whether `span_text` occurs inside a detected quote span.
2. **Edit `src/linguistic_core/multi_event_extractor.py`:**
   - Extend `_sanitize_local_antecedent(passage_text: str, surface_text: str, raw_antecedent: Any, *, enclosing_speaker: str | None = None) -> str | None` (keep `enclosing_speaker=None` default so existing callers stay compatible!).
   - Rule: if `surface_text.strip().lower() in {"i", "me", "my", "mine", "myself", "we", "us", "our"}` and `is_inside_quote(passage_text, ...)` is true:
     - If `enclosing_speaker` is provided, allow `raw_antecedent` **only** if it matches `enclosing_speaker` (whole-token containment) — otherwise return `enclosing_speaker` if `enclosing_speaker` appears verbatim in `passage_text`, or `None`.
     - If `enclosing_speaker` is `None` and the proposed `raw_antecedent` does not appear adjacent to the quote (outside a reporting clause), return `None` rather than guessing an unrelated person.
3. **Edit `src/linguistic_core/graph_compare.py`:**
   - Define `_NEGATIVE_EMBEDDING_PREDICATES = frozenset({"lc:deny.01", "lc:refute.01", "lc:reject.01", "lc:disprove.01", "lc:fail.01", "lc:naysay.01"})`.
   - Add helper `_effective_embedded_polarity(assertion: ExtractedAssertionV1, by_id: dict[str, ExtractedAssertionV1] | None) -> Literal["affirmed", "negated"]`:
     - Start from `_effective_polarity(assertion)`.
     - Walk parent assertions in `by_id` that point to `assertion.assertion_id` via `filler_kind == "relation_assertion"`.
     - If an affirmed parent in `_NEGATIVE_EMBEDDING_PREDICATES` embeds an already-negated child (double negative, e.g., `"The agency denied that Alice failed to report..."` where parent=`deny.01` affirmed, child=`report.01` negated via `fail.01`), flip cleanly without double-inverting single negations (`"Acme denied acquiring Beta"` where Stage 2 already marked `acquire.01` negated must stay `negated` — only flip when **two** distinct negative operators chain: parent in `_NEGATIVE_EMBEDDING_PREDICATES` -> intermediate child in `_NEGATIVE_EMBEDDING_PREDICATES` -> inner event!).
4. **Create `tests/packs/test_quote_and_negation.py`.**

### Explicitly DO NOT Touch
- Do **not** modify `_DECOMPOSER_SYSTEM_PROMPT` in `multi_event_extractor.py`.
- Do **not** modify `ontology_packs/` or `entity_resolver.py`.

### Required Acceptance Tests (`tests/packs/test_quote_and_negation.py`)
1. `find_quote_spans()` extracts both `"I saw the craft," Alex Morgan said.` and curly quotes cleanly.
2. `_sanitize_local_antecedent()` rejects binding `"I"` inside `"I saw the craft," Alex Morgan said. Bob disagreed.` to `"Bob"` when `enclosing_speaker="Alex Morgan"`, and accepts `"Alex Morgan"`.
3. `_sanitize_local_antecedent()` returns `None` for `"I"` inside an unattributed quote when no speaker is known.
4. Single negation (`"Acme denied that it acquired Beta"`: outer `lc:deny.01` affirmed -> inner `lc:acquire.01` negated) stays `negated` and strictly contradicts `"Acme acquired Beta"` (`affirmed`).
5. Chained double negation (`"The Pentagon denied that Alice failed to report the incident"`: `lc:deny.01` -> `lc:fail.01` -> `lc:report.01`) resolves effective polarity of `lc:report.01` to `affirmed` (matching `"Alice reported the incident"` and contradicting `"Alice did not report the incident"`).

---

## Packet 2 — Location/Domain Scope (`scope_difference`) & Specific `broaderThan` Threshold

- **Stage:** Stage 3 (Comparison)
- **External dependencies:** None (pure Python) | **LLM API spend:** `$0`
- **Goal:** Stop geographically/domain-scoped claims (`"Acme sells Widget X in Europe"` vs. `"Acme does not sell Widget X in the US"`) from falsely reporting `polarity_contradiction`, and allow tiny specific FrameNet `broaderThan` links (`Change_of_leadership`, `16` predicates: `lc:unseat.01` <-> `lc:oust.01`) without letting broader frames (`Text_creation`: `26`, `Cause_change_of_position_on_a_scale`: `45`) leak in.

### Files to Edit
1. **Edit `src/linguistic_core/graph_compare.py`:**
   - Add `"scope_difference"` to `ComparisonRelation`, `location_scope_status: Literal["confirmed_overlap", "disjoint", "unknown"] = "unknown"` to `AssertionComparisonV1`, and `scope_differences: tuple[AssertionComparisonV1, ...] = ()` to `GraphComparisonV1`.
   - Extract location/domain modifiers from `UnmappedModifierV1` (`role_hint` containing any of `{"location", "loc", "place", "where", "argm-loc", "country", "region", "jurisdiction"}`) and normalize via `_content_tokens()`.
   - When BOTH assertions carry explicit non-empty location modifiers and their normalized token sets are completely disjoint (and not linked `same` in `resolution`): return `relation="scope_difference"`, `location_scope_status="disjoint"` (before checking polarity contradiction!).
   - Add optional parameter `max_broader_fanout: int | None = 20` to `_frame_role_maps_for_predicate()`, `compare_assertions()`, `compare_graphs()`, and `propose_event_pairs()`:
     - When `include_broader_links=False` and `link.relation == "broaderThan"`, allow the link **only** if `max_broader_fanout is not None` AND `lc.frame_predicate_count(link.target_id, include_subframes=True, include_perspectives=include_perspectives) <= max_broader_fanout`.
     - **Verified pack fanouts (do not exceed `20`!):**
       - `Change_of_leadership` (`lc:unseat.01` <-> `lc:oust.01`): `16` predicates -> **allowed** (`16 <= 20`).
       - `Text_creation` (`lc:microblog.01`): `26` predicates -> **blocked** (`26 > 20`).
       - `Cause_change_of_position_on_a_scale` (`lc:abate.01` vs. `lc:add.02`): `45` predicates -> **blocked** (`45 > 20`).
2. **Edit `tests/packs/test_semantic_correctness_adversarial.py`:** add adversarial tests for both features.

### Explicitly DO NOT Touch
- Do **not** change `LinguisticCoreV2.roll_up()` default (`include_broader_links=False`) in `v2_query.py`.
- Do **not** modify `ontology_packs/`.

### Required Acceptance Tests
1. `"Acme sells Widget X in Europe"` (affirmed, modifier `location="in Europe"`) vs. `"Acme does not sell Widget X in the US"` (negated, modifier `location="in the US"`) -> `relation == "scope_difference"`, `location_scope_status == "disjoint"`, `0` `polarity_contradictions`.
2. `"Acme sells Widget X in Europe"` vs. `"Acme does not sell Widget X in Europe"` -> strict `polarity_contradiction`, `location_scope_status == "confirmed_overlap"`.
3. `"Acme sells Widget X"` (no location) vs. `"Acme does not sell Widget X in the US"` -> strict `polarity_contradiction`, `location_scope_status == "unknown"`.
4. `lc:unseat.01` (`"removal"`, `Sam Rivera`) vs. `lc:oust.01` (`"ousted"`, `Sam Rivera`) -> `relation == "match"` via `shared_framenet:Change_of_leadership`.
5. Regression check: `lc:abate.01` vs. `lc:add.02` stays `distinct` (default `max_broader_fanout=20`), and `lc:microblog.01` stays excluded from `Text_creation` (`26 > 20`).

---

## Packet 3 — Separate `part_whole_tension` & W3C-ORG Organizational `evolution_chain`

- **Stage:** Stage 3 (Post-Extraction Enrichment & Comparison)
- **External dependencies:** None (pure Python + SQLite) | **LLM API spend:** `$0`
- **Goal:** Store W3C-ORG organizational transitions (`renamed`, `evolved`, `merged`, `split`, `discontinued`, e.g., `Oculus VR -> Reality Labs`) cleanly inside `EntityResolver`, and surface part-vs-whole disputes (`"AARO hid records"` vs. `"DoD did not hide records"`) in a dedicated `part_whole_tension` bucket without ever promoting them to strict `polarity_contradiction`.

### Files to Edit
1. **Edit `src/linguistic_core/entity_resolver.py`:**
   - Add `TransitionType = Literal["renamed", "evolved", "merged", "split", "discontinued"]`.
   - Add frozen model `EntityTransitionV1(predecessor_key: str, successor_key: str, transition_type: TransitionType, effective_at: str | None = None, doc_id: str = "", evidence: str = "")`.
   - Add SQLite table `entity_transitions` in `_init_schema()` (auto-created on existing DBs via `CREATE TABLE IF NOT EXISTS`).
   - Add `EntityResolver.record_entity_transition(predecessor_text, successor_text, transition_type, *, effective_at=None, doc_id="", evidence="") -> None`.
   - Add `entity_transitions: tuple[EntityTransitionV1, ...] = ()` and helper `get_evolution_chain(text: str) -> tuple[EntityTransitionV1, ...]` to `ResolutionSnapshotV1`.
   - **Rule:** `"renamed"` and `"evolved"` transitions link predecessor/successor in `get_evolution_chain()` while keeping `"merged"` and `"split"` entities **separate** in identity clustering (never auto-merging split or merged organizations!).
2. **Edit `src/linguistic_core/graph_compare.py`:**
   - Add `"part_whole_tension"` to `ComparisonRelation` and `part_whole_tensions: tuple[AssertionComparisonV1, ...] = ()` to `GraphComparisonV1`.
   - In `_classify_filler_match()`: if `ea != eb` (distinct clusters) AND `resolution.is_related(eff_a, eff_b, relation_id="lc.state:part_of", doc_a=doc_a_id, doc_b=doc_b_id)` is `True`: return `(True, "part_of")` ONLY as a typed relation.
   - In `compare_assertions()` (when `a_actual and b_actual` and `pol_a != pol_b`): if any aligned role has `match_relation == "part_of"`, return **`part_whole_tension`** (NEVER `polarity_contradiction` and NEVER `match`!). When `pol_a == pol_b` and any aligned role has `match_relation == "part_of"`, return **`distinct`** (so `"WhatsApp launched a business app"` and `"Meta launched a business app"` do not falsely merge into a strict `match`!).
3. **Edit `src/linguistic_core/__init__.py`:** export `EntityTransitionV1`.
4. **Edit `tests/packs/test_entity_resolver.py`:** add offline unit tests.

### Explicitly DO NOT Touch
- Never promote `part_of` into `polarity_contradiction` or `match`.
- Never merge `"split"` or `"merged"` organizations into a single `ent_XXXX` cluster.

### Required Acceptance Tests
1. `AARO` `lc.state:part_of` `Department of Defense` + `"AARO hid records"` (affirmed) vs. `"Department of Defense did not hide records"` (negated) -> `relation == "part_whole_tension"`, `0` `polarity_contradictions`, `1` in `cmp.part_whole_tensions`.
2. `"WhatsApp launched a business app"` (affirmed) vs. `"Meta Platforms launched a business app"` (affirmed, `WhatsApp part_of Meta Platforms`) -> `relation == "distinct"`, `0` `matches`.
3. `record_entity_transition("Oculus VR", "Facebook Reality Labs", "renamed", effective_at="2020-08")` + `record_entity_transition("Facebook Reality Labs", "Reality Labs", "renamed", effective_at="2021-10")` -> `snap.get_evolution_chain("Reality Labs")` returns the ordered 2-step chain, and persists across SQLite reopen.
4. `record_entity_transition("ParentCorp", "SpinOffA", "split")` keeps `ParentCorp` and `SpinOffA` as distinct entity IDs.

---

## Packet 4 — Expand State-to-Predicate Cross-Links (`0.5.1` Pack)

- **Stage:** Stage 2 (Vocabulary Pack)
- **External dependencies:** OpenRouter Jev API key (`OPENROUTER_API_KEY`) | **Estimated spend:** `< $0.10`
- **Goal:** Expand domain-scoped `related_predicate_ids` across the remaining `117` unlinked persistent states in `state_relations.jsonl` (closing gaps like `lc.state:chief_executive_officer` <-> `lc:lead.02`), publishing a new immutable `ontology_packs/linguistic_core/0.5.1/` pack (leaving `0.5.0` untouched!).

### Files to Create / Edit
1. **Audit `scripts/build_state_predicate_links.py`:** widen candidate generation beyond strict stem matches (e.g., include FrameNet frames matching the state's label/description so `chief_executive_officer` surfaces `Leadership` verbs `lc:lead.02`, `lc:head.01`, `lc:chair.01`) while keeping the strict domain-scope equivalence prompt (rejecting narrow mismatches like `head.01` != `head_of_government` and `own.01` != `parent_organization`).
2. **Build `ontology_packs/linguistic_core/0.5.1/`:** emit all 5 JSONL files + SHA-256 `manifest.yaml` via `export_v2_pack()` (which now enforces role uniqueness per ADR-0048!). Keep `0.5.0/` byte-for-byte unchanged.
3. **Update `src/linguistic_core/packaged_assets.py` / `v2_query.py`:** point `load_default()` to `0.5.1`.
4. **Update `tests/packs/test_v2_query.py`:** verify `0.5.1` SHA-256 hashes, ADR-0040 SUMO allowlist, and new cross-links.

### Required Acceptance Tests
1. `lc.find_state_relations_for_predicate("lc:lead.02")` includes `lc.state:chief_executive_officer` (or vice versa in `related_predicate_ids`).
2. Negative guardrails hold: `lc.state:head_of_government` does **not** link to general `lc:head.01`, and `lc.state:parent_organization` does **not** link to general `lc:own.01`.
3. Re-running `scripts/eval_multitopic_20doc.py --cache-graphs ...` shows `sam_altman` (`lc.state:chief_executive_officer`) <-> `altman_removal` (`lc:lead.02`) now connects cleanly with **0** new false positives across all 4 topics.
4. `ontology_packs/linguistic_core/0.5.0/` has zero git diff (`git diff ontology_packs/linguistic_core/0.5.0/` is empty).

---

## Packet 5 — FactBank Epistemic Certainty (Jev Call 1) & Generalized Quantifier Scale

- **Stage:** Stage 2 (Jev Call 1) + Stage 3 (Comparison)
- **External dependencies:** None (pure Python + existing Jev client) | **LLM API spend:** `$0` for offline tests; `< $0.05` for live verification
- **Goal:** Add FactBank epistemic certainty (`certain`, `probable`, `possible`, `underspecified`) to Jev's existing bundled Call 1 (zero extra API calls, zero Stage 1 prompt bloat) and extend `QuantifierKind` to the Generalized Quantifier scale (`none`, `few`, `some`, `exists`, `most`, `all`, `unknown`).

### Files to Edit
1. **Edit `src/linguistic_core/jev_sumo_router.py`:**
   - Add `certainty: Literal["certain", "probable", "possible", "underspecified"] = "certain"` and `certainty_prob: float = 1.0` to `ScopeJudgmentV1`.
   - Add a 5th parallel question (`certainty`) to Call 1's existing `choose_many()` call with FactBank criteria (`CERTAIN`: stated as fact; `PROBABLE`: likely/probably/most likely; `POSSIBLE`: might/may/allegedly/unverified; `UNDERSPECIFIED`: non-assertive or ambiguous).
2. **Edit `src/linguistic_core/multi_event_extractor.py`:**
   - Extend `QuantifierKind = Literal["exists", "some", "few", "most", "all", "none", "unknown"]` and `_VALID_QUANTIFIERS`.
3. **Edit `src/linguistic_core/graph_compare.py`:**
   - Treat `certainty in ("possible", "probable", "underspecified")` as non-certain for strict factual contradiction (a `"certain"` affirmed claim vs. a `"possible"` negated claim -> `modality_divergence`, NOT strict `polarity_contradiction`).
   - Add deterministic Generalized Quantifier comparison helper `_compare_quantifiers(qa, qb, pol_a, pol_b)`:
     - `none` vs. `some`/`exists`/`most`/`all` (same predicate & aligned roles) -> strict `polarity_contradiction`.
     - `all` vs. `few` (both affirmed) -> `overlap_tension` / quantifier tension.
     - `some` vs. `most` (both affirmed) -> compatible (`overlap_tension` or `match` with quantifier note, never `polarity_contradiction`).
4. **Update `tests/packs/test_jev_sumo_router.py` & `tests/packs/test_semantic_correctness_adversarial.py`.**

### Required Acceptance Tests
1. Offline `ScopeJudgmentV1()` backward-compatibility test (default `certainty="certain"`).
2. `"Officials allegedly hid records"` (`certainty="possible"`, affirmed) vs. `"Officials did not hide records"` (`certainty="certain"`, negated) -> `modality_divergence`, NOT strict `polarity_contradiction`.
3. `"All officials hid records"` vs. `"No officials hid records"` -> strict `polarity_contradiction`.
4. `"Some officials hid records"` vs. `"Most officials hid records"` -> compatible (NOT `polarity_contradiction`).
5. `"Some officials hid records"` vs. `"No officials hid records"` -> strict `polarity_contradiction`.

---

## Packet 6 — Blind Single-Variable Benchmark (Stage-by-Stage Error Attribution)

- **Stage:** Evaluation (all 3 stages)
- **External dependencies:** OpenRouter API key for live run | **Estimated spend:** `$0.50`–`$1.50` for 200–400 pairs (confirm with user before running > 500 pairs)
- **Goal:** Replace reliance on small diagnostic samples with a blind, single-variable evaluation suite (per the external review's P1 recommendation) that separately measures errors introduced by **routing**, **extraction**, **resolution**, and **comparison** with exact two-sided 95% binomial confidence intervals.

### Files to Create
1. **`evaluation/blind_minimal_pairs/dataset.jsonl`:** 200+ balanced minimal pairs (expandable to 1,000) across 9 single-variable slices:
   - `subject_flip`, `object_flip`, `role_swap`, `time_window`, `location_scope`, `negation_and_double_negation`, `modality_and_certainty`, `attribution_and_quotes`, `quantifier_and_concept`.
   - Each row carries `pair_id`, `slice`, `text_a`, `text_b`, `expected_relation`, `expected_entities_match`, and `notes`.
2. **`scripts/eval_blind_minimal_pairs.py`:**
   - Runs **two arms** so comparison errors and upstream extraction/routing errors are measured separately:
     - **Arm 1 (Gold-structured offline comparison, `$0`):** tests `compare_graphs()` directly on curated structured pairs.
     - **Arm 2 (End-to-end live pipeline):** runs `MultiEventExtractor` + `EntityResolver` + `compare_graphs()` on raw text, decomposing every failure into `routing_error`, `extraction_error`, `resolution_error`, or `comparison_error`.
   - Computes exact Clopper–Pearson 95% confidence intervals (via `scipy.stats.beta.ppf`, already installed) per metric and per slice.
3. **`evaluation/blind_minimal_pairs/{REPORT.md,summary.json}`:** retained report linked from `docs/EVALUATION_SUMMARY.md`.

### Required Acceptance Criteria
1. Arm 1 (deterministic comparison on gold pairs) achieves **100%** accuracy with **0** false-positive `polarity_contradiction`s.
2. Arm 2 reports exact per-stage error counts and 95% confidence intervals (never overstating small-sample precision).

---

## Packet 7 — Optional Long-Document Coreference Preprocessor (`linguistic-core[longdoc]`)

- **Stage:** Stage 1 (Optional Pre-Extraction Extra)
- **Prerequisite:** **Packet 1 MUST be merged first** (direct-quote guardrails must protect `"I"`/`"me"`/`"my"` before long-document coreference runs).
- **External dependencies:** Optional `[project.optional-dependencies].longdoc` (`maverick-coref` or `booknlp`) — **never** added to core dependencies!
- **Goal:** Allow callers processing 3,000+ word reports, transcripts, or books to plug in an off-the-shelf coreference engine whose resolved spans flow cleanly into `MultiEventExtractor`'s existing `antecedent_text` slot (still filtered by `_sanitize_local_antecedent()` and Packet 1's quote-speaker guardrail!).

### Files to Create / Edit
1. **Create `src/linguistic_core/pre_extraction.py`:**
   - Define `CorefPreprocessor = Callable[[str], dict[str, str]]` (or span-keyed `dict[tuple[int, int], str]`) protocol.
   - Provide optional lazy adapter `MaverickCorefAdapter` raising a clear `ImportError("Install linguistic-core[longdoc]")` if `maverick-coref` is not installed.
2. **Edit `src/linguistic_core/multi_event_extractor.py`:**
   - Add optional `precomputed_antecedents: dict[str, str] | None = None` to `MultiEventExtractor.extract()`, falling back to Stage 1's local antecedent when absent and always running `_sanitize_local_antecedent()` (including Packet 1's quote-speaker check!) on every candidate antecedent.
3. **Edit `pyproject.toml`:** add optional `longdoc` extra.
4. **Create `tests/packs/test_pre_extraction.py`:** test with a deterministic offline stub `CorefPreprocessor` (zero PyTorch download required in CI!) verifying long multi-paragraph coreference injection, quote-speaker guardrail precedence, and graceful `ImportError` when `[longdoc]` is absent.
