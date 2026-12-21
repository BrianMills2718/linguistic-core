"""Multi-Source Framing & Contradiction Study: UFO/UAP Reverse-Engineering Core Story.

Runs `MultiEventExtractor` independently across 5 verbatim public CC BY-SA Wikipedia
excerpts representing contrasting vantage points on the U.S. UAP crash-retrieval
and reverse-engineering narrative:

1. `whistleblower_testimony`: David Grusch's 2023 claims (*The Debrief* & House Oversight)
2. `aaro_official_report`: Pentagon & AARO 2023–2024 official findings & Kona Blue rejection
3. `kirkpatrick_and_experts`: Scientific community & former AARO director Sean Kirkpatrick critique
4. `congressional_oversight`: July 2023 House Oversight hearing & AARO 1945 legislative mandate
5. `historical_precedent`: Roswell 1947/1978 (Project Mogul vs. Jesse Marcel) & Bob Lazar 1989

Then runs deterministic `compare_graphs()` across all 10 source pairs (`5 choose 2`)
to surface cross-source agreed events, polarity contradictions, commitment/modality
divergences, and same-frame framing shifts (different canonical verbs inside the
same FrameNet frame).
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core import (
    ExtractedAssertionV1,
    ExtractedGraphV1,
    JevSumoRouter,
    LinguisticCoreV2,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
    ScopeJudgmentV1,
    SumoRouteResultV1,
    compare_graphs,
)
from linguistic_core.multi_event_extractor import UnmappedModifierV1
from linguistic_core.relation_assertion_v1 import RoleBindingV1


@dataclass(frozen=True)
class SourceDocument:
    slug: str
    label: str
    stance: str
    attribution: str
    source_urls: tuple[str, ...]
    text: str


# Verbatim CC BY-SA 4.0 excerpts fetched from en.wikipedia.org/w/api.php (2026-12-21).
SOURCES: tuple[SourceDocument, ...] = (
    SourceDocument(
        slug="whistleblower_testimony",
        label="Whistleblower Claims (David Grusch, 2023)",
        stance="Alleges secret U.S. retrieval & reverse-engineering program",
        attribution="Wikipedia: David Grusch UFO whistleblower claims (section: Grusch's claims), CC BY-SA 4.0",
        source_urls=("https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims",),
        text=(
            "Grusch claims that the U.S. federal government maintains a highly secretive UFO retrieval program "
            'and possesses multiple spacecraft of what he calls "non-human" origin as well as corpses of deceased pilots. '
            'He also claims there is "substantive evidence that white-collar crime" took place to conceal UFO programs '
            "and that he had interviewed officials who said that people had been killed to conceal the programs. "
            'During a July 26, 2023, Congressional hearing, Grusch said that he "was informed in the course of my official '
            "duties of a multi-decade UAP crash retrieval and reverse-engineering program to which I was denied access\" "
            "and that he believed that the U.S. government was in possession of UAP based on his interviews with 40 witnesses "
            "over four years. He claimed in response to Congressional questions that the U.S. has retrieved what he terms "
            '"non-human \'biologics\'" from the crafts.'
        ),
    ),
    SourceDocument(
        slug="aaro_official_report",
        label="Official Pentagon & AARO Findings (2023–2024)",
        stance="Denies empirical evidence of hidden programs or reverse-engineered craft",
        attribution=(
            "Wikipedia: David Grusch UFO whistleblower claims (Department of Defense and NASA) & "
            "All-domain Anomaly Resolution Office (2024 report), CC BY-SA 4.0"
        ),
        source_urls=(
            "https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims",
            "https://en.wikipedia.org/wiki/All-domain_Anomaly_Resolution_Office",
        ),
        text=(
            'In a statement, Sue Gough, spokesperson for the Pentagon, said: "To date, AARO (All-domain Anomaly Resolution '
            "Office) has not discovered any verifiable information to substantiate claims that any programs regarding the "
            'possession or reverse-engineering of any extraterrestrial materials have existed in the past or exist currently." '
            'On March 6, 2024, the DOD cleared for publication the AARO "Report on the Historical Record of U.S. Government '
            'Involvement with Unidentified Anomalous Phenomena (UAP) Volume 1". The report concluded that official '
            'investigations had not found any empirical evidence that reported sightings represented "off-world technology" '
            "or any classified program that had not been reported to Congress, hidden alien technology or extraterrestrial artifacts. "
            "The report revealed for the first time that elements within the US government had proposed to create a Special Access "
            'Program under the Department of Homeland Security, to be named "Kona Blue", to reverse engineer any extraterrestrial '
            'craft that came into its possession. Advocates of the proposal "were convinced that the U.S. government was hiding '
            'UAP technologies", but DHS leaders rejected the proposal as "without merit"; AARO\'s report similarly rejected the '
            "claims of Kona Blue's advocates."
        ),
    ),
    SourceDocument(
        slug="kirkpatrick_and_experts",
        label="Scientific & Former AARO Director Critique (2023–2024)",
        stance="Attributes allegations to circular reporting, hearsay, and misidentified programs",
        attribution=(
            "Wikipedia: David Grusch UFO whistleblower claims (Responses from relevant experts & Sean Kirkpatrick), CC BY-SA 4.0"
        ),
        source_urls=("https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims",),
        text=(
            "Grusch's assertions are primarily based on alleged documents and his claimed conversations, rather than testable evidence. "
            "Claims that the government is engaged in a conspiratorial effort to conceal evidence of extraterrestrial visitation to "
            "Earth are broadly considered untrue by the majority of the scientific community, because such claims oppose the best "
            "currently available expert information. In 2024, after retiring from AARO, Kirkpatrick wrote an opinion piece for "
            'Scientific American in which he said that the US Government UFO coverup allegations "derive from inadvertent or '
            "unauthorized disclosures of legitimate U.S. programs or related R&D that have nothing to do with extraterrestrial "
            "issues or technology. Some are misrepresentations, and some derive from pure, unsupported beliefs. In many respects, "
            "the narrative is a textbook example of circular reporting, with each person relaying what they heard, but the "
            'information often ultimately being sourced to the same small group of individuals."'
        ),
    ),
    SourceDocument(
        slug="congressional_oversight",
        label="Congressional Oversight & Legislative Mandate (2022–2023)",
        stance="Frames issue as oversight, subpoena authority, and withheld records",
        attribution=(
            "Wikipedia: David Grusch UFO whistleblower claims (2023 House Committee Oversight and Accountability hearing) & "
            "All-domain Anomaly Resolution Office (Organization and remit), CC BY-SA 4.0"
        ),
        source_urls=(
            "https://en.wikipedia.org/wiki/David_Grusch_UFO_whistleblower_claims",
            "https://en.wikipedia.org/wiki/All-domain_Anomaly_Resolution_Office",
        ),
        text=(
            "On behalf of the United States House Committee on Oversight and Accountability and in response to Grusch's claims, "
            "Representatives Anna Paulina Luna and Tim Burchett organized a hearing on July 26, 2023. "
            "Grusch testified at the hearing along with other witnesses, during which he repeated his earlier UFO claims. "
            "Following the hearing a bipartisan group of U.S. representatives called for the formation of a select committee on UAPs "
            "with subpoena power. The establishing legislation empowers the office to review records as far back as 1945 to determine "
            "if federal government or contractor UFO programs were in existence that may have shielded information from either the "
            "White House or the US Congress. Following the hearing, AARO's director Sean Kirkpatrick wrote on his LinkedIn page that, "
            '"contrary to assertions made in the hearing", Grusch "has refused to speak with AARO" so that some details said to have '
            "been given to Congress had not been provided to his office."
        ),
    ),
    SourceDocument(
        slug="historical_precedent",
        label="Historical Precedent: Roswell (1947/1978) & Bob Lazar (1989)",
        stance="Documents earlier cover-story vs. fabrication patterns in UAP lore",
        attribution="Wikipedia: Roswell incident (lead) & Bob Lazar (lead), CC BY-SA 4.0",
        source_urls=(
            "https://en.wikipedia.org/wiki/Roswell_incident",
            "https://en.wikipedia.org/wiki/Bob_Lazar",
        ),
        text=(
            "After metallic and rubber debris was recovered by Roswell Army Air Field personnel, the United States Army Air Forces "
            'announced possession of a "flying disc". This announcement made international headlines, but was retracted within a day. '
            "In reality, the debris was from a complex uncrewed military balloon train operated from the nearby Alamogordo Army Air "
            "Field as part of the top-secret Project Mogul, a program intended to detect Soviet nuclear tests. To obscure the purpose "
            "and source of the debris, the army reported that it was merely a conventional weather balloon. In 1978, retired United "
            "States Air Force officer Jesse Marcel claimed that the Army's weather balloon claim had been a cover story, and "
            "speculated that the debris was of extraterrestrial origin. Robert Scott Lazar is an American conspiracy theorist who "
            "claims to have been briefly employed by a classified US government project to reverse engineer extraterrestrial "
            "technology. Lazar has provided no evidence of alien life or technology, and his claims about his education and "
            "employment history are replete with fabrications."
        ),
    ),
)


def _direct_frames(lc: LinguisticCoreV2, a: ExtractedAssertionV1) -> list[str]:
    if a.canonical_kind != "predicate":
        return []
    pred = lc.get_predicate(a.canonical_id)
    if pred is None:
        return []
    return sorted({link.target_id for link in pred.verified_framenet_links()})


def _assertion_to_dict(lc: LinguisticCoreV2, a: ExtractedAssertionV1) -> dict:
    return {
        "id": a.assertion_id,
        "span": a.target_span,
        "canonical_id": a.canonical_id,
        "kind": a.canonical_kind,
        "direct_frames": _direct_frames(lc, a),
        "scope": a.scope.model_dump(),
        "related_state_ids": list(a.related_state_ids),
        "bindings": [b.model_dump() for b in a.bindings],
        "unmapped": [u.model_dump() for u in a.unmapped_modifiers],
        "routing_confidence": round(a.route_result.confidence, 4),
        "sumo_leaves": [
            {"sumo_class": leaf.sumo_class, "score": round(leaf.score, 4), "path": list(leaf.path)}
            for leaf in a.route_result.winning_sumo_leaves
        ],
        "local_context": a.route_result.sentence,
    }


def _enrich_comparison(
    cmp_dict: dict,
    doc_a: SourceDocument,
    doc_b: SourceDocument,
    by_id_a: dict[str, ExtractedAssertionV1],
    by_id_b: dict[str, ExtractedAssertionV1],
) -> dict:
    aa = by_id_a[cmp_dict["assertion_a_id"]]
    ab = by_id_b[cmp_dict["assertion_b_id"]]
    is_framing_shift = bool(cmp_dict["shared_frame"]) and cmp_dict["canonical_a"] != cmp_dict["canonical_b"]
    return {
        **cmp_dict,
        "doc_a": doc_a.slug,
        "doc_b": doc_b.slug,
        "span_a": aa.target_span,
        "span_b": ab.target_span,
        "scope_a": aa.scope.model_dump(),
        "scope_b": ab.scope.model_dump(),
        "is_framing_shift": is_framing_shift,
    }


def _graph_from_summary_doc(doc_row: dict) -> ExtractedGraphV1:
    assertions = []
    for a in doc_row["assertions"]:
        scope = ScopeJudgmentV1(**a["scope"])
        dummy_route = SumoRouteResultV1(
            sentence=a.get("local_context") or a["span"],
            target=a["span"],
            top_kind="Relation" if a["kind"] == "state_relation" else "Process",
            top_kind_probs={"Process": 1.0},
            scope=scope,
            winning_sumo_leaves=(),
            candidate_ids=(a["canonical_id"],),
            selected_id=a["canonical_id"],
            selected_probs={a["canonical_id"]: 1.0},
            confidence=float(a.get("routing_confidence", 1.0)),
            jev_calls=0,
            latency_s=0.0,
            cost_usd=0.0,
        )
        assertions.append(
            ExtractedAssertionV1(
                assertion_id=a["id"],
                target_span=a["span"],
                canonical_id=a["canonical_id"],
                canonical_kind=a["kind"],
                top_kind=dummy_route.top_kind,
                scope=scope,
                related_state_ids=tuple(a.get("related_state_ids", ())),
                bindings=tuple(RoleBindingV1(**b) for b in a.get("bindings", ())),
                unmapped_modifiers=tuple(UnmappedModifierV1(**u) for u in a.get("unmapped", ())),
                route_result=dummy_route,
            )
        )
    return ExtractedGraphV1(
        text=doc_row["text"],
        assertions=tuple(assertions),
        total_cost_usd=float(doc_row.get("cost_usd", 0.0)),
        latency_s=float(doc_row.get("latency_s", 0.0)),
    )


def main() -> int:
    recompare = "--recompare" in sys.argv
    lc = LinguisticCoreV2.load_default(verify_hashes=True)
    out_dir = _REPO_ROOT / "evaluation" / "uap_framing_study"
    prev_summary_path = out_dir / "summary.json"

    if recompare and prev_summary_path.is_file():
        prev = json.loads(prev_summary_path.read_text(encoding="utf-8"))
        graphs: dict[str, ExtractedGraphV1] = {
            d["slug"]: _graph_from_summary_doc(d) for d in prev["docs"]
        }
        decomposer_model = str(prev.get("decomposer_model") or "anthropic/claude-haiku-5.5")
        wall_s = float(prev.get("wall_s", 0.0))
        prev_docs_by_slug = {d["slug"]: d for d in prev["docs"]}
        print("Re-comparing saved graphs deterministically (0 API calls)...", flush=True)
    else:
        router = JevSumoRouter.from_pack(lc)
        decomposer = OpenRouterMentionDecomposer()
        extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=6)
        decomposer_model = decomposer.model
        prev_docs_by_slug = {}

        print(f"Extracting {len(SOURCES)} contrasting UAP core-story sources...", flush=True)
        t0 = time.perf_counter()
        graphs = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = {src.slug: pool.submit(extractor.extract, src.text) for src in SOURCES}
            for src in SOURCES:
                graphs[src.slug] = futs[src.slug].result()
        wall_s = round(time.perf_counter() - t0, 2)

    total_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)
    total_assertions = sum(len(g.assertions) for g in graphs.values())
    total_nested = sum(
        1
        for g in graphs.values()
        for a in g.assertions
        for b in a.bindings
        if b.filler.filler_kind == "relation_assertion"
    )
    total_states = sum(1 for g in graphs.values() for a in g.assertions if a.canonical_kind == "state_relation")
    total_none = sum(1 for g in graphs.values() for a in g.assertions if a.canonical_kind == "none")

    by_id: dict[str, dict[str, ExtractedAssertionV1]] = {
        src.slug: {a.assertion_id: a for a in graphs[src.slug].assertions} for src in SOURCES
    }
    src_by_slug = {s.slug: s for s in SOURCES}

    md: list[str] = [
        "# Multi-Source Framing & Contradiction Study: UFO/UAP Reverse-Engineering Core Story",
        "",
        f"- **Pack & Pipeline:** `linguistic_core@{lc.version}` + `MultiEventExtractor` (`{decomposer_model}` + OpenRouter Jev `~typesafe/jev-latest`) + deterministic `compare_graphs()`",
        f"- **Corpus:** `{len(SOURCES)}` verbatim public CC BY-SA Wikipedia excerpts spanning whistleblower claims, Pentagon/AARO findings, scientific/former-director critique, Congressional oversight, and Roswell/Lazar precedent",
        f"- **Extraction Totals:** `{total_assertions}` assertions, `{total_nested}` nested attribution/event links, `{total_states}` direct persistent states, `{total_none}` `NONE` routes, **`${total_cost:.5f}` total** (`{wall_s}s` wall time)",
        "",
    ]

    summary_docs = []
    for src in SOURCES:
        g = graphs[src.slug]
        print(f"\n=== {src.label} ({len(g.assertions)} assertions, ${g.total_cost_usd:.5f}, {g.latency_s:.2f}s) ===")
        md.append(f"## {src.label}")
        md.append(f"- **Stance:** {src.stance}")
        links_md = ", ".join(f"[{u.rsplit('/', 1)[-1].replace('_', ' ')}]({u})" for u in src.source_urls)
        md.append(f"- **Attribution:** {src.attribution} ({links_md})")
        md.append("")
        md.append(f"> {src.text}")
        md.append("")
        md.append("| ID | Span | Canonical ID | Direct Frames | Scope | Role Bindings |")
        md.append("| --- | --- | --- | --- | --- | --- |")
        rows = []
        for a in g.assertions:
            scope_s = f"{a.scope.polarity}/{a.scope.modality}/{a.scope.aspect}"
            dframes = _direct_frames(lc, a)
            b_strs = [
                f"`{b.role_definition_id.split('.')[-1]}` -> "
                + (
                    f"**`{b.filler.filler_id}`**"
                    if b.filler.filler_kind == "relation_assertion"
                    else f"`{b.filler.filler_id}`"
                )
                for b in a.bindings
            ]
            print(
                f"  [{a.assertion_id}] {a.target_span!r:28s} -> {a.canonical_id:24s} "
                f"| {scope_s:26s} | frames={dframes[:3]} | {b_strs}"
            )
            md.append(
                f"| `{a.assertion_id}` | `{a.target_span}` | `{a.canonical_id}` | "
                f"{', '.join(f'`{f}`' for f in dframes[:3]) or '—'} | `{scope_s}` | "
                f"{'; '.join(b_strs) or '—'} |"
            )
            if src.slug in prev_docs_by_slug:
                prev_a = {r["id"]: r for r in prev_docs_by_slug[src.slug]["assertions"]}.get(a.assertion_id, {})
                row = _assertion_to_dict(lc, a)
                if prev_a.get("sumo_leaves"):
                    row["sumo_leaves"] = prev_a["sumo_leaves"]
                rows.append(row)
            else:
                rows.append(_assertion_to_dict(lc, a))
        md.append("")
        summary_docs.append(
            {
                "slug": src.slug,
                "label": src.label,
                "stance": src.stance,
                "attribution": src.attribution,
                "source_urls": list(src.source_urls),
                "text": src.text,
                "char_count": len(src.text),
                "assertion_count": len(g.assertions),
                "nested_link_count": sum(
                    1 for a in g.assertions for b in a.bindings if b.filler.filler_kind == "relation_assertion"
                ),
                "cost_usd": g.total_cost_usd,
                "latency_s": g.latency_s,
                "assertions": rows,
            }
        )

    # Compare all 10 source pairs in two views:
    # (1) Participant-anchored (require_participant_overlap=True, min_participant_overlap=0.25)
    # (2) Unconstrained semantic frame-level shifts (require_participant_overlap=False, framing shifts + contradictions)
    pair_summaries = []
    anchored_matches_total = 0
    anchored_contradictions_total = 0
    anchored_divergences_total = 0
    framing_shifts_anchored: list[dict] = []
    framing_shifts_all: list[dict] = []

    md.append("## Cross-Source Comparisons (Participant-Anchored, `min_participant_overlap=0.25`)")
    md.append("")
    md.append("| Source A | Source B | Relation | Assertion A -> B | Matched Via | Overlap | Aligned Roles |")
    md.append("| --- | --- | --- | --- | --- | ---: | --- |")

    print("\n=== Cross-Source Comparisons (all 10 pairs, participant-anchored >= 0.25) ===")
    for sa, sb in itertools.combinations([s.slug for s in SOURCES], 2):
        doc_a, doc_b = src_by_slug[sa], src_by_slug[sb]
        cmp_anchored = compare_graphs(
            lc,
            graphs[sa],
            graphs[sb],
            require_participant_overlap=True,
            min_participant_overlap=0.25,
        )
        cmp_all = compare_graphs(
            lc,
            graphs[sa],
            graphs[sb],
            require_participant_overlap=False,
        )

        anchored_m = [_enrich_comparison(m.model_dump(), doc_a, doc_b, by_id[sa], by_id[sb]) for m in cmp_anchored.matches]
        anchored_c = [
            _enrich_comparison(m.model_dump(), doc_a, doc_b, by_id[sa], by_id[sb])
            for m in cmp_anchored.polarity_contradictions
        ]
        anchored_d = [
            _enrich_comparison(m.model_dump(), doc_a, doc_b, by_id[sa], by_id[sb])
            for m in cmp_anchored.modality_divergences
        ]

        anchored_matches_total += len(anchored_m)
        anchored_contradictions_total += len(anchored_c)
        anchored_divergences_total += len(anchored_d)

        for item in [*anchored_m, *anchored_c, *anchored_d]:
            if item["is_framing_shift"]:
                framing_shifts_anchored.append(item)

        all_enriched = [
            _enrich_comparison(m.model_dump(), doc_a, doc_b, by_id[sa], by_id[sb])
            for m in [*cmp_all.matches, *cmp_all.polarity_contradictions, *cmp_all.modality_divergences]
        ]
        pair_unanchored_shifts = [x for x in all_enriched if x["is_framing_shift"]]
        framing_shifts_all.extend(pair_unanchored_shifts)

        print(
            f"  {sa} <-> {sb}: anchored(match={len(anchored_m)}, contra={len(anchored_c)}, div={len(anchored_d)}) "
            f"| unanchored(match={len(cmp_all.matches)}, contra={len(cmp_all.polarity_contradictions)}, div={len(cmp_all.modality_divergences)})"
        )
        for h in [*anchored_m, *anchored_c, *anchored_d]:
            ar = (
                "; ".join(
                    f"`{r['shared_role']}`: `{r['filler_a']}` ~ `{r['filler_b']}`"
                    for r in h["aligned_roles"]
                )
                or "—"
            )
            tag = f"{h['relation']} [SHIFT]" if h["is_framing_shift"] else h["relation"]
            print(
                f"    [{tag}] {h['span_a']!r}({h['canonical_a']}) <-> {h['span_b']!r}({h['canonical_b']}) "
                f"via {h['vocabulary_match_via']} (overlap={h['participant_overlap']})"
            )
            md.append(
                f"| `{sa}` | `{sb}` | `{tag}` | `{h['span_a']}` (`{h['canonical_a']}`) <-> `{h['span_b']}` (`{h['canonical_b']}`) | "
                f"`{h['vocabulary_match_via']}` | `{h['participant_overlap']:.2f}` | {ar} |"
            )

        pair_summaries.append(
            {
                "doc_a": sa,
                "doc_b": sb,
                "anchored": {
                    "matches": anchored_m,
                    "polarity_contradictions": anchored_c,
                    "modality_divergences": anchored_d,
                },
                "unanchored_counts": {
                    "matches": len(cmp_all.matches),
                    "polarity_contradictions": len(cmp_all.polarity_contradictions),
                    "modality_divergences": len(cmp_all.modality_divergences),
                    "framing_shifts": len(pair_unanchored_shifts),
                },
                "unanchored_contradictions": [x for x in all_enriched if x["relation"] == "polarity_contradiction"],
                "unanchored_divergences": [x for x in all_enriched if x["relation"] == "modality_divergence"],
                "unanchored_framing_shifts": pair_unanchored_shifts,
            }
        )

    # Compute cross-source shared FrameNet frame vocabulary clusters (framing lexicon)
    frame_clusters: dict[str, list[dict]] = {}
    for src in SOURCES:
        for a in graphs[src.slug].assertions:
            for fn in _direct_frames(lc, a):
                frame_clusters.setdefault(fn, []).append(
                    {
                        "doc": src.slug,
                        "assertion_id": a.assertion_id,
                        "span": a.target_span,
                        "canonical_id": a.canonical_id,
                        "scope": a.scope.model_dump(),
                    }
                )
    cross_source_frames = {
        fn: items
        for fn, items in sorted(frame_clusters.items())
        if len({it["doc"] for it in items}) >= 2
    }

    md.append("")
    md.append("## Cross-Source Shared FrameNet Frames (Framing Lexicon)")
    md.append("")
    md.append("| FrameNet Frame | Distinct Sources | Distinct Predicates | Mentions Across Sources |")
    md.append("| --- | ---: | ---: | --- |")
    print("\n=== Cross-Source Shared FrameNet Frames (>= 2 sources) ===")
    for fn, items in sorted(
        cross_source_frames.items(),
        key=lambda kv: (-len({it["doc"] for it in kv[1]}), -len({it["canonical_id"] for it in kv[1]}), kv[0]),
    ):
        n_src = len({it["doc"] for it in items})
        n_pred = len({it["canonical_id"] for it in items})
        mentions = "; ".join(f"`{it['doc']}`: {it['span']!r} (`{it['canonical_id']}`)" for it in items)
        print(f"  {fn:28s} | {n_src} sources | {n_pred} preds | {mentions[:160]}")
        md.append(f"| `{fn}` | `{n_src}` | `{n_pred}` | {mentions} |")

    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "decomposer_model": decomposer_model,
        "sources_run": len(SOURCES),
        "pair_count": len(pair_summaries),
        "wall_s": wall_s,
        "total_cost_usd": total_cost,
        "total_assertions": total_assertions,
        "total_nested_links": total_nested,
        "total_states": total_states,
        "total_none": total_none,
        "anchored_totals": {
            "matches": anchored_matches_total,
            "polarity_contradictions": anchored_contradictions_total,
            "modality_divergences": anchored_divergences_total,
            "framing_shifts": len(framing_shifts_anchored),
        },
        "cross_source_frame_clusters": cross_source_frames,
        "docs": summary_docs,
        "comparisons": pair_summaries,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(
        f"\nSUMMARY: {len(SOURCES)} UAP sources | {total_assertions} assertions | {total_nested} nested | "
        f"anchored: {anchored_matches_total} matches, {anchored_contradictions_total} contradictions, "
        f"{anchored_divergences_total} divergences ({len(framing_shifts_anchored)} framing shifts) | "
        f"${total_cost:.5f} | {wall_s}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
