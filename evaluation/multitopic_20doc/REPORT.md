# 20-Document Multi-Topic Diagnostic & Phase 2 Hybrid Retrieval Evaluation (ADR-0046)

- **Corpus:** `20` verbatim CC BY-SA Wikipedia excerpts across `4` independent topics (`5` docs each; `20` independent syndication groups)
- **Cost:** `$0.13554` extraction (frozen across Phase 1 vs. Phase 2) + `$0.00215` Jev adjudication (`218` individual + `23` concept pairs) = **`$0.13769` total**
- **Local pronoun grounding:** **`33 / 34`** bare pronouns resolved locally | **`6`** explicit text acronyms
- **Hybrid candidate channels:** `{'bm25_name': 64, 'event_role': 50, 'vector_knn': 162}`
- **Real homonym safety (`Michael Jeffrey Jordan` NBA vs. `Michael Irwin Jordan` ML):** kept separate (`merged=False`)
- **Known alias probe recall:** **`9 / 11`** (up from `5 / 11` in Phase 1 before `entities_fts` + `sqlite-vec`/`fastembed` + parenthetical acronym linking)

## Known Alias Probe Results

| Topic | Mention A | Mention B | Resolved Same? | Entity IDs |
| --- | --- | --- | --- | --- |
| `corporate_ownership` | `meta_platforms:Meta` | `whatsapp:Meta Platforms` | `HIT` | `ent_0028` vs `ent_0028` |
| `corporate_ownership` | `meta_platforms:Meta Platforms, Inc.` | `instagram:Meta Platforms` | `HIT` | `ent_0028` vs `ent_0028` |
| `corporate_ownership` | `reality_labs:Reality Labs` | `reality_labs:Oculus VR` | `MISS` | `ent_0071` vs `None` |
| `leadership_change` | `sam_altman:Samuel Harris Altman` | `altman_removal:Sam Altman` | `HIT` | `ent_0011` vs `ent_0011` |
| `leadership_change` | `sam_altman:Samuel Harris Altman` | `altman_removal:Altman` | `HIT` | `ent_0011` vs `ent_0011` |
| `leadership_change` | `openai:OpenAI Group PBC` | `sam_altman:OpenAI` | `HIT` | `ent_0016` vs `ent_0016` |
| `leadership_change` | `openai:OpenAI Group PBC` | `altman_removal:the company` | `MISS` | `ent_0016` vs `None` |
| `homonyms_and_science` | `michael_jordan_nba:Michael Jeffrey Jordan` | `michael_jordan_nba:Jordan` | `HIT` | `ent_0062` vs `ent_0062` |
| `homonyms_and_science` | `chicago_bulls:The Chicago Bulls` | `chicago_bulls:The Bulls` | `HIT` | `ent_0020` vs `ent_0020` |
| `homonyms_and_science` | `chicago_bulls:The Chicago Bulls` | `chicago_bulls:The team` | `HIT` | `ent_0020` vs `ent_0020` |
| `homonyms_and_science` | `michael_jordan_nba:NBA` | `chicago_bulls:National Basketball Association` | `HIT` | `ent_0021` vs `ent_0021` |

## Per-Topic Comparison Summary (`require_participant_overlap=True, min_participant_overlap=0.25`)

| Topic | Baseline (m / c / t / tmp / d) | ADR-0046 Resolved (m / c / t / tmp / d) |
| --- | --- | --- |
| `corporate_ownership` | `7 / 0 / 0 / 0 / 1` | `7 / 0 / 0 / 0 / 1` |
| `leadership_change` | `0 / 0 / 0 / 0 / 0` | `0 / 0 / 0 / 0 / 0` |
| `homonyms_and_science` | `0 / 0 / 0 / 0 / 0` | `0 / 0 / 0 / 0 / 0` |
| `uap_allegations` | `10 / 0 / 0 / 0 / 0` | `13 / 0 / 2 / 0 / 1` |

## Adjudicated `SAME` Merges (`19`) & Directed `PART_OF` Edges (`59`)

| Type | Entity A | Entity B | Confidence |
| --- | --- | --- | ---: |
| `SAME` | `the American technology conglomerate Meta Platforms` | `Meta Platforms` | `1.00` |
| `SAME` | `co-founder and chief executive Sam Altman` | `Sam Altman` | `1.00` |
| `SAME` | `co-founder and chief executive Sam Altman` | `Samuel Harris Altman` | `1.00` |
| `SAME` | `OpenAI` | `OpenAI Group PBC` | `0.86` |
| `SAME` | `Sam Altman` | `Samuel Harris Altman` | `1.00` |
| `SAME` | `AARO` | `AARO (All-domain Anomaly Resolution Office)` | `0.98` |
| `SAME` | `AARO (All-domain Anomaly Resolution Office)` | `his office` | `0.92` |
| `SAME` | `AARO (All-domain Anomaly Resolution Office)` | `the office` | `0.93` |
| `SAME` | `AARO's director Sean Kirkpatrick` | `Kirkpatrick` | `0.94` |
| `SAME` | `a classified US government project` | `the top-secret Project Mogul` | `0.66` |
| `SAME` | `the government` | `the U.S. federal government` | `0.98` |
| `SAME` | `the government` | `the U.S. government` | `0.97` |
| `SAME` | `the government` | `the US government` | `0.96` |
| `SAME` | `his office` | `the office` | `0.90` |
| `SAME` | `the U.S. federal government` | `the U.S. government` | `0.99` |
| `SAME` | `the U.S. federal government` | `the US government` | `1.00` |
| `SAME` | `the U.S. government` | `the US government` | `1.00` |
| `SAME` | `AARO` | `his office` | `0.89` |
| `SAME` | `AARO` | `the office` | `0.71` |
| `B_PART_OF_A` | `the American technology conglomerate Meta Platforms` | `Meta AI` | `0.95` |
| `A_PART_OF_B` | `Facebook` | `Facebook, Instagram, WhatsApp, Messenger, and Threads` | `0.90` |
| `B_PART_OF_A` | `Facebook, Instagram, WhatsApp, Messenger, and Threads` | `Instagram` | `0.95` |
| `B_PART_OF_A` | `Facebook, Instagram, WhatsApp, Messenger, and Threads` | `WhatsApp Messenger` | `0.94` |
| `A_PART_OF_B` | `Meta AI` | `Meta Platforms` | `0.97` |
| `B_PART_OF_A` | `Meta AI` | `Meta's fundamental AI Research laboratory FAIR` | `0.95` |
| `B_PART_OF_A` | `Meta Platforms` | `Meta's fundamental AI Research laboratory FAIR` | `0.98` |
| `A_PART_OF_B` | `Meta's fundamental AI Research laboratory FAIR` | `Reality Labs - Research (RLR) division` | `0.92` |
| `B_PART_OF_A` | `Reality Labs` | `Reality Labs - Research (RLR) division` | `0.97` |
| `B_PART_OF_A` | `Meta Platforms` | `Reality Labs` | `1.00` |
| `B_PART_OF_A` | `the American technology conglomerate Meta Platforms` | `Facebook` | `0.89` |
| `A_PART_OF_B` | `Instagram` | `Meta Platforms` | `0.85` |
| `B_PART_OF_A` | `Meta Platforms` | `WhatsApp Messenger` | `0.81` |
| `A_PART_OF_B` | `Facebook, Instagram, WhatsApp, Messenger, and Threads` | `Meta Platforms` | `0.70` |
| `B_PART_OF_A` | `the American technology conglomerate Meta Platforms` | `Facebook, Instagram, WhatsApp, Messenger, and Threads` | `0.67` |
| `B_PART_OF_A` | `the American technology conglomerate Meta Platforms` | `Instagram` | `0.74` |
| `B_PART_OF_A` | `Meta Platforms` | `Reality Labs - Research (RLR) division` | `1.00` |
| `A_PART_OF_B` | `Meta's fundamental AI Research laboratory FAIR` | `Reality Labs` | `1.00` |
| `A_PART_OF_B` | `co-founder Ilya Sutskever and chief technology officer Mira Murati` | `employees and investors` | `0.66` |
| `A_PART_OF_B` | `Microsoft CEO Satya Nadella` | `Microsoft Corporation` | `0.98` |
| `B_PART_OF_A` | `OpenAI` | `OpenAI's board of directors` | `1.00` |
| `B_PART_OF_A` | `OpenAI Group PBC` | `OpenAI's board of directors` | `1.00` |
| `B_PART_OF_A` | `OpenAI` | `Sam Altman` | `0.67` |
| `A_PART_OF_B` | `Gregory Brockman` | `OpenAI` | `0.91` |
| `A_PART_OF_B` | `co-founder and chief executive Sam Altman` | `OpenAI` | `0.89` |
| `A_PART_OF_B` | `co-founder Ilya Sutskever and chief technology officer Mira Murati` | `OpenAI` | `0.99` |
| `A_PART_OF_B` | `the Central Division of the Eastern Conference` | `the National Basketball Association (NBA)` | `1.00` |
| `B_PART_OF_A` | `AARO` | `AARO's director Sean Kirkpatrick` | `0.99` |
| `B_PART_OF_A` | `AARO (All-domain Anomaly Resolution Office)` | `AARO's director Sean Kirkpatrick` | `0.99` |
| `A_PART_OF_B` | `a classified US government project` | `elements within the US government` | `0.68` |
| `A_PART_OF_B` | `a classified US government project` | `the government` | `0.94` |
| `A_PART_OF_B` | `a classified US government project` | `the U.S. government` | `0.89` |
| `A_PART_OF_B` | `a classified US government project` | `the US government` | `0.83` |
| `A_PART_OF_B` | `elements within the US government` | `the government` | `0.92` |
| `A_PART_OF_B` | `elements within the US government` | `the U.S. federal government` | `0.98` |
| `A_PART_OF_B` | `elements within the US government` | `the U.S. government` | `0.97` |
| `A_PART_OF_B` | `elements within the US government` | `the US government` | `0.91` |
| `B_PART_OF_A` | `elements within the US government` | `the White House or the US Congress` | `0.92` |
| `A_PART_OF_B` | `Roswell Army Air Field personnel` | `the United States Army Air Forces` | `1.00` |
| `A_PART_OF_B` | `the United States House Committee on Oversight and Accountability` | `the White House or the US Congress` | `0.93` |
| `B_PART_OF_A` | `the US government` | `the White House or the US Congress` | `0.94` |
| `A_PART_OF_B` | `Congressional` | `the U.S.` | `0.88` |
| `B_PART_OF_A` | `the DOD` | `Sue Gough` | `1.00` |
| `A_PART_OF_B` | `officials` | `the U.S. federal government` | `0.91` |
| `A_PART_OF_B` | `AARO (All-domain Anomaly Resolution Office)` | `the DOD` | `1.00` |
| `A_PART_OF_B` | `DHS leaders` | `the U.S. government` | `0.99` |
| `A_PART_OF_B` | `AARO` | `the U.S. government` | `0.89` |
| `A_PART_OF_B` | `Advocates of the proposal` | `the U.S. government` | `0.94` |
| `A_PART_OF_B` | `Kona Blue` | `the US government` | `0.86` |
| `B_PART_OF_A` | `officials` | `Sue Gough` | `0.81` |
| `A_PART_OF_B` | `Roswell Army Air Field personnel` | `the U.S.` | `0.95` |
| `A_PART_OF_B` | `AARO` | `the government` | `1.00` |
| `B_PART_OF_A` | `the government` | `officials` | `0.93` |
| `A_PART_OF_B` | `a bipartisan group of U.S. representatives` | `the White House or the US Congress` | `0.90` |
| `A_PART_OF_B` | `AARO` | `the U.S. federal government` | `0.99` |
| `A_PART_OF_B` | `AARO's director Sean Kirkpatrick` | `the office` | `0.84` |
| `A_PART_OF_B` | `a bipartisan group of U.S. representatives` | `Congressional` | `0.69` |
| `A_PART_OF_B` | `a bipartisan group of U.S. representatives` | `the U.S.` | `0.90` |
| `A_PART_OF_B` | `Representatives Anna Paulina Luna and Tim Burchett` | `the White House or the US Congress` | `0.97` |
