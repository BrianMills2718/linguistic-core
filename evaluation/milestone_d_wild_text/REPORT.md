# Milestone D (Phase 1) — Wild Multi-Paragraph Stress Test Report

- **Pack:** `linguistic_core@0.5.0` (`9,435` predicates, `5,932/6,024` FrameNet role maps, `138` states)
- **Pipeline:** `MultiEventExtractor` (`anthropic/claude-haiku-5.5` Stage 1 + OpenRouter Jev `~typesafe/jev-latest` Stages 2–3)
- **Totals across `6` messy passages (`19.66s`, `$0.03260`):** `58` assertions, `16` nested `relation_assertion` links, `5` direct states + `0` verb-state cross-links, `5` zero-binding assertions, `0` `NONE` routes, `4` predicates without a verified FrameNet link, `7/82` bare pronouns, `40` unmapped modifiers.

## W01_slack_incident — Messy Slack Engineering Incident Thread
> heads up — prod auth started throwing 502s around 2:15pm after the Redis config push. Maya rolled back the deploy at 2:22 and traffic recovered, tho we still haven't figured out why the healthcheck missed it. Dave said we should hold off on the v4 migration until postmortem is done, and Elena already pushed back on launching before Friday.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `started throwing` | `lc:malfunction.01` | `NO_FN` | `affirmed/actual/ongoing` | `worker_thing_malfunctioning` -> `prod auth`; `project_malfunctioning_as_what` -> `502s` | — | `around 2:15pm` (unmapped_modifier); `the Redis config push` (unmapped_modifier) |
| `e2` | `config push` | `lc:dispatch.01` | `yes` | `affirmed/actual/completed` | `entity_dispatched` -> `Redis config` | — | — |
| `e3` | `rolled back` | `lc:undo.01` | `NO_FN` | `affirmed/actual/completed` | `doer_of_deed_agent` -> `Maya`; `entity_undone` -> `the deploy` | — | `at 2:22` (unmapped_modifier) |
| `e4` | `recovered` | `lc:recover.01` | `yes` | `affirmed/actual/completed` | `that_which_was_sick_now_getting_better` -> `traffic` | — | `rolled back the deploy at 2:22` (unmapped_modifier) |
| `e5` | `figured out` | `lc:ascertain.01` | `yes` | `negated/attempted/prospective` | `ascertainer` -> `we`; `thing_figured_out` -> **`e6`** | — | — |
| `e6` | `missed` | `lc:overlook.01` | `NO_FN` | `affirmed/actual/completed` | `non_noticer_agent` -> `the healthcheck`; `thing_overlooked` -> `it` | — | — |
| `e7` | `said` | `lc:say.01` | `yes` | `affirmed/actual/completed` | `sayer` -> `Dave`; `utterance` -> **`e8`** | — | — |
| `e8` | `hold off` | `lc:defer.01` | `yes` | `affirmed/planned/prospective` | `agent_causer_of_delay` -> `we`; `event_delayed` -> **`e9`**; `delay_itself_ext_or_new_time` -> **`e10`** | — | — |
| `e9` | `v4 migration` | `lc:transition.01` | `yes` | `negated/planned/prospective` | `end_state` -> `v4` | — | — |
| `e10` | `is done` | `lc:through.01` | `yes` | `affirmed/actual/completed` | `entity_that_is_done_being_affected_effec` -> `postmortem` | — | — |
| `e11` | `pushed back` | `lc:oppose.01` | `yes` | `affirmed/actual/completed` | `opposer` -> `Elena`; `thing_opposed_to` -> **`e12`** | — | — |
| `e12` | `launching` | `lc:release.01` | `yes` | `negated/planned/prospective` | — | — | `before Friday` (unmapped_modifier) |

*Metrics:* `12` assertions, `5` nested links, `11` projected `RelationAssertionV1` (`omitted=1`, `degraded_refs=1`), `$0.01081`, `11.70s`.

## W02_sec_ma_filing — Dense SEC / M&A Corporate Filing Paragraph
> Pursuant to the Amended Merger Agreement dated October 14, 2025, Apex Holdings agreed to acquire all outstanding shares of Northstar Logistics for $420 million in cash, subject to European Commission clearance. However, following an investigation into regional freight monopolies, regulators threatened to block the transaction. On January 9, 2026, Apex's board voted to walk away from the deal and paid an $18 million breakup fee to Northstar, which remains headquartered in Rotterdam.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `Amended Merger Agreement` | `lc:assent.01` | `yes` | `affirmed/agreed/prospective` | — | — | `October 14, 2025` (unmapped_modifier) |
| `e2` | `agreed` | `lc:agree.01` | `yes` | `affirmed/agreed/prospective` | `agreer` -> `Apex Holdings`; `proposition` -> **`e3`** | — | `Amended Merger Agreement` (unmapped_modifier) |
| `e3` | `acquire` | `lc:acquire.01` | `yes` | `affirmed/agreed/prospective` | `agent_entity_acquiring_something` -> `Apex Holdings`; `thing_acquired` -> `all outstanding shares of Northstar Logistics`; `price_paid` -> `$420 million in cash` | — | `European Commission clearance` (unmapped_modifier) |
| `e4` | `clearance` | `lc:ratify.01` | `yes` | `negated/required/prospective` | `approver_agent` -> `European Commission` | — | — |
| `e5` | `investigation` | `lc:investigate.01` | `yes` | `affirmed/actual/completed` | `examined` -> `regional freight monopolies` | — | — |
| `e6` | `threatened` | `lc:threaten.01` | `yes` | `affirmed/actual/completed` | `agent_entity_making_a_threat` -> `regulators`; `threat` -> **`e7`** | — | `following an investigation into regional freight monopolies` (unmapped_modifier) |
| `e7` | `block` | `lc:block.01` | `yes` | `negated/possible/prospective` | `blocker_agent` -> `regulators`; `theme_action_or_object_being_stopped` -> `the transaction` | — | — |
| `e8` | `voted` | `lc:vote.01` | `yes` | `affirmed/actual/completed` | `voter` -> `Apex's board`; `candidate_or_ballot_issue` -> **`e9`** | — | `January 9, 2026` (unmapped_modifier) |
| `e9` | `walk away from` | `lc:bail_out.01` | `NO_FN` | `affirmed/actual/completed` | `abadoner_agent` -> `Apex's board`; `project_or_enterprise` -> `the deal` | — | — |
| `e10` | `paid` | `lc:pay.01` | `yes` | `affirmed/actual/completed` | `payer_or_buyer` -> `Apex`; `money_or_attention` -> `$18 million breakup fee`; `person_being_paid_destination_of_attenti` -> `Northstar` | — | `January 9, 2026` (unmapped_modifier) |
| `e11` | `remains headquartered in` | `lc.state:headquarters_location` | `state` | `affirmed/actual/ongoing` | `organization` -> `Northstar`; `location` -> `Rotterdam` | — | — |

*Metrics:* `11` assertions, `3` nested links, `10` projected `RelationAssertionV1` (`omitted=1`, `degraded_refs=0`), `$0.00559`, `9.61s`.

## W03_journalism_claims — Two-Paragraph Investigative News (Conflicting Claims & Attribution)
> Three former engineers alleged in court filings on Monday that Veridian Corp knowingly shipped defective battery packs to European automakers throughout 2024. According to the complaint, internal safety tests had flagged overheating risks months earlier, yet executives buried the findings to hit quarterly targets.  In a statement issued Tuesday morning, Veridian strongly denied the allegations and insisted that every unit met EU safety standards. The company also claimed that the plaintiffs had been terminated for poor performance rather than whistleblowing.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `alleged` | `lc:allege.01` | `yes` | `affirmed/actual/completed` | `speaker_alleger` -> `Three former engineers`; `utterance_allegation` -> **`e2`** | — | `court filings` (unmapped_modifier); `on Monday` (unmapped_modifier) |
| `e2` | `shipped` | `lc:ship.01` | `yes` | `affirmed/actual/completed` | `sender` -> `Veridian Corp`; `package` -> `defective battery packs`; `recipient` -> `European automakers` | — | `throughout 2024` (unmapped_modifier); `knowingly` (unmapped_modifier) |
| `e3` | `flagged` | `lc:alert.01` | `yes` | `affirmed/actual/completed` | `entity_giving_warning` -> `internal safety tests`; `warning` -> `overheating risks` | — | `months earlier` (unmapped_modifier) |
| `e4` | `buried` | `lc:conceal.01` | `yes` | `affirmed/actual/completed` | `agent_concealer` -> `executives`; `thing_hidden` -> `the findings` | — | `to hit quarterly targets` (unmapped_modifier) |
| `e5` | `hit` | `lc:achieve.01` | `yes` | `affirmed/actual/completed` | `achiever` -> `executives`; `thing_achieved_gotten_accomplished` -> `quarterly targets` | — | — |
| `e6` | `denied` | `lc:refute.01` | `yes` | `affirmed/actual/completed` | `denier_prover_agent` -> `Veridian`; `entity_refuted` -> `the allegations` | — | `strongly` (unmapped_modifier); `In a statement issued Tuesday morning` (unmapped_modifier) |
| `e7` | `insisted` | `lc:assert.02` | `yes` | `affirmed/actual/completed` | `speaker_asserter` -> `Veridian`; `utterance_claim` -> **`e8`** | — | `In a statement issued Tuesday morning` (unmapped_modifier) |
| `e8` | `met` | `lc:fulfill.01` | `yes` | `affirmed/actual/completed` | `fulfiller` -> `every unit`; `promise_contract_unresolved_issue` -> `EU safety standards` | — | — |
| `e9` | `claimed` | `lc:claim.01` | `yes` | `affirmed/actual/completed` | `claimer_asserter` -> `The company`; `thing_claimed_asserted` -> **`e10`** | — | — |
| `e10` | `terminated` | `lc:terminate.02` | `yes` | `affirmed/actual/completed` | `ex_employee` -> `the plaintiffs` | — | `for poor performance` (unmapped_modifier); `rather than whistleblowing` (unmapped_modifier) |

*Metrics:* `10` assertions, `3` nested links, `10` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00471`, `7.50s`.

## W04_clinical_abstract — Clinical Trial Abstract (Passive Voice, Quantities, Negative Finding)
> In a double-blind trial involving 1,240 patients across twelve hospitals, daily administration of compound VX-9 reduced systolic blood pressure by an average of 9.4 mmHg over sixteen weeks compared with placebo. Although the drug was well tolerated by older adults, it did not significantly lower cholesterol levels, and researchers cautioned that long-term renal effects remain unknown.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `trial` | `lc:experiment.01` | `yes` | `affirmed/actual/completed` | `experimental_method` -> `double-blind`; `experimental_subject` -> `1,240 patients` | — | `twelve hospitals` (unmapped_modifier) |
| `e2` | `administration` | `lc:administer.01` | `yes` | `affirmed/actual/completed` | `entity_administered` -> `compound VX-9` | — | `daily` (unmapped_modifier) |
| `e3` | `reduced` | `lc:reduce.01` | `yes` | `affirmed/actual/completed` | `agent` -> **`e2`**; `logical_subject_patient_thing_falling` -> `systolic blood pressure`; `ext_amount_fallen` -> `an average of 9.4 mmHg` | — | `over sixteen weeks` (unmapped_modifier); `placebo` (unmapped_modifier) |
| `e4` | `tolerated` | `lc:compatible.01` | `yes` | `affirmed/actual/completed` | `first_compatible_thing` -> `the drug`; `other_compatible_thing_compatible_with_w` -> `older adults` | — | — |
| `e5` | `lower` | `lc:reduce.01` | `yes` | `negated/actual/completed` | `agent` -> `it`; `logical_subject_patient_thing_falling` -> `cholesterol levels` | — | `significantly` (unmapped_modifier) |
| `e6` | `cautioned` | `lc:warn.01` | `yes` | `affirmed/actual/completed` | `entity_giving_warning` -> `researchers`; `warning_impelled_action` -> **`e7`** | — | — |
| `e7` | `remain unknown` | `lc:uninformed.01` | `yes` | `affirmed/actual/ongoing` | `information_subject_matter` -> `long-term renal effects` | — | — |

*Metrics:* `7` assertions, `2` nested links, `7` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00421`, `4.73s`.

## W05_regulatory_clause — Regulatory Compliance Clause (Deontic Obligations & Exceptions)
> Under Section 12(b), every licensed carrier must report any data breach affecting more than 500 customers within 72 hours of discovery. Contractors shall not retain personal records after termination of the service agreement, except where retention is required by federal tax law. Small regional operators with fewer than twenty employees are exempt from the quarterly audit requirement.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `report` | `lc:report.01` | `yes` | `affirmed/required/prospective` | `reporter` -> `every licensed carrier`; `theme_what_is_reported` -> **`e2`** | — | `within 72 hours of discovery` (unmapped_modifier) |
| `e2` | `data breach` | `lc:crisis.01` | `yes` | `affirmed/possible/prospective` | `experiencer_of_crisis` -> `more than 500 customers` | — | — |
| `e3` | `discovery` | `lc:discover.01` | `yes` | `affirmed/actual/completed` | — | — | — |
| `e4` | `retain` | `lc:keep.01` | `yes` | `negated/required/prospective` | `keeper` -> `Contractors`; `thing_kept` -> `personal records` | — | `after termination of the service agreement` (unmapped_modifier); `where retention is required by federal tax law` (unmapped_modifier) |
| `e5` | `termination` | `lc:terminate.01` | `yes` | `affirmed/possible/prospective` | `thing_ending` -> `the service agreement` | — | — |
| `e6` | `required` | `lc:compulsory.01` | `yes` | `affirmed/required/prospective` | `thing_that_is_required` -> **`e7`** | — | `federal tax law` (unmapped_modifier) |
| `e7` | `retention` | `lc:recordkeeping.01` | `yes` | `negated/required/prospective` | — | — | — |
| `e8` | `exempt` | `lc:optional.01` | `yes` | `affirmed/actual/ongoing` | `who_what_arg1_is_not_necessarily_require` -> `Small regional operators with fewer than twenty employees`; `thing_that_is_not_required` -> **`e9`** | — | — |
| `e9` | `audit requirement` | `lc:audit.01` | `yes` | `negated/required/prospective` | — | — | `quarterly` (unmapped_modifier) |

*Metrics:* `9` assertions, `3` nested links, `6` projected `RelationAssertionV1` (`omitted=3`, `degraded_refs=2`), `$0.00269`, `7.88s`.

## W06_bio_states — Biographical Wikipedia-Style Passage (Mixed States & Life Events)
> Born in Osaka in 1978, Kenji Sato studied aerospace engineering at Kyoto University before moving to Seattle in 2004. He founded Orbital Metrics in 2011 and served as its chief executive officer until stepping down in 2022. Sato is married to Dr. Hannah Lindqvist, owns a small vineyard in Oregon, and currently advises two clean-energy startups.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `Born` | `lc.state:place_of_birth` | `state` | `affirmed/actual/completed` | `person` -> `Kenji Sato`; `location` -> `Osaka` | — | `1978` (unmapped_modifier) |
| `e2` | `studied` | `lc:study.01` | `yes` | `affirmed/actual/completed` | `student` -> `Kenji Sato`; `subject` -> `aerospace engineering` | — | `Kyoto University` (unmapped_modifier) |
| `e3` | `moving to` | `lc:migrate.01` | `yes` | `affirmed/actual/completed` | `entity_in_motion` -> `Kenji Sato`; `destination` -> `Seattle` | — | `2004` (unmapped_modifier) |
| `e4` | `founded` | `lc:establish.01` | `yes` | `affirmed/actual/completed` | `agent_setter` -> `He`; `thing_set` -> `Orbital Metrics` | — | `2011` (unmapped_modifier) |
| `e5` | `served as chief executive officer` | `lc.state:chief_executive_officer` | `state` | `affirmed/actual/completed` | `organization` -> `Orbital Metrics`; `ceo` -> `He` | — | `until stepping down in 2022` (unmapped_modifier) |
| `e6` | `stepping down` | `lc:resign.01` | `yes` | `affirmed/actual/completed` | `resigner` -> `He` | — | `2022` (unmapped_modifier) |
| `e7` | `married to` | `lc.state:spouse` | `state` | `affirmed/actual/ongoing` | `subject` -> `Sato`; `object` -> `Dr. Hannah Lindqvist` | — | — |
| `e8` | `owns` | `lc.state:owned_by` | `state` | `affirmed/actual/ongoing` | `owned_entity` -> `a small vineyard`; `owner` -> `Sato` | — | `Oregon` (unmapped_modifier) |
| `e9` | `advises` | `lc:advise.01` | `yes` | `affirmed/actual/ongoing` | `entity_giving_advice` -> `Sato`; `entity_getting_advice_impelled_agent` -> `two clean-energy startups` | — | `currently` (unmapped_modifier) |

*Metrics:* `9` assertions, `0` nested links, `9` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00458`, `7.95s`.

