"""Jev-only top-down semantic router over unmodified SUMO Merge.kif and LinguisticCoreV2.

Routes sentences from SUMO's top-level `Entity` split (`Process` vs `Relation` vs
`Attribute`) down unmodified `SUMO Merge.kif` subclasses using TypeSafe AI's Jev
decision model on OpenRouter (`POST https://openrouter.ai/api/v1/decisions`,
`~typesafe/jev-latest`), then selects the exact PropBank roleset or persistent
state relation from the winning SUMO leaves.
"""

from __future__ import annotations

import collections
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field

from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/decisions"
DEFAULT_JEV_MODEL = "~typesafe/jev-latest"

_TOP_KIND_CRITERIA: dict[str, str] = {
    "Process": "An event, action, transaction, change, or occurrence happening in time (including nominalized events like 'Acme's acquisition of Beta').",
    "Relation": "A persistent state, standing attribute, or ongoing structural relationship (e.g., works for, headquartered in, owned by, citizen of, CEO of, born in).",
    "Attribute": "A static quality, property, quantity, or adjectival description of an entity.",
}

_POLARITY_CRITERIA: dict[str, str] = {
    "affirmed": (
        "The target action, event, or state itself actually occurred or holds as described — "
        "including when the target verb's own meaning is stopping, cancelling, denying, or refusing "
        "(e.g., in 'Acme called off the merger', the target 'called off' is affirmed because the "
        "cancellation happened; in 'Acme denied acquiring Beta', the target 'denied' is affirmed)."
    ),
    "negated": (
        "The target action, event, or state itself is negated or stated NOT to have occurred / NOT to hold "
        "(e.g., 'did not acquire', 'never called off', 'failed to acquire', or an embedded event cancelled "
        "or denied by an outer verb, such as 'the merger' inside 'Acme called off the merger')."
    ),
}

_MODALITY_CRITERIA: dict[str, str] = {
    "actual": "Stated as an actual event, completed action, or factual state.",
    "agreed": "Committed or agreed to happen (e.g., 'agreed to acquire', 'signed an agreement to').",
    "planned": "Intended, planned, proposed, offered, or in talks/negotiation (e.g., 'plans to', 'offered to', 'in talks to', 'considered').",
    "possible": "Uncertain or epistemic possibility (e.g., 'may acquire', 'might', 'could').",
    "attempted": "Tried or attempted without confirmed completion (e.g., 'attempted to', 'failed to').",
    "required": "Obligated, mandated, or required to happen (e.g., 'must', 'required to').",
}

_ASPECT_CRITERIA: dict[str, str] = {
    "completed": "Completed or culminated event (e.g., 'acquired', 'has acquired', 'bought', 'fired').",
    "ongoing": "In progress, progressive, or started without culmination (e.g., 'was acquiring', 'began acquiring', 'is in talks').",
    "prospective": "Future, planned, agreed, or not yet occurred (e.g., 'will acquire', 'agreed to acquire', 'may acquire', 'planned merger').",
}

# SUMO Merge.kif nodes with 0 subclasses and purely structural meaning
_SKIP_EMPTY_PROCESS_BRANCHES = frozenset({"SingleAgentProcess"})


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class JevChoiceResultV1(_Strict):
    choice: str
    probabilities: dict[str, float]
    confidence: float = 0.0
    cost_usd: float = 0.0
    model: str = ""
    latency_s: float = 0.0


class PredicateSumoMappingV1(_Strict):
    propbank_id: str
    predicate_id: str
    top_kind: Literal["Process", "Attribute"] = "Process"
    sumo_classes: tuple[str, ...]
    paths: tuple[str, ...] = ()
    native_sumo_classes: tuple[str, ...] = ()
    cost_usd: float = 0.0


class SumoBeamLeafV1(_Strict):
    sumo_class: str
    score: float
    path: tuple[str, ...]


class ScopeJudgmentV1(_Strict):
    polarity: Literal["affirmed", "negated"] = "affirmed"
    modality: Literal["actual", "agreed", "planned", "possible", "attempted", "required"] = "actual"
    aspect: Literal["completed", "ongoing", "prospective"] = "completed"
    polarity_prob: float = 1.0
    modality_prob: float = 1.0
    aspect_prob: float = 1.0


class SumoRouteResultV1(_Strict):
    sentence: str
    target: str = ""
    top_kind: str
    top_kind_probs: dict[str, float]
    scope: ScopeJudgmentV1 = Field(default_factory=ScopeJudgmentV1)
    winning_sumo_leaves: tuple[SumoBeamLeafV1, ...]
    candidate_ids: tuple[str, ...]
    selected_id: str
    selected_probs: dict[str, float]
    confidence: float
    jev_calls: int
    latency_s: float
    cost_usd: float


def load_openrouter_api_key() -> str:
    """Resolve OPENROUTER_API_KEY from environment or ~/.secrets/api_keys.env."""

    env_val = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if env_val:
        return env_val
    secrets_path = Path.home() / ".secrets" / "api_keys.env"
    if secrets_path.is_file():
        for line in secrets_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("OPENROUTER_API_KEY="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    raise RuntimeError("OPENROUTER_API_KEY not found in environment or ~/.secrets/api_keys.env")


class OpenRouterJevClient:
    """Minimal client for OpenRouter's Jev `/api/v1/decisions` endpoint.

    Uses a pooled keep-alive `httpx.Client` when `httpx` is available (much faster
    under concurrent beam walks) and falls back to stdlib `urllib.request`.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_JEV_MODEL,
        timeout_s: float = 25.0,
        max_retries: int = 3,
        decide_fn: Callable[[str, str, dict[str, str]], JevChoiceResultV1] | None = None,
    ) -> None:
        self.model = model
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self._decide_fn = decide_fn
        self._api_key = api_key if decide_fn is not None else (api_key or load_openrouter_api_key())
        self._http_client: Any = None
        if decide_fn is None:
            try:
                import httpx  # type: ignore[import-not-found]

                self._http_client = httpx.Client(
                    timeout=timeout_s,
                    limits=httpx.Limits(max_connections=160, max_keepalive_connections=80),
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                )
            except ImportError:
                self._http_client = None

    def close(self) -> None:
        """Close the underlying pooled HTTP client, if initialized."""
        if self._http_client is not None:
            self._http_client.close()
            self._http_client = None

    def __enter__(self) -> "OpenRouterJevClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def choose_many(
        self,
        *,
        state: str,
        questions: dict[str, tuple[str, dict[str, str]]],
    ) -> tuple[dict[str, JevChoiceResultV1], float, float]:
        """Evaluate multiple Jev `choice` questions in parallel in ONE single API call.

        `questions` maps `question_name -> (instructions, criteria_dict)`.
        Returns `(results_by_name, total_cost_usd, latency_s)`.
        """

        if not questions:
            raise ValueError("choose_many requires at least one question")
        for qname, (_instr, crit) in questions.items():
            if not crit:
                raise ValueError(f"Jev choice '{qname}' requires at least one criterion")
            if len(crit) > 255:
                raise ValueError(f"Jev choice '{qname}' exceeds 255 options ({len(crit)})")

        if self._decide_fn is not None:
            out: dict[str, JevChoiceResultV1] = {}
            total_c = 0.0
            for qname, (instr, crit) in questions.items():
                r = self._decide_fn(state, instr, crit)
                out[qname] = r
                total_c += r.cost_usd
            return out, total_c, 0.0

        payload = {
            "model": self.model,
            "state": state,
            "questions": {
                qname: {
                    "type": "choice",
                    "instructions": instr,
                    "criteria": crit,
                }
                for qname, (instr, crit) in questions.items()
            },
        }
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                if self._http_client is not None:
                    resp = self._http_client.post(OPENROUTER_DECISIONS_URL, json=payload)
                    if resp.status_code >= 400:
                        if resp.status_code < 500 and resp.status_code != 429:
                            raise RuntimeError(
                                f"JEV_HTTP_ERROR status={resp.status_code} body={resp.text[:400]}"
                            )
                        raise RuntimeError(
                            f"JEV_TRANSIENT_HTTP status={resp.status_code} body={resp.text[:200]}"
                        )
                    body: dict[str, Any] = resp.json()
                else:
                    data = json.dumps(payload).encode("utf-8")
                    headers = {
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    }
                    req = urllib.request.Request(
                        OPENROUTER_DECISIONS_URL, data=data, headers=headers, method="POST"
                    )
                    with urllib.request.urlopen(req, timeout=self.timeout_s) as uresp:
                        body = json.loads(uresp.read().decode("utf-8"))
                latency_s = round(time.perf_counter() - t0, 4)
                usage = body.get("usage") or {}
                total_cost = float(usage.get("cost") or 0.0)
                model_name = str(body.get("model") or self.model)
                answers = body.get("answers") or {}
                out = {}
                for qname in questions:
                    ans = answers[qname]
                    probs = {str(k): float(v) for k, v in (ans.get("probabilities") or {}).items()}
                    out[qname] = JevChoiceResultV1(
                        choice=str(ans["choice"]),
                        probabilities=probs,
                        confidence=float(ans.get("confidence") or 0.0),
                        cost_usd=0.0,
                        model=model_name,
                        latency_s=latency_s,
                    )
                return out, total_cost, latency_s
            except Exception as exc:
                last_err = exc
                if isinstance(exc, RuntimeError) and str(exc).startswith("JEV_HTTP_ERROR"):
                    raise
                if isinstance(exc, urllib.error.HTTPError) and exc.code < 500 and exc.code != 429:
                    detail = exc.read().decode("utf-8", errors="replace")[:400]
                    raise RuntimeError(f"JEV_HTTP_ERROR status={exc.code} body={detail}") from exc
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"JEV_REQUEST_FAILED after retries: {last_err}") from last_err

    def choose(
        self,
        *,
        state: str,
        instructions: str,
        criteria: dict[str, str],
    ) -> JevChoiceResultV1:
        """Run one Jev `choice` question over `criteria` (up to 255 discrete options)."""

        results, total_cost, latency_s = self.choose_many(
            state=state, questions={"pick": (instructions, criteria)}
        )
        res = results["pick"]
        return res.model_copy(update={"cost_usd": total_cost, "latency_s": latency_s})


class SumoMergeHierarchy:
    """Read-only view of unmodified SUMO `Merge.kif` class hierarchy from `sumo_plus.db`."""

    def __init__(
        self,
        *,
        children: dict[str, tuple[str, ...]],
        parents: dict[str, tuple[str, ...]],
        descriptions: dict[str, str],
    ) -> None:
        self.children = children
        self.parents = parents
        self.descriptions = descriptions
        self.process_nodes: frozenset[str] = self._collect_descendants("Process")
        self.attribute_nodes: frozenset[str] = self._collect_descendants("Attribute")

    @classmethod
    def load(cls, sumo_path: Path) -> "SumoMergeHierarchy":
        if sumo_path.suffix.lower() == ".json":
            data = json.loads(sumo_path.read_text(encoding="utf-8"))
            return cls(
                children={str(k): tuple(str(x) for x in v) for k, v in (data.get("children") or {}).items()},
                parents={str(k): tuple(str(x) for x in v) for k, v in (data.get("parents") or {}).items()},
                descriptions={str(k): str(v) for k, v in (data.get("descriptions") or {}).items()},
            )
        conn = sqlite3.connect(sumo_path)
        try:
            cur = conn.cursor()
            ch_map: dict[str, set[str]] = collections.defaultdict(set)
            pa_map: dict[str, set[str]] = collections.defaultdict(set)
            for child, parent in cur.execute(
                "SELECT child, parent FROM type_hierarchy WHERE source='sumo:Merge.kif'"
            ).fetchall():
                ch_map[str(parent)].add(str(child))
                pa_map[str(child)].add(str(parent))
            descs: dict[str, str] = {}
            for tid, desc in cur.execute("SELECT id, description FROM types").fetchall():
                cleaned = " ".join(str(desc or "").replace("&%", "").split())
                descs[str(tid)] = cleaned[:220]
        finally:
            conn.close()
        return cls(
            children={k: tuple(sorted(v)) for k, v in ch_map.items()},
            parents={k: tuple(sorted(v)) for k, v in pa_map.items()},
            descriptions=descs,
        )

    def _collect_descendants(self, root: str) -> frozenset[str]:
        visited: set[str] = {root}
        q: collections.deque[str] = collections.deque([root])
        while q:
            u = q.popleft()
            for v in self.children.get(u, ()):
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        return frozenset(visited)

    def descendants(self, node: str) -> frozenset[str]:
        return self._collect_descendants(node)

    def ancestors(self, node: str) -> frozenset[str]:
        visited: set[str] = {node}
        q: collections.deque[str] = collections.deque([node])
        while q:
            u = q.popleft()
            for p in self.parents.get(u, ()):
                if p not in visited:
                    visited.add(p)
                    q.append(p)
        return frozenset(visited)

    def child_options(self, node: str) -> tuple[str, ...]:
        return tuple(c for c in self.children.get(node, ()) if c not in _SKIP_EMPTY_PROCESS_BRANCHES)

    def describe(self, node: str) -> str:
        return self.descriptions.get(node) or node


def format_predicate_card(pred: PredicateRecordV2) -> str:
    """Compact semantic description of a PropBank roleset for Jev criteria or state."""

    roles = "; ".join(f"{r.arg_position}={r.description}" for r in pred.roles[:4] if r.description)
    frames = ", ".join(l.target_id.replace("_", " ") for l in pred.verified_framenet_links()[:2])
    parts = [f"{pred.lemma}: {pred.name}"]
    if frames:
        parts.append(f"FrameNet={frames}")
    if roles:
        parts.append(f"roles({roles})")
    return " | ".join(parts)[:240]


def map_predicate_to_sumo(
    pred: PredicateRecordV2,
    hierarchy: SumoMergeHierarchy,
    client: OpenRouterJevClient,
    *,
    beam_width: int = 2,
    min_branch_prob: float = 0.15,
    relative_threshold: float = 0.35,
    max_depth: int = 4,
    max_classes: int = 3,
) -> PredicateSumoMappingV1:
    """Classify one PropBank roleset into 1-3 multi-label SUMO Merge.kif classes via Jev.

    Predicates with a verb (`:v`) alias route under `Process`. Non-verbal predicates
    first run a quick Jev `Process` vs `Attribute` check so nominalized events stay in
    `Process` while static/adjectival qualities route cleanly into `Attribute`.
    """

    native_merge = tuple(
        sorted(
            {
                l.target_id
                for l in pred.sumo_links()
                if l.target_id in hierarchy.process_nodes or l.target_id in hierarchy.attribute_nodes
            }
        )
    )
    state = (
        f"PropBank action/predicate: {pred.propbank_id}\n"
        f"Lemma: {pred.lemma}\n"
        f"Meaning: {pred.name}\n"
        f"Aliases: {', '.join(pred.aliases[:6])}\n"
        f"Roles: {'; '.join(f'{r.arg_position}={r.description}' for r in pred.roles[:5])}\n"
        f"FrameNet frames: {', '.join(l.target_id for l in pred.verified_framenet_links()[:3])}"
    )

    total_cost = 0.0
    has_verb_alias = any(a.endswith(":v") for a in pred.aliases)
    top_kind: Literal["Process", "Attribute"] = "Process"
    if not has_verb_alias:
        kind_res = client.choose(
            state=state,
            instructions=(
                "Is this non-verbal PropBank roleset an event/action (Process, e.g., 'lawsuit', 'acquisition', 'murder') "
                "or a static quality/property/state (Attribute, e.g., 'red', 'able', 'consisting of a quantity of 1500')?"
            ),
            criteria={
                "Process": _TOP_KIND_CRITERIA["Process"],
                "Attribute": _TOP_KIND_CRITERIA["Attribute"],
            },
        )
        total_cost += kind_res.cost_usd
        top_kind = "Attribute" if kind_res.choice == "Attribute" else "Process"

    root_node = top_kind
    allowed_set = hierarchy.attribute_nodes if top_kind == "Attribute" else hierarchy.process_nodes
    fallback_node = "InternalAttribute" if top_kind == "Attribute" else "IntentionalProcess"

    frontier: list[tuple[str, float, tuple[str, ...]]] = [(root_node, 1.0, (root_node,))]
    leaves: list[tuple[str, float, tuple[str, ...]]] = []

    for _depth in range(max_depth):
        next_frontier: list[tuple[str, float, tuple[str, ...]]] = []
        expandable: list[tuple[str, float, tuple[str, ...], tuple[str, ...]]] = []
        for node, score, path in frontier:
            opts = hierarchy.child_options(node)
            if not opts:
                leaves.append((node, score, path))
            else:
                expandable.append((node, score, path, opts))
        if not expandable:
            frontier = []
            break

        def _step(
            item: tuple[str, float, tuple[str, ...], tuple[str, ...]],
        ) -> tuple[tuple[str, float, tuple[str, ...]], JevChoiceResultV1]:
            node, _score, _path, opts = item
            criteria = {o: hierarchy.describe(o) for o in opts}
            res = client.choose(
                state=state,
                instructions=(
                    f"Which SUMO Merge.kif subclass of {node} best categorizes this PropBank predicate? "
                    "Consider business, organizational, legal, and everyday meanings."
                ),
                criteria=criteria,
            )
            return (node, _score, _path), res

        if len(expandable) == 1:
            step_results = [_step(expandable[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(expandable))) as pool:
                step_results = list(pool.map(_step, expandable))

        for (node, score, path), res in step_results:
            total_cost += res.cost_usd
            ranked = sorted(res.probabilities.items(), key=lambda kv: -kv[1])
            if not ranked:
                leaves.append((node, score, path))
                continue
            top_p = ranked[0][1]
            chosen = [
                (k, p)
                for k, p in ranked[:beam_width]
                if p >= max(min_branch_prob, top_p * relative_threshold)
            ]
            if not chosen:
                chosen = [ranked[0]]
            for child, p in chosen:
                next_frontier.append((child, round(score * p, 4), (*path, f"{child}({p:.2f})")))
        frontier = next_frontier
        if not frontier:
            break

    leaves.extend(frontier)
    leaves.sort(key=lambda item: -item[1])

    # Combine Jev-discovered SUMO classes (top `max_classes`) with native Merge.kif links
    ordered_classes: list[str] = []
    ordered_paths: list[str] = []
    for node, _score, path in leaves:
        if node != root_node and node not in ordered_classes:
            ordered_classes.append(node)
            ordered_paths.append(" -> ".join(path))
        if len(ordered_classes) >= max_classes:
            break
    for nat in native_merge:
        if nat in allowed_set and nat != root_node and nat not in ordered_classes:
            ordered_classes.append(nat)

    return PredicateSumoMappingV1(
        propbank_id=pred.propbank_id,
        predicate_id=pred.predicate_id,
        top_kind=top_kind,
        sumo_classes=tuple(ordered_classes) or (fallback_node,),
        paths=tuple(ordered_paths),
        native_sumo_classes=native_merge,
        cost_usd=round(total_cost, 6),
    )


class JevSumoRouter:
    """Top-down Jev decision router over SUMO Merge.kif + multi-label 0.5.0 predicates."""

    def __init__(
        self,
        *,
        lc: LinguisticCoreV2,
        hierarchy: SumoMergeHierarchy,
        mappings: tuple[PredicateSumoMappingV1, ...],
        client: OpenRouterJevClient,
    ) -> None:
        self.lc = lc
        self.hierarchy = hierarchy
        self.client = client
        self.mappings = mappings

        # Direct index: sumo_class -> sorted propbank_ids attached directly to that class
        direct: dict[str, set[str]] = collections.defaultdict(set)
        for m in mappings:
            for cls_name in m.sumo_classes:
                direct[cls_name].add(m.propbank_id)
        self._direct_by_sumo: dict[str, frozenset[str]] = {
            k: frozenset(v) for k, v in direct.items()
        }

        # Subtree index: sumo_class -> all propbank_ids reachable at or below sumo_class
        self._subtree_preds: dict[str, frozenset[str]] = {}
        for node in hierarchy.process_nodes | hierarchy.attribute_nodes:
            desc = hierarchy.descendants(node)
            preds_in_sub: set[str] = set()
            for d in desc:
                preds_in_sub.update(direct.get(d, ()))
            if preds_in_sub:
                self._subtree_preds[node] = frozenset(preds_in_sub)

    @classmethod
    def from_pack(
        cls,
        lc: LinguisticCoreV2,
        sumo_db_path: Path | None = None,
        *,
        client: OpenRouterJevClient | None = None,
    ) -> "JevSumoRouter":
        """Build a router directly from a pack containing `jev_sumo_classified` / `linguist_native` SUMO links."""

        if sumo_db_path is None:
            from linguistic_core.packaged_assets import installed_sumo_hierarchy_path

            sumo_db_path = installed_sumo_hierarchy_path()
        hierarchy = SumoMergeHierarchy.load(sumo_db_path)
        valid_nodes = hierarchy.process_nodes | hierarchy.attribute_nodes
        mappings: list[PredicateSumoMappingV1] = []
        for pred in lc.predicates:
            sumo_classes: list[str] = []
            native_classes: list[str] = []
            top_kind: Literal["Process", "Attribute"] = "Process"
            for link in pred.sumo_links():
                if link.target_id in valid_nodes and link.target_id not in ("Process", "Attribute"):
                    if link.target_id not in sumo_classes:
                        sumo_classes.append(link.target_id)
                    if link.provenance == "linguist_native" and link.target_id not in native_classes:
                        native_classes.append(link.target_id)
                    if link.provenance == "jev_sumo_classified" and link.target_id in hierarchy.attribute_nodes:
                        top_kind = "Attribute"
            if sumo_classes:
                mappings.append(
                    PredicateSumoMappingV1(
                        propbank_id=pred.propbank_id,
                        predicate_id=pred.predicate_id,
                        top_kind=top_kind,
                        sumo_classes=tuple(sumo_classes),
                        native_sumo_classes=tuple(native_classes),
                    )
                )
        return cls(
            lc=lc,
            hierarchy=hierarchy,
            mappings=tuple(mappings),
            client=client or OpenRouterJevClient(),
        )

    def subtree_predicates(self, sumo_class: str) -> frozenset[str]:
        return self._subtree_preds.get(sumo_class, frozenset())

    def _narrow_large_pool(
        self,
        *,
        state_text: str,
        candidate_ids: list[str],
        focus_phrase: str = "the main action in this sentence",
        max_direct: int = 150,
    ) -> tuple[list[str], int, float]:
        """Zero-truncation narrowing for dense SUMO leaves (> max_direct candidates).

        Stage A: If FrameNet frames partition the pool cleanly (<= 240 unique frames),
        run 1 Jev choice over the verified FrameNet frames in this pool and keep the
        top-4 frames (plus unframed predicates if small, or chunked).
        Stage B: If still > max_direct, run parallel chunked Jev choice (<= max_direct
        per chunk) and keep top-12 finalists per chunk so every predicate is evaluated.
        """

        calls = 0
        cost = 0.0
        pool = list(candidate_ids)

        # Stage A: FrameNet sub-tier inside dense SUMO leaf
        if len(pool) > max_direct:
            by_frame: dict[str, list[str]] = collections.defaultdict(list)
            unframed: list[str] = []
            for cid in pool:
                pred = self.lc.get_predicate(cid)
                vlinks = pred.verified_framenet_links() if pred is not None else ()
                if vlinks:
                    for lk in vlinks[:2]:
                        by_frame[lk.target_id].append(cid)
                else:
                    unframed.append(cid)
            if 2 <= len(by_frame) <= 240:
                frame_criteria = {
                    fn: f"FrameNet frame {fn.replace('_', ' ')}: examples {', '.join(pids[:4])}"[:220]
                    for fn, pids in sorted(by_frame.items())
                }
                if unframed:
                    frame_criteria["__UNFRAMED__"] = (
                        f"Other actions without a FrameNet frame ({len(unframed)} predicates)"
                    )
                fn_res = self.client.choose(
                    state=state_text,
                    instructions=(
                        f"Which FrameNet semantic frame best matches {focus_phrase}? "
                        "Classify ONLY that target mention itself, not an outer governing verb."
                    ),
                    criteria=frame_criteria,
                )
                calls += 1
                cost += fn_res.cost_usd
                ranked_fn = sorted(fn_res.probabilities.items(), key=lambda kv: -kv[1])
                top_fn = [
                    k for k, p in ranked_fn[:5] if p >= max(0.05, ranked_fn[0][1] * 0.2)
                ] or [ranked_fn[0][0]]
                narrowed: list[str] = []
                seen_n: set[str] = set()
                for fn in top_fn:
                    src_list = unframed if fn == "__UNFRAMED__" else by_frame.get(fn, [])
                    for cid in src_list:
                        if cid not in seen_n:
                            seen_n.add(cid)
                            narrowed.append(cid)
                if narrowed:
                    pool = narrowed

        # Stage B: Parallel chunked tournament (zero alphabetical truncation)
        while len(pool) > max_direct:
            chunks = [pool[i : i + max_direct] for i in range(0, len(pool), max_direct)]

            def _score_chunk(chunk: list[str]) -> JevChoiceResultV1:
                crit = self._build_final_criteria(chunk)
                return self.client.choose(
                    state=state_text,
                    instructions=(
                        f"Select the closest canonical PropBank predicate (or state relation) for {focus_phrase}. "
                        "Classify ONLY that target mention itself, not an outer governing verb."
                    ),
                    criteria=crit,
                )

            with ThreadPoolExecutor(max_workers=min(6, len(chunks))) as ex:
                chunk_results = list(ex.map(_score_chunk, chunks))

            finalists: list[str] = []
            seen_f: set[str] = set()
            keep_per_chunk = max(4, max_direct // max(1, len(chunks)))
            for cres in chunk_results:
                calls += 1
                cost += cres.cost_usd
                ranked_c = sorted(cres.probabilities.items(), key=lambda kv: -kv[1])
                for cid, _p in ranked_c[:keep_per_chunk]:
                    if cid not in seen_f:
                        seen_f.add(cid)
                        finalists.append(cid)
            if len(finalists) >= len(pool):
                pool = finalists[:max_direct]
                break
            pool = finalists

        return pool, calls, cost

    def _build_final_criteria(self, candidate_ids: list[str]) -> dict[str, str]:
        final_criteria: dict[str, str] = {}
        for cid in candidate_ids:
            pred = self.lc.get_predicate(cid)
            if pred is not None:
                final_criteria[cid] = format_predicate_card(pred)
            else:
                sr = self.lc.get_state_relation(cid)
                if sr is not None:
                    final_criteria[cid] = f"{sr.label}: {sr.description}"[:220]
        return final_criteria

    def route(
        self,
        sentence: str,
        *,
        target: str | None = None,
        context: str | None = None,
        beam_width: int = 2,
        depth1_beam_width: int = 3,
        min_branch_prob: float = 0.12,
        relative_threshold: float = 0.30,
        max_depth: int = 4,
        max_leaf_predicates: int = 25,
        min_leaf_fallback: int = 5,
        max_final_candidates: int = 150,
    ) -> SumoRouteResultV1:
        """Route a sentence (or explicit `target` mention inside `context`) top-down through SUMO Merge.kif.

        Call 1 bundles `top_kind` + `polarity` + `modality` + `aspect` in parallel in ONE Jev call.
        When `target` and `context` are both provided (e.g., `target='called off'`,
        `context='Acme called off the merger.'`), Jev uses the full context to disambiguate
        idioms while classifying specifically the `target` mention (supporting multi-event
        reification / objectification).
        """

        t0 = time.perf_counter()
        total_cost = 0.0
        jev_calls = 0
        if context is not None and target is not None:
            full_text = context
            target_span = target
            state_text = f"Context: {context}\nTarget mention to classify: {target}"
            focus_phrase = f"specifically the target mention '{target}' in this context"
        elif target is not None:
            full_text = sentence
            target_span = target
            state_text = f"Context: {sentence}\nTarget mention to classify: {target}"
            focus_phrase = f"specifically the target mention '{target}' in this context"
        elif context is not None:
            full_text = context
            target_span = sentence
            state_text = f"Context: {context}\nTarget mention to classify: {sentence}"
            focus_phrase = f"specifically the target mention '{sentence}' in this context"
        else:
            full_text = sentence
            target_span = ""
            state_text = f"Sentence: {sentence}"
            focus_phrase = "the main event, action, or claim in this sentence"

        # 1. Bundled Call 1: top_kind + polarity + modality + aspect in ONE Jev GPU pass
        call1_results, call1_cost, _ = self.client.choose_many(
            state=state_text,
            questions={
                "top_kind": (
                    f"Classify {focus_phrase} into its top-level SUMO category. "
                    "Use Process for events, actions, transactions, or nominalized events ('Acme's acquisition of Beta'). "
                    "Use Relation for persistent standing states ('works for', 'headquartered in', 'owned by', 'citizen of', 'CEO of', 'born in'). "
                    "Use Attribute for static qualities or adjectival properties.",
                    _TOP_KIND_CRITERIA,
                ),
                "polarity": (
                    f"Determine the polarity of {focus_phrase}: affirmed or negated?",
                    _POLARITY_CRITERIA,
                ),
                "modality": (
                    f"Determine the modality of {focus_phrase} (actual, agreed, planned, possible, attempted, or required).",
                    _MODALITY_CRITERIA,
                ),
                "aspect": (
                    f"Determine the aspect of {focus_phrase} (completed, ongoing, or prospective).",
                    _ASPECT_CRITERIA,
                ),
            },
        )
        jev_calls += 1
        total_cost += call1_cost
        top_res = call1_results["top_kind"]
        pol_res = call1_results["polarity"]
        mod_res = call1_results["modality"]
        asp_res = call1_results["aspect"]
        top_kind = top_res.choice
        scope = ScopeJudgmentV1(
            polarity=pol_res.choice if pol_res.choice in _POLARITY_CRITERIA else "affirmed",  # type: ignore[arg-type]
            modality=mod_res.choice if mod_res.choice in _MODALITY_CRITERIA else "actual",  # type: ignore[arg-type]
            aspect=asp_res.choice if asp_res.choice in _ASPECT_CRITERIA else "completed",  # type: ignore[arg-type]
            polarity_prob=round(pol_res.probabilities.get(pol_res.choice, 0.0), 4),
            modality_prob=round(mod_res.probabilities.get(mod_res.choice, 0.0), 4),
            aspect_prob=round(asp_res.probabilities.get(asp_res.choice, 0.0), 4),
        )

        # If Relation dominates cleanly, route directly over the state relations
        if top_kind == "Relation" and top_res.probabilities.get("Relation", 0.0) >= 0.55 and self.lc.state_relations:
            state_criteria = {
                sr.relation_id: f"{sr.label}: {sr.description} (e.g. {', '.join(sr.aliases[:3])})"[:220]
                for sr in self.lc.state_relations
            }
            if len(state_criteria) <= 250:
                final_res = self.client.choose(
                    state=state_text,
                    instructions=f"Select the exact persistent state relation expressed by {focus_phrase}.",
                    criteria=state_criteria,
                )
                jev_calls += 1
                total_cost += final_res.cost_usd
                final_ids = tuple(sorted(state_criteria))
            else:
                narrowed_states, extra_c, extra_usd = self._narrow_large_pool(
                    state_text=state_text,
                    candidate_ids=sorted(state_criteria),
                    focus_phrase=focus_phrase,
                    max_direct=max_final_candidates,
                )
                jev_calls += extra_c
                total_cost += extra_usd
                final_res = self.client.choose(
                    state=state_text,
                    instructions=f"Select the exact persistent state relation expressed by {focus_phrase}.",
                    criteria={k: state_criteria[k] for k in narrowed_states},
                )
                jev_calls += 1
                total_cost += final_res.cost_usd
                final_ids = tuple(narrowed_states)
            return SumoRouteResultV1(
                sentence=full_text,
                target=target_span,
                top_kind="Relation",
                top_kind_probs=top_res.probabilities,
                scope=scope,
                winning_sumo_leaves=(SumoBeamLeafV1(sumo_class="Relation", score=1.0, path=("Entity", "Relation")),),
                candidate_ids=final_ids,
                selected_id=final_res.choice,
                selected_probs=final_res.probabilities,
                confidence=final_res.confidence,
                jev_calls=jev_calls,
                latency_s=round(time.perf_counter() - t0, 4),
                cost_usd=round(total_cost, 6),
            )

        # 2. Walk down SUMO Merge.kif Process (or Attribute) hierarchy with parallelized beam search
        walk_root = (
            "Attribute"
            if top_kind == "Attribute" and self.subtree_predicates("Attribute")
            else "Process"
        )
        frontier: list[tuple[str, float, tuple[str, ...]]] = [(walk_root, 1.0, (walk_root,))]
        leaves: list[tuple[str, float, tuple[str, ...]]] = []

        for depth in range(max_depth):
            expandable: list[tuple[str, float, tuple[str, ...], tuple[str, ...]]] = []
            for node, score, path in frontier:
                sub_preds = self.subtree_predicates(node)
                populated_children = tuple(
                    c for c in self.hierarchy.child_options(node) if self.subtree_predicates(c)
                )
                if not populated_children or len(sub_preds) <= max_leaf_predicates:
                    leaves.append((node, score, path))
                else:
                    expandable.append((node, score, path, populated_children))
            if not expandable:
                frontier = []
                break

            def _walk_step(
                item: tuple[str, float, tuple[str, ...], tuple[str, ...]],
            ) -> tuple[tuple[str, float, tuple[str, ...]], JevChoiceResultV1]:
                node, score, path, opts = item
                criteria = {o: self.hierarchy.describe(o) for o in opts}
                res = self.client.choose(
                    state=state_text,
                    instructions=(
                        f"Which SUMO Merge.kif subclass of {node} best describes {focus_phrase}? "
                        "Use the full surrounding context to interpret idioms by their true meaning, "
                        "but classify ONLY the target mention itself (not an outer governing verb)."
                    ),
                    criteria=criteria,
                )
                return (node, score, path), res

            if len(expandable) == 1:
                step_results = [_walk_step(expandable[0])]
            else:
                with ThreadPoolExecutor(max_workers=min(4, len(expandable))) as pool:
                    step_results = list(pool.map(_walk_step, expandable))

            cur_beam = depth1_beam_width if depth == 0 else beam_width
            next_frontier: list[tuple[str, float, tuple[str, ...]]] = []
            for (node, score, path), res in step_results:
                jev_calls += 1
                total_cost += res.cost_usd
                ranked = sorted(res.probabilities.items(), key=lambda kv: -kv[1])
                if not ranked:
                    leaves.append((node, score, path))
                    continue
                top_p = ranked[0][1]
                chosen = [
                    (k, p)
                    for k, p in ranked[:cur_beam]
                    if p >= max(min_branch_prob, top_p * relative_threshold)
                ]
                if not chosen:
                    chosen = [ranked[0]]
                for child, p in chosen:
                    next_frontier.append((child, round(score * p, 4), (*path, f"{child}({p:.2f})")))
            frontier = next_frontier
            if not frontier:
                break

        leaves.extend(frontier)
        leaves.sort(key=lambda item: -item[1])

        # 3. Collect ALL candidate predicates from winning SUMO leaves (with parent fallback for tiny leaves)
        candidate_ids: list[str] = []
        seen: set[str] = set()
        for node, _score, _path in leaves:
            sub = self.subtree_predicates(node)
            for pid in sorted(sub):
                if pid not in seen:
                    seen.add(pid)
                    candidate_ids.append(pid)
            if len(sub) < min_leaf_fallback:
                for parent_cls in self.hierarchy.parents.get(node, ()):
                    if parent_cls not in ("Process", "Attribute", "Entity", "Physical", "Abstract"):
                        for pid in sorted(self.subtree_predicates(parent_cls)):
                            if pid not in seen:
                                seen.add(pid)
                                candidate_ids.append(pid)

        # Also include state relations if Relation had non-trivial probability (> 0.2)
        if top_res.probabilities.get("Relation", 0.0) >= 0.20:
            for sr in self.lc.state_relations:
                if sr.relation_id not in seen:
                    seen.add(sr.relation_id)
                    candidate_ids.append(sr.relation_id)

        if not candidate_ids:
            return SumoRouteResultV1(
                sentence=full_text,
                target=target_span,
                top_kind=top_kind,
                top_kind_probs=top_res.probabilities,
                scope=scope,
                winning_sumo_leaves=tuple(
                    SumoBeamLeafV1(sumo_class=n, score=s, path=p) for n, s, p in leaves
                ),
                candidate_ids=(),
                selected_id="NONE",
                selected_probs={"NONE": 1.0},
                confidence=0.0,
                jev_calls=jev_calls,
                latency_s=round(time.perf_counter() - t0, 4),
                cost_usd=round(total_cost, 6),
            )

        # 4. Narrow dense pools via FrameNet sub-tier + chunked Jev tournament (zero truncation)
        if len(candidate_ids) > max_final_candidates:
            candidate_ids, extra_calls, extra_cost = self._narrow_large_pool(
                state_text=state_text,
                candidate_ids=candidate_ids,
                focus_phrase=focus_phrase,
                max_direct=max_final_candidates,
            )
            jev_calls += extra_calls
            total_cost += extra_cost

        # 5. Final Jev choice over the exact candidate predicates/state relations
        final_criteria = self._build_final_criteria(candidate_ids)

        final_res = self.client.choose(
            state=state_text,
            instructions=(
                f"Select the single most accurate canonical PropBank predicate (or state relation) for {focus_phrase}. "
                "Interpret idioms and nominalizations using the full surrounding context, "
                "but classify ONLY the target mention itself (not an outer governing verb)."
            ),
            criteria=final_criteria,
        )
        jev_calls += 1
        total_cost += final_res.cost_usd

        return SumoRouteResultV1(
            sentence=full_text,
            target=target_span,
            top_kind=top_kind,
            top_kind_probs=top_res.probabilities,
            scope=scope,
            winning_sumo_leaves=tuple(
                SumoBeamLeafV1(sumo_class=n, score=s, path=p) for n, s, p in leaves
            ),
            candidate_ids=tuple(candidate_ids),
            selected_id=final_res.choice,
            selected_probs=final_res.probabilities,
            confidence=final_res.confidence,
            jev_calls=jev_calls,
            latency_s=round(time.perf_counter() - t0, 4),
            cost_usd=round(total_cost, 6),
        )
