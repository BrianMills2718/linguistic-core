# Semantic preservation

From the repository root, compare packs with the same offline reader.

```sh
uv run python -m evaluation.semantic_preservation.benchmark 0.5.0 0.5.1 0.5.2
uv run python -m evaluation.semantic_preservation.benchmark --details
```

The first command compares data under the current code. It does not replay an older
reader. The second lists exact FrameNet links missing local roles in the default pack.
The [test](../../tests/packs/test_semantic_preservation.py) checks the default pack.
The command prints JSON even when historical packs fail individual controls.

## Evidence and scope

The 19 [regression controls](benchmark.py) were selected and checked by an AI agent
using the sources below. They include known failures used to develop the fixes.
The maintainer delegated the expected meanings to the reviewing agent. The cases have no independent human labels. Passing them cannot estimate accuracy on unseen data.

- **14 SUMO lookups.** Compare the PropBank senses in each pack's `predicates.jsonl`
  with [Merge.kif class descriptions](../../data/sumo_merge_kif.json). For example, an
  aftershock fits GeologicalProcess. Rain is a natural process without that requirement.
  Repairing a damaged object need not involve surgery. Borrowing requires temporary
  possession and does not imply a purchase.
- **Two FrameNet paths.** If Alice borrows a book from Bob, Alice is the recipient
  and Bob the donor. The same roles must survive when Bob lends Alice the book.
  Check `roles.jsonl` and the Borrowing → Receiving and Lending → Giving transformations
  in `hierarchy_edges.jsonl`. Receiving has no corresponding binding for collateral
  in this transform, so its omission must be explicit.
- **Three state projections.** Check argument order against the [curated definitions](../../src/linguistic_core/state_relations_v1.py).
  P108 maps an employee and employer to `employs(employer, employee)`.
  P361 and P527 describe opposite directions of the same part–whole relation.

## Interpreting the counts

Each verified FrameNet link counts once. A full map covers every declared local role.
A partial map covers some. Empty maps cover none despite having roles to map.
Predicates without roles are counted separately. The missing-role list supports review,
since a missing counterpart can be legitimate.

Each distinct path counts separately, even if two paths reach the same frame.
For every predicate the benchmark reverses link order, role keys and hierarchy rows,
then compares default and strict results with the originals. Strict paths must preserve
every participant, use only inheritance and start with a verified exact or narrower link.
These checks concern mapping structure. Consumers still have to validate scope and context.

## Comparing routes in FrameNet

```sh
python -m evaluation.semantic_preservation.consistency 0.5.1 0.5.2
python -m evaluation.semantic_preservation.consistency 0.5.2 --include-close --details
```

For each predicate, compare two ways to map the same participant to the
same frame. The audit follows inheritance to any depth without revisiting a
frame on a path. By default, both starting links must be verified exact or
narrower matches. Two surviving target sets conflict if they have no element
in common. A partially lost alternative counts separately. A wholly missing
role produces no comparison. Use the benchmark above to inspect omissions.

| Comparison | 0.5.1 | 0.5.2 |
|---|---:|---:|
| Fully comparable role pairs | 181 | 169 |
| Conflicts among those pairs | 10 | 0 |
| Partial comparisons | 8 | 10 |
| Conflicts including approximate links | 42 | 5 |

Different links qualify in each version. Both using and excluding approximate
links matter. For example, the person who escapes now maps to Theme in
Departing, whether reached directly or through Escaping. For `stop.01`, the
activity stopped and the entity that stops moving are distinct readings.
Their paths remain available for retrieval. Neither permits strict projection.

Five differences remain when approximate links are included. Two arise when
`award.01` links a reason to an event in one frame and an explanation in another.
For `join.01` the string can be an instrument or a means. For `tie.01` it may
be the fastener or the manipulated object. The fifth is the stopping example.
Consumers need context before choosing one of those readings. The
[pack tests](../../tests/packs/test_pack_052.py) fail if this set changes.

## Coverage and role evidence

The [review ledger](../../config/pack_052.json) records all 158 incomplete
exact links from 0.5.1. Of these, 84 now cover every local role and retain
the exact label, 70 still lack a counterpart and four are classified as
approximate. Of the 21 originally missing a single ARG0 or ARG1 and having
an inheritance edge, 17 now bind that participant. In `congregate.01`,
`edge.03`, `follow.01` and `snooze.01` the frame lacks the corresponding role.
A complete map can still have alternatives.

The review also checked the 81 verified role keys absent from their assigned
FrameNet 1.7 frames, including old Undergoer names. The compiler now draws
its candidate names from the [pinned inventory](../../config/framenet_17_elements.json).
The [source check](SOURCE_CHECK.md) compares other predicates with manual
FrameNet annotations. These checks have different populations and cannot
be combined into a single accuracy score.
