# ADR-0048: Strict Logical Eligibility, Explicit Abstention, Mapping Loss Propagation, and Event Identity

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0043](0043-deterministic-graph-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0047](0047-three-stage-pipeline-standards-and-post-extraction-enrichment.md)

## Context

An independent cold review of `linguistic-core` (`main` at `3ad9038`) reproduced a concrete P0 logical defect in `src/linguistic_core/graph_compare.py`:

- Comparing `"Alice is awake"` (`subject=Alice`, `object=awake`, `affirmed`) against `"Bob is not awake"` (`subject=Bob`, `object=awake`, `negated`) produced `participant_overlap = 0.5` (`awake` matched, `Alice != Bob` disagreed). Because `compare_assertions()` inspected only matched roles (`r.filler_match == True`) and ignored disagreed roles (`Alice != Bob`), it falsely reported **`polarity_contradiction`**.
- Three related semantic gaps sat beside that defect:
  1. **Similarity conflated with logical verdict:** `compare_graphs()` defaulted `require_participant_overlap=False`, and the same function served both pre-resolution candidate retrieval and logical contradiction detection.
  2. **Missing abstention & silent roll-up loss:** `compare_assertions()` had no `undecidable` verdict for unresolved pronouns (`"He is awake"` vs. `"Alice is not awake"`), empty-argument assertions, or lossy FrameNet roll-ups (`buy.01 -> Getting` dropping a bound `price_paid="$50M"`).
  3. **Modality & same-polarity temporal identity:** Opposite polarity on non-actual modalities (`"Alice acquired Acme"` vs. `"Alice might not acquire Acme"`, or `"might acquire"` vs. `"might not acquire"`) was checked before modality, and same-polarity assertions across disjoint years (`"Alice acquired Acme in 2020"` vs. `"Alice acquired Acme in 2025"`) returned `match` as if they were the same historical occurrence.
  4. **Open Issue #33 & compiler validation:** Legacy v1 packs (`0.2.0`/`0.3.0`) had 13 duplicated `(predicate_id, role_id)` edges (`lc:be_copula` lost its subject). While v2 `0.5.0` resolved all 13 via `24,353` unique predicate-local role definitions (and `lc:down.03`'s single upstream PropBank 3.4 dual `ARG4` preserves distinct `axis` and `anchor` local IDs), `export_v2_pack()` did not yet enforce uniqueness at compile time.

## Decision

### 1. Formalize Four Distinct Identity Layers

Keep four semantic identities explicitly separate across storage, resolution, and comparison:

1. **Entity identity:** Real-world individual or organization (`Alice`, `Acme`), resolved reversibly in `EntityResolver`.
2. **Proposition:** Predicate + bound argument roles (`Acquire(agent=Alice, theme=Acme)`), independent of polarity, modality, time, or speaker.
3. **Event instance:** Proposition + real-world validity interval (`Acquire(Alice, Acme, 2020)` vs. `Acquire(Alice, Acme, 2025)`). Disjoint intervals indicate distinct historical occurrences (`temporal_change`), never a strict `match` or `polarity_contradiction`.
4. **Assertion / speech act:** Attributed claim with modality and polarity (`"Bob claimed Alice acquired Acme"`). Outer reporting assertions (`lc:claim.01`) are logically distinct from their embedded propositions (`lc:acquire.01`) and compare outer-to-outer / inner-to-inner with speaker identity preserved (`"Alice said..."` != `"Bob proposed..."`).

### 2. Separate Candidate Retrieval from Strict Logical Eligibility (`src/linguistic_core/graph_compare.py`)

- **Candidate retrieval (`propose_event_pairs()`):** New explicit helper returning every vocabulary-compatible pair (`vocabulary_match_via != "none"`) regardless of participant agreement, used by `EntityResolver.generate_candidate_pairs()` so unresolved entities can be surfaced for adjudication.
- **Logical comparison (`compare_assertions()` / `compare_graphs()`):**
  - `compare_graphs()` now defaults `require_participant_overlap=True` and exposes `GraphComparisonV1.undecidable`.
  - Add `"undecidable"` to `ComparisonRelation` and surface four machine-readable audit fields on `AssertionComparisonV1`: `temporal_status` (`"confirmed_overlap" | "disjoint" | "unknown"`), `mapping_lossy: bool`, `dropped_roles: tuple[str, ...]`, and `unmatched_roles: tuple[str, ...]`.
  - Enforce five explicit logical eligibility gates in order:
    1. **Argument agreement & abstention:** Any disagreed concrete aligned role (`Alice != Bob`, `Acme != Beta`, swapped roles) returns **`distinct`** (`argument_mismatch(...)`), never `match` or `polarity_contradiction`. If mismatches involve only unresolved bare pronouns (`He` vs. `Alice`), return **`undecidable`** (`unresolved_argument(...)`).
    2. **Mapping loss propagation:** If a FrameNet `roll_up()` drops any role that is actively bound on either assertion (for example, `buy.01 -> Getting` dropping bound `price_paid`), set `mapping_lossy=True` + `dropped_roles` and abstain as **`undecidable`** (`lossy_rollup_dropped_roles(...)`).
    3. **Zero aligned roles:** If neither assertion has bound arguments, return **`undecidable`** (`no_bound_arguments`); if concrete participants fail to align at all, return **`distinct`** (`no_aligned_participants`); otherwise abstain as **`undecidable`** (`no_aligned_roles`).
    4. **Bi-temporal eligibility (both same and opposite polarity):** Disjoint bounded intervals (`2020` vs. `2025`) return **`temporal_change`** (`temporal_status="disjoint"`) even when both sides are affirmed. Overlapping bounded intervals carry `temporal_status="confirmed_overlap"`; undated pairs carry `temporal_status="unknown"` (per settled ADR-0047 policy).
    5. **Modality gate before strict factual contradiction:** Strict `polarity_contradiction` requires **both** assertions to have `modality == "actual"` and `aspect != "prospective"`. Opposite polarity involving non-actual modalities (`possible`, `planned`, `agreed`, `attempted`, `required`, or `prospective`) classifies as **`modality_divergence`** (`non_actual_polarity_contrast(...)`).

### 3. Compiler Role-Uniqueness Enforcement & Issue #33 Disposition (`src/linguistic_core/glazing_compiler_v1.py`)

- `export_v2_pack()` now raises `ValueError` (`DUPLICATE_ROLE_DEFINITION_ID` or `DUPLICATE_ROLE_LOCAL_NAME`) if any predicate emits duplicate role IDs or duplicate local role names.
- Verified directly across `ontology_packs/linguistic_core/0.5.0/roles.jsonl` (`24,353` rows): `100%` unique `(predicate_id, role_definition_id)` and `(predicate_id, local_name)`. All 13 legacy Issue #33 predicates (including `lc:be.01` with distinct `topic` and `comment`) are resolved in v2 `0.5.0`. The single upstream PropBank 3.4 dual `ARG4` on `lc:down.03` preserves both slots under distinct IDs (`lc.roledef.down.03.axis`, `lc.roledef.down.03.anchor`).
- Historical v1 packs (`0.2.0`/`0.3.0`) remain immutable; Issue #33 is closed as superseded by v2 (`0.5.0`) + compiler validation.

### 4. Evaluation Discipline

- Existing small evaluations (`evaluation/milestone_c_poc/`, `evaluation/uap_resolver_prototype/`, `evaluation/multitopic_20doc/`) are treated strictly as **diagnostic regression suites**, not population-level statistical guarantees.
- Offline adversarial minimal-pair tests (`tests/packs/test_semantic_correctness_adversarial.py`) enforce single-variable logical invariants at zero API cost ahead of any future blind multi-hundred-pair benchmark.

## Evidence

- Offline adversarial minimal-pair suite (`tests/packs/test_semantic_correctness_adversarial.py`, `5 passed`) + `tests/packs/test_graph_compare.py` (`6 passed`) + `tests/packs/test_entity_resolver.py` (`11 passed`) + full suite (`215 passed, 8 skipped`): proves `"Alice is awake"` vs. `"Bob is not awake"` -> `distinct`, `"He is awake"` vs. `"Alice is not awake"` -> `undecidable`, `2020` vs. `2025` (same polarity) -> `temporal_change`, `actual` vs. `possible/negated` -> `modality_divergence`, lossy `buy.01 -> Getting` dropping `price_paid` -> `undecidable`, `propose_event_pairs()` vs. default `compare_graphs()` separation, and `export_v2_pack()` rejection of duplicate roles.

## Consequences

- `compare_assertions()` and `compare_graphs()` no longer authorize strict contradictions or matches on partial role overlap, non-actual modality, mismatched speakers, disjoint years, or lossy FrameNet roll-ups.
- Callers needing pre-resolution candidate discovery invoke `propose_event_pairs()` explicitly rather than weakening `compare_graphs()` defaults.
