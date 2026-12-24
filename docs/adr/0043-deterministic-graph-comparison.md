# ADR-0043: Deterministic Cross-Passage Graph Comparison & Whole-Token Role Alignment

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-21
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0042](0042-multi-event-decomposition-and-reification.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md), [USAGE_AND_API.md](../USAGE_AND_API.md), [evaluation/real_wikipedia_eval/REPORT.md](../../evaluation/real_wikipedia_eval/REPORT.md)

## Context

`MultiEventExtractor` turns individual passages into validated `ExtractedGraphV1` objects, and `LinguisticCoreV2.roll_up()` compares single predicate IDs. Downstream tasks—paraphrase aggregation, contradiction detection, and cross-document alignment—need a reusable, auditable way to compare two independently extracted graphs without invoking an LLM judge.

## Decision

Implement deterministic, zero-LLM comparison functions `compare_assertions()` and `compare_graphs()` in `src/linguistic_core/graph_compare.py` (exported from `linguistic_core`):

1. **Strict vocabulary resolution order:**
   - Exact canonical ID match (`exact_id:<id>`), aligning roles directly by local role name.
   - Shared persistent state via `StateRelationV1.related_predicate_ids` (`cross_linked_state:<id>`, e.g., `lc.state:employer <-> lc:employ.01`), preserving role direction whenever local role names align.
   - Direct shared verified FrameNet frame (`shared_framenet:<frame>`, e.g., `kill.01 <-> murder.01` via `Killing`), preserving all multi-FE local role mappings while honoring `include_broader_links=False` and `max_direct_fanout=300`.
   - Specificity-bounded FrameNet roll-up (`roll_up(max_depth=2, max_target_fanout=100, include_perspectives=False, include_broader_links=False)`), picking the most specific shared frame (lowest `frame_predicate_count`) and aligning bound fillers through each predicate's `role_map` and composed `role_transforms`.
2. **Graded seven-way scope, temporal & abstention classification (extended in [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md) and [ADR-0048](0048-logical-eligibility-explicit-abstention-and-event-identity.md)):**
   - Different vocabulary, `canonical_kind == "none"`, or any disagreed concrete aligned role (`Alice != Bob`): `distinct`.
   - Unresolved pronoun mismatch, zero bound arguments, or lossy FrameNet `roll_up()` dropping a bound role: `undecidable` (explicit abstention).
   - Disjoint bounded real-world time windows (`2020` vs. `2025`, same or opposite polarity): `temporal_change` (`temporal_status="disjoint"`).
   - Opposite effective polarity where both sides are `actual` non-prospective with all aligned roles strictly entailing: `polarity_contradiction` (with `temporal_status="confirmed_overlap"` or `"unknown"`).
   - Opposite effective polarity where both sides are `actual` non-prospective and at least one aligned role relies on `overlap` or non-entailing `superset`/`subset` direction: `overlap_tension`.
   - Different commitment (`actual` vs. non-actual) or opposite polarity involving non-actual modalities (`possible`, `planned`, `attempted`, etc.): `modality_divergence`.
   - Compatible polarity, modality, time, and fully aligned non-lossy arguments: `match`.
   - Pre-resolution candidate retrieval is separated into `propose_event_pairs()`; `compare_graphs()` defaults `require_participant_overlap=True`.
3. **Whole-token participant matching & optional frozen resolution snapshot:**
   - Participant overlap (`participant_overlap` in `0.0..1.0`) uses whole-token set containment after removing stop words/corporate suffixes (`the`, `inc`, `corp`, `ltd`), forbids bare pronouns (`he`, `she`, `it`, `they`) from matching across graphs, and resolves graph-local `event:<id>` fillers via participant-checked 1-hop child comparison instead of raw ID string equality.
   - Accepts an optional read-only `ResolutionSnapshotV1` (see [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md)) to match resolved entity clusters, document-local antecedents, and quantifier/concept contradictions deterministically.

## Evidence

- Offline unit tests (`tests/packs/test_graph_compare.py`): `6 passed` covering `buy.01 <-> acquire.01` role alignment via `Getting`, `lc.state:employer <-> lc:employ.01` direction-preserving cross-link matching, `hire.01` vs. `fire.02` fanout blocking, polarity contradictions, modality divergences, participant-overlap filtering, bare-pronoun & local event-ID collision rejection, and depth-0 multi-FE / `broaderThan` / `max_direct_fanout` invariants.
- Live 6-article Wikipedia evaluation (`evaluation/real_wikipedia_eval/REPORT.md`): matched `WhatsApp` (`"Owned by Meta Platforms"`) <-> `Meta_Platforms` (`"Meta owns and operates... WhatsApp"`) on `lc.state:owned_by` with `participant_overlap=1.0` and `0` false positives across all 4 cross-document pairs.

## Consequences

- Cross-passage matching, contradiction detection, and commitment-divergence detection are deterministic, fast, reproducible, and require zero model spend once passages are extracted.
- Cross-document entity coreference (for example, linking `"the service"` to `"WhatsApp"` when an earlier sentence is absent) remains an explicit upstream responsibility.
