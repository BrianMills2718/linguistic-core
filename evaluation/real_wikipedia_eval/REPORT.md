# Real Public-Document Evaluation (Live Wikipedia Articles)

- **Source:** Live English Wikipedia REST summaries (CC BY-SA 4.0) across `6` real unscripted articles
- **Pack & Pipeline:** `linguistic_core@0.5.0` + `MultiEventExtractor` (`anthropic/claude-haiku-5.5` + OpenRouter Jev `~typesafe/jev-latest`) + `compare_graphs()`
- **Totals:** `52` assertions, `4` nested links, `20` direct states, `0` `NONE` routes, **`$0.03347` total** (`18.42s` wall time)

## Acquisition of Activision Blizzard by Microsoft
> On January 18, 2022, Microsoft announced its intent to acquire Activision Blizzard for $68.7 billion. The acquisition was completed on October 13, 2023, with its total cost amounting to $75.4 billion. Under the terms of the agreement, Microsoft brought Activision Blizzard under its Microsoft Gaming business unit as a sibling division to Xbox Game Studios and ZeniMax Media. With it, Microsoft gained ownership of several franchises under Activision, Blizzard Entertainment, and King, including Call of Duty, Crash Bandicoot, Spyro, Warcraft, StarCraft, Diablo, Overwatch, and Candy Crush. It is the largest video game acquisition by transaction value in history.

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `announced` | `lc:announce.01` | `affirmed/actual/completed` | `announcer` -> `Microsoft`; `utterance` -> **`e2`** | — | `On January 18, 2022` |
| `e2` | `intent to acquire` | `lc:intend.01` | `affirmed/planned/prospective` | `planner` -> `Microsoft`; `intent_thing_planned` -> `Activision Blizzard` | — | `$68.7 billion` |
| `e3` | `acquisition` | `lc:acquire.01` | `affirmed/actual/completed` | `agent_entity_acquiring_something` -> `Microsoft`; `thing_acquired` -> `Activision Blizzard` | — | — |
| `e4` | `was completed` | `lc:close.03` | `affirmed/actual/completed` | `the_deal` -> **`e3`** | — | `October 13, 2023` |
| `e5` | `amounting to` | `lc:have-quant.91` | `affirmed/actual/completed` | `entity_thing_being_quantified` -> `its total cost`; `numerical_quantity_or_quantifier_how_muc` -> `$75.4 billion` | — | — |
| `e6` | `agreement` | `lc:sign.02` | `affirmed/actual/completed` | — | — | `the terms of the agreement` |
| `e7` | `brought under` | `lc:group.01` | `affirmed/actual/completed` | `agent_entity_causing_some_grouping` -> `Microsoft`; `theme_thing_being_included_in_some_group` -> `Activision Blizzard`; `group` -> `Microsoft Gaming business unit` | — | `Under the terms of the agreement` |
| `e8` | `as a sibling division to` | `lc.state:parent_organization` | `affirmed/actual/completed` | `subsidiary` -> `Activision Blizzard` | — | `Xbox Game Studios`; `ZeniMax Media` |
| `e9` | `gained ownership of` | `lc:acquire.01` | `affirmed/actual/completed` | `agent_entity_acquiring_something` -> `Microsoft`; `thing_acquired` -> `several franchises under Activision, Blizzard Entertainment, and King, including Call of Duty, Crash Bandicoot, Spyro, Warcraft, StarCraft, Diablo, Overwatch, and Candy Crush` | — | `With it` |
| `e10` | `is the largest` | `lc:have-degree.92` | `affirmed/actual/completed` | — | — | `It`; `video game acquisition`; `by transaction value`; `in history` |

## Activision Blizzard
> Activision Blizzard, Inc. is an American video game holding company based in Santa Monica, California. Activision Blizzard currently includes two operating units: Activision and Blizzard Entertainment.

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `Activision Blizzard, Inc.`; `occupation` -> `an American video game holding company` | — | — |
| `e2` | `based in` | `lc.state:headquarters_location` | `affirmed/actual/ongoing` | `organization` -> `Activision Blizzard, Inc.`; `location` -> `Santa Monica, California` | — | — |
| `e3` | `includes` | `lc.state:subsidiary` | `affirmed/actual/ongoing` | `parent_organization` -> `Activision Blizzard`; `subsidiary` -> `two operating units: Activision and Blizzard Entertainment` | — | — |

## Microsoft
> Microsoft Corporation is an American multinational technology conglomerate headquartered in Redmond, Washington. The company became influential in the rise of personal computers through software like Windows and has since expanded into areas such as Internet services, cloud computing, artificial intelligence, and video gaming, among others. A Big Tech company, Microsoft is the largest software company by revenue, one of the most valuable public companies, and one of the most valuable brands globally.

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `Microsoft Corporation`; `occupation` -> `American multinational technology conglomerate` | — | — |
| `e2` | `headquartered in` | `lc.state:headquarters_location` | `affirmed/actual/completed` | `organization` -> `Microsoft Corporation`; `location` -> `Redmond, Washington` | — | — |
| `e3` | `became influential` | `lc:become.01` | `affirmed/actual/completed` | `entity_changing` -> `The company` | — | `the rise of personal computers` |
| `e4` | `rise` | `lc:rise.01` | `affirmed/actual/completed` | `logical_subject_patient_thing_rising` -> `personal computers` | — | — |
| `e5` | `through` | `lc:through.02` | `affirmed/actual/completed` | `through_entity` -> `The company` | — | `software like Windows` |
| `e6` | `expanded into` | `lc:expand.01` | `affirmed/actual/completed` | `causer_of_growth_agent` -> `The company`; `end_point` -> `areas such as Internet services, cloud computing, artificial intelligence, and video gaming` | — | `since` |
| `e7` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `Microsoft`; `occupation` -> `the largest software company by revenue` | — | — |
| `e8` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `Microsoft` | — | `one of the most valuable public companies` |
| `e9` | `is` | `lc.state:attribute` | `affirmed/actual/ongoing` | `subject` -> `Microsoft`; `object` -> `one of the most valuable brands globally` | — | — |
| `e10` | `A Big Tech company` | `lc:have-group.91` | `affirmed/actual/ongoing` | `members` -> `Microsoft` | — | — |

## Satya Nadella
> Satya Narayana Nadella is an Indian-American business executive. He is the chairman and chief executive officer (CEO) of Microsoft, succeeding Steve Ballmer in 2014 as CEO and John W. Thompson in 2021 as chairman. Before becoming CEO, he was the executive vice president of Microsoft's cloud and enterprise group, responsible for building and running the company's computing platforms.

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `Satya Narayana Nadella`; `occupation` -> `Indian-American business executive` | — | — |
| `e2` | `is` | `lc.state:occupation` | `affirmed/actual/ongoing` | `person` -> `He`; `occupation` -> `the chairman and chief executive officer (CEO) of Microsoft` | — | — |
| `e3` | `succeeding` | `lc:succeed.02` | `affirmed/actual/completed` | `successor` -> `He`; `entity_being_replaced` -> `Steve Ballmer`; `attributive_role_function` -> `CEO` | — | `in 2014` |
| `e4` | `succeeding` | `lc:succeed.02` | `affirmed/actual/completed` | `successor` -> `He`; `entity_being_replaced` -> `John W. Thompson`; `attributive_role_function` -> `chairman` | — | `in 2021` |
| `e5` | `becoming` | `lc:become.01` | `affirmed/actual/completed` | `entity_changing` -> `he`; `new_state` -> `CEO` | — | `Before` |
| `e6` | `was` | `lc.state:position_held` | `affirmed/actual/completed` | `person` -> `he`; `position` -> `the executive vice president of Microsoft's cloud and enterprise group` | — | `Before becoming CEO` |
| `e7` | `responsible for building and running` | `lc:manage.01` | `affirmed/actual/ongoing` | `manager` -> `he`; `thing_managed` -> `the company's computing platforms` | — | — |
| `e8` | `building and running` | `lc:build.01` | `affirmed/actual/ongoing` | `builder` -> `he`; `construction` -> `the company's computing platforms` | — | — |

## WhatsApp
> WhatsApp Messenger, commonly known simply as WhatsApp, is an American social media, instant messaging (IM), and Voice over IP (VoIP) service accessible via desktop and mobile app. Owned by Meta Platforms, the service allows users to send text messages, voice messages, and video messages, make voice and video calls, and share images, documents, user locations, and other content. The service requires a cellular mobile telephone number to register. WhatsApp was launched in May 2009. In January 2018, WhatsApp released a standalone business app called WhatsApp Business which can communicate with the standard WhatsApp client. As of May 2025, the service had 3 billion monthly active users, making it the most popular messenger app. The name of the app is meant to sound like "what's up".

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `accessible via` | `lc.state:property` | `affirmed/actual/ongoing` | `subject` -> `WhatsApp Messenger`; `object` -> `desktop and mobile app` | — | — |
| `e2` | `Owned by` | `lc.state:owned_by` | `affirmed/actual/completed` | `owned_entity` -> `WhatsApp`; `owner` -> `Meta Platforms` | — | — |
| `e3` | `allows` | `lc.state:has_purpose` | `affirmed/actual/ongoing` | `subject` -> `the service`; `object` -> **`e4`** | — | `users` |
| `e4` | `send` | `lc:send.01` | `affirmed/actual/ongoing` | `sender` -> `users`; `sent` -> `text messages, voice messages, and video messages` | — | — |
| `e5` | `make` | `lc:phone.01` | `affirmed/actual/ongoing` | `agent_making_a_call` -> `users` | — | `voice and video calls` |
| `e6` | `share` | `lc:transmit.01` | `affirmed/actual/ongoing` | `sender` -> `users`; `sent` -> `images, documents, user locations, and other content` | — | — |
| `e7` | `requires` | `lc.state:needs` | `affirmed/required/ongoing` | `subject` -> `The service`; `object` -> `a cellular mobile telephone number` | — | `register` |
| `e8` | `register` | `lc:register.02` | `affirmed/required/prospective` | `thing_registered` -> `a cellular mobile telephone number` | — | — |
| `e9` | `was launched` | `lc:release.01` | `affirmed/actual/completed` | `thing_released` -> `WhatsApp` | — | `May 2009` |
| `e10` | `released` | `lc:release.01` | `affirmed/actual/completed` | `releaser` -> `WhatsApp`; `thing_released` -> `a standalone business app called WhatsApp Business` | — | `January 2018` |
| `e11` | `communicate with` | `lc:communicate.01` | `affirmed/possible/ongoing` | `first_or_all_communicator_s` -> `WhatsApp Business`; `other_communicator_s_communicated_with_o` -> `the standard WhatsApp client` | — | — |
| `e12` | `had` | `lc:have-quant.91` | `affirmed/actual/completed` | `entity_thing_being_quantified` -> `the service`; `numerical_quantity_or_quantifier_how_muc` -> `3 billion monthly active users` | — | `As of May 2025` |
| `e13` | `making` | `lc:make.02` | `affirmed/actual/ongoing` | `impeller_to_action` -> `it`; `impelled_action_predication` -> `the most popular messenger app` | — | — |
| `e14` | `is meant` | `lc:intend.01` | `affirmed/planned/ongoing` | `intent_thing_planned` -> `The name of the app`; `intent_thing_planned` -> **`e15`** | — | — |
| `e15` | `sound like` | `lc:sound.01` | `affirmed/planned/ongoing` | `thing_seeming` -> `The name of the app`; `attribute_of_arg1` -> `what's up` | — | — |

## Meta Platforms
> Meta Platforms, Inc., headquartered in Menlo Park, California, is an American multinational technology company and is one of the Big Tech companies. Meta owns and operates several prominent social media platforms and communication services, including Facebook, Instagram, WhatsApp, Messenger, and Threads. The company also operates an advertising network for its own sites and third parties; as of 2023, advertising accounted for 97.8% of its total revenue.

| ID | Span | Canonical ID | Scope | Role Bindings | Cross-States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `headquartered in` | `lc.state:headquarters_location` | `affirmed/actual/ongoing` | `organization` -> `Meta Platforms, Inc.`; `location` -> `Menlo Park, California` | — | — |
| `e2` | `is` | `lc.state:member_of` | `affirmed/actual/ongoing` | `member` -> `Meta Platforms, Inc.` | — | `an American multinational technology company` |
| `e3` | `is one of` | `lc.state:member_of` | `affirmed/actual/ongoing` | `member` -> `an American multinational technology company`; `organization` -> `the Big Tech companies` | — | — |
| `e4` | `owns and operates` | `lc.state:owned_by` | `affirmed/actual/ongoing` | `owned_entity` -> `several prominent social media platforms and communication services, including Facebook, Instagram, WhatsApp, Messenger, and Threads`; `owner` -> `Meta` | — | — |
| `e5` | `operates` | `lc:manage.01` | `affirmed/actual/ongoing` | `manager` -> `The company`; `thing_managed` -> `an advertising network for its own sites and third parties` | — | — |
| `e6` | `accounted for` | `lc:equivalent.01` | `affirmed/actual/completed` | `focus_one_side_of_equation_or_equal_thin` -> `advertising`; `other_side_of_equation_when_separate_men` -> `97.8% of its total revenue` | — | `as of 2023` |

## Cross-Document Comparison (`compare_graphs(require_participant_overlap=True)`)

| Doc A | Doc B | Relation | Assertion A -> B | Matched Via | Participant Overlap | Aligned Roles |
| --- | --- | --- | --- | --- | ---: | --- |
| `WhatsApp` | `Meta_Platforms` | `match` | `lc.state:owned_by` (`e2`) <-> `lc.state:owned_by` (`e4`) | `exact_id:lc.state:owned_by` | `1.00` | `owned_entity`: `WhatsApp` ~ `several prominent social media platforms and communication services, including Facebook, Instagram, WhatsApp, Messenger, and Threads`; `owner`: `Meta Platforms` ~ `Meta` |
