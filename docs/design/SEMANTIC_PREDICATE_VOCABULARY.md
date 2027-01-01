---
schema_version: "1.1"
artifact_type: initiative_roadmap
id: linguistic-core-semantic-vocabulary
revision: linguistic-core-roadmap@20
status: active
owner: Brian Mills
dependencies: []
planning_path: durable_solo
---

# The Semantic Predicate Vocabulary — design

> [ADR-0049](../adr/0049-pure-vocabulary-pack-boundary.md) limits this repository to the offline vocabulary, compiler and verification tools. Consumers own extraction, entity resolution, comparison and temporal interpretation.

The [Python package](../../pyproject.toml) candidate `0.6.2`
loads [pack `0.5.2`](../../ontology_packs/linguistic_core/0.5.2/manifest.yaml)
by default. See the [architecture guide](../ARCHITECTURE_V2.md) for the pack layout.
[DESIGN_LOG.md](DESIGN_LOG.md) records decisions and the recoverable earlier
design. Raw runs and historical plans remain evidence, not competing roadmaps.

This repository owns the vocabulary, its source mappings, and its compiler.
`onto-canon6` is a consumer; its extraction and reasoning runtime are not owned
here.

**Actor:** Brian and future authorized coding agents continuing the build.
**Continuity consumer:** a fresh session resuming without this conversation.

Existing version pins remain available. The proposed v2
correction leaves the v1 acquisition probes and their `0.3.3` input untouched.
Publication requires a separate decision.

**Selected controls:** durable continuity, one writer, reversible repository
changes, no consequential external action, and explicit human gates for spend
or publication.
**Artifact consumer / decision value:** the next authorized implementation
session uses this document to select the dependency-ready construction slice
without reopening the product thesis or inventing later-stage detail.

The 2027-01-01 design review (`linguistic-core-roadmap@20`) uses
[offline checks](../../evaluation/semantic_preservation/README.md) to measure
argument direction, role preservation, agreement across paths and the effect
of input ordering. Human review of the selected examples remains open.

## Contents

- [Outcome](#outcome)
- [Outcome Boundaries](#outcome-boundaries)
- [Current Truth](#current-truth)
- [Backward Path and Dependencies](#backward-path-and-dependencies)
- [Critical Path](#critical-path)
- [Milestone Horizon](#milestone-horizon)
- [Completed v1 Slices (`M1`–`M3`) and Active v2 Track](#completed-v1-slices-m1m3-and-active-v2-track)
- [What richness actually buys](#what-richness-actually-buys)
- [What the representation contains — first draft](#what-the-representation-contains--first-draft)
- [Proposed architecture](#proposed-architecture)
- [Canonicalization is the hard part, and there is evidence](#canonicalization-is-the-hard-part-and-there-is-evidence)
- [Canonical Probe](#canonical-probe)
- [Current Evidence](#current-evidence)
- [Failure modes, prevention, and recovery](#failure-modes-prevention-and-recovery)
- [Open questions](#open-questions)
- [Decisions and Assumptions](#decisions-and-assumptions)
- [Course Controls](#course-controls)
- [Decision](#decision)
- [Related work and evidence](#related-work-and-where-the-evidence-lives)

## Outcome

Build the broadest, richest, best-integrated combination of decades of pre-LLM
linguistic and ontological research into a single vocabulary, valued as an
object in its own right rather than for any specific downstream application.

The product is a **semantic interlingua**: a stable, versioned vocabulary and
formal representation contract for expressing entities, events, states,
relations, and claims about claims. Historical resources supply expert-authored
distinctions; they are not forced into one indistinguishable merged ontology.
Canonical concepts coexist with preserved donor senses and typed mappings.

The first-principles argument is conditional and concrete:

- If different phrasings are to be compared, there must be a shared semantic
  contract rather than independently invented labels.
- If a distinction is discarded, downstream logic cannot reliably reconstruct
  it from the normalized object alone. Preserve distinctions before projecting.
- If the foundation is application-independent, its scope cannot be defined
  solely by one application's current corpus.
- If machines are to check or infer anything, identity, roles, scope, and
  permitted transformations must have explicit semantics.

These requirements justify building a rich foundation. They do **not** prove
that a particular predicate count is sufficient, that every application needs
the full vocabulary, or that a vocabulary alone supplies a working reasoner.

“Fixed” means stable identities and pinned versions, not an unchangeable
vocabulary. “Expert-authored” describes the donor knowledge: compiler-authored
and model-proposed mappings must retain their distinct derivation status.
“Formal” means specified machine-interpretable commitments, not that every
constraint is already enforced by every consumer.

The public vocabulary and any separate paid product retain the boundary in
[ADR-0040](../adr/0040-sumo-module-licensing-publish-under-open-terms.md).
Internal-only source experiments are a separate publication scope.

In plain language: **for Brian and future authorized coding agents, change the
current broad but semantically under-specified 0.3.3 pack into a reproducibly
compiled, directly inspectable semantic vocabulary whose identities, roles,
scope, mappings, source meanings, and declared limitations survive across
versions.** The current investment boundary is an internal prototype advancing
toward a finite integrated release, not a public release or application product.

## Outcome Boundaries

**Canonical outcome probe:** start from one pinned source inventory, the
published 0.3.3 closure, and the stable acquisition examples; compile the
selected release closure; load it through the reference package interface; and
request permitted and forbidden mappings. The directly inspectable artifact is
a retained semantic-construction report showing each source reading, canonical
reading, identity level, roles, scope, mapping operation, information loss,
decision, and provenance. The negative case swaps buyer and seller and must fail
visibly.

**Success evidence:** the finite selected inventory is fully dispositioned;
construction assertions pass against the exact reproducible closure; unsupported
or lossy operations are reported rather than silently accepted; and the same
closure loads through the existing `linguistic_core` package seam. This is
construction evidence for the object itself.

**Non-claim:** this does not establish extraction accuracy, application uplift,
complete coverage of language, a working reasoner, or production readiness.
Those require separate consumers and evidence after the foundation exists.

**Non-goals for this initiative:** application workflow semantics, entity
resolution, extraction policy, truth maintenance, world-state execution, a new
database backend, and a proprietary redistribution of donor-derived content.

**Authority limits:** ordinary reversible repository planning and construction
may proceed autonomously. Pause for paid model/data access, public release or
publication, a changed consumer contract, destructive migration, concurrent
writers on the same seam, or any redistribution decision involving an
internal-only source.

## Current Truth

- `linguistic_core@0.3.3` remains the pinned v1 canonical merged pack consumed
  by `onto-canon6` (5,995 predicates / 908 roles plus explicit predicate
  relations, role correspondences, and symmetric role pairs) and tested by the
  M1/M3/M4 construction probes.
- The `linguistic-core-v2` candidate contains 9,435 PropBank senses, 24,353 local
  roles, 1,595 FrameNet hierarchy edges, 30,517 external links and 138 state
  relations. [The builder](../../scripts/build_pack_052.py) applies
  [recorded decisions](../../config/pack_052.json) and the
  [FrameNet inventory](../../config/framenet_17_elements.json) to the pinned
  [`0.5.1` snapshot](../../ontology_packs/linguistic_core/0.5.1/manifest.yaml).
  The [release checks](../../tests/packs/test_pack_051.py) compare each
  version's file names and contents with a digest stored outside the pack.
- [FrameNet validation](../../scripts/snapshot_framenet_17.py) derives the
  inventory from the pinned 1.7 archive. Its 1,221 frames define 11,428
  frame elements (participant and circumstance roles). The builder checks
  the effective maps in `external_links.jsonl` against that inventory and
  retains the original annotations in `roles.jsonl`.
- [The reader](../../src/linguistic_core/v2_query.py) separates retrieval from
  strict role projection. [Current evidence](#current-evidence) distinguishes
  the presence of a mapping from the number of participants it preserves.
- Plan 0147 governance/inventory scaffolding (`config/first_release_inventory_v1.yaml`
  and `evaluation/first_release_inventory/`) was removed in commit `7ce4312`;
  M1 (`evaluation/semantic_construction/`), M3 (`evaluation/propbank_examples/`),
  and M4 (`evaluation/m4_acquisition_mapping/`, `evaluation/m4_role_definitions/`)
  evidence remains retained and tested.
- The M1 semantic-construction contract now encodes predicate, proposition,
  occurrence, assertion, and support identity; polarity, modality, aspect,
  time, attribution, and quantification scope; directional conditioned
  mappings; role transforms; and explicit loss classifications.
- The construction loader resolves only the exact target and its declared
  ancestors. The existing reachability check now uses that loader for
  `linguistic_core@0.3.3` and no longer treats specialization as equality.
- The repository's fact-oriented design already commits to typed n-ary facts,
  objectification, stable role identity, human-readable readings, and a
  role-aware incidence/hypergraph normalization. Those are design commitments,
  not evidence that every published predicate already exposes the final local
  role-definition shape.
- World Substrate is a current consumer stress test for this semantic boundary:
  its `SemanticBinding` cites pinned LC predicate senses and reusable role ids,
  then keeps causal classification, represented bearer, mechanic identity, and
  interpretation limits downstream. That supports richer LC relation/role
  representation without moving effects or world-state execution into this
  repository.
- The additive M4 role-definition construction probe is merged in source code:
  it distinguishes predicate-local role identity from reusable `lc.role.*`
  concepts and proves the acquisition transforms plus World Substrate `give`
  compatibility without changing `linguistic_core@0.3.3`.
- A consumer stress test exposed one further requirement: the reusable relation
  grammar cannot be restricted to `lc:` ownership. Downstream schemas such as
  `ws:semantic_binding` need their own local role identities (`ws.roledef.*`)
  while optionally citing LC types/role concepts. The grammar is reusable; the
  consumer schema remains consumer-owned.
- The same grammar now carries an `analytic:` consumer probe: an
  `InterpretationLicense` assertion groups a method result with a nested semantic
  binding, world/observation-model references, assumptions/design conditions,
  provenance/scope, and licensed claim type. The probe required no additional
  LC vocabulary, which is positive construction evidence for the generic
  relation grammar rather than an adoption of analytic concepts into LC.
- That analytic construction now extends end to end across eleven relation
  schemas: representation projection/transformation, semantic binding,
  observation and world models, methodology, inference, interpretation license,
  decision application, action realization, and feedback. The nested graph from
  feedback reaches every schema type, and one method output retains one identity
  when reused as a downstream representation.
- The construction is pinned as candidate consumer profile
  `analytic:evidence_to_action@0.1.0`, with explicit dependency on the generic
  relation/assertion grammar and two declared lossy projections. Projection
  validation requires every source role to be selected or explicitly omitted;
  n-ary-to-binary views cannot claim lossless equivalence.
- Those projection rules now execute against real grouped assertions. Retained
  binary/table receipts carry selected fillers plus explicit omitted
  role/filler values and `canonical_equivalence: false`; a lossy view cannot be
  promoted back to equivalent canonical semantics.
- WordNet and VerbNet source preservation, nominal coverage, richer donor
  fields, and reviewed role alignment remain incomplete. NomBank is permitted
  for an internal profile but is neither selected nor publishable by default.
- M2 fixes the first-release denominator at the exact pinned PropBank 3.4,
  FrameNet 1.7, and approved SUMO v2 components. Every component and field has
  an inclusion, implementation, and rights disposition.
- M3 closes the inventory's last `not_yet_retained` field. The exact PropBank
  projection now carries 23,434 source examples with their sentence, source
  label, relation and argument annotations, optional AMR, and optional note;
  source-empty annotation text is preserved instead of discarded.
- M1, M3, and M4 construction evidence is reviewable at
  `evaluation/semantic_construction/`, `evaluation/propbank_examples/`,
  `evaluation/m4_acquisition_mapping/`, and `evaluation/m4_role_definitions/`.
  Earlier Plan 0147 M2 inventory scaffolding was retired in commit `7ce4312`.

Progress is intentionally separated:

| Progress class | Current state |
|---|---|
| Outcome | M1-M3 observed: the exact closure produces the acquisition report, the release denominator is finite, and every selected donor field is retained; deliberate integration remains future work |
| Enabling | Source-native donor evidence is preserved; M4 now also has an executable acquisition mapping receipt and merged predicate-local role-definition probe, while the published pack remains unchanged |
| Process | Active: `durable_solo` route and one canonical living roadmap remain machine-validated; M4 deliberate integration is in construction, not yet promoted as a release capability |

## Backward Path and Dependencies

```text
inspectable integrated semantic report
  <- compile, load, and request allowed/forbidden projections
  <- enforce identity, role, scope, mapping, and loss decisions
  <- preserve selected donor records and adjudicated mappings
  <- pin the exact source inventory, fields, rights, and pack ancestry
```

| Capability | Canonical owner / seam | Dependency | Current evidence | State |
|---|---|---|---|---|
| Semantic contract | Linguistic Core schemas, compiler contracts, and construction assertions | hard | 11/11 acquisition assertions pass against exact 0.3.3 closure with retained report | accepted for M1 |
| Finite source inventory | Linguistic Core source configuration and retained M2 inventory/report | hard | exact donor identities, component counts, fields, rights, exclusions, and 80 matrix cells validate against pinned evidence | accepted for M2 |
| Source-preserving compilation | Linguistic Core donor projection contracts and compilers | hard | every M2-selected field is retained; exact PropBank compile reconciles 23,434 examples with no unrepaired files | accepted for M3 |
| Mapping adjudication | Linguistic Core mapping/provenance records | hard | explicit relation sections ship; semantics and role alignments are not certified | partial |
| Predicate-local role semantics | additive semantic contract over reusable LC roles | hard before coherent release | fact-oriented brief + current consumer stress test establish the need; published pack shape is not yet the final contract | design settled; serialization pending |
| Reference package load | `linguistic_core` package seam consumed by `onto-canon6` | evidence | pinned external consumer exists | reuse; no consumer rewrite |
| Internal nominal donor option | private NomBank source boundary | optional | Brian authorized internal use; incremental construction value and retained components are undecided | exploration required after inventory contract |

Selected donor fields are now source-preserved. The next boundary is M4's
deliberate directional mapping and adjudication, including enough contextual role
semantics to make role transforms inspectable rather than positional guesses;
broad or unselected ingestion remains outside the boundary.

## Critical Path

This is a **construction roadmap**, not a sequence of experiments asking
whether the foundation deserves to exist. Construction checks establish that
the object faithfully implements its contract. Downstream comparisons can
later guide application choices; they are not admission gates for this build.

| Stage | Deliverable | Completion evidence |
|---|---|---|
| 1. Fix the semantic contract | Specify identity layers, role fillers, scope, mapping operations, and loss-aware projections; turn the examples below into construction assertions | Each example has an explicit intended representation and allowed/forbidden transformation; unsupported features are named |
| 2. Bound the first release | Pin exact donor versions, selected fields, source scope, and a two-axis coverage matrix | Every selected source record has a disposition; exclusions and unimplemented features are explicit |
| 3. Preserve source meaning | Import selected definitions, roles, restrictions, examples where permitted, and native links without flattening them | Field-level reconciliation against pinned inputs; source assertions are distinguishable from authored/model mappings |
| 4. Integrate deliberately | Use explicit donor crosswalks first; add contextual role alignments, predicate-local role definitions where required, and adjudicated proposals where links are missing or inadequate | Mapping operation, direction, conditions, provenance, local/global role identity, and review status are inspectable; no ARG-number-only equivalence |
| 5. Compile a coherent release | Compose the exact version closure, validate its semantics, and demonstrate loading/querying it through a reference consumer | Reproducible compilation from retained inputs and decisions; construction assertions pass against that closure; unsupported operations fail visibly |

Stages are dependencies, not a requirement to finish every donor before
exercising the compiler. Carry one stable acquisition example through each
increment, then expand the declared matrix. A source slice may traverse all
five stages while later donors remain explicitly unintegrated.

## Milestone Horizon

| Milestone | Planning state | Inspectable output / stable boundary | Required capability and evidence | Promotion or replan trigger |
|---|---|---|---|---|
| M1. Executable semantic contract | `accepted` | Retained JSON and Markdown acquisition construction reports against exact 0.3.3 closure, including reversed-role failure | 11/11 focused assertions pass; unsupported direction, mapping, role, scope, occurrence, and support operations fail visibly | Reopen only if a later construction exposes a contract distinction M1 cannot express |
| M2. Finite first-release inventory | `accepted` | Pinned donor/component/field/rights manifest plus complete 10-by-8 coverage matrix | Three donor identities and component counts validate against exact evidence; 37 included fields and five deferred candidates have explicit dispositions | Reopen if source identity, rights evidence, component counts, or the target closure changes |
| M3. Source-preserving donor slices | `accepted` | Reproducible donor records retaining all 37 selected fields, including PropBank examples and native annotations | Existing pinned projections plus exact M3 PropBank reconciliation; inventory reports zero selected fields not retained | Reopen if a selected field, donor identity, or projection digest changes |
| M4. Deliberate integration | `fully_specifiable_now` | Reviewed directional mappings with contextual role transforms, conditions, provenance, explicit unresolved cases, and an additive predicate-local role-definition contract | M1 operations plus M3 preserved records; donor-native links reused before generated proposals; fact-oriented role identity preserved | Promote mapping families only after contextual review; replan when donors encode genuinely incompatible distinctions |
| M5. Coherent integrated release candidate | `conditional` | Exact closure builds, loads, and emits the canonical report across the selected matrix | M1-M4 accepted for the finite release boundary | Human gate before public release; reset the candidate if reproducibility or source-rights lineage fails |
| M6. Consumer-specific profiles and feedback | `deliberately_deferred` | Smaller loss-declaring projections and downstream observations | One coherent integrated release candidate and a named consumer need | Resume only after M5; application results may shape profiles, not retroactively gate construction of the foundation |

**Execution frontier:** M1-M3 are accepted. M4 is the next dependency-ready
outcome-bearing milestone; begin with the acquisition-family native links and
directional role transforms already exercised by M1.

**Design frontier:** M4 must make contextual role semantics machine-explicit.
The approved target is a predicate/fact-type-local role definition with stable
local identity, optional grounding to a reusable LC role concept, filler/player
constraints, and cardinality/constraint metadata. Prove the additive shape on
the acquisition family and one existing World Substrate semantic binding before
any published-pack or consumer-contract change. Release mechanics and consumer
profiles remain conditional.

## Completed v1 Slices (`M1`–`M3`) and Active v2 Track

The v1 construction slices (`M1` semantic-construction contract in
`evaluation/semantic_construction/`, `M2` finite release denominator, and `M3`
exact PropBank example retention across `7,566` files in
`evaluation/propbank_examples/`) are complete against pinned `0.3.3`.
The active v2 work tests the [offline query interface](../USAGE_AND_API.md)
against versioned pack data. The [evaluation summary](../EVALUATION_SUMMARY.md)
records historical runtime experiments separately.

### A finite first-release boundary

The aspiration is broad; the first release must have a finite denominator.
Stage 2 produced the actual pinned v1 inventory, not an arbitrary “6,000 is done”
target (originally recorded in `config/first_release_inventory_v1.yaml`, later
removed in commit `7ce4312` once the compiled `0.3.3`–`0.5.0` pack manifests
superseded it).

Track coverage on two axes:

- **Linguistic constructions:** verbal predicates, nominal references and
  nominalizations, adjectival/state predication, light-verb constructions,
  alternations/converses, negation/modality/aspect, quantities/comparisons,
  temporal scope, generic/kind-level claims, and nested/attributed claims.
- **Conceptual domains:** physical and spatial relations; time and change;
  agents and organizations; possession and transfer; social/legal relations;
  information and communication; cognition and argument; measurement.

For each selected source family/field and each matrix cell, name examples,
included scope, exclusions, representational support, and mapping disposition.
Use distinct states such as retained-unmapped, proposed, accepted, rejected,
and unsupported. “No selected records” is not “complete coverage of language.”

A first integrated release is complete when:

1. Every selected input record is accounted for as retained, mapped, rejected
   with reason, or explicitly excluded; every mapping retains its source.
2. Every in-scope construction has a specified representation and passing
   construction assertions; out-of-scope constructions remain explicit.
3. Role alignment, direction, scope, and projection loss are respected.
   Unmapped and unverified content cannot masquerade as verified equivalence.
4. A named release closure compiles and loads deterministically from pinned
   inputs **and retained reviewed proposals**; rerunning an LLM is not a
   reproducibility strategy.
5. Coverage, unresolved mappings, and observed defects are reported separately.
   A predicate total or a resolvable source identifier is not a quality score.

The release number follows this boundary; this update does not declare a
`1.0` release or revive an old `0.4.0-rc1` candidate.

## What richness actually buys

A shared vocabulary reduces representational drift. Richness additionally
allows distinctions across senses, constructions, and domains to survive.
These are separate benefits: a small fixed vocabulary can be stable while
being unable to preserve a sentence's meaning.

Breadth increases the number of distinctions and mappings to manage. That is
a construction obligation, not proof that breadth should be abandoned.
Profiles may expose small task-specific subsets without redefining the source
meaning or silently erasing distinctions in the stored object.

## What the representation contains — first draft

The commitments below define the target contract. Their concrete serialized
shape and consumer support must be specified in stage 1 rather than inferred
from the present pack.

### The primitives

| Primitive | Contract |
|---|---|
| Entity | Persistent identity supplied by an upstream identity/resolution stage |
| Predicate/type | A reusable meaning, distinct from an occurrence of that meaning |
| Event/process/state instance | An identity-bearing occurrence or state, with participants and applicable temporal scope |
| Proposition | Truth-evaluable content that can fill a role in another proposition |
| Assertion/support | A source's assertion of content, with attribution and provenance; repeated assertions need not create new proposition content |
| Role concept | Reusable semantic role identity such as agent/theme/recipient where warranted; comparable across predicates, but not itself a predicate-local argument position |
| Role definition | Stable predicate/fact-type-local slot with its own identity/name, optional grounding to a reusable role concept, permitted filler/player type, cardinality and constraint participation; independent of argument ordinal |
| Scope | Explicit polarity, modality, aspect, attribution, temporal scope, and applicable quantification |
| Value | Typed quantity/unit where specified; qualitative degree remains qualitative |
| Reading | Human-readable template preserving role identity for review and verbalization |
| Mapping | Typed, directional where appropriate, versioned correspondence with conditions and provenance |

Do not conflate “same predicate,” “same proposition,” and “same event.”
Two purchases by Acme from Beta on different occasions can share a predicate
and participants without being one occurrence. Two reports can support one
proposition without becoming one source assertion. Structural hashing alone
does not resolve occurrence identity.

### Three requirements that are easy to get wrong

- “A significant increase” does not license inventing a numerical threshold.
- “Dogs bark” is a generic statement about a kind, not “every dog always barks.”
- Parser confidence, evidential support, and stated likelihood are separate
  concepts; none automatically calibrates the others.

Source/assertion time is not the event's valid time. Unknown time is not an
all-time claim. Ambiguous readings remain alternatives with uncertainty; their
existence does not mean disambiguation is solved.

### Settled: the IR permits, the profile restricts

Propositions-as-arguments belongs in the representation. A profile may restrict
which features it supports. A consumer must disclose those restrictions rather
than flattening an unsupported nested claim into an asserted fact.

### Settled: proposition identity is the design, not a tax on it

Identity is part of normalization, but its complete decision procedure is not
settled. Separate content identity, assertion identity, and occurrence identity
first. Equivalence must respect roles, scope, and resolved references.

### Settled 2026-09-12: predicate-local role definitions ground reusable role concepts

A reusable role vocabulary and a predicate's argument positions are related but
not identical semantic objects.

- A **role concept** such as agent, theme, recipient, source, goal, or instrument
  provides reusable semantic comparison across predicates when donor evidence
  warrants it.
- A **role definition** belongs to one predicate/fact type. It carries the
  local role identity/name, player/filler restrictions, cardinality and
  constraint participation, and may ground to one reusable role concept.
- Two local roles may ground to the same role concept without becoming the same
  argument position. Conversely, two predicates with the same player type do
  not acquire aligned roles merely by position or type.
- An n-ary fact/relation preserves the grouping of all role fillers as one
  proposition. Binary edges are allowed as declared projections where useful;
  they are not the canonical source of participant grouping.

This refines the representation contract already supported by the fact-oriented
hypergraph brief. It does not make application workflow semantics, world-state
mechanics, or causal effects part of Linguistic Core. World Substrate's current
binding contract is a useful stress test: it can cite LC sense/role concepts
while keeping its causal class, bearer, mechanic, and interpretation limits in
the consumer profile.

### Settled 2026-09-13: the relation grammar is reusable; vocabulary ownership is not

The local-role model is a representation grammar, not a requirement that every
relation schema be owned by the `lc:` namespace. A downstream consumer may
declare a relation such as `ws:semantic_binding` with locally owned roles such
as `ws.roledef.semantic_binding.mechanic`. Those local roles may cite LC role
concepts or LC filler types when semantically warranted, but they need not force
a false global grounding.

This preserves two boundaries at once:

- Linguistic Core owns the formal grammar for role-typed relation schemas and
  the reusable semantic vocabulary it actually publishes.
- Consumers own application relation schemas, application-local filler types,
  workflow/mechanic semantics, and execution authority. A consumer schema does
  not become LC vocabulary merely because it is expressed in the LC grammar.

The first construction probe uses World Substrate's semantic-binding contract.
Its `mechanic` role remains explicitly consumer-owned consequence authority;
representing that role does not say what effects the mechanic causes.

### Settled 2026-09-13: grouped relation assertions are first-class fillers

A relation schema describes a proposition type; a relation assertion gives one
grouped proposition an identity and explicit role bindings. That assertion may
then fill a role in another relation. This is the objectification boundary the
fact-oriented design requires.

The construction contract therefore distinguishes:

- the relation schema and its locally owned role definitions;
- one relation assertion identity;
- role bindings within that assertion; and
- a filler reference that may point to an external semantic object or to another
  relation assertion.

When a role's declared filler type is itself a known relation schema, a plain
reference is insufficient: the filler must point to an assertion of that schema.
This preserves participant grouping and prevents a binary projection from
silently substituting for the richer fact. A World Substrate probe demonstrates
`ws:causal_event` referring to an objectified `ws:semantic_binding` assertion.

This is representation, not truth or execution. Objectifying a semantic binding
does not make its mechanic causal in the real world, nor does it transfer World
Substrate's commit authority into Linguistic Core.

### The mapping relation vocabulary

Each mapping must specify its source and target kinds, direction, conditions,
role transformations and permitted composition. The compiler also records `instanceOf` for WordNet
senses that denote members of SUMO classes.

| Relation | Permitted interpretation | Must not imply |
|---|---|---|
| `exactMatch` | Equivalent meaning within a stated context, with validated role alignment and scope | Universal substitutability merely because a row exists |
| `closeMatch` | Approximate correspondence for retrieval/review | Equality, bidirectional entailment, or transitive collapse |
| `narrowerThan` | A specialization; narrower-to-broader inference only when declared conditions and role mapping justify it | The reverse inference or deletion of the narrower assertion |
| `broaderThan` | The converse direction of the specialization relation | Broader-to-narrower inference |
| `instanceOf` | The source sense denotes an individual member of the target class | Subclass inclusion or equivalence to the class |
| `lexicalizes` | A lexical form/sense expresses a concept | Identity of the lexical entry and concept |
| `evokes` | A lexical unit evokes a frame | Equivalence of the frame and every evoking predicate |
| `roleEquivalentInContext` | Roles align under a specified predicate/context mapping | Global interchangeability of similarly named or numbered slots |
| `roleSpecializes` | A role is more specific in a stated context | Unconditional role equality |
| `incompatibleWith` | The proposed mapping is semantically incompatible in the declared scope | That two real-world events cannot both occur |

Converse and symmetric behavior additionally require explicit role
transformations. “Buy”/“sell” requires aligning buyer and seller under the
same transaction conditions, not blindly reversing all arguments. Symmetry
applies to declared roles of a predicate, not all its fillers.

The [WordNet compiler](../../src/linguistic_core/glazing_compiler_v1.py) reads
[SUMO's mapping operators](https://github.com/ontologyportal/sumo/blob/d7d8734f1288a1225f54f676a1501391f5b55f88/WordNetMappings/WordNetMappings30-verb.txt#L5-L13).
It maps `=`, `+` and `@` to `exactMatch`, `narrowerThan` and `instanceOf`,
respectively. The source reader preserves the complementary operators
`:`, `[` and `]` for inspection and excludes them from positive lookups.
The candidate reuses the pinned native SUMO links. The corrected translation
applies when compiling from WordNet.

The [build-time classifier](../../scripts/_build_lib/jev_sumo_router.py) can
abstain when no branch fits, or stop at a supported parent when no child
fits. The candidate retains the model assignments from the pinned input.
The additional `appendectomy.01 → Surgery` link is marked `curated_override`.

The [FrameNet roll-up](../../src/linguistic_core/v2_query.py) follows each
inheritance path separately. More than one role can arise in two ways.

- A predicate can leave the interpretation open. For `ascend.01`, the local
  `location` can identify a `Goal` or a `Source` in `Self_motion`.
- FrameNet itself can supply several targets for a single role. For example,
  `Cure.Treatment` maps to both `Cause` and `Means` in `Transitive_action`.
  Hierarchy edges store single targets in `role_transforms` and multiple
  targets in `role_alternatives`. The reader enumerates both through
  `role_pairs()`.

The reader keeps all surviving options in `role_targets` and returns only
single targets in `mapped_roles`. Once a path has lost a binding or introduced
ambiguity, convergence at a later step cannot restore strict eligibility.

`strict_projection=True` requires a verified `exactMatch` or `narrowerThan`
link, at least one local role, and inheritance that preserves distinct,
unambiguous bindings throughout the path. Other results are marked
`retrieval_only`. Even a strict match leaves scope and contextual conditions
for the consumer to verify.

## Proposed architecture

Keep three separable layers:

1. **Preserved donor records:** native identifiers, versions, definitions,
   roles, restrictions, native mappings, and retained examples where permitted.
2. **Canonical semantic layer:** stable `lc:` identities and the representation
   contract, including fact/relation schemas, predicate-local role definitions,
   reusable role concepts, proposition/occurrence/assertion identity, and scope.
   The relation-schema grammar may be reused by consumer-owned namespaces, but
   those consumer schemas remain outside the canonical LC vocabulary. No donor's identifiers alone define canonical identity.
3. **Versioned mapping/projection layer:** explicit relations from donor senses
   to canonical meanings and between canonical meanings, with provenance,
   conditions, review status, role transforms, and declared information loss.

WordNet supplies a lexical-sense layer, not a mandatory identity authority for
every entity, event, or proposition. VerbNet contributes role and alternation
structure; PropBank predicate-argument structure and its native links; FrameNet
frames and frame elements; SUMO ontological grounding. Their perspectives can
overlap without being interchangeable.

**Planned source choices are not installed capabilities.** Select exact
versions and fields in stage 2. Prefer a donor's explicit links as evidence
before generating replacements, but inspect what each link actually asserts:
an identifier correspondence alone does not prove aligned role semantics.

NomBank is **eligible for internal consideration**, following Brian's explicit
permission. Adoption is not decided. Evaluate its incremental nominal coverage,
the usable components, and the private/public artifact boundary before adding
it. Do not publish restricted source content, examples, or derived artifacts
whose distribution basis has not been established.

### Three defects, one cause: the import kept less than the source had

Shallow imports can lose the definitions needed to distinguish senses, preserve
roles, or judge frame mappings. Recovering source content is therefore a
prerequisite to trustworthy integration, not proof that all integration
problems disappear. Donor senses can still disagree or align only in context.
Argument number alone is not a cross-predicate semantic role.

## Canonicalization is the hard part, and there is evidence

Canonicalization should normalize equivalent expression while preserving
non-equivalent meaning. Similarity, entailment, and identity are different
operations and must not share a collapse rule.

### Settled 2026-09-07: what this object discards, and what it does not

The earlier user rulings remain binding:

1. **Coreference/entity resolution is upstream**, not a vocabulary capability.
   Construction assertions use controlled entity identities.
2. **Event and resulting state stay distinct and linked.** “Agreed to acquire”
   must never become “acquired”; planned, ongoing, completed, and resulting
   state descriptions retain their distinctions.
3. **Converse predicates remain distinct**, linked through conditional inference
   and explicit role alignments.
4. **“Acme sued Beta” and “Acme filed a lawsuit against Beta” normalize to
   `sue`** under the same reading and scope. This does not settle every nominal
   reference.
5. **Select the nearest predicate and retain residual meaning as prose when
   needed.** This remains allowed; residual prose is not automatically available
   to symbolic inference. A formal query must report the unsupported distinction
   rather than treating the approximation as exact.

Different donor rolesets are evidence to preserve a distinction, not a theorem
that no two records can ever align. Identical glosses do not prove identical
senses. Repair impoverished descriptions before proposing consolidation.

### Canonicalization is a choice, not a property

Keep the richest supported interpretation in the canonical object. A profile
can derive a coarser view, but the projection must identify omitted distinctions
and must not overwrite the richer original.

For example, “Acme bought Beta” may support “Acme acquired Beta” under the
appropriate acquisition sense and conditions. The reverse does not establish
purchase: acquisition can have other means. The two are not losslessly
interchangeable simply because the application wants one acquisition category.

## Canonical Probe

Starting state: the published 0.3.3 relation layer and the acquisition examples
below. Action: compile/load one explicitly selected pack closure, then request
each permitted or forbidden projection. Inspectable output: a retained report
showing the source meaning, target meaning, role transform, scope, decision, and
reason for every case. A reversed buyer/seller mapping is the negative case.
Passing this probe establishes the implemented mapping contract for these cases;
it does not establish complete linguistic coverage or downstream application
quality.

| Input/operation | Required behavior |
|---|---|
| “Acme acquired Beta” / “Beta's acquisition by Acme,” with the same resolved event and scope | Preserve one event reading across verbal and nominal expression |
| “Acme bought Beta” projected to acquisition | Permit only the supported direction/conditions; retain purchase-specific meaning in the original |
| Acquisition projected to purchase | Reject unsupported strengthening |
| “Acme sold Beta to Gamma” / “Gamma bought Beta from Acme,” same transaction | Align seller, buyer, and transferred object explicitly |
| Buyer and seller swapped accidentally | Detect the role mismatch |
| “Acme agreed to acquire Beta” / “Acme acquired Beta” | Preserve different modal/event commitments |
| “Acme denied that it acquired Beta” | Preserve attributed denial and embedded proposition; do not assert the acquisition |
| Same participants, two purchase occasions | Preserve distinct occurrences |
| Two sources report the same acquisition | Preserve separate support records, even if proposition content is shared |

The existing pair key remains useful source material, not unquestionable truth:
its “same-object” labels must be qualified by identity level and context before
reuse. Do not silently rescore old runs under the new interpretation.

## Use cases

The representation is intended to support paraphrase normalization, typed
retrieval, event/state comparison, provenance-aware claim aggregation,
contradiction analysis, and meaning-preserving projection. These are motivations
and downstream opportunities, not delivered application capabilities.

Claims about claims require nesting; contradiction analysis additionally needs
compatible subjects, times, scopes, and logical commitments. An attributed
possibility is not automatically contradicted by an assertion of actuality.

### Candidate applications (ideas, not claims)

These come from the design discussion recorded in the retired
`linguistic-vocabulary-research` repository (2026-09-04 to 2026-09-06). They are
proposed uses, not delivered capabilities, and nothing here has been measured
against this object. External facts cited below were taken from that discussion
and were not re-verified here.

**Uses that need breadth.** A small fixed vocabulary flattens the distinctions
these depend on.

- **Framing detection.** The same event described as an attack, a raid, or an
  operation is one event with three stances. Predicate choice carries the
  framing, so a rich vocabulary could make it measurable. The earlier discussion
  named an existing Iran-framing fixture (four federal instruments) as a
  bounded first test; whether framing detection recurs as a real workflow and
  beats a manual baseline was left open.
- **Gold-standard evaluation.** PropBank and FrameNet are answer keys written by
  linguists. A crosswalk to them would turn extraction quality from a judgment
  on a few paragraphs into a score over many expert-labeled sentences.
- **Cross-lingual comparison.** PropBank and FrameNet are reported to exist for
  other languages, which would let the predicate act as the shared layer for
  comparison across languages.
- **Obligation and compliance typing.** Regulations and contracts are dense with
  *must*, *shall*, *may* and *is exempt from*. Typing obligations would let a
  policy be checked against the regulation it claims to satisfy. This needs fine
  deontic distinctions that a small pack would not carry.
- **Agent interoperability.** One agent says `purchase`, another `acquisition`,
  a third `change_of_control`. A shared layer could record that these are the
  same concept and how their arguments correspond. The earlier discussion called
  this the most current framing and the least explored.

**Uses a small fixed vocabulary serves equally well:** cross-study comparison,
policy tracing, agent-memory durability, action grounding.

**Pattern (inference from the earlier discussion, not measured):** breadth pays
off where the task is comparison across something, such as sources, languages,
time, or schemes. A single project analyzing its own documents does not need it.

**The fuller list, grouped by what each needs from the object:**

- *Normalization, many phrasings to one representation.* Retrieval that treats
  "Microsoft's acquisition of X," "X was bought by Microsoft," and "Microsoft
  purchased X" as one thing; schema integration between organizations whose
  `Customer`, `Client` and `Account` differ; explainability that names the
  frame, sense and type two statements share instead of asserting similarity.
- *Interface, one representation to many systems.* Natural-language front ends
  where language compiles to a semantic form and then to a query or call,
  making the step auditable rather than prompt-dependent; agent
  interoperability as above; a semantic control plane for a composable software
  library, where capabilities declare what they provide and consume in shared
  terms.
- *Reasoning and state.* World modeling with events that carry preconditions and
  effects; planning as the same transition model read in reverse;
  counterfactual and scenario simulation over typed state; organizational
  digital twins where suppliers, contracts and obligations are live state.
- *Generation and evaluation.* Synthetic training data in which one formal
  representation yields many varied phrasings of the same meaning; benchmarks
  targeting sense distinction, role assignment, paraphrase equivalence and type
  consistency.

Most of these are normalization or interface uses. That suggests the object's
value is concentrated in being an interface, with the reasoning applications
downstream of it rather than beside it. This too is an inference from the
earlier discussion.

## Wikidata belongs in the design, scoped to states

The candidate includes 35 Wikidata properties and 103 SUMO state relations.
Seven Wikidata mappings reverse argument order when projected to SUMO. For
“Alice works for Acme”, `P108` takes Alice first, while `employs` takes Acme
first. The [state definitions](../../src/linguistic_core/state_relations_v1.py)
record this distinction in `sumo_relation_inverse`. Additional properties
and qualifiers require the same source and coverage checks.

## What the symbolic side can and cannot check

Separate domain constraints, schema/model-shape lint, and consumer enforcement
status. A represented type restriction is not evidence that extraction enforces
it. Report whether an operation is enforced, represented-but-not-enforced,
metadata-only, or unsupported.

A validator can check implemented type, role, scope, reference, and mapping
rules. It cannot infer truth from a source label or repair unknown semantics
by silently accepting them.

## Gaps this design does not currently address

Entity resolution, extraction policy, cross-document reconciliation, execution
of plans, world-state simulation, and production backend design remain outside
this repository. Their representational needs can inform the contract without
moving those runtimes here.

Time, quantities, process references, causal relations, and hypothetical
scenarios need explicit representational boundaries. Representing a causal
claim does not install a causal rule. A predicate never implies that a consumer
has installed effects, inertia, or an executable world model.

## The neurosymbolic question

A symbolic system needs explicit meanings and valid transformations if it is to
reason over normalized language. Linguistic Core supplies that foundation;
extraction, proof procedures, truth maintenance, and application behavior are
additional components.

Existing consumer experiments inform integration hazards. They do not establish
that this entire representation works, nor does a low use of one feature in one
corpus show that the feature should be removed from an application-independent
foundation. Comparative application tests are not the construction gate.

## Current Evidence

The [semantic preservation benchmark](../../evaluation/semantic_preservation/README.md)
compares both packs with the same reader. A full map binds every declared
local role, possibly with alternatives. A partial map omits some local roles.
An empty map binds none despite having roles available.

| FrameNet measure | `0.5.1` at `ce044d1` | `0.5.2` candidate |
|---|---:|---:|
| Predicates with a verified link | 5,306 | 5,311 |
| Verified links | 5,998 | 6,004 |
| Full role maps | 3,677 | 3,777 |
| Partial role maps | 2,231 | 2,139 |
| Empty role maps | 88 | 86 |
| No local roles to map | 2 | 2 |
| Exact links missing at least one role | 158 of 564 | 70 of 560 |
| Default paths through at most three edges | 11,807 | 11,821 |
| Strict paths through at most three edges | 936 | 899 |

Of the 158 incomplete exact links in the input, 84 now cover all local
roles and retain the exact classification. Four became approximate matches.
The remaining 70 still omit roles. For example, when Alice borrows a book
from Bob, `Borrowing → Receiving` preserves Alice, Bob and the book.
The hierarchy supplies no target for collateral. The reader reports this
omission and excludes the path from strict projection.

The [consistency check](../../evaluation/semantic_preservation/consistency.py)
compares the same local role at the same destination across paths that use
verified `exactMatch` or `narrowerThan` links and inheritance. It follows all
routes without repeated frames. Two complete routes conflict when their
target sets have no role in common. The check counts partially preserved
alternatives separately and cannot compare a role that disappears entirely.

The input had 10 conflicts across six predicates in 181 fully comparable
pairs, plus eight partial comparisons. The candidate had no conflicts in
169 fully comparable pairs, plus ten partial comparisons. Eligibility
depends on the mapping type. For example, `stop.01` can mean stopping
work or halting motion. Both routes remain available as `closeMatch` for
retrieval and fall outside this check. Including approximate links yields
five conflicting comparisons that need contextual interpretation.

In “Alice escaped from prison”, the direct `Departing` link
identifies Alice as the moving entity. The path through `Escaping` must also
map Alice to `Theme` and the prison to `Source`. Assigning Alice to `Vehicle`
would preserve a binding while changing her role to the means of transport.

Reversing link order, role keys and hierarchy rows together left both default
and strict results unchanged for all 9,435 predicates. The candidate passed
all 19 development controls. These examples await independent human
review and cannot estimate accuracy on unseen predicates.

The [source check](../../evaluation/semantic_preservation/SOURCE_CHECK.md)
compares frame names and role inventories with manually annotated FrameNet
examples for verbs with unique names in both inventories, excluding reviewed
predicates and development controls. This measures overlap with a donor
source. It cannot establish that each local argument fills the correct role
in a sentence.

### Known gaps in the current integration

- Full source-preserving WordNet/VerbNet integration is planned, not achieved by
  having imported the earlier selected donor predicates.
- Role correspondences derived from matching PropBank argument positions need
  semantic checking. The current derivation script has explicit divergent-role
  exceptions; positional agreement is a proposal mechanism, not certification.
- The published pack does not yet expose the settled predicate-local
  `RoleDefinition` shape uniformly. Existing reusable role ids and
  `predicate_role_edges` are useful source structure, but generic
  `relation_argN` positions and global role ids alone cannot carry the complete
  local name/grounding/player/cardinality contract now required by the design.
- Candidate modifiers and value types are not equivalent to a published
  composed release. Do not import all candidates blindly: some roles already
  exist under identical or alternative identifiers.
- Current mapping/reachability scripts blur similarity, specialization, and
  equivalence, and mix versions/candidates through directory globs.
- Richer definitions, nominal coverage, scope representation, and explicit
  projection behavior remain construction work.

## Licensing

[ADR-0040](../adr/0040-sumo-module-licensing-publish-under-open-terms.md)
continues to govern the existing public artifact. No publication terms are
changed here, and rewriting glosses is **not** assumed to remove obligations
attached to donor-derived content or mappings.

Brian's internal-use allowance makes NomBank eligible, not selected and not
cleared for public redistribution. Any selected internal-only inputs and their
outputs must remain outside the public build until their publication basis is
established. Record rights metadata per pinned component rather than assigning
one assumed license to a resource name.

SemLink has no newly adopted permission or dependency in this plan. Existing
source records should be accounted for before asserting complete exclusion.
Unresolved distribution/compatibility questions remain at the publication
boundary; they are not a reason to block permitted internal design work.

## Failure modes, prevention, and recovery

These stable IDs preserve references from the design log. Historical measured
rates belong to the cited runs, not to an unqualified present-tense score.

| IDs | Failure to prevent | Current disposition and construction response |
|---|---|---|
| VF-01, VF-10 | Wrong frame mapping or uncalibrated confidence presented as reliable | Historical frame-layer evidence below; preserve full definitions, review mappings, and do not equate confidence with correctness |
| VF-02 | Identical shallow glosses obscure different senses | Restore definitions and sense provenance; do not merge by gloss equality |
| VF-03 | Missing donor fields or representation features silently lose meaning | Reconcile selected source fields; separately specify universal modifiers and scope, rather than pretending every feature lives in frame files |
| VF-04 | Required relations cannot be represented | Relation sections ship in 0.3.3; operational semantics are still incomplete |
| VF-05 | Nominal reference is unsupported | Cover nominal constructions explicitly; internal NomBank is an optional candidate |
| VF-06, VF-07 | Over-collapse or under-collapse | Separate equivalence, entailment, and similarity; test roles and scope independently |
| VF-08 | Broader coverage creates unmanaged mapping ambiguity | Anticipated design tension; preserve source senses and explicit profiles |
| VF-09 | Incorrect cross-predicate role alignment | Published correspondences exist; argument positions alone do not validate them; predicate-local role definitions must preserve contextual identity before alignment |
| VF-11 | Donor assertion and model proposal have indistinguishable trust status | Keep derivation method, source provenance, and review status separate |
| VF-12 | Coverage is reported as correctness | Report denominator, dispositions, and quality evidence separately |
| VF-13 | Measurement survives without reproducible artifact | Retain inputs, outputs, versions, and scoring semantics; label superseded runs |
| VF-14 | Empty extraction silently means “nothing to say” | Consumer-owned behavior; integration probes must distinguish no content, unsupported meaning, and failure |
| VF-15 | Claims lack cross-document identity/reference support | Specify reference/identity contract here; reconciliation runtime remains consumer-owned |
| VF-16 | Role names are invented per extraction | Stable pack role concepts plus predicate-local role definitions; unsupported roles fail visibly |
| VF-17 | Entity-resolution errors are scored as vocabulary errors | Upstream responsibility; control resolved identities in construction assertions |
| VF-18 | Symmetry is missing or overgeneralized | Symmetric role pairs ship; enforce only declared role permutations |

Historical reachability and collapse scores cannot certify the revised semantics
until their directionality and exact-version handling are repaired. Preserve
the old artifacts unchanged and attach new results to their own contract/version.

## Open questions

These are construction decisions, not reopened questions about the goal:

- Does NomBank add enough distinct nominal structure to select it for the
  internal profile, and which components would that profile retain?
- What serialized identity/reference mechanism distinguishes proposition
  content, source assertion, and repeated event/process occurrences?
- What additive serialized shape introduces predicate-local role-definition
  identity, grounding, filler constraints, cardinality, and inheritance while
  preserving existing reusable role ids and consumer compatibility?
- How are mapping context, preconditions, role transforms, composition limits,
  and projection losses encoded and enforced?
- Which scope, quantity/unit, temporal, generic, and process features enter the
  first release, and what are their explicit unsupported cases?
- Which selected source components require a private overlay rather than
  participation in the public artifact?

Canonical-layer architecture, upstream coreference ownership, this repository's
compiler ownership, the local-role/global-role conceptual distinction, and the
right to build before application benchmarking are settled; they are not open
gates.

## Decisions and Assumptions

| Choice or uncertainty | Disposition | Reason / evidence | Affected boundary |
|---|---|---|---|
| Build the broad foundation before application comparison | `human_set` | Brian rejected downstream uplift as an admission test for constructing its prerequisite | initiative outcome and sequencing |
| Preserve donor meanings behind a canonical layer rather than flattening all sources | `human_set` | accepted design and current architecture | representation and integration |
| Predicate-local role definitions ground reusable role concepts | `human_set` | approved 2026-09-12 after reconciling the fact-oriented brief, LC's existing reusable roles, and World Substrate's real semantic-binding consumer | relation schema, role identity, M4 integration |
| World Substrate mechanics remain downstream of LC meaning | `human_set` | accepted World Substrate semantic/mechanical boundary; richer LC semantics must not imply persistence/effects/commit authority | cross-repo boundary |
| Relation-schema grammar may be reused by consumer namespaces | `agent_decided_reversible` | 2026-09-13 World Substrate stress test showed `lc:`-only local-role IDs cannot express a downstream schema without conflating grammar and vocabulary ownership | relation metamodel / consumer profiles |
| Run M1 before further bulk ingestion | `agent_decided_reversible` | the executable semantic contract is the first missing boundary and prevents new ambiguous rows | execution frontier |
| Reuse the current package/consumer seam without changing `onto-canon6` | `agent_decided_reversible` | a live pinned dependency already exists; this slice can prove the object through its own load boundary | reference observation |
| Select exact PropBank 3.4, FrameNet 1.7, and approved SUMO v2 components for the first release | `agent_decided_reversible` | they are already pinned, rights-dispositioned, and backed by retained structured evidence; unpinned candidates remain explicit exclusions | first-release inventory |
| NomBank may be evaluated only in a private internal profile | `human_set` | Brian authorized internal use but explicitly did not select it | source and publication boundary |
| The current pack can support M1 through additive candidate contracts | `assumption` | existing versioning and contract machinery suggest this; if false, M1 replans a new candidate pack shape without rewriting releases | active slice |
| Publication of NomBank-derived or other internal-only outputs | `human_required` | internal-use permission is not redistribution authority | release gate only |

## Course Controls

- **Continue** while each increment makes the acquisition report more complete
  or removes a demonstrated direct blocker to it.
- **Change tactics** after two supporting increments without a new inspectable
  report capability, or after three failures at the same semantic boundary
  without new evidence; return to the smallest real acquisition case.
- **Scale** from one example family to the two-axis coverage matrix only after
  M1's exact closure and negative case pass. Scale donor-by-donor, preserving a
  finite denominator and explicit unresolved states.
- **Reset the candidate, not the initiative**, if the representation cannot
  preserve identity/scope/role distinctions, exact compilation is not
  reproducible, or selected-source rights cannot be traced. Do not silently
  weaken the contract to keep a green score.
- **Stop and request human action** only for spend, publication/redistribution,
  a material outcome change, destructive migration, or a real concurrent-write
  collision. Application benchmark results may later change profiles or
  priorities; they do not invalidate the construction-first outcome by default.

## Decision

**Planning path: `durable_solo`.** One contributor directs reversible work that
continues across sessions, so the living design remains the one durable roadmap.
Do not add a work-unit graph, packet per slice, or separate roadmap. Reassess the
path for a slice that introduces concurrent writers, mutates an adopted shared
contract, performs a persistent migration, enters a governed registry, or makes
a consequential external change.

The construction-first outcome and five-stage sequence are accepted. No human
decision is required for the active slice. NomBank adoption and any publication
of internally sourced material remain later human-owned decisions.

**Human decisions:** the 2026-09-12 role-model review is incorporated: a
predicate/fact type owns local role definitions that may ground reusable LC role
concepts, and consumer mechanics remain downstream. The next human gate is only
encountered if a later milestone proposes selecting restricted NomBank
components, publishing an integrated release, or materially changing a consumer
contract.

Keep `0.3.3` pinned for existing consumers and construction probes. Use the
[review decisions](../../config/pack_052.json) to distinguish an unsupported
role from an omitted alignment. Prioritize independent review of corrected
links, ambiguous targets and remaining gaps. Keep incomplete paths visible
to retrieval and exclude them from strict projection.

## The sibling project, and why it is not a competitor

Linguistic Core owns the reusable vocabulary and source mappings. Semantic
Foundry and the requirement-to-runtime semantic compiler have complementary
representation/compiler concerns. Preserving source-native meaning behind
versioned canonical mappings is a shared principle, not an opposite architecture.
No current runtime/adoption claim about a sibling is made by this plan.

# Related work, and where the evidence lives

This section is a source map. Historical evidence informs the design without
becoming current execution authority. Re-read primary records before quoting
numbers or making present-tense claims about another repository.

## Prior design work on the same representation question

An earlier fact-oriented hypergraph compiler brief (removed from `docs/retired/`
and recoverable in Git history) established typed n-ary roles, objectification,
stable identities independent of display labels, human-readable readings, and
separation of domain constraints from schema lint and target enforcement. Its
PostgreSQL, MongoDB, GraphQL, and DSL plans did not transfer into this
vocabulary roadmap; its fact-type/role/objectification semantics are absorbed
into the canonical role model above.

## Local construction and integration evidence

- [v2 Evaluation Summary](../EVALUATION_SUMMARY.md): consolidated scoreboard
  across all seven retained v2 evaluations (full-scale Jev SUMO routing, `0.5.0`
  pack verification, Milestone B multi-event extraction, Milestone C 32-passage
  PoC benchmark, Milestone D messy multi-paragraph stress test, live
  Wikipedia cross-document comparison, and the 5-source UAP framing study).

- [`linguistic_core@0.5.0` verification report](../../evaluation/pack_050_verification/REPORT.md):
  end-to-end live check of `JevSumoRouter.from_pack()` over `0.5.0` (`6/6`
  bundled Call-1 scope, `7/7` contextualized idioms & multi-event reification,
  `5/8` direct `Relation` hits across `138` state relations).
- [Jev-only SUMO `Merge.kif` full-scale routing evaluation](../../evaluation/jev_sumo_full_v1/REPORT.md):
  full `9,435`-predicate + `35`-state benchmark using OpenRouter Jev
  (`~typesafe/jev-latest`) over unmodified SUMO `Merge.kif` (`0.851 F1` / `0.909`
  precision on the 62-pair in-scope key; `6/6` persistent states; zero keyword
  lookup and zero embeddings).
- [Canonicalization key and runs](../../evaluation/_archive/canonicalization/README.md):
  historical paraphrase judgments and scores. Reuse requires the identity,
  directionality, role, scope, and exact-version corrections above.
- [Frame-layer audit](../../evaluation/_archive/frame_layer/README.md): retained sample,
  judge output, and analysis. A sampled result is not a universal defect rate.
- [Consumer-wiring probes](../../evaluation/_archive/consumer_wiring/README.md):
  September 8 negation/value-kind probes against a public baseline and scratch
  overlay. They demonstrate scoped integration failures, not a production
  guarantee or the behavior of every negated statement.
- [Source coverage](../runs/artifacts/plan0147_source_coverage_v1.json) and
  [SUMO module publication v2](../runs/artifacts/plan0147_sumo_module_publication_v2.json):
  retained source inventory and ADR-0040 module dispositions. Earlier Plan 0147
  crosswalk coverage, quality preregistration, and quality harness JSON files
  were removed in commit `7ce4312` and remain recoverable in Git history.

## Cross-project sources

The [design log](DESIGN_LOG.md) retains the dated interpretation of July
`onto-canon6/document_map` work, September consumer wiring, and relation-layer
release evidence. Consumer runtime questions belong to their primary source,
not to this plan's historical account.

World Substrate is a current semantic consumer/testbed, not a scope authority
for Linguistic Core. Its primary [architecture](https://github.com/BrianMills2718/world-substrate/blob/main/docs/architecture.md),
[Decision 003](https://github.com/BrianMills2718/world-substrate/blob/main/docs/decisions/003-semantic-mechanical-boundary.md),
[semantic-binding contract](https://github.com/BrianMills2718/world-substrate/blob/main/docs/contracts/semantic-mechanical-binding-v0.md),
and [`SemanticBinding` implementation](https://github.com/BrianMills2718/world-substrate/blob/main/src/world_substrate/semantic.py)
show the boundary used in the 2026-09-12 stress test: LC sense/role identity is
reused while causal class, bearer, mechanic identity, interpretation limits,
and state mutation remain consumer-owned. `unheat` is deliberately left unbound
when the pinned LC vocabulary lacks an adequate reviewed sense, rather than
minting a local `lc:` term.

The source conversation lives at
`requirement-to-runtime-semantic-compiler/sources/semantic_interlingua_part1.md`.
The [vision knowledge index](https://github.com/BrianMills2718/vision/blob/main/wiki/index.md)
routes cross-project relationships; its summaries are not substitutes for
primary decisions. The previous full design is recoverable through the revision
linked in the log, including its older cross-project evidence inventory.

## External resources

These are donor discovery references, not pinned release inputs or a fresh
license opinion:

- [WordNet](https://wordnet.princeton.edu/) — lexical senses.
- [VerbNet](https://uvi.colorado.edu/) — verb classes, roles, and alternations.
- [PropBank frames](https://github.com/propbank/propbank-frames) — predicate-argument structure.
- [FrameNet](https://framenet.icsi.berkeley.edu/) — frames and frame elements.
- [SUMO](https://www.ontologyportal.org/) — ontological grounding.
- NomBank — optional internal nominal-structure donor; component/version
  selection remains open.