# Usage & Python API Reference (`linguistic-core` `v0.6.0`)

Practical guide to installing `linguistic-core` and calling the pure offline vocabulary pack API (`LinguisticCoreV2`, `StateRelationV1`, and `packaged_assets`).

> **Scope (`ADR-0049`):** `linguistic-core` (`v0.6.0`) is strictly a pure offline vocabulary pack and compiler/verification repository. It makes zero network calls, requires zero API keys, and has only `pydantic` and `PyYAML` as runtime dependencies. Earlier in-repo runtime experiments (`JevSumoRouter`, `MultiEventExtractor`, `compare_graphs`, `EntityResolver`, `temporal`) were retired in `v0.6.0` and remain preserved in git history at commit `43e4e32`.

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

The wheel (`~8.0 MB`, Python `>=3.11`) bundles:
- `ontology_packs/linguistic_core/` (`0.5.0` plus `0.1.0`–`0.4.0`)
- `linguistic_trace_adjuncts/linguistic_core/`
- `data/sumo_merge_kif.json` (clean IEEE-licensed SUMO `Merge.kif` hierarchy; `data/sumo_plus.db` is excluded)

Runtime dependencies: `pydantic>=2.8.0` and `PyYAML>=6.0.1` only.

---

## 2. Read-Only Vocabulary Query & Roll-Up (`LinguisticCoreV2`)

Module: `src/linguistic_core/v2_query.py`

```python
from linguistic_core import LinguisticCoreV2, installed_sumo_hierarchy_path

lc = LinguisticCoreV2.load_default()           # loads bundled 0.5.0 pack + verifies SHA-256 hashes
# Or explicit path:
# lc = LinguisticCoreV2.load(Path("ontology_packs/linguistic_core/0.5.0"), verify_hashes=True)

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
| `roll_up(predicate_id, *, max_depth=3, include_unverified=False, include_perspectives=False, include_broader_links=False, max_target_fanout=None)` | Walks FrameNet `Inherits from` edges upward, composing `role_map` + `role_transforms` and returning `tuple[RollUpStepV2, ...]` with `mapped_roles`, `dropped_roles`, and `lossy`. Pass `max_target_fanout=100` to suppress overly broad parent frames (`Intentionally_affect`: `725`, `Intentionally_act`: `1,406`, `Transitive_action`: `1,718`). |

---

## 3. Packaged Asset & Provenance Helpers

- `linguistic_core.packaged_assets.installed_pack_root()` — returns the `Path` to the bundled `ontology_packs/linguistic_core/` directory.
- `linguistic_core.packaged_assets.installed_sumo_hierarchy_path()` — returns the `Path` to the bundled IEEE `data/sumo_merge_kif.json`.
- `linguistic_core.linguistic_bundle_v1`, `linguistic_core.lineage_inspector`, and `linguistic_core.semantic_provenance` — bundle inspection and provenance verification interfaces for downstream consumers.
