"""Extract FrameNet 1.7 role names and one-to-many transforms for offline validation."""

from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
SNAPSHOT = CONFIG / "framenet_17_elements.json"
RELATIONS = {
    "Inheritance": "Inherits from", "Perspective_on": "Perspective on",
    "Using": "Uses", "Subframe": "Subframe of",
}


def _frame_data(z: ZipFile) -> tuple[dict, dict]:
    elements = {}
    transforms = {}
    for name in z.namelist():
        if name.startswith("framenet_v17/frame/") and name.endswith(".xml"):
            frame = ET.fromstring(z.read(name))
            elements[frame.attrib["name"]] = sorted(fe.attrib["name"] for fe in frame.findall("{*}FE"))
    for group in ET.fromstring(z.read("framenet_v17/frRelation.xml")):
        relation = RELATIONS.get(group.attrib["name"])
        if not relation:
            continue
        for edge in group:
            key = (edge.attrib["subFrameName"], edge.attrib["superFrameName"], relation)
            pairs = transforms.setdefault(key, defaultdict(set))
            for pair in edge:
                pairs[pair.attrib["subFEName"]].add(pair.attrib["superFEName"])

    return elements, transforms


def snapshot(archive: Path) -> bytes:
    sources = yaml.safe_load((CONFIG / "linguistic_sources_v1.yaml").read_bytes())["sources"]
    source = next(s for s in sources if s["source_key"] == "framenet_17")["archive_identity"]
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != source["sha256"]:
        raise ValueError("Unrecognized FrameNet archive")

    with ZipFile(archive) as z:
        elements, transforms = _frame_data(z)

    # The old table chose one target per source. Verify every retained pair and
    # store only multi-target replacements, so a missing edge cannot go unnoticed.
    old = ROOT / "ontology_packs/linguistic_core/0.5.1/hierarchy_edges.jsonl"
    alternatives = []
    for row in map(json.loads, old.read_bytes().splitlines()):
        key = (row["sub_frame"], row["super_frame"], row["relation_type"])
        groups = transforms.pop(key)
        prev = row["role_transforms"]
        if prev.keys() != groups.keys() or any(prev[k] not in v for k, v in groups.items()):
            raise ValueError(f"Unexpected transform in base table {key}")
        for name, targets in sorted(groups.items()):
            if len(targets) > 1:
                alternatives.append([*key, name, sorted(targets)])
    if transforms:
        raise ValueError("Missing base edges")
    chunks = [json.dumps(k) + ": " + json.dumps(v) for k, v in sorted(elements.items())]
    lines = [f'  "archive_sha256": "{digest}"', '  "elements": {\n    ' + ',\n    '.join(chunks) + '\n  }',
             '  "alternatives": [\n    ' + ',\n    '.join(map(json.dumps, alternatives)) + '\n  ]']
    return ('{\n' + ',\n'.join(lines) + '\n}\n').encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = snapshot(args.archive)
    if args.check:
        if data != SNAPSHOT.read_bytes():
            raise SystemExit("FrameNet snapshot differs from source")
    else:
        SNAPSHOT.write_bytes(data)
