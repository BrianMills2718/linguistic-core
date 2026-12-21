"""Unit tests for the LinguisticCoreV2 query and coarse-to-fine roll-up API."""

from __future__ import annotations

from pathlib import Path

import pytest

from linguistic_core.glazing_compiler_v1 import (
    CanonicalPredicateV2,
    CanonicalRoleV2,
    ExternalLinkV2,
    HierarchyEdgeV2,
    VerticalSlicePackV2,
    export_v2_pack,
)
from linguistic_core.v2_query import LinguisticCoreV2


def _build_sample_pack(tmp_path: Path) -> Path:
    pack = VerticalSlicePackV2(
        lemmas=("buy", "acquire"),
        predicates=(
            CanonicalPredicateV2(
                predicate_id="lc:buy.01",
                propbank_id="buy.01",
                lemma="buy",
                name="purchase",
                aliases=("buy:v", "buying:n"),
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.buyer",
                        arg_position="ARG0",
                        local_name="buyer",
                        description="buyer",
                    ),
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.thing_bought",
                        arg_position="ARG1",
                        local_name="thing_bought",
                        description="thing bought",
                    ),
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.buy.01.price_paid",
                        arg_position="ARG3",
                        local_name="price_paid",
                        description="price paid",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Commerce_buy",
                        relation="exactMatch",
                        provenance="two_model_verified",
                        role_map={"buyer": "buyer", "goods": "thing_bought"},
                    ),
                ),
                sumo_links=(
                    ExternalLinkV2(
                        resource="sumo",
                        target_id="Buying",
                        relation="exactMatch",
                        provenance="linguist_native",
                    ),
                ),
            ),
            CanonicalPredicateV2(
                predicate_id="lc:acquire.01",
                propbank_id="acquire.01",
                lemma="acquire",
                name="get, acquire",
                aliases=("acquire:v", "acquisition:n"),
                roles=(
                    CanonicalRoleV2(
                        role_definition_id="lc.roledef.acquire.01.agent",
                        arg_position="ARG0",
                        local_name="agent",
                        description="agent acquiring something",
                    ),
                ),
                framenet_links=(
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Getting",
                        relation="exactMatch",
                        provenance="two_model_verified",
                    ),
                    ExternalLinkV2(
                        resource="framenet",
                        target_id="Come_down_with",
                        relation="incompatibleWith",
                        provenance="rejected_by_two_models",
                    ),
                ),
            ),
        ),
        hierarchy_edges=(
            HierarchyEdgeV2(
                sub_frame="Commerce_buy",
                super_frame="Getting",
                relation_type="Inherits from",
                role_transforms={"Buyer": "Recipient", "Goods": "Theme"},
            ),
            HierarchyEdgeV2(
                sub_frame="Getting",
                super_frame="Transfer",
                relation_type="Inherits from",
                role_transforms={"Recipient": "Recipient", "Theme": "Theme"},
            ),
        ),
    )
    out_dir = tmp_path / "0.4.0"
    export_v2_pack(pack, out_dir, version="0.4.0")
    return out_dir


def test_load_queries_and_rollup_with_dropped_roles(tmp_path: Path) -> None:
    pack_dir = _build_sample_pack(tmp_path)
    lc = LinguisticCoreV2.load(pack_dir)

    assert lc.version == "0.4.0"
    assert lc.get_predicate("buy.01") is not None
    assert [p.propbank_id for p in lc.find_by_alias("buying", pos="n")] == ["buy.01"]
    assert [p.propbank_id for p in lc.find_by_sumo("Buying")] == ["buy.01"]

    # Rejected native links are excluded by default
    assert lc.find_by_frame("Come_down_with") == ()

    # Query-time roll-up: querying Getting with include_subframes=True returns both acquire.01 and buy.01!
    getting_preds = {p.propbank_id for p in lc.find_by_frame("Getting", include_subframes=True)}
    assert getting_preds == {"acquire.01", "buy.01"}

    # Explicit role-to-role roll-up from buy.01 -> Getting -> Transfer
    steps = lc.roll_up("lc:buy.01", max_depth=2)
    by_target = {s.to_frame: s for s in steps}
    assert by_target["Getting"].mapped_roles == {"buyer": "Recipient", "thing_bought": "Theme"}
    assert by_target["Getting"].dropped_roles == ("price_paid",)
    assert by_target["Getting"].lossy is True
    assert by_target["Transfer"].depth == 2
    assert by_target["Transfer"].mapped_roles == {"buyer": "Recipient", "thing_bought": "Theme"}


def test_load_rejects_tampered_jsonl_hash(tmp_path: Path) -> None:
    pack_dir = _build_sample_pack(tmp_path)
    (pack_dir / "predicates.jsonl").write_text('{"tampered": true}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="PACK_HASH_MISMATCH"):
        LinguisticCoreV2.load(pack_dir)


def test_installed_040_pack_loads_verifies_hashes_and_rolls_up() -> None:
    pack_dir = Path(__file__).resolve().parents[2] / "ontology_packs" / "linguistic_core" / "0.4.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    assert lc.version == "0.4.0"
    assert len(lc.predicates) == 9435
    assert len(lc.hierarchy_edges) == 1595
    assert len(lc.state_relations) == 35
    assert lc.get_state_relation("P108") is not None
    assert lc.get_state_relation("P108").relation_id == "lc.state:employer"
    assert lc.get_state_relation("lc.state:parent_organization").inverse_relation_id == "lc.state:subsidiary"
    assert any(r.wikidata_property_id == "P159" for r in lc.find_state_relations("headquartered"))
    assert any(p.propbank_id == "buy.01" for p in lc.find_by_frame("Getting", include_subframes=True))
    steps = lc.roll_up("lc:buy.01", max_depth=2)
    assert any(s.to_frame == "Getting" and s.mapped_roles.get("buyer") == "Recipient" for s in steps)
