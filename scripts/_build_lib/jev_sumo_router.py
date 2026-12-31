"""Build-time Jev + SUMO Merge.kif indexing helpers for offline pack build scripts.

Relocated out of `src/linguistic_core/` into `scripts/_build_lib/` per ADR-0049 so the
published `linguistic-core` wheel stays a pure offline vocabulary pack with zero LLM/Jev
runtime code, while all `0.5.0` build scripts remain reproducible and importable.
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

from pydantic import BaseModel, ConfigDict

from linguistic_core.v2_query import PredicateRecordV2

OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/decisions"
DEFAULT_JEV_MODEL = "~typesafe/jev-latest"

_TOP_KIND_CRITERIA: dict[str, str] = {
    "Process": "An event, action, transaction, change, or occurrence happening in time (including nominalized events like 'Acme's acquisition of Beta').",
    "Relation": "A persistent state, standing attribute, or ongoing structural relationship (e.g., works for, headquartered in, owned by, citizen of, CEO of, born in).",
    "Attribute": "A static quality, property, quantity, or adjectival description of an entity.",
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

    Uses a pooled keep-alive `httpx.Client` when `httpx` is available and falls back
    to stdlib `urllib.request`.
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

    def _post_decisions(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._http_client is not None:
            resp = self._http_client.post(OPENROUTER_DECISIONS_URL, json=payload)
            if resp.status_code >= 400:
                tag = "JEV_HTTP_ERROR" if resp.status_code < 500 and resp.status_code != 429 else "JEV_TRANSIENT_HTTP"
                raise RuntimeError(f"{tag} status={resp.status_code} body={resp.text[:400]}")
            return resp.json()
        data = json.dumps(payload).encode("utf-8")
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        req = urllib.request.Request(OPENROUTER_DECISIONS_URL, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as uresp:
            return json.loads(uresp.read().decode("utf-8"))

    def _parse_decisions_response(
        self,
        body: dict[str, Any],
        questions: dict[str, tuple[str, dict[str, str]]],
        latency_s: float,
    ) -> tuple[dict[str, JevChoiceResultV1], float, float]:
        usage = body.get("usage") or {}
        total_cost = float(usage.get("cost") or 0.0)
        model_name = str(body.get("model") or self.model)
        answers = body.get("answers") or {}
        out: dict[str, JevChoiceResultV1] = {}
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

    def choose_many(
        self,
        *,
        state: str,
        questions: dict[str, tuple[str, dict[str, str]]],
    ) -> tuple[dict[str, JevChoiceResultV1], float, float]:
        """Evaluate multiple Jev `choice` questions in parallel in ONE single API call."""

        if not questions:
            raise ValueError("choose_many requires at least one question")
        for qname, (_instr, crit) in questions.items():
            if not crit or len(crit) > 255:
                raise ValueError(f"Jev choice '{qname}' requires 1..255 options (got {len(crit)})")

        if self._decide_fn is not None:
            out = {qn: self._decide_fn(state, instr, crit) for qn, (instr, crit) in questions.items()}
            return out, sum(r.cost_usd for r in out.values()), 0.0

        payload = {
            "model": self.model,
            "state": state,
            "questions": {
                qn: {"type": "choice", "instructions": instr, "criteria": crit}
                for qn, (instr, crit) in questions.items()
            },
        }
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                body = self._post_decisions(payload)
                return self._parse_decisions_response(body, questions, round(time.perf_counter() - t0, 4))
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
    """Read-only view of unmodified SUMO `Merge.kif` class hierarchy from `sumo_plus.db` or JSON."""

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


def _expand_sumo_frontier(
    frontier: list[tuple[str, float, tuple[str, ...]]],
    *,
    state: str,
    hierarchy: SumoMergeHierarchy,
    client: OpenRouterJevClient,
    beam_width: int,
    min_branch_prob: float,
    relative_threshold: float,
) -> tuple[list[tuple[str, float, tuple[str, ...]]], list[tuple[str, float, tuple[str, ...]]], float]:
    leaves: list[tuple[str, float, tuple[str, ...]]] = []
    expandable: list[tuple[str, float, tuple[str, ...], tuple[str, ...]]] = []
    for node, score, path in frontier:
        opts = hierarchy.child_options(node)
        if not opts:
            leaves.append((node, score, path))
        else:
            expandable.append((node, score, path, opts))
    if not expandable:
        return [], leaves, 0.0

    def _step(
        item: tuple[str, float, tuple[str, ...], tuple[str, ...]],
    ) -> tuple[tuple[str, float, tuple[str, ...]], JevChoiceResultV1]:
        node, score, path, opts = item
        res = client.choose(
            state=state,
            instructions=(
                f"Which SUMO Merge.kif subclass of {node} best categorizes this PropBank predicate? "
                "Consider business, organizational, legal, and everyday meanings."
            ),
            criteria={o: hierarchy.describe(o) for o in opts},
        )
        return (node, score, path), res

    if len(expandable) == 1:
        step_results = [_step(expandable[0])]
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(expandable))) as pool:
            step_results = list(pool.map(_step, expandable))

    next_frontier: list[tuple[str, float, tuple[str, ...]]] = []
    step_cost = 0.0
    for (node, score, path), res in step_results:
        step_cost += res.cost_usd
        ranked = sorted(res.probabilities.items(), key=lambda kv: -kv[1])
        if not ranked:
            leaves.append((node, score, path))
            continue
        top_p = ranked[0][1]
        chosen = [
            (k, p) for k, p in ranked[:beam_width] if p >= max(min_branch_prob, top_p * relative_threshold)
        ] or [ranked[0]]
        for child, p in chosen:
            next_frontier.append((child, round(score * p, 4), (*path, f"{child}({p:.2f})")))
    return next_frontier, leaves, step_cost


def _select_sumo_classes(
    leaves: list[tuple[str, float, tuple[str, ...]]],
    *,
    root_node: str,
    native_merge: tuple[str, ...],
    allowed_set: frozenset[str],
    max_classes: int,
) -> tuple[list[str], list[str]]:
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
    return ordered_classes, ordered_paths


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
    """Classify one PropBank roleset into 1-3 multi-label SUMO Merge.kif classes via Jev."""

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
    top_kind: Literal["Process", "Attribute"] = "Process"
    if not any(a.endswith(":v") for a in pred.aliases):
        kind_res = client.choose(
            state=state,
            instructions=(
                "Is this non-verbal PropBank roleset an event/action (Process, e.g., 'lawsuit', 'acquisition', 'murder') "
                "or a static quality/property/state (Attribute, e.g., 'red', 'able', 'consisting of a quantity of 1500')?"
            ),
            criteria={"Process": _TOP_KIND_CRITERIA["Process"], "Attribute": _TOP_KIND_CRITERIA["Attribute"]},
        )
        total_cost += kind_res.cost_usd
        top_kind = "Attribute" if kind_res.choice == "Attribute" else "Process"

    allowed_set = hierarchy.attribute_nodes if top_kind == "Attribute" else hierarchy.process_nodes
    fallback_node = "InternalAttribute" if top_kind == "Attribute" else "IntentionalProcess"
    frontier: list[tuple[str, float, tuple[str, ...]]] = [(top_kind, 1.0, (top_kind,))]
    leaves: list[tuple[str, float, tuple[str, ...]]] = []

    for _depth in range(max_depth):
        frontier, new_leaves, step_cost = _expand_sumo_frontier(
            frontier,
            state=state,
            hierarchy=hierarchy,
            client=client,
            beam_width=beam_width,
            min_branch_prob=min_branch_prob,
            relative_threshold=relative_threshold,
        )
        leaves.extend(new_leaves)
        total_cost += step_cost
        if not frontier:
            break

    leaves.extend(frontier)
    leaves.sort(key=lambda item: -item[1])
    ordered_classes, ordered_paths = _select_sumo_classes(
        leaves, root_node=top_kind, native_merge=native_merge, allowed_set=allowed_set, max_classes=max_classes
    )
    return PredicateSumoMappingV1(
        propbank_id=pred.propbank_id,
        predicate_id=pred.predicate_id,
        top_kind=top_kind,
        sumo_classes=tuple(ordered_classes) or (fallback_node,),
        paths=tuple(ordered_paths),
        native_sumo_classes=native_merge,
        cost_usd=round(total_cost, 6),
    )
