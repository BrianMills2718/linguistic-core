# Milestone D (Phase 1) — Wild Multi-Paragraph Stress Test Report

- **Pack:** `linguistic_core@0.5.0` (`9,435` predicates, `5,932/6,024` FrameNet role maps, `138` states)
- **Pipeline:** `MultiEventExtractor` (`anthropic/claude-haiku-5.5` Stage 1 + OpenRouter Jev `~typesafe/jev-latest` Stages 2–3)
- **Totals across `6` messy passages (`18.38s`, `$0.02756`):** `60` assertions, `21` nested `relation_assertion` links, `7` direct states + `0` verb-state cross-links, `4` zero-binding assertions, `0` `NONE` routes, `4` predicates without a verified FrameNet link, `6/81` bare pronouns, `40` unmapped modifiers.

## W01_slack_incident — Messy Slack Engineering Incident Thread
> heads up — prod auth started throwing 502s around 2:15pm after the Redis config push. Maya rolled back the deploy at 2:22 and traffic recovered, tho we still haven't figured out why the healthcheck missed it. Dave said we should hold off on the v4 migration until postmortem is done, and Elena already pushed back on launching before Friday.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `started` | `lc:bud.01` | `yes` | `affirmed/actual/ongoing` | `thing_starting` -> `prod auth` | — | `throwing 502s` (unmapped_modifier) |
| `e2` | `throwing` | `lc:radiate.01` | `yes` | `affirmed/actual/ongoing` | `entity_emitting` -> `prod auth`; `thing_emitted` -> `502s` | — | `around 2:15pm` (unmapped_modifier); `the Redis config push` (unmapped_modifier) |
| `e3` | `Redis config push` | `lc:release.01` | `yes` | `affirmed/actual/completed` | `thing_released` -> `Redis config` | — | — |
| `e4` | `rolled back` | `lc:undo.01` | `NO_FN` | `affirmed/actual/completed` | `doer_of_deed_agent` -> `Maya`; `entity_undone` -> `the deploy` | — | `at 2:22` (unmapped_modifier) |
| `e5` | `recovered` | `lc:recover.01` | `yes` | `affirmed/actual/completed` | `that_which_was_sick_now_getting_better` -> `traffic` | — | — |
| `e6` | `figured out` | `lc:discover.01` | `yes` | `negated/attempted/prospective` | `finder` -> `we`; `thing_found_discovery` -> **`e7`** | — | — |
| `e7` | `missed` | `lc:detect.01` | `yes` | `affirmed/actual/completed` | `detector` -> `the healthcheck`; `detected` -> `it` | — | — |
| `e8` | `said` | `lc:say.01` | `yes` | `affirmed/actual/completed` | `sayer` -> `Dave`; `utterance` -> **`e9`** | — | — |
| `e9` | `hold off` | `lc:defer.01` | `yes` | `affirmed/planned/prospective` | `agent_causer_of_delay` -> `we`; `event_delayed` -> **`e10`**; `delay_itself_ext_or_new_time` -> **`e11`** | — | — |
| `e10` | `v4 migration` | `lc:overhaul.01` | `yes` | `negated/planned/prospective` | — | — | — |
| `e11` | `is done` | `lc:through.01` | `yes` | `affirmed/actual/completed` | `entity_that_is_done_being_affected_effec` -> `postmortem` | — | — |
| `e12` | `pushed back` | `lc:oppose.01` | `yes` | `affirmed/actual/completed` | `opposer` -> `Elena`; `thing_opposed_to` -> **`e13`** | — | `already` (unmapped_modifier) |
| `e13` | `launching` | `lc:release.01` | `yes` | `negated/planned/prospective` | — | — | `before Friday` (unmapped_modifier) |

*Metrics:* `13` assertions, `5` nested links, `11` projected `RelationAssertionV1` (`omitted=2`, `degraded_refs=2`), `$0.00694`, `12.69s`.

## W02_sec_ma_filing — Dense SEC / M&A Corporate Filing Paragraph
> Pursuant to the Amended Merger Agreement dated October 14, 2025, Apex Holdings agreed to acquire all outstanding shares of Northstar Logistics for $420 million in cash, subject to European Commission clearance. However, following an investigation into regional freight monopolies, regulators threatened to block the transaction. On January 9, 2026, Apex's board voted to walk away from the deal and paid an $18 million breakup fee to Northstar, which remains headquartered in Rotterdam.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `Amended Merger Agreement` | `lc:assent.01` | `yes` | `affirmed/actual/prospective` | — | — | `October 14, 2025` (unmapped_modifier) |
| `e2` | `agreed` | `lc:agree.01` | `yes` | `affirmed/agreed/prospective` | `agreer` -> `Apex Holdings`; `proposition` -> **`e3`** | — | — |
| `e3` | `acquire` | `lc:acquire.01` | `yes` | `negated/agreed/prospective` | `agent_entity_acquiring_something` -> `Apex Holdings`; `thing_acquired` -> `all outstanding shares of Northstar Logistics`; `price_paid` -> `$420 million in cash` | — | `Amended Merger Agreement` (unmapped_modifier) |
| `e4` | `subject to` | `lc.state:holds_obligation` | `state` | `affirmed/required/prospective` | `subject` -> **`e3`** | — | `European Commission clearance` (duplicate_binary_state_slot) |
| `e5` | `investigation` | `lc:investigate.01` | `yes` | `affirmed/actual/completed` | `examined` -> `regional freight monopolies` | — | — |
| `e6` | `threatened` | `lc:threaten.01` | `yes` | `affirmed/actual/completed` | `agent_entity_making_a_threat` -> `regulators`; `threat` -> **`e7`** | — | `following an investigation into regional freight monopolies` (unmapped_modifier) |
| `e7` | `block` | `lc:block.01` | `yes` | `negated/possible/prospective` | `blocker_agent` -> `regulators`; `theme_action_or_object_being_stopped` -> **`e3`** | — | — |
| `e8` | `voted` | `lc:vote.01` | `yes` | `affirmed/actual/completed` | `voter` -> `Apex's board`; `candidate_or_ballot_issue` -> **`e9`** | — | `On January 9, 2026` (unmapped_modifier) |
| `e9` | `walk away from` | `lc:bail_out.01` | `NO_FN` | `affirmed/actual/completed` | `abadoner_agent` -> `Apex's board`; `project_or_enterprise` -> **`e3`** | — | — |
| `e10` | `paid` | `lc:disburse.01` | `yes` | `affirmed/actual/completed` | `bursar` -> `Apex`; `money` -> `an $18 million breakup fee`; `recipient` -> `Northstar` | — | `walk away from the deal` (unmapped_modifier) |
| `e11` | `remains headquartered in` | `lc.state:headquarters_location` | `state` | `affirmed/actual/ongoing` | `organization` -> `Northstar`; `location` -> `Rotterdam` | — | — |

*Metrics:* `11` assertions, `6` nested links, `10` projected `RelationAssertionV1` (`omitted=1`, `degraded_refs=0`), `$0.00367`, `10.57s`.

## W03_journalism_claims — Two-Paragraph Investigative News (Conflicting Claims & Attribution)
> Three former engineers alleged in court filings on Monday that Veridian Corp knowingly shipped defective battery packs to European automakers throughout 2024. According to the complaint, internal safety tests had flagged overheating risks months earlier, yet executives buried the findings to hit quarterly targets.  In a statement issued Tuesday morning, Veridian strongly denied the allegations and insisted that every unit met EU safety standards. The company also claimed that the plaintiffs had been terminated for poor performance rather than whistleblowing.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `alleged` | `lc:allege.01` | `yes` | `affirmed/actual/completed` | `speaker_alleger` -> `Three former engineers`; `utterance_allegation` -> **`e2`** | — | `in court filings` (unmapped_modifier); `on Monday` (unmapped_modifier) |
| `e2` | `shipped` | `lc:ship.01` | `yes` | `affirmed/actual/completed` | `sender` -> `Veridian Corp`; `package` -> `defective battery packs`; `recipient` -> `European automakers` | — | `throughout 2024` (unmapped_modifier); `knowingly` (unmapped_modifier) |
| `e3` | `flagged` | `lc:mark.01` | `yes` | `affirmed/actual/completed` | `signifier` -> `internal safety tests`; `signified` -> `overheating risks` | — | `months earlier` (unmapped_modifier) |
| `e4` | `buried` | `lc:conceal.01` | `yes` | `affirmed/actual/completed` | `agent_concealer` -> `executives`; `thing_hidden` -> `the findings` | — | `to hit quarterly targets` (unmapped_modifier) |
| `e5` | `hit` | `lc:achieve.01` | `yes` | `affirmed/actual/completed` | `achiever` -> `executives`; `thing_achieved_gotten_accomplished` -> `quarterly targets` | — | — |
| `e6` | `issued` | `lc:announce.01` | `yes` | `affirmed/actual/completed` | `utterance` -> `a statement` | — | `Tuesday morning` (unmapped_modifier) |
| `e7` | `denied` | `lc:refute.01` | `yes` | `affirmed/actual/completed` | `denier_prover_agent` -> `Veridian`; `entity_refuted` -> **`e1`** | — | `strongly` (unmapped_modifier) |
| `e8` | `insisted` | `lc:assert.02` | `yes` | `affirmed/actual/completed` | `speaker_asserter` -> `Veridian`; `utterance_claim` -> **`e9`** | — | — |
| `e9` | `met` | `lc:fulfill.01` | `yes` | `affirmed/actual/completed` | `fulfiller` -> `every unit`; `promise_contract_unresolved_issue` -> `EU safety standards` | — | — |
| `e10` | `claimed` | `lc:claim.01` | `yes` | `affirmed/actual/completed` | `claimer_asserter` -> `The company`; `thing_claimed_asserted` -> **`e11`** | — | `also` (unmapped_modifier) |
| `e11` | `terminated` | `lc:terminate.02` | `yes` | `affirmed/actual/completed` | `ex_employee` -> `the plaintiffs` | — | `poor performance` (unmapped_modifier); `whistleblowing` (unmapped_modifier) |
| `e12` | `whistleblowing` | `lc:whistleblow.01` | `yes` | `negated/actual/completed` | `whistleblower` -> `the plaintiffs` | — | — |

*Metrics:* `12` assertions, `4` nested links, `12` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00577`, `11.15s`.

## W04_clinical_abstract — Clinical Trial Abstract (Passive Voice, Quantities, Negative Finding)
> In a double-blind trial involving 1,240 patients across twelve hospitals, daily administration of compound VX-9 reduced systolic blood pressure by an average of 9.4 mmHg over sixteen weeks compared with placebo. Although the drug was well tolerated by older adults, it did not significantly lower cholesterol levels, and researchers cautioned that long-term renal effects remain unknown.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `involving` | `lc:involve.01` | `NO_FN` | `affirmed/actual/completed` | `causer_of_inclusion` -> `a double-blind trial`; `theme_thing_being_included_into_a_group` -> `1,240 patients` | — | `twelve hospitals` (unmapped_modifier) |
| `e2` | `administration` | `lc:administer.01` | `yes` | `affirmed/actual/completed` | `entity_administered` -> `compound VX-9` | — | `daily` (unmapped_modifier) |
| `e3` | `reduced` | `lc:reduce.01` | `yes` | `affirmed/actual/completed` | `agent` -> **`e2`**; `logical_subject_patient_thing_falling` -> `systolic blood pressure`; `ext_amount_fallen` -> `an average of 9.4 mmHg` | — | `over sixteen weeks` (unmapped_modifier); `compared with placebo` (unmapped_modifier) |
| `e4` | `tolerated` | `lc:painless.01` | `NO_FN` | `affirmed/actual/completed` | `thing_not_causing_pain` -> `the drug`; `experiencer` -> `older adults` | — | — |
| `e5` | `lower` | `lc:reduce.01` | `yes` | `negated/actual/completed` | `agent` -> `the drug`; `logical_subject_patient_thing_falling` -> `cholesterol levels` | — | — |
| `e6` | `cautioned` | `lc:alert.01` | `yes` | `affirmed/actual/completed` | `entity_giving_warning` -> `researchers`; `warning` -> **`e7`** | — | — |
| `e7` | `remain unknown` | `lc:uninformed.01` | `yes` | `affirmed/actual/ongoing` | `information_subject_matter` -> `long-term renal effects` | — | — |

*Metrics:* `7` assertions, `2` nested links, `7` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00595`, `4.84s`.

## W05_regulatory_clause — Regulatory Compliance Clause (Deontic Obligations & Exceptions)
> Under Section 12(b), every licensed carrier must report any data breach affecting more than 500 customers within 72 hours of discovery. Contractors shall not retain personal records after termination of the service agreement, except where retention is required by federal tax law. Small regional operators with fewer than twenty employees are exempt from the quarterly audit requirement.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `report` | `lc:report.01` | `yes` | `affirmed/required/prospective` | `reporter` -> `every licensed carrier`; `theme_what_is_reported` -> **`e2`** | — | `within 72 hours of discovery` (unmapped_modifier); `Under Section 12(b)` (unmapped_modifier) |
| `e2` | `data breach affecting more than 500 customers` | `lc:occur.01` | `yes` | `affirmed/possible/prospective` | `benefactive` -> `more than 500 customers` | — | — |
| `e3` | `discovery` | `lc:discover.01` | `yes` | `affirmed/actual/completed` | `thing_found_discovery` -> **`e2`** | — | — |
| `e4` | `retain` | `lc:keep.01` | `yes` | `negated/required/prospective` | `keeper` -> `Contractors`; `thing_kept` -> `personal records` | — | `after termination of the service agreement` (unmapped_modifier); `except where retention is required by federal tax law` (unmapped_modifier) |
| `e5` | `termination` | `lc:terminate.01` | `yes` | `affirmed/possible/prospective` | `thing_ending` -> `service agreement` | — | — |
| `e6` | `required` | `lc:compulsory.01` | `yes` | `affirmed/required/prospective` | `thing_that_is_required` -> **`e4`** | — | `federal tax law` (unmapped_modifier) |
| `e7` | `are exempt from` | `lc.state:holds_right` | `state` | `affirmed/actual/ongoing` | `subject` -> **`e8`**; `object` -> `Small regional operators with fewer than twenty employees` | — | — |
| `e8` | `audit requirement` | `lc:audit.01` | `yes` | `negated/required/ongoing` | — | — | `quarterly` (unmapped_modifier) |

*Metrics:* `8` assertions, `4` nested links, `7` projected `RelationAssertionV1` (`omitted=1`, `degraded_refs=1`), `$0.00241`, `5.21s`.

## W06_bio_states — Biographical Wikipedia-Style Passage (Mixed States & Life Events)
> Born in Osaka in 1978, Kenji Sato studied aerospace engineering at Kyoto University before moving to Seattle in 2004. He founded Orbital Metrics in 2011 and served as its chief executive officer until stepping down in 2022. Sato is married to Dr. Hannah Lindqvist, owns a small vineyard in Oregon, and currently advises two clean-energy startups.

| ID | Span | Canonical ID | FN Linked? | Scope | Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `e1` | `Born` | `lc.state:place_of_birth` | `state` | `affirmed/actual/completed` | `person` -> `Kenji Sato`; `location` -> `Osaka` | — | `1978` (unmapped_modifier) |
| `e2` | `studied` | `lc:major.01` | `yes` | `affirmed/actual/completed` | `student` -> `Kenji Sato`; `major` -> `aerospace engineering` | — | `Kyoto University` (unmapped_modifier) |
| `e3` | `moving` | `lc:migrate.01` | `yes` | `affirmed/actual/completed` | `entity_in_motion` -> `Kenji Sato`; `destination` -> `Seattle` | — | `2004` (unmapped_modifier) |
| `e4` | `founded` | `lc:establish.01` | `yes` | `affirmed/actual/completed` | `agent_setter` -> `He`; `thing_set` -> `Orbital Metrics` | — | `2011` (unmapped_modifier) |
| `e5` | `served as chief executive officer` | `lc.state:chief_executive_officer` | `state` | `affirmed/actual/completed` | `organization` -> `Orbital Metrics`; `ceo` -> `He` | — | — |
| `e6` | `stepping down` | `lc:resign.01` | `yes` | `affirmed/actual/completed` | `resigner` -> `He`; `position_resigned` -> `chief executive officer` | — | `2022` (unmapped_modifier) |
| `e7` | `married to` | `lc.state:spouse` | `state` | `affirmed/actual/completed` | `subject` -> `Kenji Sato`; `object` -> `Dr. Hannah Lindqvist` | — | — |
| `e8` | `owns` | `lc.state:owned_by` | `state` | `affirmed/actual/ongoing` | `owned_entity` -> `a small vineyard`; `owner` -> `Sato` | — | `Oregon` (unmapped_modifier) |
| `e9` | `advises` | `lc:advise.01` | `yes` | `affirmed/actual/ongoing` | `entity_giving_advice` -> `Sato`; `entity_getting_advice_impelled_agent` -> `two clean-energy startups` | — | `currently` (unmapped_modifier) |

*Metrics:* `9` assertions, `0` nested links, `9` projected `RelationAssertionV1` (`omitted=0`, `degraded_refs=0`), `$0.00282`, `5.69s`.

