# Alignment with manual FrameNet annotations

The [offline check](source_check.py) compares the pack with FrameNet 1.7 annotations.
The reference comes from human annotators. It was produced independently of these
fixes, although the pack itself also uses FrameNet. These counts measure agreement with a
source. Estimating accuracy on new sentences requires a separate evaluation.

Use the external `framenet_v17.zip` listed in the [source manifest](../../config/linguistic_sources_v1.yaml).
The command checks its SHA-256 digest before reading XML. It downloads nothing and
outputs aggregate counts only.

```sh
export FRAMENET_17_ARCHIVE=/path/to/framenet_v17.zip
python -m evaluation.semantic_preservation.source_check "$FRAMENET_17_ARCHIVE" --version 0.5.1
python -m evaluation.semantic_preservation.source_check "$FRAMENET_17_ARCHIVE"
python -m pytest -q tests/packs/test_source_check.py
```

## Selection and counting

1. Count all lowercase, single-word verb lemmas whose verb alias refers to just
   one predicate in the pack. Require exactly one corresponding verb lexical unit
   (a word and sense) in FrameNet's full index. Bracketed sense
   qualifiers count against uniqueness. Both checks precede exclusions.
   A unique entry in each inventory can still refer to different senses.
2. Exclude predicates in the [0.5.2 review](../../config/pack_052.json), the
   [semantic controls](benchmark.py) and the predicates linked to the three
   state properties tested there. Use the same exclusions for both versions.
3. Require at least one frame element (participant or circumstance) marked on
   actual text in a `MANUAL` annotation. Omitted participants and automated
   annotations contribute no evidence.
4. Each eligible predicate counts once. A match means any verified direct link
   names the annotated frame, including approximate links. The remaining
   predicates have either another verified frame only or no verified frame.
5. For matched frames only, count distinct case-insensitive role names per
   predicate in the annotations, in the pack mapping, and in both. Repeated
   occurrences contribute once. A frame may have circumstances such as time
   that a predicate need not encode. Unobserved roles may be valid in other
   examples. Overlap cannot establish that the right person fills each role.

The exclusions prevent direct reuse of development cases. The restricted
vocabulary favors unambiguous names. Neither a frame match nor role overlap
proves logical entailment (that one meaning necessarily follows from another).

## Comparison

Packs 0.5.1 and 0.5.2 have the same counts after the exclusions. This is
expected because the reviewed predicates were removed. The result checks
for changes outside the reviewed set. It cannot measure the effect of the fixes.

There are 1,083 eligible verbs.
Of these, 922 have a verified link to the annotated frame, 34 have verified
links only to other frames and 127 lack a verified link. Among the matches,
the annotations contain 5,197 distinct role names counted per verb. The pack
maps 2,434, with 2,107 in common.

Reference data by Collin F. Baker, [FrameNet 1.7](http://framenet.icsi.berkeley.edu),
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). This check aggregates
annotation labels without reproducing sentences.
