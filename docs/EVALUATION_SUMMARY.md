# v2 Evaluation Summary & Empirical Ledger

Consolidated scoreboard across all seven retained v2 evaluations on `linguistic_core@0.4.0` and `0.5.0`, linking directly to each retained report and JSON artifact.

---

## Consolidated Scoreboard

| Evaluation | Scope | Key Result | Measured Cost | Primary Artifact |
| --- | --- | --- | ---: | --- |
| **1. Full-Scale Jev SUMO Benchmark (`0.4.0`)** | 66 paraphrase pairs (`62` clean in-scope) + 24 idiom/state/core sentences over all `9,435` predicates | **`0.851 F1`** (`0.909` precision, `2` FPs) combining Jev top-1 routing + `claude-haiku-5.5` role/scope extraction; **`6/6`** states (`100%`) | `$0.069` (`$0.034` Jev + `$0.030` Haiku + `$0.005` 24-sent) | [evaluation/jev_sumo_full_v1/REPORT.md](../evaluation/jev_sumo_full_v1/REPORT.md) |
| **2. `0.5.0` Pack & Router Verification** | 6 flagship scope contrasts + 7 contextualized idioms / two-span reification cases + 8 state tests | **`6/6`** bundled Call-1 scope; **`7/7`** contextual idioms & reification (`called off` -> `affirmed`); **`7/8`** states direct (`5/8`) or cross-linked (`2/8`) | `$0.011` (`2.35s`) | [evaluation/pack_050_verification/REPORT.md](../evaluation/pack_050_verification/REPORT.md) |
| **3. Milestone B Multi-Event Verification** | 6 raw passages (2-sentence idioms, nested cancellation/announcement/denial, multi-state) through `MultiEventExtractor` | **`16` assertions**, **`4` nested `relation_assertion` links**, `0` `NONE` routes; prior-sentence idioms flipped cleanly (`fire.02` vs `give.01`) | `$0.009` (`20.0s`) | [evaluation/milestone_b_multi_event/REPORT.md](../evaluation/milestone_b_multi_event/REPORT.md) |
| **4. Milestone C Multi-Sentence PoC Benchmark** | 32 unique multi-sentence passages across 4 independent slices (idioms, nesting+scope, states, cross-passage matching) | **`9/10` strict (`10/10` semantic)** prior-sentence idioms; **`6/6`** nested links; **`6/6`** nested scope; **`8/8`** states; **`8/8` (`F1=1.000`)** cross-passage matching; `1/140` (`0.7%`) bare pronouns | `$0.062` (`29.2s`) | [evaluation/milestone_c_poc/REPORT.md](../evaluation/milestone_c_poc/REPORT.md) |
| **5. Milestone D Wild Multi-Paragraph Stress Test** | 6 messy real-world style passages (Slack thread, SEC M&A filing, 2-paragraph news, clinical abstract, regulatory clause, biography) | **`58` assertions**, **`16` nested links**, `0` `NONE` routes, `49/53` (`92.5%`) extracted predicates already FrameNet-linked | `$0.033` (`19.7s`) | [evaluation/milestone_d_wild_text/REPORT.md](../evaluation/milestone_d_wild_text/REPORT.md) |
| **6. Live Public Wikipedia Evaluation** | 6 unscripted English Wikipedia summaries (CC BY-SA 4.0) + cross-article `compare_graphs()` | **`52` assertions**, **`4` nested links**, `0` `NONE` routes; `WhatsApp <-> Meta_Platforms` matched on `lc.state:owned_by` (`overlap=1.0`, `0` FPs) | `$0.033` (`18.4s`) | [evaluation/real_wikipedia_eval/REPORT.md](../evaluation/real_wikipedia_eval/REPORT.md) |
| **7. Multi-Source UAP Framing & Contradiction Study** | 5 contrasting CC BY-SA Wikipedia excerpts on the UFO/UAP reverse-engineering core story + all `10` cross-source pairs (`compare_graphs()`) | **`97` assertions**, **`35` nested attribution/event links**, `0` `NONE` routes; **`4` strict participant-anchored matches (`0` FPs, `3` framing shifts; `lc:microblog.01` `broaderThan` excluded by default)**; **`22`** shared FrameNet frames (`Eclipse` unified `conceal`/`hiding`/`shielded`/`obscure` across all `5` sources); exposed cross-doc entity coreference boundary (`UFO`/`UAP`, `U.S. federal government`/`AARO`/`DOD`) | `$0.056` (`39.3s`) | [evaluation/uap_framing_study/REPORT.md](../evaluation/uap_framing_study/REPORT.md) |

---

## Concrete Bugs Caught and Fixed Through Evaluation

Every later evaluation caught real systemic defects that earlier clean tests missed:

1. **Paraphrase roll-up over-collapse (`0.4.0`):** `hire.01` and `fire.02` collided at `Intentionally_affect` (`725`), `Intentionally_act` (`1,406`), and `Transitive_action` (`1,718`) -> fixed via measured `max_target_fanout` in `LinguisticCoreV2.roll_up()`.
2. **Call-1 double-negation (`0.5.0` initial verification):** `"called off"` (`abort.01`) received `polarity="negated"` (`0.87`) -> fixed in `_POLARITY_CRITERIA` by separating outer-action occurrence from embedded argument negation.
3. **Dense-leaf target-focus bleed (`Milestone D`):** `_narrow_large_pool()` had hardcoded `"the main action in this sentence"`, pulling `"v4 migration"` into `defer.01` and `"hit quarterly targets"` into `miss.02` -> fixed by forwarding `focus_phrase` (with regression test).
4. **Merged control verbs & modal spans (`Milestone D`):** `"agreed to acquire"`, `"threatened to block"`, and `"must report"` collapsed into single spans -> fixed in Stage 1 decomposition rules.
5. **Domain-narrow state cross-links (`Milestone D`):** `head.01` cross-linked to `lc.state:head_of_government` on a private CEO -> fixed by requiring domain-scope equivalence (`33 -> 21` high-precision cross-linked states).
6. **Long-passage context dilution (`Milestone D`):** `"the healthcheck missed it"` inside a 4-sentence Slack thread diluted into `detect.01` -> fixed via `select_local_context()` (`[prev_sentence, target_sentence]` -> `lc:overlook.01`).
7. **Character-substring participant false positive (`Live Wikipedia`):** `"He"` matched `"The company"` via `"he"` inside `"the"` -> fixed in `graph_compare.py` by whole-token matching excluding bare pronouns from matching named entities.
8. **Cross-graph bare-pronoun & local event-ID collisions (`UAP Framing Study`):** Unresolved `"He"` (Grusch) matched `"he"` (Kirkpatrick), and graph-local nested pointers (`event:e13`, `event:e19`, `event:e3`) collided by raw ID string across independent graphs -> fixed in `graph_compare.py` by forbidding bare pronouns on either side and resolving `event:<id>` fillers via participant-checked child-assertion comparison (bringing anchored cross-entity FPs from `6` to `0` and dropping `2` ungrounded bare-pronoun hits; `13 -> 5` anchored hits, with unit regression tests).
