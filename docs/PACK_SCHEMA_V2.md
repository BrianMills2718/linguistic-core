# Pack Schema & Build Pipeline (`linguistic_core@0.5.2`)

Exact schema specification for the `linguistic-core-v2` pack format stored under `ontology_packs/linguistic_core/0.5.2/`, plus how the pack is built and verified.

---

## 1. Directory Layout & Hash Verification

The distributed `linguistic-core-v2` pack contains six files. Small test slices may omit the state table entirely.

| File | Rows in `0.5.2` | Purpose |
| --- | ---: | --- |
| `manifest.yaml` | — | Pack metadata (`id`, `version`, `schema_version`), exact row counts, compiler version, and SHA-256 digests of all 5 JSONL files. |
| `predicates.jsonl` | `9,435` | One row per PropBank 3.4 roleset (`7,682` with `:v` alias, `1,753` non-verbal). |
| `roles.jsonl` | `24,353` | Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`). |
| `external_links.jsonl` | `30,517` | Provenance-tagged links to FrameNet 1.7 (`7,405`), SUMO (`16,499`), and VerbNet 3.4 (`6,613`). |
| `hierarchy_edges.jsonl` | `1,595` | FrameNet frame-to-frame relations (`Inherits from`, `Uses`, `Subframe of`, `Perspective on`) with single or multiple role targets. |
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
- `14` PropBank rolesets in `0.5.2` legitimately declare `0` roles (e.g., `lc:be.03`, `lc:make.LV`).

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
  - Verified FrameNet links include 5,076 `two_model_verified`, 905 `three_model_majority` and 23 `curated_override` rows. Of these 6,004 links, 3,777 map all local roles and 2,139 map some. Another 86 map none and two predicates have no roles. The original votes remain in `note`. Curated role corrections preserve the prior relation decision. A changed decision records the old status and uses `curated_override`.
  - Explicitly rejected native FrameNet (`1,349` rows): `"rejected_by_two_models"`, `"rejected_by_majority"` (retained for auditability; never returned by `LinguisticCoreV2`).
  - Unresolved disagreed native FrameNet (`52` rows): `"three_model_disagreed"`.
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
Of 1,595 edges, 1,589 carry pairs. For 70 source elements on 63 edges,
FrameNet lists several targets. Pack 0.5.2 stores those separately in
`role_alternatives`, such as `{"Cognizer": ["Cognizer", "Medium"]}` on
Scrutinizing_for → Scrutiny. Each source key occurs in just one dictionary.
The optional field defaults to an empty dictionary when loading older packs.
Use reader 0.6.2 or newer and `edge.role_pairs()` for all 9,224 correspondences.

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
- `sumo_relation_inverse` swaps the local subject and object when expressing the SUMO relation. For example, Alice works for Acme becomes `employs(Acme, Alice)`. Since 0.5.1 the pack stores the flag explicitly for every row. Older rows without it load as false.
- `138` rows total: `35` CC0 Wikidata properties (`source="wikidata_cc0"`) + `103` factual `Merge.kif` binary relations (`source="sumo_merge_kif"`, `license="IEEE-SUMO"`).
- `21` state relations carry domain-scoped `related_predicate_ids` (`28` total cross-links) linking equivalent PropBank predicates to standing states.
- Consumers binding arguments to a state relation use deterministic synthetic role IDs: `lc.state.roledef.<slug>.<subject_role>` and `lc.state.roledef.<slug>.<object_role>` (formerly emitted by the retired `MultiEventExtractor` at commit `43e4e32`).

---

## 3. Reproduce pack 0.5.2 offline

```bash
python scripts/build_pack_052.py --out-pack-dir out/rebuild-052
python -m pytest -q tests/packs/test_pack_052.py tests/packs/test_frame_consistency.py
python -m evaluation.semantic_preservation.consistency 0.5.1 0.5.2
```

Use a fresh output directory outside the bundled packs. The builder verifies
the merged [0.5.1 manifest](../ontology_packs/linguistic_core/0.5.1/manifest.yaml)
and [FrameNet inventory](../config/framenet_17_elements.json) against the
[review ledger](../config/pack_052.json). Every review identifies a predicate
and frame and explains its rationale. Optional `bindings` replace the complete
effective map. Optional `relation` records a new judgment. A rationale alone
records a decision to leave the input unchanged. The ledger contains agent
judgments based on the pinned sources, without independent human approval.

The builder retains the raw PropBank hints in `roles.jsonl`. Consumers should
use verified links in `external_links.jsonl` for the reviewed mapping. The
builder checks every verified element against its frame, recomputes table
counts and digests, reloads the result, then moves it into place.
The [release tests](../tests/packs/test_pack_051.py) pin every version.

The inventory derives from FrameNet 1.7 by Collin F. Baker, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
It contains frame and element names plus selected pairs from `frRelation.xml`.
To verify it using the [pinned archive](../config/linguistic_sources_v1.yaml),
run `python scripts/snapshot_framenet_17.py /path/to/framenet_v17.zip --check`.
Normal rebuilds need neither the archive nor model checkpoints.

The predecessor remains reproducible via
`python scripts/build_pack_051.py --out-pack-dir out/rebuild-051`. Its pinned
input is the 0.5.0 snapshot at `37e78af`. It replays native votes, preserves
state direction, and supplements the loan role maps and appendectomy link.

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
