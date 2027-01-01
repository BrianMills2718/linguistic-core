# Usage & Python API Reference (`linguistic-core` `v0.6.2`)

Practical guide to installing `linguistic-core` and calling the pure offline vocabulary pack API (`LinguisticCoreV2`, `StateRelationV1`, and `packaged_assets`).

> **Scope (`ADR-0049`):** `linguistic-core` (`v0.6.2`) is strictly a pure offline vocabulary pack and compiler/verification repository. It makes zero network calls, requires zero API keys, and has only `pydantic` and `PyYAML` as runtime dependencies. Earlier in-repo runtime experiments (`JevSumoRouter`, `MultiEventExtractor`, `compare_graphs`, `EntityResolver`, `temporal`) were retired in `v0.6.0` and remain preserved in git history at commit `43e4e32`.

---

## 1. Installation & Environment

### From a local checkout

```bash
uv sync --extra dev
uv run python -m pytest -q
```

### Build a standalone wheel

```bash
uv build --wheel
```

The wheel (Python `>=3.11`) bundles:
- `ontology_packs/linguistic_core/` (`0.5.2` plus `0.1.0`–`0.5.1`)
- `linguistic_trace_adjuncts/linguistic_core/`
- `data/sumo_merge_kif.json` (clean IEEE-licensed SUMO `Merge.kif` hierarchy; `data/sumo_plus.db` is excluded)

Runtime dependencies: `pydantic>=2.8.0` and `PyYAML>=6.0.1` only.

---

## 2. Read-Only Vocabulary Query & Roll-Up (`LinguisticCoreV2`)

Module: `src/linguistic_core/v2_query.py`

```python
from linguistic_core import LinguisticCoreV2, installed_sumo_hierarchy_path

lc = LinguisticCoreV2.load_default()           # loads bundled 0.5.2 pack + verifies SHA-256 hashes
# Or explicit path:
# lc = LinguisticCoreV2.load(Path("ontology_packs/linguistic_core/0.5.2"), verify_hashes=True)

lc.get_predicate("lc:acquire.01")              # PredicateRecordV2 (roles, aliases, links)
lc.find_by_frame("Getting", include_subframes=True)
lc.find_by_alias("acquisition", pos="n")
lc.roll_up("lc:buy.01", max_depth=2, max_target_fanout=100)
lc.get_state_relation("P108")                  # lc.state:employer
lc.find_state_relations_for_predicate("lc:wear.01")

merge_kif_json = installed_sumo_hierarchy_path()  # Path to bundled IEEE SUMO Merge.kif JSON
```

### Key methods

| Method | Signature / Behavior |
| --- | --- |
| `get_predicate(id)` | Accepts `"lc:acquire.01"` or `"acquire.01"`. Returns `PredicateRecordV2 \| None`. |
| `find_by_lemma(lemma)` | All rolesets for a lemma (e.g., `"fire"` -> `fire.01`..`fire.05`). |
| `find_by_alias(alias, *, pos=None)` | Lookup by lexical/nominal alias (e.g., `find_by_alias("acquisition", pos="n")` -> `[acquire.01]`). |
| `find_by_frame(frame, *, include_subframes=False, include_perspectives=False, include_unverified=False, max_depth=4)` | Reverse lookup by FrameNet frame. Rejected links (`1,349`) are never returned even if `include_unverified=True`. |
| `find_by_sumo(sumo_class)` | Reverse lookup by SUMO `Merge.kif` class (e.g., `"Firing"`, `"Buying"`). |
| `get_state_relation(key)` | Lookup by canonical ID (`"lc.state:employer"`) or Wikidata ID (`"P108"`). |
| `find_state_relations_for_predicate(predicate_id)` | Returns persistent state relations cross-linked to a PropBank predicate (e.g., `"lc:wear.01"` -> `(lc.state:wears,)`). |
| `frame_predicate_count(frame, *, include_subframes=True, include_perspectives=False, max_depth=4)` | Counts distinct verified predicates reachable under `frame` (used by `max_target_fanout`). |
| `roll_up(predicate_id, *, max_depth=3, include_unverified=False, include_perspectives=False, include_broader_links=False, max_target_fanout=None, strict_projection=False)` | Walks FrameNet inheritance edges and returns a tuple of `RollUpStepV2`. Use `max_target_fanout` to suppress generic parents. |

---

### Choosing a generalization

The default is a retrieval query. Use `strict_projection=True` when the caller
needs verified inheritance paths that preserve every declared participant.
Check the scope and context separately. Each result records `link_relation`,
`link_provenance`, `frame_path`, `relation_path` and `retrieval_only`. Two paths
can reach the same parent with different role bindings. Index results by their
full path if both interpretations matter.

```python
step = next(s for s in lc.roll_up("ascend.01") if s.to_frame == "Self_motion")
assert step.role_targets["location"] == ("Goal", "Source")
assert "location" not in step.mapped_roles
assert step.ambiguous_roles == ("location",)
assert step.lossy and step.retrieval_only
assert lc.get_state_relation("P108").sumo_relation_inverse  # employs(employer, employee)
```

`mapped_roles` exposes only single targets. `dropped_roles` lists local roles
with no surviving target. A partially lost mapping, conflicting alternatives or
merged participants also make the path lossy. A close match is always for
retrieval, even if all its participants survive.

For legacy data use `LinguisticCoreV2.load_default("0.5.0")`. Pinning an older
pack preserves its stored rows. The current reader still uses the new traversal
rules. The older state data omits argument direction and defaults to false.
Packs 0.5.1 and 0.5.2 store SUMO argument direction explicitly.

### Reading hierarchy edges

Pack 0.5.2 needs reader 0.6.2 or later. Use `edge.role_pairs()` to enumerate
all pairs, including the alternatives omitted from the single-target
`role_transforms` dictionary. Earlier packs keep their original rows. For example,
the source lists two targets for one role on the path from Inspecting to Scrutiny.

```python
step = next(s for s in lc.roll_up("inspect.01")
            if s.frame_path == ("Inspecting", "Scrutinizing_for", "Scrutiny"))
assert step.role_targets["examiner"] == ("Cognizer", "Medium")
assert "examiner" not in step.mapped_roles and step.retrieval_only
```

`pred.roles[*].framenet_roles` records the original donor hints. For reviewed
bindings use each link's `role_map` from `pred.verified_framenet_links()`.
One role can have multiple readings. A gunshot, for instance, can occur
without a fatality. `shoot.02` retains Killing only as a close match.

## 3. Packaged Asset & Provenance Helpers

- `linguistic_core.packaged_assets.installed_pack_root()` — returns the `Path` to the bundled `ontology_packs/linguistic_core/` directory.
- `linguistic_core.packaged_assets.installed_sumo_hierarchy_path()` — returns the `Path` to the bundled IEEE `data/sumo_merge_kif.json`.
- `linguistic_core.linguistic_bundle_v1` and `linguistic_core.semantic_provenance` — bundle inspection and provenance verification interfaces for downstream consumers.
