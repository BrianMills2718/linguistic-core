# `linguistic_core@0.5.0` End-to-End Verification Report

- **Pack:** `ontology_packs/linguistic_core/0.5.0/` (SHA-256 verified)
- **Predicates:** `9,435` (`24,353` predicate-local roles; **`9,435 / 9,435` (`100%`) SUMO `Merge.kif` coverage**)
- **External links:** `35,068` (`3,087` `linguist_native` SUMO + `17,967` `jev_sumo_classified` SUMO `Merge.kif` + `6,613` VerbNet 3.4 + `7,401` FrameNet [`6,024` verified; **`5,932 / 6,024` (`98.5%`) carry `role_map`**, up from `1,662` via `+4,270` Jev role alignments across both gap-filled and native verified links])
- **State relations:** `138` (`35` CC0 Wikidata + `103` Jev-filtered factual `Merge.kif` SUMO relations; **`33` cross-linked to `52` equivalent PropBank predicates** via `related_predicate_ids`)
- **Live router run (`scripts/eval_pack_050.py` via `JevSumoRouter.from_pack()`):** `2.35s` wall time, `$0.01114` total cost

## 1. Bundled Call-1 Jev Scope (`polarity`, `modality`, `aspect`) — `6 / 6` (`100%`)

| Case | Sentence | Observed Jev Scope | Routed Predicate |
| --- | --- | --- | --- |
| `SC01` | `"Acme acquired Beta."` | `affirmed / actual / completed` | `acquire.01` |
| `SC02` | `"Acme did not acquire Beta."` | `negated / actual / completed` | `acquire.01` |
| `SC03` | `"Acme agreed to acquire Beta."` | `affirmed / agreed / prospective` | `agree.01` |
| `SC04` | `"Acme was acquiring Beta."` | `affirmed / actual / ongoing` | `unite.01` |
| `SC05` | `"Acme may acquire Beta."` | `affirmed / possible / prospective` | `acquire.01` |
| `SC06` | `"Acme planned to acquire Beta."` | `affirmed / planned / prospective` | `plan.01` |

## 2. Contextualized Idioms & Multi-Event Reification (`target` + `context`) — `7 / 7` (`100%`)

| Case | Context | Target Span | Selected ID | Jev Scope |
| --- | --- | --- | --- | --- |
| `CI01` | `"After Q3 budget cuts, Acme gave Jane the ax on Friday."` | `"gave Jane the ax"` | `fire.02` | `affirmed / actual / completed` |
| `CI02` | `"Before heading into the woods to chop firewood, Acme gave Jane the ax and a rope."` | `"gave Jane the ax"` | `give.01` | `affirmed / actual / completed` |
| `CI03` | `"Following the reorganization, Acme let Jane go after six years with the firm."` | `"let Jane go"` | `fire.02` | `affirmed / actual / completed` |
| `CI04` | `"Under antitrust pressure, Acme called off the merger with Beta."` | `"called off"` | `abort.01` | `affirmed / actual / completed` |
| `CI05` | `"Under antitrust pressure, Acme called off the merger with Beta."` | `"the merger"` | `merge.01` | `negated / planned / prospective` |
| `CI06` | `"In a press release today, Acme announced the acquisition of Beta."` | `"announced"` | `announce.01` | `affirmed / actual / completed` |
| `CI07` | `"In a press release today, Acme announced the acquisition of Beta."` | `"the acquisition"` | `acquire.01` | `affirmed / actual / completed` |

## 3. Expanded `138` Persistent State Relations — `5 / 8` direct `Relation` hits (`7 / 8` including `related_predicate_ids` cross-links)

- **Direct `Entity -> Relation` hits (`5/8`):** `"Alice works for Acme."` -> `lc.state:employer`; `"Acme is headquartered in Austin."` -> `lc.state:headquarters_location`; `"Alice is married to Bob."` -> `lc.state:spouse`; `"The wooden crate contains fresh apples."` -> `lc.state:contains`; `"Alice lives in Seattle."` -> `lc.state:inhabits`.
- **Verb-routed + cross-linked to `lc.state:*` (`2/8`):** `"Alice wears a blue wool coat."` -> `[Process] wear.01` (cross-linked to `lc.state:wears`); `"Alice believes that the deal will close."` -> `[Process] believe.01` (cross-linked to `lc.state:believes`).
- **Attribute-routed without direct cross-link (`1/8`):** `"The steel bridge weighs 500 tons."` -> `[Attribute] heavy.01`.

Raw JSON artifact: `evaluation/pack_050_verification/summary.json`.
