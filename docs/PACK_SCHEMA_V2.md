# Pack Schema & Build Pipeline (`linguistic_core@0.5.0`)

Exact schema specification for the `linguistic-core-v2` pack format stored under `ontology_packs/linguistic_core/0.5.0/`, plus how the pack is built and verified.

---

## 1. Directory Layout & Hash Verification

Every `linguistic-core-v2` pack directory contains 6 files:

| File | Rows in `0.5.0` | Purpose |
| --- | ---: | --- |
| `manifest.yaml` | — | Pack metadata (`id`, `version`, `schema_version`), exact row counts, compiler version, and SHA-256 digests of all 5 JSONL files. |
| `predicates.jsonl` | `9,435` | One row per PropBank 3.4 roleset (`7,682` with `:v` alias, `1,753` non-verbal). |
| `roles.jsonl` | `24,353` | Predicate-local role definitions (`lc.roledef.<roleset>.<local_name>`). |
| `external_links.jsonl` | `35,068` | Provenance-tagged links to FrameNet 1.7 (`7,401`), SUMO (`21,054`), and VerbNet 3.4 (`6,613`). |
| `hierarchy_edges.jsonl` | `1,595` | FrameNet frame-to-frame relations (`Inherits from`, `Uses`, `Subframe of`, `Perspective on`) with `role_transforms`. |
| `state_relations.jsonl` | `138` | Persistent standing relations (`35` CC0 Wikidata + `103` Jev-filtered factual `Merge.kif` SUMO relations). |

On load, `LinguisticCoreV2.load(pack_dir, verify_hashes=True)` computes the SHA-256 digest of every JSONL file's raw UTF-8 LF bytes (enforced across Windows/Linux via `.gitattributes`) and raises `PACK_HASH_MISMATCH` if any byte differs from `manifest.yaml`.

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
- `14` PropBank rolesets in `0.5.0` legitimately declare `0` roles (e.g., `lc:be.03`, `lc:make.LV`).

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
- **`relation`:** `"exactMatch"` | `"closeMatch"` | `"narrowerThan"` | `"broaderThan"` | `"incompatibleWith"` | `"unverified_native"`
- **`provenance` values:**
  - Verified FrameNet (`6,024` rows): `"two_model_verified"`, `"three_model_majority"` (`5,932 / 6,024` = `98.5%` carry non-empty `role_map`, where keys are FrameNet Frame Elements and values are predicate-local `local_name`s).
  - Explicitly rejected native FrameNet (`1,349` rows): `"rejected_by_two_models"`, `"rejected_by_majority"` (retained for auditability; never returned by `LinguisticCoreV2`).
  - Unresolved disagreed native FrameNet (`28` rows): `"three_model_disagreed"`.
  - SUMO (`21,054` rows, `9,435 / 9,435` = `100%` coverage): `"linguist_native"` (`3,087` WordNet-bridged) and `"jev_sumo_classified"` (`17,967` multi-label `Merge.kif`). Every SUMO term is verified by pytest against the 46 ADR-0040-approved modules.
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
  "aliases": ["works for", "employed by", "employee of"],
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
  "wikidata_property_id": "P108"
}
```
- `138` rows total: `35` CC0 Wikidata properties (`source="wikidata_cc0"`) + `103` factual `Merge.kif` binary relations (`source="sumo_merge_kif"`, `license="IEEE-SUMO"`).
- `21` state relations carry domain-scoped `related_predicate_ids` (`28` total cross-links) linking equivalent PropBank predicates to standing states.
- Consumers binding arguments to a state relation use deterministic synthetic role IDs: `lc.state.roledef.<slug>.<subject_role>` and `lc.state.roledef.<slug>.<object_role>` (formerly emitted by the retired `MultiEventExtractor` at commit `43e4e32`).

---

## 3. Rebuilding `0.5.0` from `0.4.0` (Historical `43e4e32`-era Build Scripts)

> **Build-script note (`ADR-0049`):** The five Jev enrichment and pack-assembly scripts below import `linguistic_core.jev_sumo_router`, which was retired from `main` in `v0.6.0` (preserved at git commit `43e4e32`). Re-running these offline build scripts from scratch requires checking out `43e4e32` (or providing a compatible router client).

`0.5.0` was assembled deterministically from `0.4.0` + four Jev checkpoint JSONL files in gitignored `out/`:

1. **Multi-label SUMO `Merge.kif` index (`9,435` predicates, `~$0.59`):**
   ```bash
   uv run python scripts/build_jev_sumo_index.py
   ```
2. **Verified FrameNet `role_map` alignment (`4,311` links missing native/gap role maps, `~$0.11`):**
   ```bash
   uv run python scripts/build_jev_framenet_role_maps.py
   ```
3. **Factual `Merge.kif` binary state relation filter (`204` candidates -> `103` states, `~$0.003`):**
   ```bash
   uv run python scripts/build_merge_state_relations.py
   ```
4. **Domain-scoped state-to-predicate cross-links (`138` states -> `21` cross-linked, `~$0.008`):**
   ```bash
   uv run python scripts/build_state_predicate_links.py
   ```
5. **Deterministic pack assembly + SHA-256 verification:**
   ```bash
   uv run python scripts/build_pack_050.py
   uv run --extra dev pytest -q tests/packs/test_v2_query.py
   ```
