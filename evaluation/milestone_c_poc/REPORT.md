# Milestone C — Multi-Sentence End-to-End Proof-of-Concept Benchmark

- **Pack:** `linguistic_core@0.5.0` (`9,435` predicates, `5,932/6,024` FrameNet role maps, `138` state relations, `33` cross-linked states)
- **Pipeline:** `MultiEventExtractor` (`anthropic/claude-haiku-5.5` Stage 1 + OpenRouter Jev `~typesafe/jev-latest` Stages 2–3) + `LinguisticCoreV2.roll_up(max_target_fanout=100)`
- **Scale & Cost:** `32` unique multi-sentence passages extracted independently in `29.15s` wall time, **`$0.06211` total** (`Stage 1 LLM: $0.01052`, `Jev Stages 2+3: $0.05159`)
- **Upstream coreference note:** `1 / 140` (`0.7%`) extracted entity arguments were bare unresolved pronouns (`it`, `she`, `he`, `they`).

## Scoreboard

| Slice | Metric | Score |
| --- | --- | --- |
| **1. Prior-sentence context idioms** | Correct sense selected (5 contrasting pairs) | **`9 / 10`** |
| **2. Multi-sentence nested events** | Structural `relation_assertion` link (`e_outer -> e_inner`) | **`6 / 6`** |
| **2. Multi-sentence nested events** | Outer + embedded scope (`polarity` + `modality`/`aspect`) | **`6 / 6`** |
| **3. Persistent states & verb cross-links** | Target states found directly or via `related_predicate_ids` | **`8 / 8`** |
| **4. Independent cross-passage matching** | Accuracy on 4 paraphrases + 4 hard negatives | **`8 / 8`** (F1=`1.000`, P=`1.000`, R=`1.000`) |

## Slice 1 — Prior-Sentence Idiom Disambiguation

| Case | Kind | Target Span | Observed ID | Result | Diagnostic |
| --- | --- | --- | --- | --- | --- |
| `ID01_ax_fire` | `idiom` | `gave Jane the ax` | `lc:fire.02` | PASS | `ok` |
| `ID02_ax_give` | `literal` | `gave` | `lc:give.01` | PASS | `ok` |
| `ID03_letgo_fire` | `idiom` | `let go` | `lc:fire.02` | PASS | `ok` |
| `ID04_letgo_release` | `literal` | `let Jane go` | `lc:release.01` | PASS | `ok` |
| `ID05_plug_cancel` | `idiom` | `pulled the plug on` | `lc:abort.01` | PASS | `ok` |
| `ID06_plug_unplug` | `literal` | `pulled the plug from the wall outlet` | `lc:unplug.01` | PASS | `ok` |
| `ID07_walk_abandon` | `idiom` | `walked away from` | `lc:backpedal.01` | MISS | `stage2_outside_expected` |
| `ID08_walk_literal` | `literal` | `walked away from` | `lc:depart.01` | PASS | `ok` |
| `ID09_step_resign` | `idiom` | `stepped down` | `lc:resign.01` | PASS | `ok` |
| `ID10_step_descend` | `literal` | `stepped down` | `lc:descend.01` | PASS | `ok` |

## Slice 2 — Multi-Sentence Nested Events & Scope

| Case | Outer Event | Outer Scope | Inner Event | Inner Scope | Nested Link | Scope Match |
| --- | --- | --- | --- | --- | --- | --- |
| `NS01_cancel_merger` | `lc:abort.01` | `affirmed/actual/completed` | `lc:merge.01` | `negated/planned/prospective` | PASS | PASS |
| `NS02_deny_acquire` | `lc:refute.01` | `affirmed/actual/completed` | `lc:acquire.01` | `negated/actual/completed` | PASS | PASS |
| `NS03_announce_acquisition` | `lc:announce.01` | `affirmed/actual/completed` | `lc:acquire.01` | `affirmed/actual/completed` | PASS | PASS |
| `NS04_agree_acquire` | `lc:agree.01` | `affirmed/agreed/prospective` | `lc:acquire.01` | `affirmed/agreed/prospective` | PASS | PASS |
| `NS05_fail_acquire` | `lc:undertake.01` | `negated/attempted/completed` | `lc:acquire.01` | `negated/attempted/prospective` | PASS | PASS |
| `NS06_suggest_may_acquire` | `lc:indicate.01` | `affirmed/possible/completed` | `lc:acquire.01` | `affirmed/possible/prospective` | PASS | PASS |

## Slice 3 — Persistent States & Cross-Links

| Passage | Expected State | Result | Matched Via |
| --- | --- | --- | --- |
| `ST01_work_hq` | `lc.state:employer` | PASS | `direct` |
| `ST01_work_hq` | `lc.state:headquarters_location` | PASS | `direct` |
| `ST02_employ_own` | `lc.state:employer` | PASS | `direct` |
| `ST02_employ_own` | `lc.state:owned_by` | PASS | `direct` |
| `ST03_live_wear` | `lc.state:inhabits` | PASS | `direct` |
| `ST03_live_wear` | `lc.state:wears` | PASS | `cross_link:lc:wear.01` |
| `ST04_contain_believe` | `lc.state:contains` | PASS | `direct` |
| `ST04_contain_believe` | `lc.state:believes` | PASS | `cross_link:lc:believe.01` |

## Slice 4 — Independent Cross-Passage Paraphrase Matching

| Pair | Expected | Observed | Result | Reason | Pred A vs. Pred B |
| --- | --- | --- | --- | --- | --- |
| `P01_bought_vs_acquisition` | `MATCH` | `MATCH` | PASS | `shared_frame(Getting)` | `lc:buy.01` vs `lc:acquire.01` |
| `P02_ax_vs_fired` | `MATCH` | `MATCH` | PASS | `shared_id(lc:fire.02)` | `lc:fire.02` vs `lc:fire.02` |
| `P03_works_for_vs_employs` | `MATCH` | `MATCH` | PASS | `shared_id(lc.state:employer)` | `lc.state:employer` vs `lc.state:employer` |
| `P04_murdered_vs_killed` | `MATCH` | `MATCH` | PASS | `shared_frame(Killing)` | `lc:murder.01` vs `lc:kill.01` |
| `N01_hired_vs_fired` | `NO_MATCH` | `NO_MATCH` | PASS | `no_semantic_overlap` | `lc:hire.01` vs `lc:fire.02` |
| `N02_acquired_vs_not_acquired` | `NO_MATCH` | `NO_MATCH` | PASS | `polarity_mismatch(affirmed!=negated)` | `lc:acquire.01` vs `lc:acquire.01` |
| `N03_acquired_vs_agreed` | `NO_MATCH` | `NO_MATCH` | PASS | `modality_aspect_mismatch(actual/completed!=agreed/prospective)` | `lc:acquire.01` vs `lc:agree.01` |
| `N04_ax_fire_vs_ax_give` | `NO_MATCH` | `NO_MATCH` | PASS | `no_semantic_overlap` | `lc:fire.02` vs `lc:give.01` |

Raw JSON artifact: `evaluation/milestone_c_poc/summary.json`.
