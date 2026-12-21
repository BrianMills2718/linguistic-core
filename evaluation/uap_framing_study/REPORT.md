# Multi-Source Framing & Contradiction Study: UFO/UAP Reverse-Engineering Core Story

- **Pack & Pipeline:** `linguistic_core@0.5.0` + `MultiEventExtractor` (`anthropic/claude-haiku-5.5` + OpenRouter Jev `~typesafe/jev-latest`) + deterministic `compare_graphs()`
- **Corpus:** `5` verbatim public CC BY-SA Wikipedia excerpts spanning whistleblower claims, Pentagon/AARO findings, scientific/former-director critique, Congressional oversight, and Roswell/Lazar precedent
- **Extraction Totals:** `97` assertions, `35` nested attribution/event links, `10` direct persistent states, `0` `NONE` routes, **`$0.05634` total** (`39.3s` wall time)

## Whistleblower Claims (David Grusch, 2023)
- **Stance:** Alleges secret U.S. retrieval & reverse-engineering program
- **Attribution:** Wikipedia: David Grusch UFO whistleblower claims (section: Grusch's claims), CC BY-SA 4.0 ([David Grusch UFO whistleblower claims](https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims))

> Grusch claims that the U.S. federal government maintains a highly secretive UFO retrieval program and possesses multiple spacecraft of what he calls "non-human" origin as well as corpses of deceased pilots. He also claims there is "substantive evidence that white-collar crime" took place to conceal UFO programs and that he had interviewed officials who said that people had been killed to conceal the programs. During a July 26, 2023, Congressional hearing, Grusch said that he "was informed in the course of my official duties of a multi-decade UAP crash retrieval and reverse-engineering program to which I was denied access" and that he believed that the U.S. government was in possession of UAP based on his interviews with 40 witnesses over four years. He claimed in response to Congressional questions that the U.S. has retrieved what he terms "non-human 'biologics'" from the crafts.

| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |
| --- | --- | --- | --- | --- | --- |
| `e1` | `claims` | `lc:claim.01` | `Statement` | `affirmed/actual/ongoing` | `claimer_asserter` -> `Grusch`; `thing_claimed_asserted` -> **`e2`** |
| `e2` | `maintains` | `lc:maintain.01` | `Activity_ongoing` | `affirmed/actual/ongoing` | `maintainer` -> `the U.S. federal government`; `thing_maintained` -> `a highly secretive UFO retrieval program` |
| `e3` | `possesses` | `lc.state:owned_by` | — | `affirmed/actual/ongoing` | `owned_entity` -> `multiple spacecraft of what he calls "non-human" origin`; `owner` -> `the U.S. federal government` |
| `e4` | `calls` | `lc:call.01` | `Labeling`, `Name_conferral`, `Referring_by_name` | `affirmed/actual/ongoing` | `caller` -> `he`; `item_being_labelled` -> `"non-human" origin` |
| `e5` | `claims` | `lc:claim.01` | `Statement` | `affirmed/actual/ongoing` | `claimer_asserter` -> `He`; `thing_claimed_asserted` -> **`e6`** |
| `e6` | `took place` | `lc:cheat.02` | — | `affirmed/actual/completed` | — |
| `e7` | `conceal` | `lc:conceal.01` | `Eclipse`, `Hiding_objects`, `Secrecy_status` | `affirmed/actual/completed` | `thing_hidden` -> `UFO programs` |
| `e8` | `interviewed` | `lc:question.01` | `Questioning` | `affirmed/actual/completed` | `asker` -> `he`; `entity_asked_hearer` -> `officials` |
| `e9` | `said` | `lc:say.01` | `Communication`, `Statement`, `Text_creation` | `affirmed/actual/completed` | `sayer` -> `officials`; `utterance` -> **`e10`** |
| `e10` | `killed` | `lc:kill.01` | `Killing` | `affirmed/actual/completed` | `corpse` -> `people` |
| `e11` | `Congressional hearing` | `lc:convene.01` | `Assemble` | `affirmed/actual/completed` | — |
| `e12` | `said` | `lc:say.01` | `Communication`, `Statement`, `Text_creation` | `affirmed/actual/completed` | `sayer` -> `Grusch`; `utterance` -> **`e13`** |
| `e13` | `informed` | `lc:inform.01` | `Telling` | `affirmed/actual/completed` | `informed` -> `I`; `information` -> `a multi-decade UAP crash retrieval and reverse-engineering program` |
| `e14` | `denied access` | `lc:deny.01` | — | `affirmed/actual/completed` | `anti_benefactive_entity_being_denied_arg` -> `I`; `thing_denied` -> `a multi-decade UAP crash retrieval and reverse-engineering program` |
| `e15` | `believed` | `lc:believe.01` | `Awareness`, `Certainty`, `Opinion` | `affirmed/possible/ongoing` | `believer` -> `he`; `believed` -> **`e16`** |
| `e16` | `was in possession of` | `lc.state:owned_by` | — | `affirmed/actual/ongoing` | `owned_entity` -> `UAP`; `owner` -> `the U.S. government` |
| `e17` | `interviews` | `lc:question.01` | `Questioning` | `affirmed/actual/completed` | `asker` -> `his`; `entity_asked_hearer` -> `40 witnesses` |
| `e18` | `claimed` | `lc:claim.01` | `Statement` | `affirmed/actual/completed` | `claimer_asserter` -> `He`; `thing_claimed_asserted` -> **`e19`** |
| `e19` | `retrieved` | `lc:recover.02` | `Source_of_getting` | `affirmed/actual/completed` | `entity_getting_something` -> `the U.S.`; `thing_gotten` -> `"non-human 'biologics'"`; `gotten_from` -> `the crafts` |
| `e20` | `terms` | `lc:term.01` | `Labeling`, `Simple_naming` | `affirmed/actual/completed` | `caller` -> `he`; `attribute` -> `"non-human 'biologics'"` |

## Official Pentagon & AARO Findings (2023–2024)
- **Stance:** Denies empirical evidence of hidden programs or reverse-engineered craft
- **Attribution:** Wikipedia: David Grusch UFO whistleblower claims (Department of Defense and NASA) & All-domain Anomaly Resolution Office (2024 report), CC BY-SA 4.0 ([David Grusch UFO whistleblower claims](https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims), [All-domain Anomaly Resolution Office](https://en.wikipedia.org/wiki/All-domain_Anomaly_Resolution_Office))

> In a statement, Sue Gough, spokesperson for the Pentagon, said: "To date, AARO (All-domain Anomaly Resolution Office) has not discovered any verifiable information to substantiate claims that any programs regarding the possession or reverse-engineering of any extraterrestrial materials have existed in the past or exist currently." On March 6, 2024, the DOD cleared for publication the AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1". The report concluded that official investigations had not found any empirical evidence that reported sightings represented "off-world technology" or any classified program that had not been reported to Congress, hidden alien technology or extraterrestrial artifacts. The report revealed for the first time that elements within the US government had proposed to create a Special Access Program under the Department of Homeland Security, to be named "Kona Blue", to reverse engineer any extraterrestrial craft that came into its possession. Advocates of the proposal "were convinced that the U.S. government was hiding UAP technologies", but DHS leaders rejected the proposal as "without merit"; AARO's report similarly rejected the claims of Kona Blue's advocates.

| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |
| --- | --- | --- | --- | --- | --- |
| `e1` | `said` | `lc:say.01` | `Communication`, `Statement`, `Text_creation` | `affirmed/actual/completed` | `sayer` -> `Sue Gough, spokesperson for the Pentagon`; `utterance` -> **`e2`** |
| `e2` | `discovered` | `lc:discover.01` | `Becoming_aware` | `negated/actual/completed` | `finder` -> `AARO (All-domain Anomaly Resolution Office)`; `thing_found_discovery` -> `any verifiable information` |
| `e3` | `substantiate` | `lc:substantiate.01` | `Evidence`, `Verification` | `negated/attempted/prospective` | `justified` -> **`e4`** |
| `e4` | `existed` | `lc:be.02` | `Existence` | `negated/actual/completed` | `thing_that_is` -> `any programs regarding the possession or reverse-engineering of any extraterrestrial materials` |
| `e5` | `exist` | `lc.state:inception` | — | `negated/actual/ongoing` | `entity` -> `any programs regarding the possession or reverse-engineering of any extraterrestrial materials`; `time` -> `currently` |
| `e6` | `cleared for publication` | `lc:declassify.01` | — | `affirmed/actual/completed` | `secret_keeper` -> `the DOD`; `secret` -> `the AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1"` |
| `e7` | `concluded` | `lc:conclude.01` | `Coming_to_believe` | `affirmed/actual/completed` | `decider` -> `The report`; `decision_made` -> **`e8`** |
| `e8` | `had not found` | `lc:find.01` | `Becoming_aware`, `Locating` | `negated/actual/completed` | `finder` -> `official investigations`; `thing_found` -> **`e9`**; `thing_found` -> **`e10`** |
| `e9` | `represented` | `lc.state:represents` | — | `negated/actual/completed` | `subject` -> `reported sightings`; `object` -> `"off-world technology"` |
| `e10` | `reported` | `lc:report.01` | `Reporting`, `Statement` | `affirmed/actual/completed` | `theme_what_is_reported` -> `any classified program`; `entity_reported_to` -> `Congress` |
| `e11` | `revealed` | `lc:reveal.01` | `Reveal_secret` | `affirmed/actual/completed` | `speaker_revealer` -> `The report`; `utterance_truth_condition` -> **`e12`** |
| `e12` | `had proposed` | `lc:propose.01` | `Statement` | `affirmed/planned/completed` | `proposer` -> `elements within the US government`; `proposition` -> **`e13`** |
| `e13` | `create` | `lc:launch.01` | `Activity_start`, `Launch_process` | `negated/planned/prospective` | `thing_being_launched` -> `a Special Access Program under the Department of Homeland Security` |
| `e14` | `reverse engineer` | `lc:analyze.01` | `Scrutiny` | `negated/planned/prospective` | `subject` -> `any extraterrestrial craft` |
| `e15` | `came into its possession` | `lc:custody.01` | `Possession` | `negated/planned/prospective` | `possessor` -> `its`; `possession` -> `any extraterrestrial craft` |
| `e16` | `were convinced` | `lc:believe.01` | `Awareness`, `Certainty`, `Opinion` | `affirmed/actual/completed` | `believer` -> `Advocates of the proposal`; `believed` -> **`e17`** |
| `e17` | `hiding` | `lc:hide.01` | `Eclipse`, `Hiding_objects` | `negated/actual/ongoing` | `hider` -> `the U.S. government`; `thing_hidden` -> `UAP technologies` |
| `e18` | `rejected` | `lc:reject.01` | `Respond_to_proposal` | `affirmed/actual/completed` | `rejecter` -> `DHS leaders`; `thing_rejected` -> `the proposal`; `attribute` -> `without merit` |
| `e19` | `rejected` | `lc:reject.01` | `Respond_to_proposal` | `affirmed/actual/completed` | `rejecter` -> `AARO's report`; `thing_rejected` -> `the claims of Kona Blue's advocates` |
| `e20` | `named` | `lc:name.01` | `Name_conferral` | `negated/planned/prospective` | `named` -> `a Special Access Program`; `name_of_arg1` -> `Kona Blue` |

## Scientific & Former AARO Director Critique (2023–2024)
- **Stance:** Attributes allegations to circular reporting, hearsay, and misidentified programs
- **Attribution:** Wikipedia: David Grusch UFO whistleblower claims (Responses from relevant experts & Sean Kirkpatrick), CC BY-SA 4.0 ([David Grusch UFO whistleblower claims](https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims))

> Grusch's assertions are primarily based on alleged documents and his claimed conversations, rather than testable evidence. Claims that the government is engaged in a conspiratorial effort to conceal evidence of extraterrestrial visitation to Earth are broadly considered untrue by the majority of the scientific community, because such claims oppose the best currently available expert information. In 2024, after retiring from AARO, Kirkpatrick wrote an opinion piece for Scientific American in which he said that the US Government UFO coverup allegations "derive from inadvertent or unauthorized disclosures of legitimate U.S. programs or related R&D that have nothing to do with extraterrestrial issues or technology. Some are misrepresentations, and some derive from pure, unsupported beliefs. In many respects, the narrative is a textbook example of circular reporting, with each person relaying what they heard, but the information often ultimately being sourced to the same small group of individuals."

| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |
| --- | --- | --- | --- | --- | --- |
| `e1` | `based on` | `lc.state:refers` | — | `affirmed/actual/completed` | `subject` -> `Grusch's assertions`; `object` -> `his claimed conversations` |
| `e2` | `is engaged in` | `lc:plot.01` | `Making_arrangements` | `negated/actual/ongoing` | `plotter_s_agent` -> `the government`; `plotted_action_plan` -> `a conspiratorial effort to conceal evidence of extraterrestrial visitation to Earth` |
| `e3` | `conceal` | `lc:conceal.01` | `Eclipse`, `Hiding_objects`, `Secrecy_status` | `negated/possible/ongoing` | `thing_hidden` -> `evidence of extraterrestrial visitation to Earth` |
| `e4` | `oppose` | `lc:conflict.01` | `Hostile_encounter` | `affirmed/actual/ongoing` | `agentive_clasher_or_all_clashers_in_one_` -> `such claims`; `entity_clashed_with` -> `the best currently available expert information` |
| `e5` | `considered untrue` | `lc:incorrect.01` | `Correctness` | `affirmed/actual/ongoing` | `false_entity_proposition` -> **`e2`** |
| `e6` | `retiring from` | `lc:retire.01` | `Quitting` | `affirmed/actual/completed` | `retiree` -> `Kirkpatrick`; `former_job` -> `AARO` |
| `e7` | `wrote` | `lc:write.01` | `Statement`, `Text_creation` | `affirmed/actual/completed` | `writer` -> `Kirkpatrick`; `thing_written` -> `an opinion piece`; `benefactive` -> `Scientific American` |
| `e8` | `said` | `lc:say.01` | `Communication`, `Statement`, `Text_creation` | `affirmed/actual/completed` | `sayer` -> `he`; `utterance` -> **`e9`** |
| `e9` | `derive from` | `lc:stem.01` | — | `affirmed/actual/ongoing` | `thing_state_arising` -> `the US Government UFO coverup allegations`; `source_from_or_in_or_of` -> `inadvertent or unauthorized disclosures of legitimate U.S. programs or related R&D` |
| `e10` | `have nothing to do with` | `lc.state:in_scope_of_interest` | — | `affirmed/actual/ongoing` | `object` -> `extraterrestrial issues or technology` |
| `e11` | `are misrepresentations` | `lc:incorrect.01` | `Correctness` | `affirmed/actual/ongoing` | `false_entity_proposition` -> `Some` |
| `e12` | `derive from` | `lc:stem.01` | — | `affirmed/actual/ongoing` | `thing_state_arising` -> `Some`; `source_from_or_in_or_of` -> `pure, unsupported beliefs` |
| `e13` | `is a textbook example of` | `lc:abnormal.01` | `Typicality` | `affirmed/actual/ongoing` | `atypical_thing` -> `the narrative` |
| `e14` | `relaying` | `lc:tell.01` | `Reporting`, `Statement`, `Telling` | `affirmed/actual/ongoing` | `speaker` -> `each person`; `utterance` -> **`e15`** |
| `e15` | `heard` | `lc:hear.01` | `Perception_experience` | `affirmed/actual/completed` | `hearer` -> `they`; `utterance_sound` -> `what` |
| `e16` | `sourced to` | `lc:cite.91` | `Reference_text` | `affirmed/actual/completed` | `text_accompanied_by_a_citation` -> `the information`; `source_publication_may_use_publication_9` -> `the same small group of individuals` |

## Congressional Oversight & Legislative Mandate (2022–2023)
- **Stance:** Frames issue as oversight, subpoena authority, and withheld records
- **Attribution:** Wikipedia: David Grusch UFO whistleblower claims (2023 House Committee Oversight and Accountability hearing) & All-domain Anomaly Resolution Office (Organization and remit), CC BY-SA 4.0 ([David Grusch UFO whistleblower claims](https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims), [All-domain Anomaly Resolution Office](https://en.wikipedia.org/wiki/All-domain_Anomaly_Resolution_Office))

> On behalf of the United States House Committee on Oversight and Accountability and in response to Grusch's claims, Representatives Anna Paulina Luna and Tim Burchett organized a hearing on July 26, 2023. Grusch testified at the hearing along with other witnesses, during which he repeated his earlier UFO claims. Following the hearing a bipartisan group of U.S. representatives called for the formation of a select committee on UAPs with subpoena power. The establishing legislation empowers the office to review records as far back as 1945 to determine if federal government or contractor UFO programs were in existence that may have shielded information from either the White House or the US Congress. Following the hearing, AARO's director Sean Kirkpatrick wrote on his LinkedIn page that, "contrary to assertions made in the hearing", Grusch "has refused to speak with AARO" so that some details said to have been given to Congress had not been provided to his office.

| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |
| --- | --- | --- | --- | --- | --- |
| `e1` | `organized` | `lc:institute.01` | — | `affirmed/actual/completed` | `agent_setter` -> `Representatives Anna Paulina Luna and Tim Burchett`; `thing_set` -> **`e2`** |
| `e2` | `hearing` | `lc:convene.01` | `Assemble` | `affirmed/actual/prospective` | — |
| `e3` | `claims` | `lc:claim.01` | `Statement` | `affirmed/actual/completed` | `claimer_asserter` -> `Grusch` |
| `e4` | `testified` | `lc:attest.01` | `Evidence`, `Statement` | `affirmed/actual/completed` | `attestor_agent` -> `Grusch`; `attestor_agent` -> `other witnesses`; `thing_attested` -> **`e5`** |
| `e5` | `repeated` | `lc:repeat.01` | `Statement` | `affirmed/actual/completed` | `speaker_agent` -> `he`; `utterance_or_action` -> **`e3`** |
| `e6` | `called for` | `lc:call.03` | `Request` | `affirmed/planned/completed` | `demander` -> `a bipartisan group of U.S. representatives`; `thing_being_demanded` -> **`e7`** |
| `e7` | `formation` | `lc:institute.01` | — | `negated/planned/prospective` | `thing_set` -> `a select committee on UAPs`; `attribute` -> `subpoena power` |
| `e8` | `empowers` | `lc:entitle.01` | `Prohibiting_or_licensing` | `affirmed/actual/ongoing` | `allower` -> `The establishing legislation`; `explicit_allowed_agent` -> `the office`; `action_allowed` -> **`e9`** |
| `e9` | `review` | `lc:inspect.01` | `Inspecting`, `Scrutiny` | `affirmed/possible/prospective` | `examiner` -> `the office`; `entity_inspected` -> `records`; `inspected_for_what` -> **`e10`** |
| `e10` | `determine` | `lc:ascertain.01` | `Coming_to_believe` | `affirmed/possible/prospective` | `thing_figured_out` -> **`e11`** |
| `e11` | `were in existence` | `lc.state:inception` | — | `affirmed/possible/completed` | `entity` -> `federal government or contractor UFO programs` |
| `e12` | `shielded` | `lc:conceal.01` | `Eclipse`, `Hiding_objects`, `Secrecy_status` | `negated/possible/prospective` | `agent_concealer` -> `federal government or contractor UFO programs`; `thing_hidden` -> `information`; `seeker` -> `either the White House or the US Congress` |
| `e13` | `wrote` | `lc:microblog.01` | `Text_creation` | `affirmed/actual/completed` | `writer` -> `AARO's director Sean Kirkpatrick`; `entry_topic_written_on_or_thing_ie_photo` -> **`e14`** |
| `e14` | `assertions made` | `lc:assert.02` | `Statement` | `affirmed/actual/completed` | — |
| `e15` | `refused to speak` | `lc:refuse.01` | `Agree_or_refuse_to_act` | `affirmed/actual/completed` | `entity_refusing` -> `Grusch`; `refused_action_or_object` -> **`e16`** |
| `e16` | `speak with` | `lc:speak.01` | `Chatting`, `Communication`, `Statement` | `negated/actual/completed` | `hearer` -> `AARO` |
| `e17` | `said` | `lc:say.01` | `Communication`, `Statement`, `Text_creation` | `affirmed/actual/completed` | `utterance` -> **`e18`** |
| `e18` | `given` | `lc:give.01` | `Giving` | `affirmed/actual/completed` | `thing_given` -> `some details`; `entity_given_to` -> `Congress` |
| `e19` | `provided` | `lc:provide.01` | `Supply` | `negated/actual/completed` | `thing_provided` -> `some details`; `entity_provided_for_benefactive` -> `his office` |

## Historical Precedent: Roswell (1947/1978) & Bob Lazar (1989)
- **Stance:** Documents earlier cover-story vs. fabrication patterns in UAP lore
- **Attribution:** Wikipedia: Roswell incident (lead) & Bob Lazar (lead), CC BY-SA 4.0 ([Roswell incident](https://en.wikipedia.org/wiki/Roswell_incident), [Bob Lazar](https://en.wikipedia.org/wiki/Bob_Lazar))

> After metallic and rubber debris was recovered by Roswell Army Air Field personnel, the United States Army Air Forces announced possession of a "flying disc". This announcement made international headlines, but was retracted within a day. In reality, the debris was from a complex uncrewed military balloon train operated from the nearby Alamogordo Army Air Field as part of the top-secret Project Mogul, a program intended to detect Soviet nuclear tests. To obscure the purpose and source of the debris, the army reported that it was merely a conventional weather balloon. In 1978, retired United States Air Force officer Jesse Marcel claimed that the Army's weather balloon claim had been a cover story, and speculated that the debris was of extraterrestrial origin. Robert Scott Lazar is an American conspiracy theorist who claims to have been briefly employed by a classified US government project to reverse engineer extraterrestrial technology. Lazar has provided no evidence of alien life or technology, and his claims about his education and employment history are replete with fabrications.

| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |
| --- | --- | --- | --- | --- | --- |
| `e1` | `recovered` | `lc:recover.02` | `Source_of_getting` | `affirmed/actual/completed` | `thing_gotten` -> `metallic and rubber debris`; `entity_getting_something` -> `Roswell Army Air Field personnel` |
| `e2` | `announced` | `lc:announce.01` | `Statement` | `affirmed/actual/completed` | `announcer` -> `the United States Army Air Forces`; `utterance` -> **`e3`** |
| `e3` | `possession` | `lc.state:owned_by` | — | `affirmed/actual/completed` | `owned_entity` -> `a "flying disc"` |
| `e4` | `made international headlines` | `lc:cover.03` | — | `affirmed/actual/completed` | `event_thing_covered` -> **`e2`** |
| `e5` | `retracted` | `lc:resile.01` | `Going_back_on_a_commitment` | `affirmed/actual/completed` | `reneged_on` -> **`e2`** |
| `e6` | `was from` | `lc.state:part_of` | — | `affirmed/actual/completed` | `part` -> `the debris`; `whole` -> `a complex uncrewed military balloon train` |
| `e7` | `operated` | `lc:manage.01` | `Being_in_control`, `Operating_a_system` | `affirmed/actual/completed` | `thing_managed` -> `a complex uncrewed military balloon train` |
| `e8` | `intended` | `lc:point.03` | `Purpose` | `affirmed/planned/prospective` | `person_with_intensions` -> `a program`; `larger_goal_the_point_itself` -> **`e9`** |
| `e9` | `detect` | `lc:detect.01` | `Becoming_aware`, `Perception_experience` | `affirmed/planned/prospective` | `detected` -> `Soviet nuclear tests` |
| `e10` | `obscure` | `lc:obscure.01` | `Eclipse` | `affirmed/actual/prospective` | `entity_obscured` -> `the purpose and source of the debris` |
| `e11` | `reported` | `lc:report.01` | `Reporting`, `Statement` | `affirmed/actual/completed` | `reporter` -> `the army`; `theme_what_is_reported` -> **`e12`** |
| `e12` | `was` | `lc:be.03` | — | `affirmed/actual/completed` | — |
| `e13` | `claimed` | `lc:claim.01` | `Statement` | `affirmed/actual/completed` | `claimer_asserter` -> `retired United States Air Force officer Jesse Marcel`; `thing_claimed_asserted` -> **`e14`** |
| `e14` | `had been` | `lc:be.01` | — | `affirmed/actual/completed` | `topic` -> `the Army's weather balloon claim`; `comment` -> `a cover story` |
| `e15` | `speculated` | `lc:speculate.01` | `Coming_to_believe` | `affirmed/possible/completed` | `speculator` -> `retired United States Air Force officer Jesse Marcel`; `actual_speculation` -> **`e16`** |
| `e16` | `was of` | `lc.state:attribute` | — | `affirmed/possible/completed` | `subject` -> `the debris`; `object` -> `extraterrestrial origin` |
| `e17` | `is` | `lc:be.01` | — | `affirmed/actual/completed` | `topic` -> `Robert Scott Lazar`; `comment` -> `an American conspiracy theorist` |
| `e18` | `claims` | `lc:claim.01` | `Statement` | `affirmed/actual/completed` | `claimer_asserter` -> `Robert Scott Lazar`; `thing_claimed_asserted` -> **`e19`** |
| `e19` | `employed` | `lc:employ.01` | `Being_employed`, `Employing` | `affirmed/actual/completed` | `employee` -> `Robert Scott Lazar`; `employer` -> `a classified US government project` |
| `e20` | `reverse engineer` | `lc:engineer.01` | — | `affirmed/actual/ongoing` | `engineer` -> `a classified US government project`; `engineered` -> `extraterrestrial technology` |
| `e21` | `provided` | `lc:provide.01` | `Supply` | `negated/actual/completed` | `provider` -> `Lazar`; `thing_provided` -> `no evidence of alien life or technology` |
| `e22` | `are replete with` | `lc:rife.01` | `Abounding_with` | `affirmed/actual/ongoing` | `location_perhaps_abstract_teeming_with_a` -> `his claims about his education and employment history`; `theme_abundant_thing` -> `fabrications` |

## Cross-Source Comparisons (Participant-Anchored, `min_participant_overlap=0.25`)

| Source A | Source B | Relation | Assertion A -> B | Matched Via | Overlap | Aligned Roles |
| --- | --- | --- | --- | --- | ---: | --- |
| `whistleblower_testimony` | `congressional_oversight` | `match` | `claims` (`lc:claim.01`) <-> `claims` (`lc:claim.01`) | `exact_id:lc:claim.01` | `1.00` | `claimer_asserter`: `Grusch` ~ `Grusch` |
| `whistleblower_testimony` | `congressional_oversight` | `match [SHIFT]` | `claims` (`lc:claim.01`) <-> `testified` (`lc:attest.01`) | `shared_framenet:Statement` | `1.00` | `speaker`: `Grusch` ~ `Grusch` |
| `whistleblower_testimony` | `congressional_oversight` | `match [SHIFT]` | `said` (`lc:say.01`) <-> `claims` (`lc:claim.01`) | `shared_framenet:Statement` | `1.00` | `speaker`: `Grusch` ~ `Grusch` |
| `whistleblower_testimony` | `congressional_oversight` | `match [SHIFT]` | `said` (`lc:say.01`) <-> `testified` (`lc:attest.01`) | `shared_framenet:Statement` | `0.50` | `message`: `event:e13` ~ `event:e5`; `speaker`: `Grusch` ~ `Grusch` |
| `kirkpatrick_and_experts` | `congressional_oversight` | `match [SHIFT]` | `wrote` (`lc:write.01`) <-> `wrote` (`lc:microblog.01`) | `shared_framenet:Text_creation` | `0.50` | `author`: `Kirkpatrick` ~ `AARO's director Sean Kirkpatrick`; `text`: `an opinion piece` ~ `event:e14` |

## Cross-Source Shared FrameNet Frames (Framing Lexicon)

| FrameNet Frame | Distinct Sources | Distinct Predicates | Mentions Across Sources |
| --- | ---: | ---: | --- |
| `Statement` | `5` | `11` | `whistleblower_testimony`: 'claims' (`lc:claim.01`); `whistleblower_testimony`: 'claims' (`lc:claim.01`); `whistleblower_testimony`: 'said' (`lc:say.01`); `whistleblower_testimony`: 'said' (`lc:say.01`); `whistleblower_testimony`: 'claimed' (`lc:claim.01`); `aaro_official_report`: 'said' (`lc:say.01`); `aaro_official_report`: 'reported' (`lc:report.01`); `aaro_official_report`: 'had proposed' (`lc:propose.01`); `kirkpatrick_and_experts`: 'wrote' (`lc:write.01`); `kirkpatrick_and_experts`: 'said' (`lc:say.01`); `kirkpatrick_and_experts`: 'relaying' (`lc:tell.01`); `congressional_oversight`: 'claims' (`lc:claim.01`); `congressional_oversight`: 'testified' (`lc:attest.01`); `congressional_oversight`: 'repeated' (`lc:repeat.01`); `congressional_oversight`: 'assertions made' (`lc:assert.02`); `congressional_oversight`: 'speak with' (`lc:speak.01`); `congressional_oversight`: 'said' (`lc:say.01`); `historical_precedent`: 'announced' (`lc:announce.01`); `historical_precedent`: 'reported' (`lc:report.01`); `historical_precedent`: 'claimed' (`lc:claim.01`); `historical_precedent`: 'claims' (`lc:claim.01`) |
| `Eclipse` | `5` | `3` | `whistleblower_testimony`: 'conceal' (`lc:conceal.01`); `aaro_official_report`: 'hiding' (`lc:hide.01`); `kirkpatrick_and_experts`: 'conceal' (`lc:conceal.01`); `congressional_oversight`: 'shielded' (`lc:conceal.01`); `historical_precedent`: 'obscure' (`lc:obscure.01`) |
| `Text_creation` | `4` | `4` | `whistleblower_testimony`: 'said' (`lc:say.01`); `whistleblower_testimony`: 'said' (`lc:say.01`); `aaro_official_report`: 'said' (`lc:say.01`); `kirkpatrick_and_experts`: 'wrote' (`lc:write.01`); `kirkpatrick_and_experts`: 'said' (`lc:say.01`); `congressional_oversight`: 'wrote' (`lc:microblog.01`); `congressional_oversight`: 'speak with' (`lc:speak.01`); `congressional_oversight`: 'said' (`lc:say.01`) |
| `Communication` | `4` | `2` | `whistleblower_testimony`: 'said' (`lc:say.01`); `whistleblower_testimony`: 'said' (`lc:say.01`); `aaro_official_report`: 'said' (`lc:say.01`); `kirkpatrick_and_experts`: 'said' (`lc:say.01`); `congressional_oversight`: 'speak with' (`lc:speak.01`); `congressional_oversight`: 'said' (`lc:say.01`) |
| `Hiding_objects` | `4` | `2` | `whistleblower_testimony`: 'conceal' (`lc:conceal.01`); `aaro_official_report`: 'hiding' (`lc:hide.01`); `kirkpatrick_and_experts`: 'conceal' (`lc:conceal.01`); `congressional_oversight`: 'shielded' (`lc:conceal.01`) |
| `Coming_to_believe` | `3` | `3` | `aaro_official_report`: 'concluded' (`lc:conclude.01`); `congressional_oversight`: 'determine' (`lc:ascertain.01`); `historical_precedent`: 'speculated' (`lc:speculate.01`) |
| `Reporting` | `3` | `2` | `aaro_official_report`: 'reported' (`lc:report.01`); `kirkpatrick_and_experts`: 'relaying' (`lc:tell.01`); `historical_precedent`: 'reported' (`lc:report.01`) |
| `Secrecy_status` | `3` | `1` | `whistleblower_testimony`: 'conceal' (`lc:conceal.01`); `kirkpatrick_and_experts`: 'conceal' (`lc:conceal.01`); `congressional_oversight`: 'shielded' (`lc:conceal.01`) |
| `Becoming_aware` | `2` | `3` | `aaro_official_report`: 'discovered' (`lc:discover.01`); `aaro_official_report`: 'had not found' (`lc:find.01`); `historical_precedent`: 'detect' (`lc:detect.01`) |
| `Evidence` | `2` | `2` | `aaro_official_report`: 'substantiate' (`lc:substantiate.01`); `congressional_oversight`: 'testified' (`lc:attest.01`) |
| `Name_conferral` | `2` | `2` | `whistleblower_testimony`: 'calls' (`lc:call.01`); `aaro_official_report`: 'named' (`lc:name.01`) |
| `Perception_experience` | `2` | `2` | `kirkpatrick_and_experts`: 'heard' (`lc:hear.01`); `historical_precedent`: 'detect' (`lc:detect.01`) |
| `Scrutiny` | `2` | `2` | `aaro_official_report`: 'reverse engineer' (`lc:analyze.01`); `congressional_oversight`: 'review' (`lc:inspect.01`) |
| `Telling` | `2` | `2` | `whistleblower_testimony`: 'informed' (`lc:inform.01`); `kirkpatrick_and_experts`: 'relaying' (`lc:tell.01`) |
| `Assemble` | `2` | `1` | `whistleblower_testimony`: 'Congressional hearing' (`lc:convene.01`); `congressional_oversight`: 'hearing' (`lc:convene.01`) |
| `Awareness` | `2` | `1` | `whistleblower_testimony`: 'believed' (`lc:believe.01`); `aaro_official_report`: 'were convinced' (`lc:believe.01`) |
| `Certainty` | `2` | `1` | `whistleblower_testimony`: 'believed' (`lc:believe.01`); `aaro_official_report`: 'were convinced' (`lc:believe.01`) |
| `Opinion` | `2` | `1` | `whistleblower_testimony`: 'believed' (`lc:believe.01`); `aaro_official_report`: 'were convinced' (`lc:believe.01`) |
| `Religious_belief` | `2` | `1` | `whistleblower_testimony`: 'believed' (`lc:believe.01`); `aaro_official_report`: 'were convinced' (`lc:believe.01`) |
| `Source_of_getting` | `2` | `1` | `whistleblower_testimony`: 'retrieved' (`lc:recover.02`); `historical_precedent`: 'recovered' (`lc:recover.02`) |
| `Supply` | `2` | `1` | `congressional_oversight`: 'provided' (`lc:provide.01`); `historical_precedent`: 'provided' (`lc:provide.01`) |
| `Trust` | `2` | `1` | `whistleblower_testimony`: 'believed' (`lc:believe.01`); `aaro_official_report`: 'were convinced' (`lc:believe.01`) |
