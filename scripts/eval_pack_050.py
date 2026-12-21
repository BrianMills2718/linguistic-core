"""Live end-to-end verification of `linguistic_core@0.5.0` + `JevSumoRouter.from_pack()`.

Tests four capabilities over the self-contained 0.5.0 pack (9,435 predicates + 138 state relations):
1. Bundled Call-1 Jev scope (`polarity`, `modality`, `aspect`) on 6 flagship contrast sentences.
2. Contextualized idiom disambiguation (`route(sentence, *, target=...)`) on contrasting contexts.
3. Multi-event reification / nesting (`called off` + `the merger`; `announced` + `the acquisition`).
4. Expanded 138 persistent state relations (Wikidata + newly added Merge.kif factual states).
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
from linguistic_core.v2_query import LinguisticCoreV2

SCOPE_CASES = (
    ("SC01", "Acme acquired Beta.", ("affirmed", "actual", "completed")),
    ("SC02", "Acme did not acquire Beta.", ("negated", "actual", "completed")),
    ("SC03", "Acme agreed to acquire Beta.", ("affirmed", "agreed", "prospective")),
    ("SC04", "Acme was acquiring Beta.", ("affirmed", "actual", "ongoing")),
    ("SC05", "Acme may acquire Beta.", ("affirmed", "possible", "prospective")),
    ("SC06", "Acme planned to acquire Beta.", ("affirmed", "planned", "prospective")),
)

CONTEXT_IDIOM_CASES = (
    (
        "CI01",
        "After Q3 budget cuts, Acme gave Jane the ax on Friday.",
        "gave Jane the ax",
        ("fire.02", "dismiss.01", "terminate.01", "oust.01", "axe.01"),
    ),
    (
        "CI02",
        "Before heading into the woods to chop firewood, Acme gave Jane the ax and a rope.",
        "gave Jane the ax",
        ("give.01", "hand.01", "provide.01", "pass.05", "supply.01"),
    ),
    (
        "CI03",
        "Following the reorganization, Acme let Jane go after six years with the firm.",
        "let Jane go",
        ("fire.02", "dismiss.01", "terminate.01", "terminate.02", "oust.01"),
    ),
    (
        "CI04",
        "Under antitrust pressure, Acme called off the merger with Beta.",
        "called off",
        ("cancel.01", "abort.01", "terminate.01", "end.01", "stop.01", "suspend.01"),
    ),
    (
        "CI05",
        "Under antitrust pressure, Acme called off the merger with Beta.",
        "the merger",
        ("merge.01", "combine.01", "amalgamate.01", "unite.01"),
    ),
    (
        "CI06",
        "In a press release today, Acme announced the acquisition of Beta.",
        "announced",
        ("announce.01", "declare.01", "state.01", "report.01", "proclaim.01"),
    ),
    (
        "CI07",
        "In a press release today, Acme announced the acquisition of Beta.",
        "the acquisition",
        ("acquire.01", "buy.01", "purchase.01", "obtain.01"),
    ),
)

STATE_138_CASES = (
    ("ST01", "Alice works for Acme.", ("lc.state:employer",)),
    ("ST02", "Acme is headquartered in Austin.", ("lc.state:headquarters_location",)),
    ("ST03", "Alice is married to Bob.", ("lc.state:spouse", "lc.state:wife", "lc.state:husband")),
    ("ST04", "The wooden crate contains fresh apples.", ("lc.state:contains", "lc.state:has_part")),
    ("ST05", "Alice wears a blue wool coat.", ("lc.state:wears",)),
    ("ST06", "Alice lives in Seattle.", ("lc.state:inhabits", "lc.state:home", "lc.state:located_in_administrative_entity", "lc.state:stays")),
    ("ST07", "The steel bridge weighs 500 tons.", ("lc.state:weight", "lc.state:measure")),
    ("ST08", "Alice believes that the deal will close.", ("lc.state:believes", "lc.state:expects", "lc.state:considers")),
)


def main() -> int:
    pack_dir = _REPO_ROOT / "ontology_packs" / "linguistic_core" / "0.5.0"
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, _REPO_ROOT / "data" / "sumo_plus.db")

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=12) as pool:
        f_scope = [pool.submit(router.route, sent) for _, sent, _ in SCOPE_CASES]
        f_ctx = [pool.submit(router.route, ctx, target=tgt) for _, ctx, tgt, _ in CONTEXT_IDIOM_CASES]
        f_st = [pool.submit(router.route, sent) for _, sent, _ in STATE_138_CASES]
        r_scope = [f.result() for f in f_scope]
        r_ctx = [f.result() for f in f_ctx]
        r_st = [f.result() for f in f_st]
    wall = time.perf_counter() - t0

    scope_ok = 0
    scope_rows = []
    print("=== 1. Bundled Call-1 Jev Scope (polarity, modality, aspect) ===")
    for (cid, sent, exp), res in zip(SCOPE_CASES, r_scope):
        obs = (res.scope.polarity, res.scope.modality, res.scope.aspect)
        ok = obs == exp
        scope_ok += int(ok)
        scope_rows.append({"id": cid, "sentence": sent, "expected": list(exp), "observed": list(obs), "ok": ok, "selected_id": res.selected_id, "cost_usd": res.cost_usd})
        print(f"  [{'OK  ' if ok else 'DIFF'}] {cid} {sent!r} -> {obs} (exp={exp}) | pred={res.selected_id}")

    ctx_ok = 0
    ctx_rows = []
    print("\n=== 2. Contextualized Idioms & Multi-Event Reification (target + context) ===")
    for (cid, ctx, tgt, exp), res in zip(CONTEXT_IDIOM_CASES, r_ctx):
        top3 = [k for k, _ in sorted(res.selected_probs.items(), key=lambda kv: -kv[1])[:3]]
        ok = res.selected_id in set(exp)
        ctx_ok += int(ok)
        ctx_rows.append({"id": cid, "context": ctx, "target": tgt, "expected": list(exp), "selected_id": res.selected_id, "top3": top3, "ok": ok, "scope": res.scope.model_dump(), "cost_usd": res.cost_usd})
        print(f"  [{'OK  ' if ok else 'MISS'}] {cid} target={tgt!r} -> {res.selected_id} (top3={top3}) | scope=({res.scope.polarity},{res.scope.modality},{res.scope.aspect})")

    st_ok = 0
    st_rows = []
    print("\n=== 3. Expanded 138 Persistent State Relations (35 Wikidata + 103 Merge.kif) ===")
    for (cid, sent, exp), res in zip(STATE_138_CASES, r_st):
        top3 = [k for k, _ in sorted(res.selected_probs.items(), key=lambda kv: -kv[1])[:3]]
        ok = res.selected_id in set(exp)
        st_ok += int(ok)
        st_rows.append({"id": cid, "sentence": sent, "expected": list(exp), "top_kind": res.top_kind, "selected_id": res.selected_id, "top3": top3, "ok": ok, "cost_usd": res.cost_usd})
        print(f"  [{'OK  ' if ok else 'MISS'}] {cid} {sent!r} -> [{res.top_kind}] {res.selected_id} (top3={top3})")

    total_cost = sum(r.cost_usd for r in (*r_scope, *r_ctx, *r_st))
    out_dir = _REPO_ROOT / "evaluation" / "pack_050_verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "pack_version": lc.version,
        "predicates": len(lc.predicates),
        "state_relations": len(lc.state_relations),
        "wall_s": round(wall, 2),
        "total_cost_usd": round(total_cost, 6),
        "scope_accuracy": f"{scope_ok}/{len(SCOPE_CASES)}",
        "context_and_reification_top1": f"{ctx_ok}/{len(CONTEXT_IDIOM_CASES)}",
        "state_138_top1": f"{st_ok}/{len(STATE_138_CASES)}",
        "scope_cases": scope_rows,
        "context_idiom_cases": ctx_rows,
        "state_cases": st_rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"\nSUMMARY (wall={wall:.2f}s, cost=${total_cost:.5f}): "
        f"scope={scope_ok}/{len(SCOPE_CASES)} | context+reification={ctx_ok}/{len(CONTEXT_IDIOM_CASES)} | state_138={st_ok}/{len(STATE_138_CASES)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
