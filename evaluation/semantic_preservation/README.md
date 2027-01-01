# Semantic preservation

From the repository root, compare packs with the same offline reader.

```sh
uv run python -m evaluation.semantic_preservation.benchmark 0.5.0 0.5.1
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
