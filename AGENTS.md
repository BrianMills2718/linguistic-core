# linguistic-core

A broad, honestly-sourced predicate and relation vocabulary compiled from SUMO,
PropBank and FrameNet, with a governed pipeline for compiling, verifying and
extending it. Split out of `onto-canon6` so it can be published and licensed
independently of any platform that consumes it.

## Project-information entrypoint

**[`docs/INDEX.md`](docs/INDEX.md) is this repository's auto-generated routing front door**
(rebuilt by `lockstep check project`; never edit directly), pairing [docs/GOAL.md](docs/GOAL.md),
[docs/architecture/arc42.md](docs/architecture/arc42.md), [docs/decisions/DECISIONS.md](docs/decisions/DECISIONS.md),
[docs/REVIEW_BRIEF.md](docs/REVIEW_BRIEF.md), and [docs/generated/files.md](docs/generated/files.md).
The formal semantic contract lives in [`docs/design/SEMANTIC_PREDICATE_VOCABULARY.md`](docs/design/SEMANTIC_PREDICATE_VOCABULARY.md)
with chronological history in [`docs/design/DESIGN_LOG.md`](docs/design/DESIGN_LOG.md) and historical/accepted numbered ADRs in `docs/adr/`.

## Read first

- **[`docs/INDEX.md`](docs/INDEX.md)** — auto-generated routing front door (goal, architecture diagram, decisions, open questions, Projection Flow Map, and [`docs/generated/files.md`](docs/generated/files.md); never edit directly, rebuilt by `lockstep check project`).
- `README.md` — what is here and how to build it.
- **`docs/GUIDE.md`** — complete technical reading guide (v2 pack guides, schema, evaluation history, ADRs `0040`–`0049`).
- **`docs/decisions/DECISIONS.md`** — single living decision register (`ADR-0040` licensing, `ADR-0049` pure vocabulary pack boundary, and ruled-out runtime options).
- **`docs/design/SEMANTIC_PREDICATE_VOCABULARY.md`** — the living design. What this
  vocabulary is becoming, what is settled, what is open, and where every piece
  of cited evidence lives. Read this before proposing any change to the pack's
  shape.
- `docs/design/DESIGN_LOG.md` — what changed in that design and why.
- `docs/adr/` — accepted decisions (`ADR-0040` licensing, `ADR-0049` pure vocabulary pack boundary; historical runtime exploration ADRs `0041`–`0048` superseded per `ADR-0049`).

## Working rules

**The design document is living, re-derived rather than appended.** On update,
re-read it in full and rewrite affected sections so it reads as current state.
An overturned claim is corrected or deleted, never left standing beside its
replacement. History goes in the design log, never in the design.

**Attribute precisely.** Keep "this source states", "this was measured", "this
is inference" and "this is contested" visibly distinct. Several positions in the
design were corrected after being stated confidently.

**Goal and intent statements get stricter handling than anything else here.**
They are the one thing that cannot be recovered from the current state of the
code, because the current state is what you would check them against. Any
inconsistency, ambiguity or open question touching what this object *is for*
must be recorded and surfaced immediately, never silently resolved and never
left to be caught on a later pass. A 2026-09-06 cold review found this document
asserting two incompatible things about whether the object is a merge — written
here, unnoticed through several revisions. Before editing a goal statement,
re-read the others.

**Cite the primary source, not the map.** The vision wiki's pages are derived
summaries that point at primary authorities. Reading a wiki page's one-line index
gloss and treating it as the content is how this design came to say a
neurosymbolic test found nothing when the record held a controlled positive, and
to assert that events carry effects when its only world-model consumer has an
accepted decision forbidding exactly that. Both times the primary was one hop
away. Follow the hop.

**Verify before recording.** Numbers should be checked against the thing they
describe, not relayed. Absence claims — "X does not exist", "nothing reads Y" —
are the class that has failed most often here; check them directly.

**Evidence belongs where it was produced.** This repository holds the vocabulary
and its design. Run records, traces and measurements from consumers are cited by
path, not restated as if produced here.

**Licensing is not incidental to this repository, it is a constraint on the
artifact.** PropBank's ShareAlike and SUMO's GPL modules independently prevent a
proprietary merged artifact. Any paid product is a separate layer that does not
redistribute licensed content — see ADR-0040 decision 7. Before adding a source,
read its actual license file or terms page; two planned resources were dropped
in 2026-09 precisely because "expected to be permissive" was wrong.

## Consumers

`onto-canon6` consumes this pack as a pinned external package. It is a consumer:
it cites this design and this design does not describe its runtime. Do not
resolve an onto-canon6 runtime question by changing the pack.
