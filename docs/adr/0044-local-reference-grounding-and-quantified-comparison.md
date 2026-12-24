# ADR-0044: Document-Local Reference Grounding, Reversible Entity Resolution, and Quantifier-Aware Comparison

- **Status:** Superseded by [ADR-0049](0049-pure-vocabulary-pack-boundary.md) (historical runtime exploration preserved at git commit 43e4e32)
- **Date:** 2026-12-23
- **Relates to:** [ARCHITECTURE_V2.md](../ARCHITECTURE_V2.md), [ADR-0042](0042-multi-event-decomposition-and-reification.md), [ADR-0043](0043-deterministic-graph-comparison.md), [ADR-0045](0045-bitemporal-graded-comparison-and-syndication-dedup.md), [evaluation/uap_framing_study/REPORT.md](../../evaluation/uap_framing_study/REPORT.md)

## Context

Our 5-source UFO/UAP framing study (`evaluation/uap_framing_study/REPORT.md`, `97` assertions, `135` reference fillers across `103` unique strings) exposed four distinct participant-matching problems that deterministic string overlap alone cannot solve:

1. **Document-local coreference (`13 / 135 = 9.6%` bare pronouns under `_BARE_PRONOUNS`):** `"He"`, `"I"`, `"his"`, `"its"`, `"they"`, plus short definite references (`"the office"`) stayed unresolved across sentences inside the same passage.
2. **Cross-document entity identity:** linking distinct names/acronyms for the same individual or organization (`"AARO"` <-> `"All-domain Anomaly Resolution Office"`, `"DoD"` <-> `"Department of Defense"`) while keeping homonyms (`two Alex Morgans`) separate when structured properties conflict.
3. **Directed organizational/part-whole relations (mereology):** `"AARO"` is an office inside `"the Department of Defense"`, which is part of `"the U.S. federal government"`. A proper part is logically **distinct** from its whole and must never be conflated with identity (`SAME`).
4. **Generic & quantified descriptions (not named entities):** comparing *"the government operates a secret UFO retrieval program"* ($\exists x$) against *"AARO found no verifiable information that any extraterrestrial reverse-engineering programs exist"* ($\neg \exists x$). The second statement denies an entire class of programs rather than naming a particular object; forcing `"UFO programs"` and `"any programs regarding the possession or reverse-engineering of any extraterrestrial materials"` through an entity merger is a category error.

An independent cross-model architecture review (2026-12-23) confirmed that conflating these four problems—or letting Stage 1 invent canonical world names, using hard ontology partitions that break on metonymy (`"Pentagon"` = building vs. agency), or running unconstrained union-find over provisionally merged entity cards—creates self-reinforcing false merges.

## Decision

Keep `linguistic-core` lightweight and deterministic (`pydantic` + `PyYAML` + standard-library `sqlite3` with FTS5 BM25; zero PyTorch or embedding requirement in core) and adopt four clean separations:

1. **Separate the four semantic problems explicitly:**
   - **Document-local coreference (`RawArgumentV1.antecedent_text` / `ArgumentMetadataV1`):** Stage 1 may attach an observable, strictly document-local `antecedent_text` (an exact span appearing in the same passage) to pronouns and short definite references (`"He"` -> `"Grusch"`), while keeping possessive heads distinct (`"his office"` is never collapsed into `"Grusch"`), preserving quotation-speaker bindings (`"I"` -> quoted speaker), and leaving ambiguous references `None`. Stage 1 never invents world names absent from the text.
   - **Entity identity (`IdentityVerdict`: `same`, `different`, `uncertain`):** Identity is an inference over evidence and must remain retractable.
   - **Directed entity relations (`EntityRelationEdgeV1`):** Stored independently from identity, reusing canonical `linguistic_core@0.5.0` state-relation IDs (`lc.state:part_of`, `lc.state:owned_by`, `lc.state:employer`, `lc.state:member_of`, `lc.state:followed_by`). Two entities can simultaneously have `IdentityVerdict` `"different"` and `lc.state:part_of`.
   - **Referentiality, quantifiers, and concept relations (`ReferenceKind`: `individual`, `collection`, `generic`, `quantified`, `unknown`; `QuantifierKind`: `exists`, `all`, `none`, `unknown`; `ConceptRelation`: `equivalent`, `subset`, `superset`, `overlap`, `disjoint`, `unknown`):** Only `individual` / `collection` references enter entity-identity clustering; `generic` and `quantified` descriptions compare via `ConceptRelation` and quantifier polarity (`exists` vs. `none` / `negated` -> `polarity_contradiction`).

2. **Soft SUMO `type_hints`, never hard exclusion walls:**
   - Optional coarse type hints (`Human`, `GovernmentOrganization`, `Organization`, `Artifact`, `GeographicArea`, `Document`, `Program`) rank candidates and flag conflicts without permanently discarding metonymous references (`"Pentagon"`, `"Washington"`, `"Kona Blue"`).

3. **Reversible SQLite mention/decision store + constrained clustering (`src/linguistic_core/entity_resolver.py`):**
   - One unified `EntityResolver(database=":memory:" | "path.sqlite")` backed by SQLite + built-in FTS5 BM25 (verified on Windows Python 3.13, SQLite `3.50.4`).
   - **Immutable observations:** raw `documents`, `mentions`, and attributed `assertions` are append-only; derived entity clusters are recomputed from active decisions rather than mutating source evidence (preventing circular corroboration).
   - **Append-only decisions with supersession:** `identity_decisions` supports superseding earlier verdicts when new evidence arrives.
   - **Conflict-aware clustering (no blind union-find):** merging two clusters checks for any active `different` verdict across cluster members and blocks automatic merges on conflicting single-valued properties (such as conflicting extracted `date_of_birth` values) instead of silently merging or blindly asserting `different` from one noisy extraction.
   - **Optional Jev adjudication (`JevEntityAdjudicator`):** invoked only on genuinely ambiguous candidates (`same`/`different`/`uncertain` for individuals; `equivalent`/`subset`/`superset`/`overlap`/`disjoint`/`unknown` for generic/quantified concepts).

4. **Deterministic read-only snapshot hook in `compare_graphs()`:**
   - `EntityResolver.resolve()` emits a frozen `ResolutionSnapshotV1` (read-only cluster map, document-local antecedent map, directed relations, and concept relations).
   - `compare_assertions(..., resolution=snapshot)` and `compare_graphs(..., resolution=snapshot)` consume the frozen snapshot deterministically with zero network calls; omitting `resolution` preserves exact pre-ADR-0044 behavior.
   - Event candidate generation (`compare_graphs(..., require_participant_overlap=False)`) runs independently of strict participant filtering so unresolved participants never hide candidate event clashes before adjudication.

## Consequences

- `linguistic-core` preserves its core advantage—attributed, scope-aware assertions—while gaining clean support for document-local pronoun grounding, reversible cross-document entity resolution, `PART_OF` hierarchy separation, and quantifier-aware contradiction detection (`exists` vs. `none`).
- Embeddings and generated entity dossiers remain explicitly deferred until SQLite FTS5 BM25 + token normalization + structured properties show a measured retrieval deficit.
- All pre-v1 prototype code stays modular inside `src/linguistic_core/entity_resolver.py` until stabilized with a second consumer.
