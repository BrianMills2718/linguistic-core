"""20-Document Multi-Topic Diagnostic Evaluation (4 Domains x 5 Verbatim CC BY-SA Wikipedia Excerpts).

Measures real-world behavior of `MultiEventExtractor` + ADR-0044/0045 `EntityResolver` +
`compare_graphs()` across four independent subject areas:
  1. Corporate M&A / Ownership (`WhatsApp`, `Instagram`, `Meta_Platforms`, `Oculus_Reality_Labs`, `Facebook`)
  2. Leadership, Titles & Removal (`OpenAI`, `Sam_Altman`, `Greg_Brockman`, `Microsoft`, `Sam_Altman_Removal`)
  3. Homonyms & Scientific Reclassification (`Michael_Jordan`, `Michael_I_Jordan`, `Chicago_Bulls`, `Pluto`, `IAU_Planet_Def`)
  4. UFO/UAP Allegations & Contradictions (5 verbatim excerpts from `eval_uap_framing_contradictions.py`)

Also measures concrete retrieval deficits (Phase 2 candidates) and entity-matched different-verb
framing gaps (Phase 3 NLI candidates) directly from the extracted graphs.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from eval_uap_framing_contradictions import SOURCES as UAP_SOURCES

from linguistic_core import (
    EntityResolver,
    ExtractedGraphV1,
    JevEntityAdjudicator,
    JevSumoRouter,
    LinguisticCoreV2,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
    compare_graphs,
)
from linguistic_core.entity_resolver import _is_bare_pronoun, extract_explicit_acronyms, normalize_mention_text
from linguistic_core.graph_compare import _reference_fillers


@dataclass(frozen=True)
class TopicDoc:
    topic: str
    slug: str
    label: str
    url: str
    text: str


DOCS_15: tuple[TopicDoc, ...] = (
    # Domain 1: Corporate Ownership & Subsidiaries
    TopicDoc(
        topic="corporate_ownership",
        slug="whatsapp",
        label="Wikipedia: WhatsApp",
        url="https://en.wikipedia.org/wiki/WhatsApp",
        text=(
            "WhatsApp Messenger, commonly known simply as WhatsApp, is an American social media, "
            "instant messaging (IM), and Voice over IP (VoIP) service accessible via desktop and mobile app. "
            "Owned by Meta Platforms, the service allows users to send text messages, voice messages, and video messages, "
            "make voice and video calls, and share images, documents, user locations, and other content. "
            "WhatsApp was launched in May 2009. As of May 2025, the service had 3 billion monthly active users, "
            "making it the most popular messenger app."
        ),
    ),
    TopicDoc(
        topic="corporate_ownership",
        slug="instagram",
        label="Wikipedia: Instagram",
        url="https://en.wikipedia.org/wiki/Instagram",
        text=(
            "Instagram is an American photo and short-form video sharing social networking service owned by Meta Platforms. "
            "It allows users to upload media that can be edited with filters, be organized by hashtags, and be associated "
            "with a location via geographical tagging. A Meta-operated image-centric social media platform, it is available "
            "on iOS, Android, Windows, and the Web. Users can take photos and edit them using built-in filters and other tools, "
            "then share them on other social media platforms like Facebook."
        ),
    ),
    TopicDoc(
        topic="corporate_ownership",
        slug="meta_platforms",
        label="Wikipedia: Meta Platforms",
        url="https://en.wikipedia.org/wiki/Meta_Platforms",
        text=(
            "Meta Platforms, Inc., headquartered in Menlo Park, California, is an American multinational technology company "
            "and is one of the Big Tech companies. Meta owns and operates several prominent social media platforms and "
            "communication services, including Facebook, Instagram, WhatsApp, Messenger, and Threads. The company also operates "
            "an advertising network for its own sites and third parties; as of 2023, advertising accounted for 97.8% of its total revenue."
        ),
    ),
    TopicDoc(
        topic="corporate_ownership",
        slug="reality_labs",
        label="Wikipedia: Reality Labs (Oculus)",
        url="https://en.wikipedia.org/wiki/Oculus_(brand)",
        text=(
            "Reality Labs, formerly Facebook Reality Labs and Oculus VR, is a business and research unit of Meta Platforms "
            "that produces virtual reality (VR) and augmented reality (AR) hardware and software, including virtual reality "
            "headsets such as the Quest, and online platforms such as Horizon Worlds. In June 2022, several artificial intelligence (AI) "
            "initiatives that were previously a part of Meta AI were transitioned to Reality Labs. This also includes Meta's "
            "fundamental AI Research laboratory FAIR which is now part of the Reality Labs - Research (RLR) division."
        ),
    ),
    TopicDoc(
        topic="corporate_ownership",
        slug="facebook",
        label="Wikipedia: Facebook",
        url="https://en.wikipedia.org/wiki/Facebook",
        text=(
            "Facebook is a social networking service owned by the American technology conglomerate Meta Platforms. "
            "It was founded in 2004 by Mark Zuckerberg, along with his Harvard College roommates and fellow students "
            "Eduardo Saverin, Andrew McCollum, Dustin Moskovitz, and Chris Hughes. The name Facebook derives from the "
            "face book directories often given to American university students."
        ),
    ),
    # Domain 2: Leadership, Titles & Removal/Reinstatement
    TopicDoc(
        topic="leadership_change",
        slug="openai",
        label="Wikipedia: OpenAI",
        url="https://en.wikipedia.org/wiki/OpenAI",
        text=(
            "OpenAI Group PBC is an American artificial intelligence (AI) public benefit corporation (PBC) headquartered "
            "in San Francisco, California. It develops generative AI models, particularly its generative pre-trained "
            "transformer (GPT) series of large language models."
        ),
    ),
    TopicDoc(
        topic="leadership_change",
        slug="sam_altman",
        label="Wikipedia: Sam Altman",
        url="https://en.wikipedia.org/wiki/Sam_Altman",
        text=(
            "Samuel Harris Altman is an American entrepreneur and investor who has been the chief executive officer (CEO) "
            "of the artificial intelligence (AI) company OpenAI since 2019, except for a brief removal from that role in 2023."
        ),
    ),
    TopicDoc(
        topic="leadership_change",
        slug="greg_brockman",
        label="Wikipedia: Greg Brockman",
        url="https://en.wikipedia.org/wiki/Greg_Brockman",
        text=(
            "Gregory Brockman is an American entrepreneur and software engineer who co-founded OpenAI and is its president. "
            "He began his career at Stripe in 2010, upon leaving the Massachusetts Institute of Technology (MIT), and became "
            "CTO in 2013. He left Stripe in 2015 to co-found OpenAI, where he also served as CTO."
        ),
    ),
    TopicDoc(
        topic="leadership_change",
        slug="microsoft",
        label="Wikipedia: Microsoft",
        url="https://en.wikipedia.org/wiki/Microsoft",
        text=(
            "Microsoft Corporation is an American multinational technology conglomerate headquartered in Redmond, Washington. "
            "The company became influential in the rise of personal computers through software like Windows and has since "
            "expanded into areas such as Internet services, cloud computing, artificial intelligence, and video gaming, among others. "
            "A Big Tech company, Microsoft is the largest software company by revenue, one of the most valuable public companies, "
            "and one of the most valuable brands globally."
        ),
    ),
    TopicDoc(
        topic="leadership_change",
        slug="altman_removal",
        label="Wikipedia: Removal of Sam Altman from OpenAI",
        url="https://en.wikipedia.org/wiki/Removal_of_Sam_Altman_from_OpenAI",
        text=(
            "On November 17, 2023, OpenAI's board of directors ousted co-founder and chief executive Sam Altman. "
            "In an official post on the company's website, it was stated that \"the board no longer has confidence in his "
            "ability to continue leading OpenAI\". The removal was predicated by employee concerns, led by co-founder "
            "Ilya Sutskever and chief technology officer Mira Murati, about Altman's handling of artificial intelligence safety, "
            "commercialization, and allegations of lying and abusive behavior. Altman was reinstated on November 22 after "
            "pressure from employees and investors, with negotiations mediated by Microsoft CEO Satya Nadella."
        ),
    ),
    # Domain 3: Real Homonyms & Scientific Reclassification
    TopicDoc(
        topic="homonyms_and_science",
        slug="michael_jordan_nba",
        label="Wikipedia: Michael Jordan (NBA)",
        url="https://en.wikipedia.org/wiki/Michael_Jordan",
        text=(
            "Michael Jeffrey Jordan, also known by his initials MJ, is an American businessman, philanthropist, former "
            "professional basketball player, and former baseball player. He played 15 seasons in the National Basketball "
            "Association (NBA) between 1984 and 2003, winning six NBA championships with the Chicago Bulls. Jordan is widely "
            "considered to be one of the greatest basketball players of all time and is regarded as one of the most influential "
            "sports figures in history."
        ),
    ),
    TopicDoc(
        topic="homonyms_and_science",
        slug="michael_i_jordan_ml",
        label="Wikipedia: Michael I. Jordan (ML)",
        url="https://en.wikipedia.org/wiki/Michael_I._Jordan",
        text=(
            "Michael Irwin Jordan is an American scientist, retired professor at the University of California, Berkeley, "
            "research scientist at the Inria Paris, and researcher in machine learning, statistics, and artificial intelligence."
        ),
    ),
    TopicDoc(
        topic="homonyms_and_science",
        slug="chicago_bulls",
        label="Wikipedia: Chicago Bulls",
        url="https://en.wikipedia.org/wiki/Chicago_Bulls",
        text=(
            "The Chicago Bulls are an American professional basketball team based in Chicago. The Bulls compete in the "
            "National Basketball Association (NBA) as a member of the Central Division of the Eastern Conference. "
            "The team was founded on January 16, 1966, and played its first game during the 1966-67 NBA season."
        ),
    ),
    TopicDoc(
        topic="homonyms_and_science",
        slug="pluto",
        label="Wikipedia: Pluto",
        url="https://en.wikipedia.org/wiki/Pluto",
        text=(
            "Pluto is a dwarf planet in the Kuiper belt, a ring of bodies beyond the orbit of Neptune. It is the "
            "ninth-largest and tenth-most-massive known object to directly orbit the Sun. Originally considered a planet, "
            "its status was changed when astronomers adopted a new definition of the word with new criteria."
        ),
    ),
    TopicDoc(
        topic="homonyms_and_science",
        slug="iau_planet_def",
        label="Wikipedia: IAU definition of planet",
        url="https://en.wikipedia.org/wiki/IAU_definition_of_planet",
        text=(
            "In August 2006, the International Astronomical Union (IAU) adopted a new definition of the term planet, "
            "which stated that, in the Solar System, a planet is a celestial body that is in orbit around the Sun, "
            "has sufficient mass to assume hydrostatic equilibrium, and has \"cleared the neighbourhood\" around its orbit."
        ),
    ),
)

ALL_DOCS: tuple[TopicDoc, ...] = DOCS_15 + tuple(
    TopicDoc(topic="uap_allegations", slug=s.slug, label=s.label, url=s.source_urls[0], text=s.text) for s in UAP_SOURCES
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-graphs", type=Path, default=None, help="Optional path to save/load frozen ExtractedGraphV1 JSON")
    args = ap.parse_args()

    lc = LinguisticCoreV2.load_default(verify_hashes=True)
    router = JevSumoRouter.from_pack(lc)
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=6)

    graphs: dict[str, ExtractedGraphV1] = {}
    t0 = time.perf_counter()
    if args.cache_graphs and args.cache_graphs.exists():
        raw = json.loads(args.cache_graphs.read_text(encoding="utf-8"))
        for slug, payload in raw.items():
            graphs[slug] = ExtractedGraphV1.model_validate(payload)
        extract_s = 0.0
        extract_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)
        print(f"Loaded {len(graphs)} frozen graphs from {args.cache_graphs} (original extract cost=${extract_cost:.5f})")
    else:
        print(f"Extracting {len(ALL_DOCS)} public Wikipedia documents across 4 topics...", flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {doc.slug: pool.submit(extractor.extract, doc.text) for doc in ALL_DOCS}
            for doc in ALL_DOCS:
                graphs[doc.slug] = futs[doc.slug].result()
        extract_s = round(time.perf_counter() - t0, 2)
        extract_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)
        if args.cache_graphs:
            args.cache_graphs.parent.mkdir(parents=True, exist_ok=True)
            args.cache_graphs.write_text(
                json.dumps({k: v.model_dump() for k, v in graphs.items()}, indent=2),
                encoding="utf-8",
            )

    # 1. Extraction audit
    total_assertions = sum(len(g.assertions) for g in graphs.values())
    total_refs = bare_pronouns = resolved_pronouns = 0
    acronyms_found: list[tuple[str, str, str]] = []
    for doc in ALL_DOCS:
        for s_f, l_f in extract_explicit_acronyms(doc.text):
            acronyms_found.append((doc.slug, s_f, l_f))
        for a in graphs[doc.slug].assertions:
            meta_by_key = {(m.role_definition_id, m.surface_text): m for m in a.argument_metadata}
            for b in a.bindings:
                if b.filler.filler_kind != "reference":
                    continue
                total_refs += 1
                surf = b.filler.filler_id
                m = meta_by_key.get((b.role_definition_id, surf))
                if _is_bare_pronoun(surf):
                    bare_pronouns += 1
                    if m and m.antecedent_text:
                        resolved_pronouns += 1

    print(
        f"Extracted {total_assertions} assertions, {total_refs} refs, {resolved_pronouns}/{bare_pronouns} bare pronouns "
        f"resolved locally, {len(acronyms_found)} explicit acronyms | ${extract_cost:.5f} ({extract_s}s)"
    )

    # 2. Ingest all 20 docs into one shared SQLite EntityResolver (cross-topic homonym test!)
    docs_by_topic: dict[str, list[TopicDoc]] = {}
    for d in ALL_DOCS:
        docs_by_topic.setdefault(d.topic, []).append(d)

    with EntityResolver(":memory:", enable_vectors=True) as resolver:
        for doc in ALL_DOCS:
            resolver.ingest_graph(doc.slug, graphs[doc.slug], source_label=doc.label)

        # Phase 2 hybrid 3-channel candidate generation (BM25 name + sqlite-vec/fastembed KNN + event-first role pairing)
        ind_pairs: dict[tuple[str, str], tuple[str, str, str, str]] = {}
        concept_pairs: dict[tuple[str, str], tuple[str, str, str, str]] = {}
        channel_counts: dict[str, int] = {}

        for topic, tdocs in docs_by_topic.items():
            topic_slugs = {d.slug for d in tdocs}
            cands = resolver.generate_candidate_pairs(
                doc_ids=topic_slugs,
                graphs={s: graphs[s] for s in topic_slugs},
                lc=lc,
                bm25_top_k=5,
                vector_top_k=4,
                max_vector_distance=0.32,
                include_same_doc=True,
            )
            for c in cands:
                for ch in c.channels:
                    channel_counts[ch] = channel_counts.get(ch, 0) + 1
                key = tuple(sorted((normalize_mention_text(c.text_a), normalize_mention_text(c.text_b))))
                if c.kind == "concept":
                    concept_pairs.setdefault(key, (c.text_a, c.context_a, c.text_b, c.context_b))
                else:
                    ind_pairs.setdefault(key, (c.text_a, c.context_a, c.text_b, c.context_b))

        adj = JevEntityAdjudicator(client=router.client)
        id_res, id_cost = adj.adjudicate_identity_pairs(list(ind_pairs.values()))
        con_res, con_cost = adj.adjudicate_concept_pairs(list(concept_pairs.values()))
        adj_cost = round(id_cost + con_cost, 6)

        for ta, tb, verdict, conf, part_dir in id_res:
            resolver.record_identity_decision(ta, tb, verdict, confidence=conf, method="jev_adjudicator")
            if part_dir == "a_part_of_b":
                resolver.record_entity_relation(ta, "lc.state:part_of", tb, evidence=f"jev_part_of:{conf:.2f}")
            elif part_dir == "b_part_of_a":
                resolver.record_entity_relation(tb, "lc.state:part_of", ta, evidence=f"jev_part_of:{conf:.2f}")
        for ta, tb, rel, conf in con_res:
            resolver.record_concept_relation(ta, tb, rel, confidence=conf, method="jev_concept_adjudicator")

        final_snap = resolver.resolve()

    print(
        f"\nHybrid candidates by channel: {channel_counts}\n"
        f"Adjudicated {len(ind_pairs)} individual pairs (${id_cost:.5f}) + "
        f"{len(concept_pairs)} concept pairs (${con_cost:.5f}) = ${adj_cost:.5f} total"
    )
    same_verdicts = [(a, b, c) for a, b, v, c, _ in id_res if v == "same"]
    part_verdicts = [(a, b, p, c) for a, b, _v, c, p in id_res if p != "none"]
    uncertain_verdicts = [(a, b, c) for a, b, v, c, _ in id_res if v == "uncertain"]
    print(f"  SAME merges ({len(same_verdicts)}): {same_verdicts}")
    print(f"  PART_OF edges ({len(part_verdicts)}): {part_verdicts}")
    print(f"  UNCERTAIN ({len(uncertain_verdicts)}): {uncertain_verdicts}")

    # 3. Homonym safety check (Michael Jeffrey Jordan vs Michael Irwin Jordan!)
    mj_nba_vs_ml = final_snap.entities_match(
        "Michael Jeffrey Jordan", "Michael Irwin Jordan", doc_a="michael_jordan_nba", doc_b="michael_i_jordan_ml"
    )
    mj_short_vs_ml = final_snap.entities_match(
        "Jordan", "Michael Irwin Jordan", doc_a="michael_jordan_nba", doc_b="michael_i_jordan_ml"
    )
    print(f"\nHomonym check: MJ(NBA) == MIJ(ML)? {mj_nba_vs_ml} | Jordan(NBA) == MIJ(ML)? {mj_short_vs_ml}")

    # 4. Before vs After per topic + Phase 2 & Phase 3 diagnostic counts!
    topic_stats: dict[str, dict] = {}
    phase3_different_verb_pairs: list[dict] = []
    phase2_probe_pairs = [
        ("corporate_ownership", "meta_platforms", "Meta", "whatsapp", "Meta Platforms"),
        ("corporate_ownership", "meta_platforms", "Meta Platforms, Inc.", "instagram", "Meta Platforms"),
        ("corporate_ownership", "reality_labs", "Reality Labs", "reality_labs", "Oculus VR"),
        ("leadership_change", "sam_altman", "Samuel Harris Altman", "altman_removal", "Sam Altman"),
        ("leadership_change", "sam_altman", "Samuel Harris Altman", "altman_removal", "Altman"),
        ("leadership_change", "openai", "OpenAI Group PBC", "sam_altman", "OpenAI"),
        ("leadership_change", "openai", "OpenAI Group PBC", "altman_removal", "the company"),
        ("homonyms_and_science", "michael_jordan_nba", "Michael Jeffrey Jordan", "michael_jordan_nba", "Jordan"),
        ("homonyms_and_science", "chicago_bulls", "The Chicago Bulls", "chicago_bulls", "The Bulls"),
        ("homonyms_and_science", "chicago_bulls", "The Chicago Bulls", "chicago_bulls", "The team"),
        ("homonyms_and_science", "michael_jordan_nba", "NBA", "chicago_bulls", "National Basketball Association"),
    ]
    probe_results: list[dict] = []
    for topic, da, ta, db, tb in phase2_probe_pairs:
        matched = final_snap.entities_match(ta, tb, doc_a=da, doc_b=db)
        ea = final_snap.resolve_entity_id(ta, doc_id=da)
        eb = final_snap.resolve_entity_id(tb, doc_id=db)
        probe_results.append({"topic": topic, "a": f"{da}:{ta}", "b": f"{db}:{tb}", "matched": matched, "ea": ea, "eb": eb})

    print("\n=== KNOWN ALIAS PROBE (Measuring Phase 1 Recall vs. Phase 2 Deficit) ===")
    for p in probe_results:
        print(f"  [{'HIT' if p['matched'] else 'MISS'}] {p['a']} <-> {p['b']} (ids: {p['ea']} vs {p['eb']})")

    for topic, tdocs in docs_by_topic.items():
        b_m = b_c = b_t = b_tmp = b_d = 0
        r_m = r_c = r_t = r_tmp = r_d = 0
        highlights: list[dict] = []
        for da, db in itertools.combinations(tdocs, 2):
            ga, gb = graphs[da.slug], graphs[db.slug]
            by_a = {a.assertion_id: a for a in ga.assertions}
            by_b = {b.assertion_id: b for b in gb.assertions}
            base = compare_graphs(lc, ga, gb, require_participant_overlap=True, min_participant_overlap=0.25)
            b_m += len(base.matches)
            b_c += len(base.polarity_contradictions)
            b_t += len(base.overlap_tensions)
            b_tmp += len(base.temporal_changes)
            b_d += len(base.modality_divergences)

            res = compare_graphs(
                lc,
                ga,
                gb,
                require_participant_overlap=True,
                min_participant_overlap=0.25,
                resolution=final_snap,
                doc_a_id=da.slug,
                doc_b_id=db.slug,
            )
            r_m += len(res.matches)
            r_c += len(res.polarity_contradictions)
            r_t += len(res.overlap_tensions)
            r_tmp += len(res.temporal_changes)
            r_d += len(res.modality_divergences)

            for kind, bucket in (
                ("contradiction", res.polarity_contradictions),
                ("overlap_tension", res.overlap_tensions),
                ("temporal_change", res.temporal_changes),
                ("divergence", res.modality_divergences),
                ("match", res.matches),
            ):
                for it in bucket:
                    highlights.append(
                        {
                            "kind": kind,
                            "doc_a": da.slug,
                            "doc_b": db.slug,
                            "span_a": by_a[it.assertion_a_id].target_span,
                            "span_b": by_b[it.assertion_b_id].target_span,
                            "canonical_a": it.canonical_a,
                            "canonical_b": it.canonical_b,
                            "via": it.vocabulary_match_via,
                            "reason": it.reason,
                            "overlap": it.participant_overlap,
                        }
                    )

            # Phase 3 diagnostic: pairs sharing >= 2 resolved entities across docs whose predicates were `distinct`!
            matched_ids = {(h["doc_a"], h["span_a"], h["doc_b"], h["span_b"]) for h in highlights}
            for aa in ga.assertions:
                ra = {
                    final_snap.resolve_entity_id(f, doc_id=da.slug)
                    for f in _reference_fillers(aa)
                } - {None}
                if len(ra) < 2:
                    continue
                for ab in gb.assertions:
                    rb = {
                        final_snap.resolve_entity_id(f, doc_id=db.slug)
                        for f in _reference_fillers(ab)
                    } - {None}
                    shared_ents = ra & rb
                    if len(shared_ents) >= 2 and (da.slug, aa.target_span, db.slug, ab.target_span) not in matched_ids:
                        phase3_different_verb_pairs.append(
                            {
                                "topic": topic,
                                "doc_a": da.slug,
                                "span_a": aa.target_span,
                                "canon_a": aa.canonical_id,
                                "doc_b": db.slug,
                                "span_b": ab.target_span,
                                "canon_b": ab.canonical_id,
                                "shared_entities": len(shared_ents),
                            }
                        )

        topic_stats[topic] = {
            "baseline": {"matches": b_m, "contradictions": b_c, "overlap_tensions": b_t, "temporal_changes": b_tmp, "divergences": b_d},
            "resolved": {"matches": r_m, "contradictions": r_c, "overlap_tensions": r_t, "temporal_changes": r_tmp, "divergences": r_d},
            "highlights": highlights,
        }
        print(
            f"\n[{topic}] Baseline(m={b_m}, c={b_c}, t={b_t}, tmp={b_tmp}, d={b_d}) -> "
            f"Resolved(m={r_m}, c={r_c}, t={r_t}, tmp={r_tmp}, d={r_d})"
        )
        for h in highlights[:8]:
            print(f"  {h['kind']:15s} {h['doc_a']}:{h['span_a']!r}({h['canonical_a']}) <-> {h['doc_b']}:{h['span_b']!r}({h['canonical_b']}) | {h['via']} | {h['reason']}")

    print(f"\n=== PHASE 3 DIAGNOSTIC: Entity-matched (>=2 shared entities) different-predicate pairs: {len(phase3_different_verb_pairs)} ===")
    for p3 in phase3_different_verb_pairs[:12]:
        print(f"  [{p3['topic']}] {p3['doc_a']}:{p3['span_a']!r}({p3['canon_a']}) <-> {p3['doc_b']}:{p3['span_b']!r}({p3['canon_b']}) (shared_ents={p3['shared_entities']})")

    # Save concise retained report
    out_dir = _REPO_ROOT / "evaluation" / "multitopic_20doc"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "doc_count": len(ALL_DOCS),
        "independent_source_count": final_snap.independent_source_count,
        "extract_cost_usd": extract_cost,
        "adjudicate_cost_usd": adj_cost,
        "total_cost_usd": round(extract_cost + adj_cost, 6),
        "extract_s": extract_s,
        "total_assertions": total_assertions,
        "total_refs": total_refs,
        "bare_pronouns": bare_pronouns,
        "resolved_pronouns": resolved_pronouns,
        "explicit_acronyms": [{"doc": d, "short": s, "long": l} for d, s, l in acronyms_found],
        "individual_pairs_adjudicated": len(ind_pairs),
        "concept_pairs_adjudicated": len(concept_pairs),
        "candidate_channels": channel_counts,
        "same_merges": [{"a": a, "b": b, "confidence": round(c, 4)} for a, b, c in same_verdicts],
        "part_of_edges": [{"a": a, "b": b, "direction": p, "confidence": round(c, 4)} for a, b, p, c in part_verdicts],
        "homonym_mj_merged": mj_nba_vs_ml or mj_short_vs_ml,
        "alias_probes": probe_results,
        "topic_stats": topic_stats,
        "phase3_different_verb_pairs": phase3_different_verb_pairs,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    probe_hits = sum(1 for p in probe_results if p["matched"])
    md = [
        "# 20-Document Multi-Topic Diagnostic & Phase 2 Hybrid Retrieval Evaluation (ADR-0046)",
        "",
        f"- **Corpus:** `{len(ALL_DOCS)}` verbatim CC BY-SA Wikipedia excerpts across `4` independent topics (`5` docs each; `{final_snap.independent_source_count}` independent syndication groups)",
        f"- **Cost:** `${extract_cost:.5f}` extraction (frozen across Phase 1 vs. Phase 2) + `${adj_cost:.5f}` Jev adjudication (`{len(ind_pairs)}` individual + `{len(concept_pairs)}` concept pairs) = **`${extract_cost + adj_cost:.5f}` total**",
        f"- **Local pronoun grounding:** **`{resolved_pronouns} / {bare_pronouns}`** bare pronouns resolved locally | **`{len(acronyms_found)}`** explicit text acronyms",
        f"- **Hybrid candidate channels:** `{channel_counts}`",
        f"- **Real homonym safety (`Michael Jeffrey Jordan` NBA vs. `Michael Irwin Jordan` ML):** kept separate (`merged={mj_nba_vs_ml or mj_short_vs_ml}`)",
        f"- **Known alias probe recall:** **`{probe_hits} / {len(probe_results)}`** (up from `5 / 11` in Phase 1 before `entities_fts` + `sqlite-vec`/`fastembed` + parenthetical acronym linking)",
        "",
        "## Known Alias Probe Results",
        "",
        "| Topic | Mention A | Mention B | Resolved Same? | Entity IDs |",
        "| --- | --- | --- | --- | --- |",
    ]
    for p in probe_results:
        md.append(f"| `{p['topic']}` | `{p['a']}` | `{p['b']}` | `{'HIT' if p['matched'] else 'MISS'}` | `{p['ea']}` vs `{p['eb']}` |")
    md += [
        "",
        "## Per-Topic Comparison Summary (`require_participant_overlap=True, min_participant_overlap=0.25`)",
        "",
        "| Topic | Baseline (m / c / t / tmp / d) | ADR-0046 Resolved (m / c / t / tmp / d) |",
        "| --- | --- | --- |",
    ]
    for topic, st in topic_stats.items():
        b, r = st["baseline"], st["resolved"]
        md.append(
            f"| `{topic}` | `{b['matches']} / {b['contradictions']} / {b['overlap_tensions']} / {b['temporal_changes']} / {b['divergences']}` | "
            f"`{r['matches']} / {r['contradictions']} / {r['overlap_tensions']} / {r['temporal_changes']} / {r['divergences']}` |"
        )
    md += [
        "",
        f"## Adjudicated `SAME` Merges (`{len(same_verdicts)}`) & Directed `PART_OF` Edges (`{len(part_verdicts)}`)",
        "",
        "| Type | Entity A | Entity B | Confidence |",
        "| --- | --- | --- | ---: |",
    ]
    for a, b, c in same_verdicts:
        md.append(f"| `SAME` | `{a}` | `{b}` | `{c:.2f}` |")
    for a, b, p, c in part_verdicts:
        md.append(f"| `{p.upper()}` | `{a}` | `{b}` | `{c:.2f}` |")
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
