# ADR-0042: Three-Stage Multi-Event Decomposition and Reification (`MultiEventExtractor`)

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-21
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0041](0041-jev-sumo-merge-kif-routing.md), [ADR-0044](0044-local-reference-grounding-and-quantified-comparison.md), [evaluation/milestone_b_multi_event/REPORT.md](../../evaluation/milestone_b_multi_event/REPORT.md)

## Context

`JevSumoRouter.route(sentence, *, target=None, context=None)` classifies one `(target, context)` mention at a time. Real sentences and multi-sentence passages frequently contain:
- **Context-dependent idioms** whose disambiguating clues sit in an earlier sentence (`"leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax."` vs. `"running low on firewood... Acme gave Jane the ax and a rope."`).
- **Multiple nested (reified) events** where one event fills a role slot inside another event (`"Acme called off the merger with Beta"` -> `abort.01` taking `merge.01` as `entity_aborted`; `"Acme denied that it acquired Beta"` -> `naysay.01` taking `acquire.01` as `entity_position_opposed`).
- **Mixed persistent states and verb-expressed states** in the same passage (`"Alice works for Acme, which is headquartered in Austin, and she wears a blue wool coat."`).

We need a clean, testable extraction wrapper that produces validated multi-event graphs without letting an LLM invent PropBank/SUMO/state IDs or conflate structural role bindings with truth/scope assertions.

## Decision

Implement `MultiEventExtractor` (`src/linguistic_core/multi_event_extractor.py`) as a strict three-stage pipeline:

1. **Stage 1 — Surface mention & nesting decomposition (pluggable callable; default `OpenRouterMentionDecomposer` using `anthropic/claude-haiku-5.5`):**
   - Extracts surface event/state spans (`MentionSpecV1`), their surface arguments (`RawArgumentV1`), optional document-local reference metadata (`antecedent_text`, `reference_kind`, `quantifier`, `type_hints` per ADR-0044), and event-nesting pointers (`ref_mention_id`).
   - **Hard boundary:** Stage 1 never selects PropBank, SUMO, FrameNet, or state-relation IDs, and never invents canonical world names absent from the passage. Cross-document entity resolution remains outside Stage 1 (see ADR-0044).
2. **Stage 2 — Canonical routing & scope (`JevSumoRouter.route(local_ctx, target=target_span)` in parallel):**
   - Uses `select_local_context()` (`[prev_sentence, target_sentence]` window with word-boundary matching and argument `hint_texts` disambiguation; full text untouched on 1–2 sentence passages) so prior-sentence clues resolve idioms without unrelated distant paragraphs diluting routing.
   - Dispatches canonical schema lookup on `lc.get_predicate(selected_id)` vs. `lc.get_state_relation(selected_id)` (never on `top_kind`), and attaches `related_state_ids` via `lc.find_state_relations_for_predicate()`.
3. **Stage 3 — Canonical role-slot binding & graph validation (1 Jev `choose_many()` pass per mention):**
   - Binds each argument to the predicate's local `role_definition_id` (or deterministic synthetic state role ID `lc.state.roledef.<state>.<role>`, with full state descriptions and SUMO types in Jev criteria and strict binary deduplication).
   - Preserves adjuncts explicitly in `unmapped_modifiers` (`UNMAPPED_MODIFIER`) rather than forcing them into core slots.
   - Enforces graph integrity on `ExtractedGraphV1` (rejects duplicate IDs, self-references, dangling `ref_mention_id`s, and cycles).
   - Exposes `to_structural_projection() -> StructuralProjectionV1` producing native `RelationAssertionV1` / `FillerRefV1` objects, omitting 0-binding mentions safely without dangling pointers, and explicitly marking `scope_dropped=True` so callers needing truth/scope status read `ExtractedAssertionV1.scope`.

## Evidence

- Offline unit suite (`tests/packs/test_multi_event_extractor.py`): `6 passed` covering nested reification, binary state deduplication, `selected_id`-based dispatch, `0`-role/`NONE`/empty-input safety, dangling-ref omission handling, pre-routing mention cycle rejection, and word-boundary + argument-anchored `select_local_context()`.
- Live 6-passage verification (`evaluation/milestone_b_multi_event/REPORT.md`): `16` extracted assertions, `4` nested `relation_assertion` links (`order.01 -> furlough.01`, `abort.01 -> merge.01`, `announce.01 -> acquire.01`, `naysay.01 -> acquire.01`), multi-sentence idiom disambiguation (`fire.02` vs. `give.01`), `lc.state:employer` + `lc.state:headquarters_location`, and `wear.01` cross-linked to `lc.state:wears` — `$0.00867` total cost across all 6 passages (`20.03s` wall time).

## Consequences

- `linguistic-core` now has a complete, auditable raw-text-to-graph pipeline (`MultiEventExtractor`) with strict separation between surface parsing (LLM) and canonical vocabulary/scope/role grounding (Jev + `LinguisticCoreV2`), verified through Milestones C & D, live Wikipedia articles, and the 5-source UAP framing study.
