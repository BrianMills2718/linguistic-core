# ADR-0044/0045 Prototype Evaluation: Local Coref, Reversible Resolver & Graded Bi-Temporal Comparison

- **Corpus:** Exact 5 verbatim CC BY-SA UAP excerpts from `evaluation/uap_framing_study/` (`5` independent syndication groups)
- **Cost:** `$0.06492` extraction + `$0.00031` Jev adjudication = **`$0.06524` total**
- **Local coreference:** `15 / 15` bare pronouns resolved to verified in-passage antecedents
- **Reference kinds:** `{'individual': 55, 'quantified': 11, 'generic': 52, 'collection': 13, 'unknown': 4}` | **Quantifiers:** `{'unknown': 84, 'exists': 40, 'none': 9, 'all': 2}`

## Before vs. After (`compare_graphs(require_participant_overlap=True, min_participant_overlap=0.25)`)

| Arm | Anchored Matches | Strict Contradictions | Overlap Tensions | Temporal Changes | Divergences |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Arm A — Baseline (`resolution=None`)** | `8` | `1` | `0` | `0` | `0` |
| **Arm B — ADR-0044/0045 Frozen Snapshot** | `11` | `1` | `3` | `0` | `1` |

## Adjudicated Identity & Directed `PART_OF` Verdicts

| Entity A | Entity B | Identity Verdict | Directed `lc.state:part_of` | Confidence |
| --- | --- | --- | --- | ---: |
| `Grusch` | `Advocates of the proposal` | `different` | `none` | `0.88` |
| `officials` | `Sue Gough` | `different` | `none` | `0.73` |
| `Grusch` | `Sue Gough` | `different` | `none` | `1.00` |
| `officials` | `Kirkpatrick` | `different` | `none` | `0.93` |
| `Grusch` | `Kirkpatrick` | `different` | `none` | `1.00` |
| `Grusch` | `Jesse Marcel` | `different` | `none` | `1.00` |
| `Grusch` | `Robert Scott Lazar` | `different` | `none` | `1.00` |
| `the U.S.` | `Roswell Army Air Field personnel` | `different` | `b_part_of_a` | `0.99` |
| `AARO` | `each person` | `different` | `none` | `0.97` |
| `Sue Gough` | `Kirkpatrick` | `different` | `none` | `0.99` |
| `DHS leaders` | `Grusch` | `different` | `none` | `0.94` |
| `AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1"` | `Grusch` | `different` | `none` | `0.96` |
| `AARO` | `the top-secret Project Mogul` | `different` | `none` | `1.00` |
| `the U.S. government` | `the army` | `different` | `b_part_of_a` | `0.97` |
| `AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1"` | `Jesse Marcel` | `different` | `none` | `1.00` |
| `each person` | `the top-secret Project Mogul` | `different` | `none` | `0.99` |

## Adjudicated Generic/Quantified Concept Relations

| Concept A | Concept B | Relation | Confidence |
| --- | --- | --- | ---: |
| `UFO programs` | `UAP technologies` | `overlap` | `0.83` |
| `UFO programs` | `evidence of extraterrestrial visitation to Earth` | `disjoint` | `0.91` |
| `UFO programs` | `information` | `disjoint` | `0.90` |
| `multiple spacecraft` | `a "flying disc"` | `superset` | `0.66` |
| `UAP` | `a "flying disc"` | `superset` | `0.82` |
| `"non-human 'biologics'"` | `metallic and rubber debris` | `disjoint` | `0.99` |
| `official investigations` | `each person` | `disjoint` | `0.99` |
| `the U.S. government` | `a conspiratorial effort` | `disjoint` | `0.85` |
| `UAP technologies` | `evidence of extraterrestrial visitation to Earth` | `unknown` | `0.53` |
| `any programs regarding the possession or reverse-engineering of any extraterrestrial materials` | `federal government or contractor UFO programs` | `subset` | `0.75` |
| `the U.S. government` | `federal government or contractor UFO programs` | `superset` | `0.82` |
| `UAP technologies` | `information` | `disjoint` | `0.90` |
| `any verifiable information` | `Soviet nuclear tests` | `disjoint` | `0.96` |
| `official investigations` | `the top-secret Project Mogul` | `disjoint` | `0.62` |
| `any empirical evidence` | `Soviet nuclear tests` | `disjoint` | `0.99` |
| `UAP technologies` | `the purpose and source of the debris` | `disjoint` | `0.96` |
| `a conspiratorial effort` | `federal government or contractor UFO programs` | `unknown` | `0.40` |
| `evidence of extraterrestrial visitation to Earth` | `information` | `subset` | `0.98` |
| `some details` | `no evidence of alien life or technology` | `disjoint` | `0.88` |

## Promoted Strict Contradictions & Overlap Tensions (Arm B)

| Grade | Source A | Source B | Span A -> B | Matched Via | Reason | Overlap | Aligned Roles |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| `polarity_contradiction` | `kirkpatrick_and_experts` | `congressional_oversight` | `conversations` (`lc:converse.01`) <-> `speak with` (`lc:confer.01`) | `rollup_frame:Chatting` | `polarity_mismatch(affirmed!=negated)` | `1.00` | `interlocutor_1`: `his` ~ `Grusch` (entity_same) |
| `overlap_tension` | `whistleblower_testimony` | `aaro_official_report` | `conceal` (`lc:conceal.01`) <-> `was hiding` (`lc:hide.01`) | `shared_framenet:Hiding_objects` | `overlap_tension(overlap:affirmed!=negated)` | `1.00` | `hidden_object`: `UFO programs` ~ `UAP technologies` (overlap) |
| `overlap_tension` | `whistleblower_testimony` | `aaro_official_report` | `conceal` (`lc:conceal.01`) <-> `was hiding` (`lc:hide.01`) | `shared_framenet:Hiding_objects` | `overlap_tension(overlap:affirmed!=negated)` | `1.00` | `hidden_object`: `the programs` ~ `UAP technologies` (overlap) |
| `overlap_tension` | `aaro_official_report` | `congressional_oversight` | `exist` (`lc.state:inception`) <-> `were in existence` (`lc.state:inception`) | `exact_id:lc.state:inception` | `overlap_tension(subset:negated!=affirmed)` | `1.00` | `entity`: `any programs regarding the possession or reverse-engineering of any extraterrestrial materials` ~ `federal government or contractor UFO programs` (subset) |
