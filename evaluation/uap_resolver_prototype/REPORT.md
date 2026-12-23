# ADR-0044 Prototype Evaluation: Local Coref, Reversible Resolver & Quantifier-Aware Comparison

- **Corpus:** Exact 5 verbatim CC BY-SA UAP excerpts from `evaluation/uap_framing_study/`
- **Cost:** `$0.06183` extraction + `$0.00024` Jev adjudication = **`$0.06207` total**
- **Local coreference:** `14 / 15` bare pronouns resolved to verified in-passage antecedents
- **Reference kinds:** `{'individual': 56, 'quantified': 11, 'generic': 49, 'collection': 14}` | **Quantifiers:** `{'unknown': 82, 'exists': 41, 'none': 5, 'all': 2}`

## Before vs. After (`compare_graphs(require_participant_overlap=True, min_participant_overlap=0.25)`)

| Arm | Anchored Matches | Anchored Contradictions | Anchored Divergences |
| --- | ---: | ---: | ---: |
| **Arm A — Baseline (`resolution=None`)** | `14` | `0` | `0` |
| **Arm B — ADR-0044 Frozen Snapshot** | `13` | `2` | `2` |

## Adjudicated Identity & Directed `PART_OF` Verdicts

| Entity A | Entity B | Identity Verdict | `lc.state:part_of` (undirected in v1 run) | Confidence |
| --- | --- | --- | --- | ---: |
| `Grusch` | `Advocates of the proposal` | `different` | `no` | `0.95` |
| `officials` | `Sue Gough` | `different` | `no` | `0.84` |
| `Grusch` | `Sue Gough` | `different` | `no` | `1.00` |
| `officials` | `Kirkpatrick` | `different` | `no` | `0.89` |
| `Grusch` | `Kirkpatrick` | `different` | `no` | `0.99` |
| `Congressional` | `the United States House Committee on Oversight and Accountability` | `uncertain` | `no` | `0.54` |
| `Grusch` | `retired United States Air Force officer Jesse Marcel` | `different` | `no` | `1.00` |
| `Grusch` | `Robert Scott Lazar` | `different` | `no` | `1.00` |
| `Grusch` | `Lazar` | `different` | `no` | `1.00` |
| `the U.S.` | `Roswell Army Air Field personnel` | `different` | `yes` | `0.75` |
| `Sue Gough` | `Kirkpatrick` | `different` | `no` | `0.94` |
| `DHS leaders` | `Grusch` | `different` | `no` | `0.99` |
| `AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1"` | `Grusch` | `different` | `no` | `0.98` |
| `AARO "Report on the Historical Record of U.S. Government Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1"` | `Jesse Marcel` | `different` | `no` | `1.00` |

## Adjudicated Generic/Quantified Concept Relations

| Concept A | Concept B | Relation | Confidence |
| --- | --- | --- | ---: |
| `UFO programs` | `UAP technologies` | `overlap` | `0.83` |
| `UFO programs` | `evidence of extraterrestrial visitation to Earth` | `disjoint` | `0.87` |
| `a multi-decade UAP crash retrieval and reverse-engineering program` | `what they heard` | `disjoint` | `0.78` |
| `UFO programs` | `information` | `disjoint` | `0.90` |
| `multiple spacecraft of what he calls "non-human" origin as well as corpses of deceased pilots` | `a "flying disc"` | `unknown` | `0.45` |
| `UAP` | `a "flying disc"` | `superset` | `0.63` |
| `"non-human 'biologics'"` | `metallic and rubber debris` | `disjoint` | `0.98` |
| `UAP technologies` | `evidence of extraterrestrial visitation to Earth` | `unknown` | `0.41` |
| `the U.S. government` | `federal government or contractor UFO programs` | `superset` | `0.85` |
| `UAP technologies` | `information` | `disjoint` | `0.89` |
| `any verifiable information` | `Soviet nuclear tests` | `disjoint` | `1.00` |
| `any empirical evidence` | `Soviet nuclear tests` | `disjoint` | `1.00` |
| `UAP technologies` | `the purpose and source of the debris` | `disjoint` | `0.96` |
| `evidence of extraterrestrial visitation to Earth` | `information` | `subset` | `0.98` |
| `some details` | `no evidence of alien life or technology` | `disjoint` | `0.85` |

## Promoted Anchored Polarity Contradictions (Arm B)

| Source A | Source B | Span A -> B | Matched Via | Reason | Overlap | Aligned Roles |
| --- | --- | --- | --- | --- | ---: | --- |
| `whistleblower_testimony` | `aaro_official_report` | `conceal` (`lc:conceal.01`) <-> `hiding` (`lc:hide.01`) | `shared_framenet:Hiding_objects` | `quantifier_contradiction(affirmed!=negated)` | `1.00` | `hidden_object`: `UFO programs` ~ `UAP technologies` |
| `whistleblower_testimony` | `aaro_official_report` | `conceal` (`lc:conceal.01`) <-> `hiding` (`lc:hide.01`) | `shared_framenet:Hiding_objects` | `polarity_mismatch(affirmed!=negated)` | `1.00` | `hidden_object`: `the programs` ~ `UAP technologies` |
