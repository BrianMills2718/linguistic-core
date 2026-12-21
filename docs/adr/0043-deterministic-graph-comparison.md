# ADR-0043: Deterministic Cross-Passage Graph Comparison & Whole-Token Role Alignment

- **Status:** Accepted
- **Date:** 2026-12-21
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0042](0042-multi-event-decomposition-and-reification.md), [USAGE_AND_API.md](../USAGE_AND_API.md), [evaluation/real_wikipedia_eval/REPORT.md](../../evaluation/real_wikipedia_eval/REPORT.md)

## Context

`MultiEventExtractor` turns individual passages into validated `ExtractedGraphV1` objects, and `LinguisticCoreV2.roll_up()` compares single predicate IDs. Downstream tasks—paraphrase aggregation, contradiction detection, and cross-document alignment—need a reusable, auditable way to compare two independently extracted graphs without invoking an LLM judge.

## Decision

Implement deterministic, zero-LLM comparison functions `compare_assertions()` and `compare_graphs()` in `src/linguistic_core/graph_compare.py` (exported from `linguistic_core`):

1. **Strict vocabulary resolution order:**
   - Exact canonical ID match (`exact_id:<id>`), aligning roles directly by local role name.
   - Shared persistent state via `StateRelationV1.related_predicate_ids` (`cross_linked_state:<id>`, e.g., `lc.state:employer <-> lc:employ.01`).
   - Direct shared verified FrameNet frame (`shared_framenet:<frame>`, e.g., `kill.01 <-> murder.01` via `Killing`).
   - Specificity-bounded FrameNet roll-up (`roll_up(max_depth=2, max_target_fanout=100, include_perspectives=False)`), picking the most specific shared frame (lowest `frame_predicate_count`) and aligning bound fillers through each predicate's `role_map` and composed `role_transforms`.
2. **Four-way scope classification:**
   - Different vocabulary (or `canonical_kind == "none"`): `distinct`.
   - Same vocabulary + opposite `scope.polarity`: `polarity_contradiction`.
   - Same vocabulary + same polarity + different commitment (`actual` non-prospective vs. `agreed`/`planned`/`possible`/`attempted`/`required`/prospective): `modality_divergence`.
   - Same vocabulary + compatible polarity and commitment: `match`.
3. **Whole-token participant matching (no character substrings):**
   - Participant overlap (`participant_overlap` in `0.0..1.0`) uses whole-token set containment after removing stop words/corporate suffixes (`the`, `inc`, `corp`, `ltd`) and explicitly forbids bare pronouns (`he`, `she`, `it`, `they`) from matching named entities.
   - This prevents character-substring false positives observed on live Wikipedia (`"He"` falsely matching `"The company"` via `"he"` in `"the"`) while preserving legitimate matches (`"Meta"` <-> `"Meta Platforms, Inc."`).

## Evidence

- Offline unit tests (`tests/packs/test_graph_compare.py`): `6 passed` covering `buy.01 <-> acquire.01` role alignment via `Getting`, `lc.state:employer <-> lc:employ.01` direction-preserving cross-link matching, `hire.01` vs. `fire.02` fanout blocking, polarity contradictions, modality divergences, participant-overlap filtering, bare-pronoun & local event-ID collision rejection, and depth-0 multi-FE / `broaderThan` / `max_direct_fanout` invariants.
- Live 6-article Wikipedia evaluation (`evaluation/real_wikipedia_eval/REPORT.md`): matched `WhatsApp` (`"Owned by Meta Platforms"`) <-> `Meta_Platforms` (`"Meta owns and operates... WhatsApp"`) on `lc.state:owned_by` with `participant_overlap=1.0` and `0` false positives across all 4 cross-document pairs.

## Consequences

- Cross-passage matching, contradiction detection, and commitment-divergence detection are deterministic, fast, reproducible, and require zero model spend once passages are extracted.
- Cross-document entity coreference (for example, linking `"the service"` to `"WhatsApp"` when an earlier sentence is absent) remains an explicit upstream responsibility.
