"""Offline source alignment without requiring FrameNet for the ordinary test run."""

from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from evaluation.semantic_preservation import source_check
from linguistic_core import LinguisticCoreV2
from linguistic_core.glazing_compiler_v1 import ExternalLinkV2
from linguistic_core.v2_query import PredicateRecordV2


def _predicate(lemma, target=None, *, aliases=None, rejected=False):
    links = () if not target else (ExternalLinkV2(
        resource="framenet", target_id=target, relation="exactMatch",
        provenance="rejected_by_majority" if rejected else "two_model_verified",
        role_map={"agent": "person", "Instrument": "tool"},
    ),)
    return PredicateRecordV2(
        predicate_id=f"lc:{lemma}.01", propbank_id=f"{lemma}.01", lemma=lemma,
        name=lemma, aliases=aliases or (f"{lemma}:v",), external_links=links,
    )


def test_independent_reference_filters_ambiguity_and_counts_overt_roles():
    core = LinguisticCoreV2(
        version="fixture", hierarchy_edges=(), predicates=(
            _predicate("carry", "Transport"), _predicate("lift", "Other"),
            _predicate("raise", "Transport", rejected=True), _predicate("push"),
            _predicate("send", "Transport"), _predicate("close"),
            _predicate("drive"), _predicate("haul", aliases=("drive:v",)),
            _predicate("bank", aliases=("bank:n",)), _predicate("move"),
        ),
    )
    manual = """<lexUnit xmlns="urn:test">
        <annotationSet status="MANUAL"><layer name="FE">
            <label name="Agent" start="0" end="3"/><label name="Agent" start="5" end="8"/>
            <label name="Theme" start="9" end="10"/><label name="Instrument" itype="INI"/>
        </layer></annotationSet>
        <annotationSet status="AUTO"><layer name="FE"><label name="Instrument" start="0" end="1"/></layer></annotationSet>
    </lexUnit>"""
    lemmas = ["carry", "lift", "raise", "push", "send", "close", "close [second sense]", "drive", "bank", "move"]
    with ZipFile(BytesIO(), "w") as archive:
        rows = []
        for num, lemma in enumerate(lemmas):
            rows.append(f'<lu ID="{num}" name="{lemma}.v" frameName="Transport"/>')
            xml = manual if lemma != "move" else manual.replace("MANUAL", "AUTO")
            archive.writestr(f"framenet_v17/lu/lu{num}.xml", xml)
        archive.writestr("framenet_v17/luIndex.xml", '<index xmlns="urn:test">' + "".join(rows) + "</index>")
        report = source_check.compare(core, archive, {"lc:send.01", "lc:haul.01"})
    assert report == {
        "pack": "fixture", "eligible": 4, "matched_frame": 1,
        "no_verified_frame": 2, "other_frame_only": 1,
        "observed_roles": 2, "mapped_roles": 2, "overlapping_roles": 1,
    }


def test_wrong_archive_fails_before_xml_parsing(tmp_path: Path):
    archive = tmp_path / "wrong.zip"
    archive.write_bytes(b"not the pinned distribution")
    core = LinguisticCoreV2(version="fixture", hierarchy_edges=(), predicates=())
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        source_check.evaluate_source(core, archive)


def test_review_and_control_exclusions():
    core = LinguisticCoreV2(version="fixture", hierarchy_edges=(), predicates=())
    excluded = source_check.exclusions(core)
    assert {"lc:escape.01", "lc:desist.01", "lc:lend.01", "lc:repair.01", "lc:appendectomy.01"} <= excluded


@pytest.mark.skipif(not os.getenv("FRAMENET_17_ARCHIVE"), reason="external FrameNet 1.7 archive unavailable")
def test_pinned_source_alignment():
    core = LinguisticCoreV2.load_default("0.5.2")
    report = source_check.evaluate_source(core, Path(os.environ["FRAMENET_17_ARCHIVE"]))
    assert report == {
        "pack": "0.5.2", "eligible": 1083, "matched_frame": 922,
        "other_frame_only": 34, "no_verified_frame": 127,
        "observed_roles": 5197, "mapped_roles": 2434, "overlapping_roles": 2107,
    }
