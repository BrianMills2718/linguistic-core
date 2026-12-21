# Jev-Only SUMO `Merge.kif` Top-Down Routing — Full-Scale Evaluation (`0.4.0`)

- **Pack:** `linguistic_core@0.4.0` (`9,435` PropBank 3.4 rolesets + `35` Wikidata state relations)
- **Hierarchy:** pure, unmodified SUMO `Merge.kif` (`data/sumo_plus.db`: `226` `Process` nodes + `54` `Attribute` nodes + `Relation`)
- **Router model:** OpenRouter Jev (`~typesafe/jev-latest` -> `typesafe/jev-1.16-20261216`, `POST /api/v1/decisions`)
- **Zero keyword lookup and zero embeddings.**

## 1. Full-Pack Multi-Label Indexing (`scripts/build_jev_sumo_index.py`)

- **Predicates mapped:** `9,435 / 9,435` (`0` errors)
- **Top-level split:** `8,151` `Process` + `1,284` `Attribute`
- **SUMO `Merge.kif` classes populated:** `231`
- **Total indexing cost:** `$0.5928` (`798s` wall time with 64 workers and keep-alive HTTP pooling)
- **Dense-leaf handling:** whenever winning SUMO leaves yield `> 150` candidates, `JevSumoRouter` narrows via verified FrameNet frames first and then parallel chunked Jev tournaments (zero alphabetical truncation).

## 2. Full-Scale 24-Sentence Idiom / State / Core Routing Benchmark

- **Wall time:** `2.62s` (`0.76s` average latency per sentence, `6.7` Jev calls avg)
- **Total cost:** `$0.00463` (`$0.00019` per sentence)

| Slice | Strict Top-1 | Strict Top-3 | Semantically Verified Top-1 | Notes |
| --- | ---: | ---: | ---: | --- |
| **12 idioms / non-lemma** | `5/12` | `7/12` | `6/12` (+ `table.02` "postpone consideration of" for `I08`) | `I01` picked `discharge.101` ("release from location") with `dismiss.01` at #2; `I04` picked `file.01` with `lawsuit.04` at #3; `I11` picked `collapse.02` ("stock reportage"); genuine misses: `I03` (`dominate.01`), `I06` (`close.03`), `I12` (`give.01`) |
| **6 persistent states (`Relation`)** | `6/6` | `6/6` | `6/6` (`100%`) | All 6 routed via `Entity -> Relation` in 2 Jev calls each |
| **6 core verbal / passive / nominal** | `5/6` | `5/6` | `6/6` (`100%`) | `V06` ("Acme agreed to acquire Beta") picked `consent.01` ("agree (to), agreed upon by both parties", `FN=Agree_or_refuse_to_act`) |

*(Compare the earlier 65-predicate vertical slice: `10/12` top-1 idioms, `6/6` states, `6/6` core — full `9,435`-predicate density exposed fine-grained sense competition such as `discharge.101` vs `dismiss.01` and `close.03` vs `cancel.01`.)*

## 3. Full-Scale 66-Pair Canonicalization Benchmark (`9,435` Predicates)

- **Jev SUMO routing:** `84` unique sentences in `6.51s` wall (`10.5` Jev calls avg, `$0.03428` total = `$0.00041`/sentence)
- **Role/scope extraction:** `openrouter/anthropic/claude-haiku-5.5` (`$0.0299` total)
- **Pure Jev top-1 predicate** and **Jev top-10 shortlist + Haiku selection** produced **identical** scores across all three strategies:

### Full 66-pair archived key

| Strategy | Precision | Recall | F1 | Under-Collapse (FN) | Over-Collapse (FP) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `exact_propbank` | 0.900 | 0.310 | **0.462** | 20 | 1 |
| `shared_framenet` | 0.905 | 0.655 | **0.760** | 10 | 2 |
| `hierarchy_rollup` (`max_target_fanout=100`) | 0.909 | 0.690 | **0.784** | 9 | 2 |

### Clean in-scope 62-pair subset (excluding out-of-scope coref `D07, D08` and contested `A11, C13`)

| Strategy | Precision | Recall | F1 | Under-Collapse (FN) | Over-Collapse (FP) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `exact_propbank` | 0.900 | 0.360 | **0.514** | 16 | 1 |
| `shared_framenet` | 0.905 | 0.760 | **0.826** | 6 | 2 |
| `hierarchy_rollup` (`max_target_fanout=100`) | **0.909** | **0.800** | **0.851** | 5 | **2** |

## Key Takeaways

1. **Pure Jev top-1 over unmodified SUMO `Merge.kif` beat the repaired lexical baseline on the clean 62-pair key (`0.851 F1` vs `0.840 F1`) and cut over-collapse false positives in half (`2` vs `4`)**—with zero keyword lookup, zero embeddings, and zero custom top-level ontology redesign.
2. **State routing (`Entity -> Relation`) was `6/6` (`100%`) in 2 Jev calls.**
3. **Where full-scale idiom routing still loses points:** literal-verb traps (`"gave Jane the ax"` -> `give.01`), embedded-noun traps (`"called off the merger"` -> `close.03`), and subtle PropBank sense collisions (`discharge.101` vs `dismiss.01` on `"let Jane go"`).
4. **Raw JSON artifact:** `evaluation/jev_sumo_full_v1/summary.json`.
