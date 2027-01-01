"""Compare a census of unambiguous verb names with manually marked FrameNet spans."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import yaml

from evaluation.semantic_preservation.benchmark import _SUMO
from linguistic_core import LinguisticCoreV2

CONFIG = Path(__file__).resolve().parents[2] / "config"


def exclusions(core: LinguisticCoreV2) -> set[str]:
    """Use identical development exclusions for the baseline and the corrected pack."""
    reviews = json.loads((CONFIG / "pack_052.json").read_bytes())["reviews"]
    excluded = {row["predicate"] for row in reviews}
    excluded.update(f"lc:{pid}" for pid, _, _ in _SUMO)
    excluded.update({"lc:borrow.01", "lc:lend.01"})
    for key in ("P108", "P361", "P527"):
        state = core.get_state_relation(key)
        if state:
            excluded.update(state.related_predicate_ids)
    return excluded


def _overt_roles(archive: ZipFile, lu_id: str) -> set[str]:
    unit = ElementTree.fromstring(archive.read(f"framenet_v17/lu/lu{lu_id}.xml"))
    return {
        span.attrib["name"].casefold()
        for annotation in unit.findall(".//{*}annotationSet[@status='MANUAL']")
        for span in annotation.findall("{*}layer[@name='FE']/{*}label")
        if "start" in span.attrib and "end" in span.attrib
    }


def compare(core: LinguisticCoreV2, archive: ZipFile, excluded: set[str]) -> dict:
    """Count each qualifying predicate once and each distinct role once per predicate."""
    index = ElementTree.fromstring(archive.read("framenet_v17/luIndex.xml"))
    units = defaultdict(list)
    for unit in index.findall("{*}lu"):
        # A glossed second sense such as "sanction [allow].v" also makes a verb ambiguous.
        base = re.sub(r"\s*\[[^]]+\](?=\.v$)", "", unit.attrib["name"])
        units[base].append(unit)

    # Test uniqueness before removing development cases, including aliases of other senses.
    aliases = Counter(a for p in core.predicates for a in set(p.aliases) if a.endswith(":v"))
    counts = Counter(
        eligible=0, matched_frame=0, other_frame_only=0, no_verified_frame=0,
        observed_roles=0, mapped_roles=0, overlapping_roles=0,
    )
    for pred in core.predicates:
        alias = f"{pred.lemma}:v"
        if pred.predicate_id in excluded or not re.fullmatch("[a-z]+", pred.lemma):
            continue
        candidates = units.get(f"{pred.lemma}.v", ())
        if alias not in pred.aliases or aliases[alias] != 1 or len(candidates) != 1:
            continue
        unit = candidates[0]
        if unit.attrib["name"] != f"{pred.lemma}.v":
            continue
        observed = _overt_roles(archive, unit.attrib["ID"])
        if not observed:
            continue
        counts["eligible"] += 1
        links = pred.verified_framenet_links()
        matches = [link for link in links if link.target_id == unit.attrib["frameName"]]
        if not matches:
            counts["other_frame_only" if links else "no_verified_frame"] += 1
            continue
        counts["matched_frame"] += 1
        mapped = {key.casefold() for link in matches for key in link.role_map}
        counts["observed_roles"] += len(observed)
        counts["mapped_roles"] += len(mapped)
        counts["overlapping_roles"] += len(observed & mapped)
    return {"pack": core.version, **counts}


def evaluate_source(core: LinguisticCoreV2, path: Path) -> dict:
    """Validate the externally cached archive before parsing any XML."""
    sources = yaml.safe_load((CONFIG / "linguistic_sources_v1.yaml").read_bytes())["sources"]
    source = next(s for s in sources if s["source_key"] == "framenet_17")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != source["archive_identity"]["sha256"]:
            raise ValueError("FrameNet 1.7 archive SHA-256 mismatch")
        stream.seek(0)
        with ZipFile(stream) as archive:
            return compare(core, archive, exclusions(core))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--version", help="Pack version, defaults to the current pack")
    args = parser.parse_args()
    core = LinguisticCoreV2.load_default(args.version) if args.version else LinguisticCoreV2.load_default()
    print(json.dumps(evaluate_source(core, args.archive), indent=2))
