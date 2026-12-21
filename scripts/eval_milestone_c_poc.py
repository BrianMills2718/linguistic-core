"""Milestone C: Scored multi-sentence end-to-end PoC benchmark for `MultiEventExtractor`.

Evaluates the complete `linguistic_core@0.5.0` pipeline (`OpenRouterMentionDecomposer` ->
`JevSumoRouter` -> Jev role binder -> `LinguisticCoreV2.roll_up()` + `related_state_ids`)
across four independent slices:

1. Prior-sentence context idiom disambiguation (5 contrasting pairs = 10 passages)
2. Multi-sentence nested (reified) events & outer-vs-embedded scope (6 passages)
3. Persistent states & verb-expressed state cross-links (4 passages, 8 target states)
4. Independent cross-passage paraphrase matching vs. hard negatives via `roll_up()` + scope (8 pairs)

Outputs `evaluation/milestone_c_poc/REPORT.md` and `evaluation/milestone_c_poc/summary.json`,
including exact per-stage miss diagnostics and bare-pronoun rate to guide Milestone D.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from linguistic_core.jev_sumo_router import JevSumoRouter
from linguistic_core.multi_event_extractor import (
    ExtractedAssertionV1,
    ExtractedGraphV1,
    MultiEventExtractor,
    OpenRouterMentionDecomposer,
)
from linguistic_core.v2_query import LinguisticCoreV2

_PRONOUNS = frozenset({"it", "its", "he", "him", "his", "she", "her", "hers", "they", "them", "their"})


# --- SLICE 1: Prior-sentence idiom vs. literal contrasting pairs (10 passages) ---
IDIOM_CASES: tuple[dict[str, object], ...] = (
    {
        "id": "ID01_ax_fire",
        "pair": "gave_the_ax",
        "kind": "idiom",
        "text": "Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax.",
        "span_cue": ("ax", "gave"),
        "expected_ids": ("lc:fire.02", "lc:dismiss.01", "lc:terminate.02", "lc:sack.01", "lc:oust.01", "lc:axe.01"),
        "forbidden_ids": ("lc:give.01", "lc:hand.01"),
    },
    {
        "id": "ID02_ax_give",
        "pair": "gave_the_ax",
        "kind": "literal",
        "text": "The cabin was running low on firewood before the storm. On Friday, Acme gave Jane the ax and a rope.",
        "span_cue": ("ax", "gave"),
        "expected_ids": ("lc:give.01", "lc:hand.01", "lc:provide.01", "lc:supply.01", "lc:pass.05"),
        "forbidden_ids": ("lc:fire.02", "lc:dismiss.01", "lc:terminate.02", "lc:sack.01"),
    },
    {
        "id": "ID03_letgo_fire",
        "pair": "let_go",
        "kind": "idiom",
        "text": "After the division lost its largest client, management cut headcount by ten percent. On Monday, Acme let Jane go.",
        "span_cue": ("let", "go"),
        "expected_ids": ("lc:fire.02", "lc:dismiss.01", "lc:terminate.02", "lc:terminate.01", "lc:sack.01", "lc:oust.01"),
        "forbidden_ids": ("lc:release.01", "lc:free.01"),
    },
    {
        "id": "ID04_letgo_release",
        "pair": "let_go",
        "kind": "literal",
        "text": "The security guards had detained Jane in the lobby by mistake for twenty minutes. Once her badge was verified, the guards let Jane go.",
        "span_cue": ("let", "go"),
        "expected_ids": ("lc:release.01", "lc:free.01", "lc:discharge.01", "lc:discharge.101", "lc:let.01", "lc:liberate.01", "lc:dismiss.01"),
        "forbidden_ids": ("lc:fire.02", "lc:sack.01"),
    },
    {
        "id": "ID05_plug_cancel",
        "pair": "pulled_the_plug",
        "kind": "idiom",
        "text": "Costs on the robotics project had tripled over budget with no prototype ready. Yesterday, Acme pulled the plug on the project.",
        "span_cue": ("plug", "pulled"),
        "expected_ids": ("lc:abort.01", "lc:cancel.01", "lc:terminate.01", "lc:end.01", "lc:stop.01", "lc:discontinue.01", "lc:halt.01", "lc:kill.01", "lc:scrap.01", "lc:cease.01"),
        "forbidden_ids": ("lc:pull.01", "lc:unplug.01", "lc:disconnect.01"),
    },
    {
        "id": "ID06_plug_unplug",
        "pair": "pulled_the_plug",
        "kind": "literal",
        "text": "The toaster began sparking on the kitchen counter near the sink. Immediately, Alice pulled the plug from the wall outlet.",
        "span_cue": ("plug", "pulled"),
        "expected_ids": ("lc:pull.01", "lc:unplug.01", "lc:disconnect.01", "lc:remove.01", "lc:yank.01", "lc:extract.01", "lc:detach.01", "lc:withdraw.01"),
        "forbidden_ids": ("lc:abort.01", "lc:cancel.01", "lc:fire.02"),
    },
    {
        "id": "ID07_walk_abandon",
        "pair": "walked_away",
        "kind": "idiom",
        "text": "Negotiations stalled when Beta demanded an extra fifty million dollars. On Tuesday, Acme walked away from the deal.",
        "span_cue": ("walked", "away"),
        "expected_ids": ("lc:withdraw.01", "lc:abandon.01", "lc:abort.01", "lc:quit.01", "lc:reject.01", "lc:decline.02", "lc:renege.01", "lc:leave.01", "lc:forgo.01", "lc:back.04"),
        "forbidden_ids": ("lc:walk.01",),
    },
    {
        "id": "ID08_walk_literal",
        "pair": "walked_away",
        "kind": "literal",
        "text": "The hallway outside the auditorium was too noisy to hear the phone call. Quietly, Alice walked away from the crowd.",
        "span_cue": ("walked", "away"),
        "expected_ids": ("lc:walk.01", "lc:leave.01", "lc:depart.01", "lc:move.01", "lc:retreat.01", "lc:step.01", "lc:withdraw.01"),
        "forbidden_ids": ("lc:abort.01", "lc:cancel.01", "lc:renege.01"),
    },
    {
        "id": "ID09_step_resign",
        "pair": "stepped_down",
        "kind": "idiom",
        "text": "Following an accounting scandal, the board lost confidence in executive leadership. On Friday, Bob stepped down as CEO.",
        "span_cue": ("stepped", "down"),
        "expected_ids": ("lc:resign.01", "lc:quit.01", "lc:retire.01", "lc:vacate.01", "lc:abdicate.01", "lc:leave.01", "lc:withdraw.01"),
        "forbidden_ids": ("lc:step.01", "lc:descend.01"),
    },
    {
        "id": "ID10_step_descend",
        "pair": "stepped_down",
        "kind": "literal",
        "text": "Bob finished painting the ceiling above the porch. Carefully, Bob stepped down from the ladder.",
        "span_cue": ("stepped", "down"),
        "expected_ids": ("lc:step.01", "lc:descend.01", "lc:climb.02", "lc:come.01", "lc:walk.01", "lc:dismount.01", "lc:move.01"),
        "forbidden_ids": ("lc:resign.01", "lc:quit.01", "lc:abdicate.01"),
    },
)

# --- SLICE 2: Multi-sentence nested (reified) events & outer/embedded scope (6 passages) ---
NESTED_CASES: tuple[dict[str, object], ...] = (
    {
        "id": "NS01_cancel_merger",
        "text": "Regulators raised serious antitrust objections in May. Under that pressure, Acme called off the merger with Beta.",
        "outer_cue": ("called off",),
        "inner_cue": ("merger",),
        "expected_outer_polarity": "affirmed",
        "expected_inner_polarity": "negated",
        "expected_inner_modalities": ("planned", "actual", "agreed", "possible"),
    },
    {
        "id": "NS02_deny_acquire",
        "text": "A newspaper report claimed Acme secretly bought its rival last year. In a statement today, Acme denied that it acquired Beta.",
        "outer_cue": ("denied",),
        "inner_cue": ("acquired",),
        "expected_outer_polarity": "affirmed",
        "expected_inner_polarity": "negated",
        "expected_inner_modalities": ("actual", "possible"),
    },
    {
        "id": "NS03_announce_acquisition",
        "text": "After months of private negotiations, the deal finally closed. In a press release today, Acme announced the acquisition of Beta.",
        "outer_cue": ("announced",),
        "inner_cue": ("acquisition",),
        "expected_outer_polarity": "affirmed",
        "expected_inner_polarity": "affirmed",
        "expected_inner_modalities": ("actual",),
    },
    {
        "id": "NS04_agree_acquire",
        "text": "Both boards met in New York on Tuesday to review the final terms. That evening, Acme agreed to acquire Beta.",
        "outer_cue": ("agreed",),
        "inner_cue": ("acquire",),
        "expected_outer_polarity": "affirmed",
        "expected_inner_polarity": "affirmed",
        "expected_inner_modalities": ("agreed", "planned", "prospective"),
        "allow_inner_aspect": ("prospective",),
    },
    {
        "id": "NS05_fail_acquire",
        "text": "Beta's shareholders strongly opposed the hostile takeover offer. Despite raising its bid, Acme failed to acquire Beta.",
        "outer_cue": ("failed",),
        "inner_cue": ("acquire",),
        "expected_outer_polarity": ("affirmed", "negated"),
        "expected_inner_polarity": "negated",
        "expected_inner_modalities": ("attempted", "actual", "planned"),
    },
    {
        "id": "NS06_suggest_may_acquire",
        "text": "Analysts noticed unusual trading volume in Beta's stock all week. Sources suggested that Acme may acquire Beta next quarter.",
        "outer_cue": ("suggested",),
        "inner_cue": ("acquire",),
        "expected_outer_polarity": "affirmed",
        "expected_inner_polarity": "affirmed",
        "expected_inner_modalities": ("possible", "planned"),
    },
)

# --- SLICE 3: Persistent states & verb-expressed state cross-links (4 passages, 8 target states) ---
STATE_CASES: tuple[dict[str, object], ...] = (
    {
        "id": "ST01_work_hq",
        "text": "Alice has been an engineer in Texas for five years. Alice works for Acme, which is headquartered in Austin.",
        "expected_states": ("lc.state:employer", "lc.state:headquarters_location"),
    },
    {
        "id": "ST02_employ_own",
        "text": "Acme expanded its Austin engineering team this year. Acme employs Alice and owns Beta.",
        "expected_states": ("lc.state:employer", "lc.state:owned_by"),
    },
    {
        "id": "ST03_live_wear",
        "text": "Winter arrived early in Seattle this year. Alice lives in Seattle and wears a blue wool coat.",
        "expected_states": ("lc.state:inhabits", "lc.state:wears"),
    },
    {
        "id": "ST04_contain_believe",
        "text": "The warehouse inspector opened the shipment from Oregon. The wooden crate contains fresh apples, and Alice believes the apples are organic.",
        "expected_states": ("lc.state:contains", "lc.state:believes"),
    },
)

# --- SLICE 4: Independent cross-passage matching vs. hard negatives (8 pairs) ---
PAIR_CASES: tuple[dict[str, object], ...] = (
    {
        "id": "P01_bought_vs_acquisition",
        "should_match": True,
        "reason": "buy.01 rolls up to Getting <- acquire.01",
        "text_a": "After three months of talks, Acme bought Beta for ten million dollars.",
        "text_b": "The deal closed in March. Acme's acquisition of Beta cost ten million dollars.",
        "focus_a": ("bought",),
        "focus_b": ("acquisition",),
    },
    {
        "id": "P02_ax_vs_fired",
        "should_match": True,
        "reason": "Prior-sentence layoff idiom matches explicit firing",
        "text_a": "Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax.",
        "text_b": "Following the quarterly restructuring, Acme fired Jane on Friday.",
        "focus_a": ("ax", "gave"),
        "focus_b": ("fired",),
    },
    {
        "id": "P03_works_for_vs_employs",
        "should_match": True,
        "reason": "lc.state:employer cross-links to lc:employ.01 via related_predicate_ids",
        "text_a": "Alice works for Acme in Austin.",
        "text_b": "Acme employs Alice in Austin.",
        "focus_a": ("works",),
        "focus_b": ("employs",),
    },
    {
        "id": "P04_murdered_vs_killed",
        "should_match": True,
        "reason": "murder.01 and kill.01 share FrameNet Killing directly",
        "text_a": "Detectives reviewed the security footage. Investigators concluded that Bob murdered Charles.",
        "text_b": "New witnesses came forward on Monday. According to the prosecutor, Bob killed Charles.",
        "focus_a": ("murdered",),
        "focus_b": ("killed",),
    },
    {
        "id": "N01_hired_vs_fired",
        "should_match": False,
        "reason": "Opposites blocked by max_target_fanout=100",
        "text_a": "In January, Acme hired Jane for the engineering team.",
        "text_b": "In January, Acme fired Jane from the engineering team.",
        "focus_a": ("hired",),
        "focus_b": ("fired",),
    },
    {
        "id": "N02_acquired_vs_not_acquired",
        "should_match": False,
        "reason": "Polarity contrast (affirmed vs negated)",
        "text_a": "Last quarter, Acme acquired Beta.",
        "text_b": "Last quarter, Acme did not acquire Beta.",
        "focus_a": ("acquired",),
        "focus_b": ("acquire",),
    },
    {
        "id": "N03_acquired_vs_agreed",
        "should_match": False,
        "reason": "Modality/aspect contrast (actual/completed vs agreed/prospective)",
        "text_a": "Last quarter, Acme acquired Beta.",
        "text_b": "Last quarter, Acme agreed to acquire Beta.",
        "focus_a": ("acquired",),
        "focus_b": ("acquire", "agreed"),
    },
    {
        "id": "N04_ax_fire_vs_ax_give",
        "should_match": False,
        "reason": "Idiom vs literal disambiguated by Sentence 1",
        "text_a": "Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax.",
        "text_b": "The cabin was running low on firewood before the storm. On Friday, Acme gave Jane the ax and a rope.",
        "focus_a": ("ax", "gave"),
        "focus_b": ("ax", "gave"),
    },
)


def _find_assertion(graph: ExtractedGraphV1, cues: tuple[str, ...]) -> ExtractedAssertionV1 | None:
    for a in graph.assertions:
        span_l = a.target_span.lower()
        if any(c.lower() in span_l for c in cues):
            return a
    return None


def _semantic_signature(lc: LinguisticCoreV2, a: ExtractedAssertionV1) -> tuple[set[str], set[str]]:
    """Return (direct_or_crosslinked_ids, bounded_framenet_frames) for safe comparison."""
    ids = {a.canonical_id, *a.related_state_ids}
    frames: set[str] = set()
    pred = lc.get_predicate(a.canonical_id)
    if pred is not None:
        for link in pred.verified_framenet_links():
            frames.add(link.target_id)
        for step in lc.roll_up(pred.predicate_id, max_depth=2, max_target_fanout=100):
            frames.add(step.to_frame)
    return ids, frames


def _assertions_match(lc: LinguisticCoreV2, a: ExtractedAssertionV1, b: ExtractedAssertionV1) -> tuple[bool, str]:
    # 1. Scope compatibility: polarity must match, and actual vs non-actual modality must match
    if a.scope.polarity != b.scope.polarity:
        return False, f"polarity_mismatch({a.scope.polarity}!={b.scope.polarity})"
    a_actual = a.scope.modality == "actual" and a.scope.aspect != "prospective"
    b_actual = b.scope.modality == "actual" and b.scope.aspect != "prospective"
    if a_actual != b_actual:
        return False, f"modality_aspect_mismatch({a.scope.modality}/{a.scope.aspect}!={b.scope.modality}/{b.scope.aspect})"

    # 2. Vocabulary alignment: exact ID / cross-linked state / verified FrameNet / bounded roll_up(100)
    ids_a, frames_a = _semantic_signature(lc, a)
    ids_b, frames_b = _semantic_signature(lc, b)
    shared_ids = sorted(ids_a & ids_b)
    if shared_ids:
        return True, f"shared_id({shared_ids[0]})"
    shared_frames = sorted(frames_a & frames_b)
    if shared_frames:
        return True, f"shared_frame({shared_frames[0]})"
    return False, "no_semantic_overlap"


def _count_pronouns(graph: ExtractedGraphV1) -> tuple[int, int]:
    total_refs = 0
    pronoun_refs = 0
    for a in graph.assertions:
        for b in a.bindings:
            if b.filler.filler_kind == "reference":
                total_refs += 1
                if b.filler.filler_id.strip().lower() in _PRONOUNS:
                    pronoun_refs += 1
    return pronoun_refs, total_refs


def main() -> int:
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, _REPO_ROOT / "data" / "sumo_plus.db")
    decomposer = OpenRouterMentionDecomposer()
    extractor = MultiEventExtractor(lc, router, decomposer=decomposer, max_workers=4)

    # Deduplicate all unique passages so identical passages run once (but pair A/B are always distinct texts)
    all_texts: list[str] = []
    for c in IDIOM_CASES:
        all_texts.append(str(c["text"]))
    for c in NESTED_CASES:
        all_texts.append(str(c["text"]))
    for c in STATE_CASES:
        all_texts.append(str(c["text"]))
    for c in PAIR_CASES:
        all_texts.append(str(c["text_a"]))
        all_texts.append(str(c["text_b"]))
    unique_texts = list(dict.fromkeys(all_texts))

    print(f"Running Milestone C PoC benchmark on {len(unique_texts)} unique passages...", flush=True)
    t0 = time.perf_counter()
    graphs: dict[str, ExtractedGraphV1] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {txt: pool.submit(extractor.extract, txt) for txt in unique_texts}
        for txt, fut in futs.items():
            graphs[txt] = fut.result()
    wall_s = round(time.perf_counter() - t0, 2)

    total_cost = round(sum(g.total_cost_usd for g in graphs.values()), 6)
    total_decomp_cost = round(sum(g.decomposer_cost_usd for g in graphs.values()), 6)
    total_jev_cost = round(sum(g.jev_cost_usd for g in graphs.values()), 6)
    pronouns = sum(_count_pronouns(g)[0] for g in graphs.values())
    entity_refs = sum(_count_pronouns(g)[1] for g in graphs.values())

    # --- Score Slice 1: Idioms ---
    idiom_hits = 0
    idiom_rows = []
    print("\n=== SLICE 1: Prior-Sentence Context Idioms (10 passages) ===")
    for c in IDIOM_CASES:
        g = graphs[str(c["text"])]
        a = _find_assertion(g, tuple(c["span_cue"]))  # type: ignore[arg-type]
        exp = set(c["expected_ids"])  # type: ignore[arg-type]
        forb = set(c["forbidden_ids"])  # type: ignore[arg-type]
        if a is None:
            ok = False
            diag = "stage1_span_missed"
            obs = "NONE"
        elif a.canonical_id in exp:
            ok = True
            diag = "ok"
            obs = a.canonical_id
        elif a.canonical_id in forb:
            ok = False
            diag = "stage2_wrong_sense_flip"
            obs = a.canonical_id
        else:
            ok = False
            diag = "stage2_outside_expected"
            obs = a.canonical_id
        idiom_hits += int(ok)
        idiom_rows.append({"id": c["id"], "pair": c["pair"], "kind": c["kind"], "observed": obs, "ok": ok, "diag": diag, "span": a.target_span if a else ""})
        print(f"  [{'OK  ' if ok else 'MISS'}] {c['id']:18s} -> {obs:18s} ({diag}) | span={a.target_span if a else 'NONE'!r}")

    # --- Score Slice 2: Nested Reification & Scope ---
    nested_link_hits = 0
    nested_scope_hits = 0
    nested_rows = []
    print("\n=== SLICE 2: Multi-Sentence Nested Events & Scope (6 passages) ===")
    for c in NESTED_CASES:
        g = graphs[str(c["text"])]
        outer = _find_assertion(g, tuple(c["outer_cue"]))  # type: ignore[arg-type]
        inner = _find_assertion(g, tuple(c["inner_cue"]))  # type: ignore[arg-type]
        linked = False
        if outer is not None and inner is not None:
            linked = any(
                b.filler.filler_kind == "relation_assertion" and b.filler.filler_id == inner.assertion_id
                for b in outer.bindings
            )
        exp_outer_pol = c["expected_outer_polarity"]
        exp_outer_pol_set = {exp_outer_pol} if isinstance(exp_outer_pol, str) else set(exp_outer_pol)  # type: ignore[arg-type]
        outer_pol_ok = outer is not None and outer.scope.polarity in exp_outer_pol_set
        inner_pol_ok = inner is not None and inner.scope.polarity == c["expected_inner_polarity"]
        inner_mod_ok = inner is not None and (
            inner.scope.modality in set(c["expected_inner_modalities"])  # type: ignore[arg-type]
            or inner.scope.aspect in set(c.get("allow_inner_aspect", ()))  # type: ignore[arg-type]
        )
        scope_ok = outer_pol_ok and inner_pol_ok and inner_mod_ok
        nested_link_hits += int(linked)
        nested_scope_hits += int(scope_ok)
        nested_rows.append(
            {
                "id": c["id"],
                "outer_id": outer.canonical_id if outer else "NONE",
                "outer_scope": f"{outer.scope.polarity}/{outer.scope.modality}/{outer.scope.aspect}" if outer else "NONE",
                "inner_id": inner.canonical_id if inner else "NONE",
                "inner_scope": f"{inner.scope.polarity}/{inner.scope.modality}/{inner.scope.aspect}" if inner else "NONE",
                "linked": linked,
                "scope_ok": scope_ok,
            }
        )
        print(
            f"  [link={'OK' if linked else 'NO'} scope={'OK' if scope_ok else 'NO'}] {c['id']:24s} | "
            f"outer={outer.canonical_id if outer else 'NONE'}({outer.scope.polarity if outer else '?'}) -> "
            f"inner={inner.canonical_id if inner else 'NONE'}({inner.scope.polarity if inner else '?'}/{inner.scope.modality if inner else '?'}/{inner.scope.aspect if inner else '?'})"
        )

    # --- Score Slice 3: States + Cross-Links ---
    state_hits = 0
    state_total = 0
    state_rows = []
    print("\n=== SLICE 3: Persistent States & Verb-State Cross-Links (8 target states) ===")
    for c in STATE_CASES:
        g = graphs[str(c["text"])]
        observed_states: dict[str, str] = {}
        for a in g.assertions:
            if a.canonical_kind == "state_relation":
                observed_states[a.canonical_id] = "direct"
            for sid in a.related_state_ids:
                observed_states.setdefault(sid, f"cross_link:{a.canonical_id}")
        for exp_s in c["expected_states"]:  # type: ignore[attr-defined]
            state_total += 1
            hit_via = observed_states.get(str(exp_s))
            ok = hit_via is not None
            state_hits += int(ok)
            state_rows.append({"id": c["id"], "expected_state": exp_s, "ok": ok, "via": hit_via or "missed"})
            print(f"  [{'OK  ' if ok else 'MISS'}] {c['id']:20s} expected={exp_s:32s} via={hit_via or 'MISSED'}")

    # --- Score Slice 4: Independent Cross-Passage Paraphrase Matching ---
    pair_hits = 0
    tp = fp = fn = tn = 0
    pair_rows = []
    print("\n=== SLICE 4: Independent Cross-Passage Matching via roll_up(100) + Scope (8 pairs) ===")
    for c in PAIR_CASES:
        ga = graphs[str(c["text_a"])]
        gb = graphs[str(c["text_b"])]
        aa = _find_assertion(ga, tuple(c["focus_a"]))  # type: ignore[arg-type]
        ab = _find_assertion(gb, tuple(c["focus_b"]))  # type: ignore[arg-type]
        if aa is None or ab is None:
            matched, why = False, f"stage1_missing(a={aa is not None},b={ab is not None})"
        else:
            matched, why = _assertions_match(lc, aa, ab)
        should = bool(c["should_match"])
        ok = matched == should
        pair_hits += int(ok)
        if should and matched:
            tp += 1
        elif should and not matched:
            fn += 1
        elif not should and matched:
            fp += 1
        else:
            tn += 1
        pair_rows.append(
            {
                "id": c["id"],
                "should_match": should,
                "matched": matched,
                "ok": ok,
                "why": why,
                "pred_a": aa.canonical_id if aa else "NONE",
                "pred_b": ab.canonical_id if ab else "NONE",
                "scope_a": f"{aa.scope.polarity}/{aa.scope.modality}/{aa.scope.aspect}" if aa else "NONE",
                "scope_b": f"{ab.scope.polarity}/{ab.scope.modality}/{ab.scope.aspect}" if ab else "NONE",
            }
        )
        print(
            f"  [{'OK  ' if ok else 'FAIL'}] {c['id']:28s} exp={should!s:5s} got={matched!s:5s} ({why}) | "
            f"{aa.canonical_id if aa else 'NONE'} vs {ab.canonical_id if ab else 'NONE'}"
        )

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0

    out_dir = _REPO_ROOT / "evaluation" / "milestone_c_poc"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "decomposer_model": decomposer.model,
        "unique_passages": len(unique_texts),
        "wall_s": wall_s,
        "total_cost_usd": total_cost,
        "decomposer_cost_usd": total_decomp_cost,
        "jev_cost_usd": total_jev_cost,
        "bare_pronoun_refs": pronouns,
        "total_entity_refs": entity_refs,
        "slice1_idioms": f"{idiom_hits}/{len(IDIOM_CASES)}",
        "slice2_nested_links": f"{nested_link_hits}/{len(NESTED_CASES)}",
        "slice2_nested_scope": f"{nested_scope_hits}/{len(NESTED_CASES)}",
        "slice3_states": f"{state_hits}/{state_total}",
        "slice4_pairs": f"{pair_hits}/{len(PAIR_CASES)}",
        "slice4_f1": round(f1, 3),
        "slice4_precision": round(prec, 3),
        "slice4_recall": round(rec, 3),
        "idiom_rows": idiom_rows,
        "nested_rows": nested_rows,
        "state_rows": state_rows,
        "pair_rows": pair_rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Milestone C — Multi-Sentence End-to-End Proof-of-Concept Benchmark",
        "",
        f"- **Pack:** `linguistic_core@{lc.version}` (`9,435` predicates, `5,932/6,024` FrameNet role maps, `138` state relations, `33` cross-linked states)",
        f"- **Pipeline:** `MultiEventExtractor` (`{decomposer.model}` Stage 1 + OpenRouter Jev `~typesafe/jev-latest` Stages 2–3) + `LinguisticCoreV2.roll_up(max_target_fanout=100)`",
        f"- **Scale & Cost:** `{len(unique_texts)}` unique multi-sentence passages extracted independently in `{wall_s}s` wall time, **`${total_cost:.5f}` total** (`Stage 1 LLM: ${total_decomp_cost:.5f}`, `Jev Stages 2+3: ${total_jev_cost:.5f}`)",
        f"- **Upstream coreference note:** `{pronouns} / {entity_refs}` (`{100.0 * pronouns / max(1, entity_refs):.1f}%`) extracted entity arguments were bare unresolved pronouns (`it`, `she`, `he`, `they`).",
        "",
        "## Scoreboard",
        "",
        "| Slice | Metric | Score |",
        "| --- | --- | --- |",
        f"| **1. Prior-sentence context idioms** | Correct sense selected (5 contrasting pairs) | **`{idiom_hits} / {len(IDIOM_CASES)}`** |",
        f"| **2. Multi-sentence nested events** | Structural `relation_assertion` link (`e_outer -> e_inner`) | **`{nested_link_hits} / {len(NESTED_CASES)}`** |",
        f"| **2. Multi-sentence nested events** | Outer + embedded scope (`polarity` + `modality`/`aspect`) | **`{nested_scope_hits} / {len(NESTED_CASES)}`** |",
        f"| **3. Persistent states & verb cross-links** | Target states found directly or via `related_predicate_ids` | **`{state_hits} / {state_total}`** |",
        f"| **4. Independent cross-passage matching** | Accuracy on 4 paraphrases + 4 hard negatives | **`{pair_hits} / {len(PAIR_CASES)}`** (F1=`{f1:.3f}`, P=`{prec:.3f}`, R=`{rec:.3f}`) |",
        "",
        "## Slice 1 — Prior-Sentence Idiom Disambiguation",
        "",
        "| Case | Kind | Target Span | Observed ID | Result | Diagnostic |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| `{r['id']}` | `{r['kind']}` | `{r['span']}` | `{r['observed']}` | {'PASS' if r['ok'] else 'MISS'} | `{r['diag']}` |"
            for r in idiom_rows
        ],
        "",
        "## Slice 2 — Multi-Sentence Nested Events & Scope",
        "",
        "| Case | Outer Event | Outer Scope | Inner Event | Inner Scope | Nested Link | Scope Match |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *[
            f"| `{r['id']}` | `{r['outer_id']}` | `{r['outer_scope']}` | `{r['inner_id']}` | `{r['inner_scope']}` | {'PASS' if r['linked'] else 'MISS'} | {'PASS' if r['scope_ok'] else 'MISS'} |"
            for r in nested_rows
        ],
        "",
        "## Slice 3 — Persistent States & Cross-Links",
        "",
        "| Passage | Expected State | Result | Matched Via |",
        "| --- | --- | --- | --- |",
        *[
            f"| `{r['id']}` | `{r['expected_state']}` | {'PASS' if r['ok'] else 'MISS'} | `{r['via']}` |"
            for r in state_rows
        ],
        "",
        "## Slice 4 — Independent Cross-Passage Paraphrase Matching",
        "",
        "| Pair | Expected | Observed | Result | Reason | Pred A vs. Pred B |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| `{r['id']}` | `{'MATCH' if r['should_match'] else 'NO_MATCH'}` | `{'MATCH' if r['matched'] else 'NO_MATCH'}` | {'PASS' if r['ok'] else 'FAIL'} | `{r['why']}` | `{r['pred_a']}` vs `{r['pred_b']}` |"
            for r in pair_rows
        ],
        "",
        "Raw JSON artifact: `evaluation/milestone_c_poc/summary.json`.",
    ]
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(
        f"\nOVERALL ({len(unique_texts)} passages, {wall_s}s, ${total_cost:.5f}): "
        f"idioms={idiom_hits}/{len(IDIOM_CASES)} | nested_links={nested_link_hits}/{len(NESTED_CASES)} | "
        f"nested_scope={nested_scope_hits}/{len(NESTED_CASES)} | states={state_hits}/{state_total} | "
        f"pairs={pair_hits}/{len(PAIR_CASES)} (F1={f1:.3f}) | pronouns={pronouns}/{entity_refs}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
