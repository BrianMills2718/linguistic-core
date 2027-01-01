# Pack Schema & Build Pipeline (`linguistic_core@0.5.1`)

Exact schema specification for the `linguistic-core-v2` pack format stored under `ontology_packs/linguistic_core/0.5.1/`, plus how the pack is built and verified.

---

## 1. Directory Layout & Hash Verification

The distributed `linguistic-core-v2` pack contains six files. Small test slices may omit the state table entirely.

| File | Rows in `0.5.1` | Purpose |
| --- | ---: | --- |
| `manifest.yaml` | — | Pack metadata (`id`, `version`, `schema_version`), exact row counts, compiler version, and SHA-256 digests of all 5 JSONL files. |
| `predicates.jsonl` | `9,435` | One row per PropBank 3.4 roleset (`7,682` with `:v` alias, `1,753` non-verbal). |
| `roles.jsonl` | `24,353` | Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`). |
| `external_links.jsonl` | `30,513` | Provenance-tagged links to FrameNet 1.7 (`7,401`), SUMO (`16,499`), and VerbNet 3.4 (`6,613`). |
| `hierarchy_edges.jsonl` | `1,595` | FrameNet frame-to-frame relations (`Inherits from`, `Uses`, `Subframe of`, `Perspective on`) with `role_transforms`. |
| `state_relations.jsonl` | `138` | Persistent standing relations (`35` CC0 Wikidata + `103` Jev-filtered factual `Merge.kif` SUMO relations). |

On load, `LinguisticCoreV2.load(pack_dir, verify_hashes=True)` computes the SHA-256 digest of every JSONL file's raw UTF-8 LF bytes (enforced across Windows/Linux via `.gitattributes`) and raises `PACK_HASH_MISMATCH` if any byte differs from `manifest.yaml`. Missing digests, undeclared or missing tables, incorrect row counts, duplicate keys and broken predicate/role references also fail validation. Setting `verify_hashes=False` skips only the digest checks.

---

## 2. Per-File JSONL Schemas

### `predicates.jsonl` (`PredicateRecordV2`)
```json
{
  "aliases": ["acquire:v", "acquisition:n"],
  "lemma": "acquire",
  "name": "get",
  "predicate_id": "lc:acquire.01",
  "propbank_id": "acquire.01",
  "wordnet_keys": ["acquire%2:40:00::"]
}
```

### `roles.jsonl` (`CanonicalRoleV2` + `predicate_id`)
```json
{
  "arg_position": "ARG0",
  "description": "agent, entity acquiring something",
  "framenet_roles": ["Getting:Recipient"],
  "local_name": "agent_entity_acquiring_something",
  "predicate_id": "lc:acquire.01",
  "role_definition_id": "lc.roledef.acquire.01.agent_entity_acquiring_something",
  "verbnet_roles": ["Agent"]
}
```
- Role identity is strictly **predicate-local** (`ARG0` on `buy.01` is never assumed equivalent to `ARG0` on `sell.01` or `acquire.01`).
- `14` PropBank rolesets in `0.5.1` legitimately declare `0` roles (e.g., `lc:be.03`, `lc:make.LV`).

### `external_links.jsonl` (`ExternalLinkV2` + `predicate_id`)
```json
{
  "note": "verified | role_map=jev",
  "predicate_id": "lc:acquire.01",
  "provenance": "two_model_verified",
  "relation": "exactMatch",
  "resource": "framenet",
  "role_map": {
    "Recipient": "agent_entity_acquiring_something",
    "Theme": "thing_acquired"
  },
  "source_detail": "propbank_lexlink:manual+strict-conv:conf=0.8",
  "target_id": "Getting"
}
```

- **`resource`:** `"framenet"` | `"sumo"` | `"verbnet"`
- **`relation`:** `"exactMatch"` | `"closeMatch"` | `"narrowerThan"` | `"broaderThan"` | `"instanceOf"` | `"incompatibleWith"` | `"unverified_native"`
- **`provenance` values:**
  - Verified FrameNet (5,998 rows) uses `two_model_verified` or `three_model_majority`. A nonempty `role_map` occurs on 5,908 links and maps frame elements to local role names. Of these, 3,677 cover every declared local role. The other 2,231 are partial. The `note` field preserves votes and records supplemental bindings via `role_additions=curated_pack_051`.
  - Explicitly rejected native FrameNet (`1,349` rows): `"rejected_by_two_models"`, `"rejected_by_majority"` (retained for auditability; never returned by `LinguisticCoreV2`).
  - Unresolved disagreed native FrameNet (`54` rows): `"three_model_disagreed"`.
  - SUMO (16,499 rows) includes 3,087 `linguist_native` links, 13,384 `jev_sumo_classified` links and 28 `curated_override` links. Tests check every term against the approved modules.
  - VerbNet 3.4 (`6,613` rows across `4,809` predicates): `"linguist_native"`.

### `hierarchy_edges.jsonl` (`HierarchyEdgeV2`)
```json
{
  "relation_type": "Inherits from",
  "role_transforms": {
    "Buyer": "Recipient",
    "Goods": "Theme"
  },
  "sub_frame": "Commerce_buy",
  "super_frame": "Getting"
}
```
- `1,595` rows total (`781` `Inherits from`, `556` `Uses`, `131` `Subframe of`, `127` `Perspective on`; `1,589` with non-empty `role_transforms`).

### `state_relations.jsonl` (`StateRelationV1`)
```json
{
  "aliases": ["worked for", "employed by", "joined the staff of", "employee of"],
  "description": "Person or organization for which the subject works or worked.",
  "example": "'Alice works for Acme' -> subject=Alice, object=Acme",
  "inverse_relation_id": null,
  "label": "employer",
  "license": "CC0-1.0",
  "object_role": "employer",
  "object_sumo_type": "Organization",
  "related_predicate_ids": ["lc:employ.01", "lc:work.01"],
  "relation_id": "lc.state:employer",
  "source": "wikidata_cc0",
  "subject_role": "employee",
  "subject_sumo_type": "Human",
  "sumo_relation": "employs",
  "sumo_relation_inverse": true,
  "wikidata_property_id": "P108"
}
```
- `sumo_relation_inverse` swaps the local subject and object when expressing the SUMO relation. For example, Alice works for Acme becomes `employs(Acme, Alice)`. Pack 0.5.1 stores the flag explicitly for every row. Older rows without it load as false.
- `138` rows total: `35` CC0 Wikidata properties (`source="wikidata_cc0"`) + `103` factual `Merge.kif` binary relations (`source="sumo_merge_kif"`, `license="IEEE-SUMO"`).
- `21` state relations carry domain-scoped `related_predicate_ids` (`28` total cross-links) linking equivalent PropBank predicates to standing states.
- Consumers binding arguments to a state relation use deterministic synthetic role IDs: `lc.state.roledef.<slug>.<subject_role>` and `lc.state.roledef.<slug>.<object_role>` (formerly emitted by the retired `MultiEventExtractor` at commit `43e4e32`).

---

## 3. Reproduce pack 0.5.1 offline

Run from a checkout with the project and test dependencies installed.

```bash
python scripts/build_pack_051.py --out-pack-dir out/rebuild-051
python -m pytest -q tests/packs/test_pack_051.py tests/packs/test_semantic_preservation.py
python -m evaluation.semantic_preservation.benchmark 0.5.0 0.5.1
```

Use a fresh output directory. The builder refuses to overwrite existing output.
It starts from the 0.5.0 snapshot at commit `37e78af` and checks its manifest
against the independent pin in [pack_051.yaml](../config/pack_051.yaml).
That snapshot retains the model decisions needed here. Rebuilding the original
model run from its untracked checkpoints is outside this procedure.

1. Reconcile the saved label votes on 5,145 native FrameNet rows with the
   current voting rules. Keep the original notes. The 26 conflicting results
   become `three_model_disagreed`. Gap-fill decisions also select a frame and
   are excluded from this replay.
2. Supplement the two loan role maps, retaining their existing Theme bindings.
   Serialize all state directions from the curated definitions while preserving
   predicate cross-links and the independent SUMO rows.
3. Add the curated Surgery link for `appendectomy.01` with the existing module
   and hierarchy checks. Recompute the file counts and hashes, then reload.
4. The [release tests](../tests/packs/test_pack_051.py) check every versioned
   directory against a separate digest and rebuild 0.5.1 into temporary storage.
   Add a new version and digest when content changes. Keep older entries intact.

## 4. Rules for future builds

The [upstream mapping header](https://github.com/ontologyportal/sumo/blob/d7d8734f1288a1225f54f676a1501391f5b55f88/WordNetMappings/WordNetMappings30-verb.txt#L5-L13)
defines `=` as equivalence, `+` as class specialization and `@` as instance membership.
The parser retains the three complement tags (`:`, `[`, `]`) as source evidence and
excludes them from the positive lookup index. These parsing changes apply to
fresh donor compilations. The correction preserves the native links from 0.5.0.

The optional model indexer in `scripts/` uses `__ABSTAIN__` at the root and
`__STAY__` below it. No supported branch means the last supported parent survives,
or the model contributes no label at the root. An explicit abstention is a
completed checkpoint. Independent native labels retain their source.
Start a fresh checkpoint when the model or decision policy changes.

Historical assembly scripts now stage under `out/0.5.0`. For a new enrichment
run, `build_pack_050.py --bootstrap` produces the provisional input to
`build_state_predicate_links.py --pack-dir out/0.5.0`. Final assembly requires
the state-link checkpoint. Model enrichment can incur charges and is unnecessary
for the offline correction.
