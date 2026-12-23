"""Milestone B: Multi-event decomposition & extraction wrapper over `JevSumoRouter` and `LinguisticCoreV2`.

Takes a raw sentence or multi-sentence passage and produces a validated, scope-aware
`ExtractedGraphV1` linking events, persistent states, and nested (reified) events:

1. **Stage 1 (Decomposer, pluggable callable):** extracts surface event/state mentions
   (`MentionSpecV1`) with participant arguments and nesting pointers (`ref_mention_id`).
   Stage 1 never chooses PropBank, SUMO, or state-relation IDs.
2. **Stage 2 (Canonical routing via `JevSumoRouter`):** routes each `(target_span, full_text)`
   in parallel through unmodified SUMO `Merge.kif`, attaching canonical `lc:*` / `lc.state:*`
   IDs, bundled `ScopeJudgmentV1`, and `related_state_ids` cross-links.
3. **Stage 3 (Canonical role binding via Jev + `LinguisticCoreV2`):** maps each extracted
   argument to the predicate's local `role_definition_id` (or deterministic synthetic state
   role ID `lc.state.roledef.<state>.<role>`) in one `choose_many()` pass per mention,
   preserving adjuncts explicitly in `unmapped_modifiers` and validating graph integrity
   (no duplicate IDs, self-references, dangling refs, or cycles).
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from linguistic_core.jev_sumo_router import (
    JevSumoRouter,
    OpenRouterJevClient,
    ScopeJudgmentV1,
    SumoRouteResultV1,
    format_predicate_card,
    load_openrouter_api_key,
)
from linguistic_core.relation_assertion_v1 import (
    FillerRefV1,
    RelationAssertionV1,
    RoleBindingV1,
)
from linguistic_core.state_relations_v1 import StateRelationV1
from linguistic_core.v2_query import LinguisticCoreV2, PredicateRecordV2

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_DECOMPOSER_MODEL = "anthropic/claude-haiku-5.5"
_UNMAPPED_SLOT = "UNMAPPED_MODIFIER"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


ReferenceKind = Literal["individual", "collection", "generic", "quantified", "unknown"]
QuantifierKind = Literal["exists", "all", "none", "unknown"]

_BARE_PRONOUNS = frozenset(
    {
        "i", "me", "my", "mine", "myself",
        "he", "him", "his", "himself",
        "she", "her", "hers", "herself",
        "it", "its", "itself",
        "they", "them", "their", "theirs", "themselves",
        "we", "us", "our", "ours", "ourselves",
        "who", "whom", "whose", "which", "that",
    }
)
_POSSESSIVE_NP_RE = re.compile(r"^(?:my|his|her|its|their|our)\s+\w+", flags=re.IGNORECASE)
_VALID_REF_KINDS = frozenset({"individual", "collection", "generic", "quantified", "unknown"})
_VALID_QUANTIFIERS = frozenset({"exists", "all", "none", "unknown"})


def _sanitize_local_antecedent(
    passage_text: str,
    surface_text: str,
    raw_antecedent: Any,
) -> str | None:
    """Enforce ADR-0044 guardrails on Stage 1 document-local `antecedent_text`.

    - Must appear verbatim (case-insensitive) inside `passage_text` (no invented world names).
    - Must not equal `surface_text` or be a bare pronoun itself.
    - Never collapses a possessive noun phrase (e.g. 'his office') onto a shorter person/pronoun name.
    """
    if raw_antecedent is None:
        return None
    ant = str(raw_antecedent).strip()
    if not ant:
        return None
    surf_low = surface_text.strip().lower()
    ant_low = ant.lower()
    if ant_low == surf_low or ant_low in _BARE_PRONOUNS:
        return None
    if ant_low not in passage_text.lower():
        return None
    if _POSSESSIVE_NP_RE.match(surface_text.strip()):
        # A possessive NP like "his office" denotes the possessed object (the office), NOT the possessor!
        # Only accept an antecedent if it shares a non-stop head noun or is an explicit org/entity expansion.
        surf_words = [w for w in re.findall(r"[a-z0-9]+", surf_low) if w not in _BARE_PRONOUNS]
        ant_words = set(re.findall(r"[a-z0-9]+", ant_low))
        if surf_words and surf_words[-1] not in ant_words and len(ant_words) <= 2:
            return None
    return ant


class RawArgumentV1(_Strict):
    role_hint: str = Field(min_length=1)
    text: str = Field(min_length=1)
    ref_mention_id: str | None = None
    reference_kind: ReferenceKind = "unknown"
    quantifier: QuantifierKind = "unknown"
    antecedent_text: str | None = None
    type_hints: tuple[str, ...] = ()


class ArgumentMetadataV1(_Strict):
    """Per-binding ADR-0044 reference, quantifier, local-antecedent, and soft type metadata."""

    role_definition_id: str = Field(min_length=1)
    surface_text: str = Field(min_length=1)
    reference_kind: ReferenceKind = "unknown"
    quantifier: QuantifierKind = "unknown"
    antecedent_text: str | None = None
    type_hints: tuple[str, ...] = ()


class MentionSpecV1(_Strict):
    mention_id: str = Field(min_length=1)
    target_span: str = Field(min_length=1)
    arguments: tuple[RawArgumentV1, ...] = ()


class DecompositionResultV1(_Strict):
    mentions: tuple[MentionSpecV1, ...] = ()
    cost_usd: float = 0.0
    model: str = ""


class UnmappedModifierV1(_Strict):
    role_hint: str
    text: str
    ref_mention_id: str | None = None
    reason: Literal["unmapped_modifier", "no_canonical_roles", "duplicate_binary_state_slot", "below_threshold"] = (
        "unmapped_modifier"
    )


class ExtractedAssertionV1(_Strict):
    assertion_id: str = Field(min_length=1)
    target_span: str = Field(min_length=1)
    canonical_id: str = Field(min_length=1)
    canonical_kind: Literal["predicate", "state_relation", "none"]
    top_kind: str
    scope: ScopeJudgmentV1
    related_state_ids: tuple[str, ...] = ()
    bindings: tuple[RoleBindingV1, ...] = ()
    argument_metadata: tuple[ArgumentMetadataV1, ...] = ()
    unmapped_modifiers: tuple[UnmappedModifierV1, ...] = ()
    valid_at: str | None = None
    invalid_at: str | None = None
    route_result: SumoRouteResultV1


class StructuralProjectionV1(_Strict):
    """Lossy structural projection of an `ExtractedGraphV1` onto `RelationAssertionV1`.

    `RelationAssertionV1` carries grouped role bindings and nested `relation_assertion`
    pointers, but has no fields for `ScopeJudgmentV1` (polarity/modality/aspect),
    `target_span`, `related_state_ids`, or `unmapped_modifiers`. Callers that need
    truth/scope status MUST read `ExtractedAssertionV1.scope`.
    """

    assertions: tuple[RelationAssertionV1, ...] = ()
    omitted_assertion_ids: tuple[str, ...] = ()
    degraded_dangling_refs: int = 0
    scope_dropped: bool = True


class ExtractedGraphV1(_Strict):
    text: str
    assertions: tuple[ExtractedAssertionV1, ...] = ()
    decomposer_model: str = ""
    decomposer_cost_usd: float = 0.0
    jev_cost_usd: float = 0.0
    total_cost_usd: float = 0.0
    latency_s: float = 0.0

    @model_validator(mode="after")
    def _validate_graph_integrity(self) -> "ExtractedGraphV1":
        ids = [a.assertion_id for a in self.assertions]
        if len(ids) != len(set(ids)):
            raise ValueError("EXTRACTED_GRAPH_DUPLICATE_ASSERTION_ID")
        id_set = set(ids)
        edges: dict[str, list[str]] = {aid: [] for aid in ids}
        for a in self.assertions:
            for b in a.bindings:
                if b.filler.filler_kind == "relation_assertion":
                    if b.filler.filler_id == a.assertion_id:
                        raise ValueError(f"EXTRACTED_GRAPH_SELF_REFERENCE id={a.assertion_id}")
                    if b.filler.filler_id not in id_set:
                        raise ValueError(
                            f"EXTRACTED_GRAPH_DANGLING_REF from={a.assertion_id} to={b.filler.filler_id}"
                        )
                    edges[a.assertion_id].append(b.filler.filler_id)
        # Acyclicity check (3-color DFS)
        visit: dict[str, int] = {}

        def _dfs(node: str) -> None:
            visit[node] = 1
            for nxt in edges[node]:
                st = visit.get(nxt, 0)
                if st == 1:
                    raise ValueError(f"EXTRACTED_GRAPH_CYCLE_DETECTED node={nxt}")
                if st == 0:
                    _dfs(nxt)
            visit[node] = 2

        for aid in ids:
            if visit.get(aid, 0) == 0:
                _dfs(aid)
        return self

    def to_structural_projection(self) -> StructuralProjectionV1:
        """Project onto native `RelationAssertionV1` objects without dangling pointers.

        Because `RelationAssertionV1.bindings` requires `min_length=1`, any assertion
        with 0 canonical bindings (or `canonical_kind == "none"`) is omitted and recorded
        in `omitted_assertion_ids`. Any binding pointing to an omitted assertion is
        explicitly degraded to `FillerRefV1(filler_kind="reference", filler_id="omitted_mention:<id>")`
        rather than emitting a dangling `relation_assertion` reference.
        """

        kept_ids = {
            a.assertion_id
            for a in self.assertions
            if a.canonical_kind != "none" and len(a.bindings) > 0
        }
        omitted = tuple(a.assertion_id for a in self.assertions if a.assertion_id not in kept_ids)
        degraded = 0
        out: list[RelationAssertionV1] = []
        for a in self.assertions:
            if a.assertion_id not in kept_ids:
                continue
            fixed_bindings: list[RoleBindingV1] = []
            for b in a.bindings:
                if (
                    b.filler.filler_kind == "relation_assertion"
                    and b.filler.filler_id not in kept_ids
                ):
                    degraded += 1
                    fixed_bindings.append(
                        RoleBindingV1(
                            role_definition_id=b.role_definition_id,
                            filler=FillerRefV1(
                                filler_kind="reference",
                                filler_id=f"omitted_mention:{b.filler.filler_id}",
                            ),
                        )
                    )
                else:
                    fixed_bindings.append(b)
            out.append(
                RelationAssertionV1(
                    assertion_id=a.assertion_id,
                    relation_schema_id=a.canonical_id,
                    bindings=tuple(fixed_bindings),
                )
            )
        return StructuralProjectionV1(
            assertions=tuple(out),
            omitted_assertion_ids=omitted,
            degraded_dangling_refs=degraded,
            scope_dropped=True,
        )


def state_role_definition_id(sr: StateRelationV1, side: Literal["subject", "object"]) -> str:
    """Deterministic synthetic role-definition ID for binary persistent state relations."""
    slug = sr.relation_id.removeprefix("lc.state:")
    role_name = sr.subject_role if side == "subject" else sr.object_role
    return f"lc.state.roledef.{slug}.{role_name}"


DecomposerFn = Callable[[str], DecompositionResultV1]


_DECOMPOSER_SYSTEM_PROMPT = """You decompose English text (a sentence or short multi-sentence passage) into surface event/state mentions and their arguments.

Rules:
1. Extract every distinct event, action, nominalized event (e.g. "the merger", "the acquisition", "the v4 migration"), or persistent state (e.g. "works for", "headquartered in", "wears", "is married to") as a separate mention with IDs "e1", "e2", ...
2. Keep `target_span` concise — ONLY the predicate verb, multi-word idiom (e.g. "gave Jane the ax", "called off", "rolled back", "hold off"), or event noun phrase (e.g. "the merger", "v4 migration"). Do NOT include subjects, full clauses, or trailing time clauses in `target_span` (use "missed", NOT "the healthcheck missed it"; use "served as chief executive officer", NOT "served as its chief executive officer until stepping down in 2022"). NEVER invent ontology IDs.
3. Modals and chained verbs:
   - Keep pure modal auxiliaries ("must", "shall", "shall not", "should", "may", "might", "did not") out of `target_span` when there is a main content verb (e.g. for "must report", set `target_span`="report"; for "shall not retain", set `target_span`="retain").
   - Always split control/raising verb chains into TWO linked mentions (e.g. "agreed to acquire" -> e1="agreed" pointing to e2="acquire"; "threatened to block" -> e1="threatened" pointing to e2="block"; "voted to walk away" -> e1="voted" pointing to e2="walk away").
4. Nested / reified events: when one event or state is an argument of another event (e.g. "Acme called off the merger with Beta" -> e1="the merger", e2="called off"; "Acme denied that it acquired Beta" -> e1="acquired", e2="denied"), put the nested mention's ID in `ref_mention_id` on the outer mention's argument.
5. Shared participants & document-local reference metadata (ADR-0044):
   - Keep `text` faithful to the exact surface span in the passage (NEVER invent canonical world names not present in the passage).
   - For pronouns ("he", "she", "it", "they", "I", "his", "its") or short definite references ("the office", "the report", "the crafts"), set `antecedent_text` to the exact earlier span in the passage that it refers to, or `null` if ambiguous/absent.
   - Inside direct quotations, "I"/"my"/"me" refers to the quoted speaker, not the document author.
   - Keep possessive noun phrases distinct from their possessor: in "his office", "his office" is the office (an organization/place), NOT the person; only set `antecedent_text` to an exact mention of that office (e.g. "AARO"), NEVER to the person's name.
   - Tag each non-event argument with:
     - `reference_kind`: `"individual"` (named person/org/project/thing, e.g. "Grusch", "AARO", "Kona Blue"), `"collection"` (specific group, e.g. "40 witnesses", "DHS leaders"), `"generic"` (category/class, e.g. "UFO programs", "UAP technologies", "extraterrestrial life"), `"quantified"` (explicitly quantified class, e.g. "any verifiable information", "any programs regarding...", "no evidence", "a highly secretive UFO retrieval program"), or `"unknown"`.
     - `quantifier`: `"exists"` ("a secret program", "some details", "multiple spacecraft"), `"none"` ("no evidence", "not ... any verifiable information", "any programs" under negation), `"all"` ("every", "all official efforts"), or `"unknown"`.
     - `type_hints`: 0–2 coarse SUMO-style soft hints from `["Human", "GovernmentOrganization", "Organization", "Program", "Artifact", "Document", "GeographicArea", "Concept"]`.
6. Return ONLY valid JSON matching this schema:
{
  "mentions": [
    {
      "mention_id": "e1",
      "target_span": "concise predicate or event noun phrase from text",
      "arguments": [
        {
          "role_hint": "short plain-English role label",
          "text": "exact surface text from passage",
          "ref_mention_id": null,
          "reference_kind": "individual",
          "quantifier": "unknown",
          "antecedent_text": null,
          "type_hints": ["Human"]
        }
      ]
    }
  ]
}"""


def _strip_json_fences(raw: str) -> str:
    s = raw.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, flags=re.DOTALL)
    return m.group(1).strip() if m else s


class OpenRouterMentionDecomposer:
    """Stage 1 surface mention & nesting decomposer backed by OpenRouter chat completions."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_DECOMPOSER_MODEL,
        timeout_s: float = 30.0,
    ) -> None:
        self.api_key = api_key or load_openrouter_api_key()
        self.model = model
        self.timeout_s = timeout_s

    def __call__(self, text: str) -> DecompositionResultV1:
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": _DECOMPOSER_SYSTEM_PROMPT},
                {"role": "user", "content": f"Text:\n{text}"},
            ],
        }
        req = urllib.request.Request(
            OPENROUTER_CHAT_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/BrianMills2718/linguistic-core",
                "X-Title": "linguistic-core-multi-event-extractor",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err = exc.read().decode("utf-8", errors="replace")[:400]
            raise RuntimeError(f"OpenRouter decomposer HTTP {exc.code}: {err}") from exc

        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(_strip_json_fences(content))
        mentions: list[MentionSpecV1] = []
        for item in parsed.get("mentions") or ():
            parsed_args: list[RawArgumentV1] = []
            for a in item.get("arguments") or ():
                surf = str(a.get("text") or "").strip()
                if not surf:
                    continue
                rk = str(a.get("reference_kind") or "unknown").strip().lower()
                qk = str(a.get("quantifier") or "unknown").strip().lower()
                raw_hints = a.get("type_hints") or ()
                hints = tuple(str(h).strip() for h in raw_hints if str(h).strip())[:3] if isinstance(raw_hints, list) else ()
                parsed_args.append(
                    RawArgumentV1(
                        role_hint=str(a.get("role_hint") or "participant").strip() or "participant",
                        text=surf,
                        ref_mention_id=(
                            str(a["ref_mention_id"]).strip()
                            if a.get("ref_mention_id") is not None and str(a["ref_mention_id"]).strip()
                            else None
                        ),
                        reference_kind=rk if rk in _VALID_REF_KINDS else "unknown",  # type: ignore[arg-type]
                        quantifier=qk if qk in _VALID_QUANTIFIERS else "unknown",  # type: ignore[arg-type]
                        antecedent_text=_sanitize_local_antecedent(text, surf, a.get("antecedent_text")),
                        type_hints=hints,
                    )
                )
            args = tuple(parsed_args)
            mid = str(item.get("mention_id") or "").strip()
            tspan = str(item.get("target_span") or "").strip()
            if mid and tspan:
                mentions.append(MentionSpecV1(mention_id=mid, target_span=tspan, arguments=args))

        usage = body.get("usage") or {}
        cost = float(usage.get("cost") or 0.0)
        return DecompositionResultV1(
            mentions=tuple(mentions),
            cost_usd=round(cost, 6),
            model=str(body.get("model") or self.model),
        )


_ABBREV_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|Inc|Corp|Ltd|Co|vs|etc|e\.g|i\.e|U\.S|U\.K|No|Fig|Sec)\.$",
    flags=re.IGNORECASE,
)


def split_sentences(text: str) -> tuple[str, ...]:
    """Split English prose into sentences without breaking on decimals or common abbreviations."""
    cleaned = text.strip()
    if not cleaned:
        return ()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
    sentences: list[str] = []
    for para in paragraphs:
        tokens = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", " ".join(para.split()))
        buf = ""
        for tok in tokens:
            if not buf:
                buf = tok
            elif _ABBREV_RE.search(buf):
                buf = f"{buf} {tok}"
            else:
                sentences.append(buf)
                buf = tok
        if buf:
            sentences.append(buf)
    return tuple(sentences)


def select_local_context(
    text: str,
    target_span: str,
    *,
    prev_sentences: int = 1,
    next_sentences: int = 0,
    hint_texts: tuple[str, ...] = (),
) -> str:
    """Return a focused local sentence window around `target_span` for multi-paragraph passages.

    For short 1-2 sentence passages, returns the full text untouched. For longer
    multi-sentence/multi-paragraph passages, matches `target_span` at word boundaries
    (preventing substring false hits like 'met' inside 'method' or 'is' inside 'debris'),
    uses optional `hint_texts` (extracted argument strings) to disambiguate repeated spans,
    and returns `[prev_sentences ... target_sentence ... next_sentences]`.
    """
    sents = split_sentences(text)
    if len(sents) <= 1 + max(0, prev_sentences) + max(0, next_sentences):
        return text

    def _hint_score(sent: str) -> int:
        if not hint_texts:
            return 0
        s_low = sent.lower()
        score = 0
        for hint in hint_texts:
            h = hint.strip().lower()
            if not h:
                continue
            if len(h) >= 4 and h in s_low:
                score += 2
            else:
                toks = [t for t in re.findall(r"[a-z0-9']{3,}", h)]
                score += sum(1 for t in toks if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", s_low))
        return score

    def _pick_best(indices: list[int]) -> int:
        if len(indices) == 1 or not hint_texts:
            return indices[0]
        return max(indices, key=lambda idx: (_hint_score(sents[idx]), -idx))

    tgt = target_span.strip()
    hit_idx: int | None = None
    if tgt:
        # 1. Whole-word / boundary match for the full target span
        pat = re.compile(rf"(?<!\w){re.escape(tgt)}(?!\w)", flags=re.IGNORECASE)
        matches = [i for i, s in enumerate(sents) if pat.search(s)]
        if matches:
            hit_idx = _pick_best(matches)
        else:
            # 2. Fallback: whole-word match on longest informative tokens from target_span
            words = sorted(re.findall(r"[A-Za-z0-9']{3,}", tgt.lower()), key=len, reverse=True)
            for w in words:
                wpat = re.compile(rf"(?<!\w){re.escape(w)}(?!\w)", flags=re.IGNORECASE)
                wmatches = [i for i, s in enumerate(sents) if wpat.search(s)]
                if wmatches:
                    hit_idx = _pick_best(wmatches)
                    break
            if hit_idx is None:
                # 3. Last resort: if hint_texts uniquely anchor a sentence, use it
                if hint_texts:
                    scored = [(i, _hint_score(s)) for i, s in enumerate(sents)]
                    best_i, best_sc = max(scored, key=lambda pair: (pair[1], -pair[0]))
                    if best_sc > 0:
                        hit_idx = best_i
    if hit_idx is None:
        return text
    start = max(0, hit_idx - max(0, prev_sentences))
    end = min(len(sents), hit_idx + 1 + max(0, next_sentences))
    return " ".join(sents[start:end])


def _validate_mentions(mentions: tuple[MentionSpecV1, ...]) -> None:
    seen: set[str] = set()
    for m in mentions:
        if m.mention_id in seen:
            raise ValueError(f"DECOMPOSER_DUPLICATE_MENTION_ID id={m.mention_id}")
        seen.add(m.mention_id)
    edges: dict[str, list[str]] = {m.mention_id: [] for m in mentions}
    for m in mentions:
        for arg in m.arguments:
            if arg.ref_mention_id is not None:
                if arg.ref_mention_id == m.mention_id:
                    raise ValueError(f"DECOMPOSER_SELF_REFERENCE id={m.mention_id}")
                if arg.ref_mention_id not in seen:
                    raise ValueError(
                        f"DECOMPOSER_DANGLING_REF from={m.mention_id} to={arg.ref_mention_id}"
                    )
                edges[m.mention_id].append(arg.ref_mention_id)
    # Fail fast on cycles BEFORE spending Stage 2/3 Jev API calls
    visit: dict[str, int] = {}

    def _dfs(node: str) -> None:
        state = visit.get(node, 0)
        if state == 1:
            raise ValueError(f"DECOMPOSER_CYCLE_DETECTED at={node}")
        if state == 2:
            return
        visit[node] = 1
        for nxt in edges.get(node, ()):
            _dfs(nxt)
        visit[node] = 2

    for mid in edges:
        if visit.get(mid, 0) == 0:
            _dfs(mid)


class MultiEventExtractor:
    """End-to-end Milestone B wrapper: Decomposer -> JevSumoRouter -> Jev Role Binder."""

    def __init__(
        self,
        lc: LinguisticCoreV2,
        router: JevSumoRouter,
        *,
        decomposer: DecomposerFn | None = None,
        jev_client: OpenRouterJevClient | None = None,
        min_role_prob: float = 0.45,
        max_workers: int = 6,
        context_prev_sentences: int | None = 1,
        context_next_sentences: int = 0,
    ) -> None:
        self.lc = lc
        self.router = router
        self.decomposer: DecomposerFn = decomposer or OpenRouterMentionDecomposer()
        self.jev_client = jev_client or router.client
        self.min_role_prob = min_role_prob
        self.max_workers = max(1, min(max_workers, 8))
        self.context_prev_sentences = context_prev_sentences
        self.context_next_sentences = context_next_sentences

    def _bind_predicate_roles(
        self,
        text: str,
        mention: MentionSpecV1,
        pred: PredicateRecordV2,
    ) -> tuple[tuple[RoleBindingV1, ...], tuple[ArgumentMetadataV1, ...], tuple[UnmappedModifierV1, ...], float]:
        if not mention.arguments:
            return (), (), (), 0.0
        if not pred.roles:
            return (
                (),
                (),
                tuple(
                    UnmappedModifierV1(
                        role_hint=a.role_hint,
                        text=a.text,
                        ref_mention_id=a.ref_mention_id,
                        reason="no_canonical_roles",
                    )
                    for a in mention.arguments
                ),
                0.0,
            )

        roles_block = "\n".join(
            f"- {r.role_definition_id} ({r.arg_position} / {r.local_name}): {r.description}"
            for r in pred.roles
        )
        args_block = "\n".join(
            f"- arg_{i}: text={a.text!r}, hint={a.role_hint!r}"
            + (f", nested_event={a.ref_mention_id}" if a.ref_mention_id else "")
            for i, a in enumerate(mention.arguments)
        )
        state_text = (
            f"Full context:\n{text}\n\n"
            f"Target mention ({mention.mention_id}): {mention.target_span!r}\n"
            f"Canonical predicate: {format_predicate_card(pred)}\n"
            f"Canonical role slots:\n{roles_block}\n\n"
            f"Extracted arguments:\n{args_block}"
        )
        criteria: dict[str, str] = {
            r.role_definition_id: f"{r.arg_position} ({r.local_name}): {r.description}"[:220]
            for r in pred.roles
        }
        criteria[_UNMAPPED_SLOT] = (
            "Adjunct or modifier (such as time, location, reason, or manner) that does not match "
            "any of the predicate's core argument roles above."
        )
        valid_role_ids = {r.role_definition_id for r in pred.roles}
        questions = {
            f"arg_{i}": (
                f"Which canonical role slot of {pred.propbank_id} does argument '{a.text}' "
                f"(hint: '{a.role_hint}') fill for the mention '{mention.target_span}' in this context? "
                f"Pay attention to active vs. passive voice. Choose {_UNMAPPED_SLOT} if it is an adjunct.",
                criteria,
            )
            for i, a in enumerate(mention.arguments)
        }
        answers, cost_usd, _lat = self.jev_client.choose_many(state=state_text, questions=questions)

        bindings: list[RoleBindingV1] = []
        arg_meta: list[ArgumentMetadataV1] = []
        unmapped: list[UnmappedModifierV1] = []
        for i, a in enumerate(mention.arguments):
            ans = answers[f"arg_{i}"]
            chosen = ans.choice
            prob = float(ans.probabilities.get(chosen, 0.0))
            if chosen in valid_role_ids and prob >= self.min_role_prob:
                filler = (
                    FillerRefV1(filler_kind="relation_assertion", filler_id=a.ref_mention_id)
                    if a.ref_mention_id is not None
                    else FillerRefV1(filler_kind="reference", filler_id=a.text)
                )
                bindings.append(RoleBindingV1(role_definition_id=chosen, filler=filler))
                if a.ref_mention_id is None:
                    arg_meta.append(
                        ArgumentMetadataV1(
                            role_definition_id=chosen,
                            surface_text=a.text,
                            reference_kind=a.reference_kind,
                            quantifier=a.quantifier,
                            antecedent_text=a.antecedent_text,
                            type_hints=a.type_hints,
                        )
                    )
            else:
                reason: Literal["unmapped_modifier", "below_threshold"] = (
                    "unmapped_modifier" if chosen == _UNMAPPED_SLOT else "below_threshold"
                )
                unmapped.append(
                    UnmappedModifierV1(
                        role_hint=a.role_hint,
                        text=a.text,
                        ref_mention_id=a.ref_mention_id,
                        reason=reason,
                    )
                )
        return tuple(bindings), tuple(arg_meta), tuple(unmapped), cost_usd

    def _bind_state_roles(
        self,
        text: str,
        mention: MentionSpecV1,
        sr: StateRelationV1,
    ) -> tuple[tuple[RoleBindingV1, ...], tuple[ArgumentMetadataV1, ...], tuple[UnmappedModifierV1, ...], float]:
        if not mention.arguments:
            return (), (), (), 0.0

        subj_id = state_role_definition_id(sr, "subject")
        obj_id = state_role_definition_id(sr, "object")
        args_block = "\n".join(
            f"- arg_{i}: text={a.text!r}, hint={a.role_hint!r}"
            + (f", nested_event={a.ref_mention_id}" if a.ref_mention_id else "")
            for i, a in enumerate(mention.arguments)
        )
        state_text = (
            f"Full context:\n{text}\n\n"
            f"Target state mention ({mention.mention_id}): {mention.target_span!r}\n"
            f"Persistent state relation: {sr.relation_id} ({sr.label})\n"
            f"Definition: {sr.description}\n"
            f"First argument (subject / {sr.subject_role}, SUMO type {sr.subject_sumo_type}): {subj_id}\n"
            f"Second argument (object / {sr.object_role}, SUMO type {sr.object_sumo_type}): {obj_id}\n"
            f"Example: {sr.example or 'N/A'}\n\n"
            f"Extracted arguments:\n{args_block}"
        )
        criteria = {
            subj_id: (
                f"First argument ({sr.subject_role}, type {sr.subject_sumo_type}) of "
                f"'{sr.label}': {sr.description}"
            )[:220],
            obj_id: (
                f"Second argument ({sr.object_role}, type {sr.object_sumo_type}) of "
                f"'{sr.label}': {sr.description}"
            )[:220],
            _UNMAPPED_SLOT: (
                "Adjunct or modifier (e.g. time/reason) that is neither the subject nor the object of this binary state relation."
            ),
        }
        questions = {
            f"arg_{i}": (
                f"For binary state relation '{sr.label}' ({sr.relation_id}), is argument '{a.text}' "
                f"(hint: '{a.role_hint}') the first argument ({sr.subject_role}), the second argument "
                f"({sr.object_role}), or {_UNMAPPED_SLOT}?",
                criteria,
            )
            for i, a in enumerate(mention.arguments)
        }
        answers, cost_usd, _lat = self.jev_client.choose_many(state=state_text, questions=questions)

        # Binary state relations allow at most 1 subject and 1 object; keep highest-probability per slot
        chosen_by_slot: dict[str, tuple[float, int, RawArgumentV1]] = {}
        unmapped: list[UnmappedModifierV1] = []
        for i, a in enumerate(mention.arguments):
            ans = answers[f"arg_{i}"]
            chosen = ans.choice
            prob = float(ans.probabilities.get(chosen, 0.0))
            if chosen in (subj_id, obj_id) and prob >= self.min_role_prob:
                prev = chosen_by_slot.get(chosen)
                if prev is None:
                    chosen_by_slot[chosen] = (prob, i, a)
                elif prob > prev[0]:
                    # Displace lower-probability collision explicitly
                    unmapped.append(
                        UnmappedModifierV1(
                            role_hint=prev[2].role_hint,
                            text=prev[2].text,
                            ref_mention_id=prev[2].ref_mention_id,
                            reason="duplicate_binary_state_slot",
                        )
                    )
                    chosen_by_slot[chosen] = (prob, i, a)
                else:
                    unmapped.append(
                        UnmappedModifierV1(
                            role_hint=a.role_hint,
                            text=a.text,
                            ref_mention_id=a.ref_mention_id,
                            reason="duplicate_binary_state_slot",
                        )
                    )
            else:
                reason: Literal["unmapped_modifier", "below_threshold"] = (
                    "unmapped_modifier" if chosen == _UNMAPPED_SLOT else "below_threshold"
                )
                unmapped.append(
                    UnmappedModifierV1(
                        role_hint=a.role_hint,
                        text=a.text,
                        ref_mention_id=a.ref_mention_id,
                        reason=reason,
                    )
                )

        bindings: list[RoleBindingV1] = []
        arg_meta: list[ArgumentMetadataV1] = []
        for slot_id in (subj_id, obj_id):
            hit = chosen_by_slot.get(slot_id)
            if hit is not None:
                a = hit[2]
                filler = (
                    FillerRefV1(filler_kind="relation_assertion", filler_id=a.ref_mention_id)
                    if a.ref_mention_id is not None
                    else FillerRefV1(filler_kind="reference", filler_id=a.text)
                )
                bindings.append(RoleBindingV1(role_definition_id=slot_id, filler=filler))
                if a.ref_mention_id is None:
                    arg_meta.append(
                        ArgumentMetadataV1(
                            role_definition_id=slot_id,
                            surface_text=a.text,
                            reference_kind=a.reference_kind,
                            quantifier=a.quantifier,
                            antecedent_text=a.antecedent_text,
                            type_hints=a.type_hints,
                        )
                    )
        return tuple(bindings), tuple(arg_meta), tuple(unmapped), cost_usd

    def _process_mention(self, text: str, mention: MentionSpecV1) -> tuple[ExtractedAssertionV1, float]:
        hint_texts = tuple(a.text for a in mention.arguments if a.ref_mention_id is None and a.text.strip())
        local_ctx = (
            select_local_context(
                text,
                mention.target_span,
                prev_sentences=self.context_prev_sentences,
                next_sentences=self.context_next_sentences,
                hint_texts=hint_texts,
            )
            if self.context_prev_sentences is not None
            else text
        )
        route_res = self.router.route(local_ctx, target=mention.target_span)
        sel = route_res.selected_id
        pred = self.lc.get_predicate(sel) if sel and sel != "NONE" else None
        sr = self.lc.get_state_relation(sel) if pred is None and sel and sel != "NONE" else None

        if pred is not None:
            bindings, arg_meta, unmapped, bind_cost = self._bind_predicate_roles(local_ctx, mention, pred)
            related_states = tuple(
                s.relation_id for s in self.lc.find_state_relations_for_predicate(pred.predicate_id)
            )
            assertion = ExtractedAssertionV1(
                assertion_id=mention.mention_id,
                target_span=mention.target_span,
                canonical_id=pred.predicate_id,
                canonical_kind="predicate",
                top_kind=route_res.top_kind,
                scope=route_res.scope,
                related_state_ids=related_states,
                bindings=bindings,
                argument_metadata=arg_meta,
                unmapped_modifiers=unmapped,
                route_result=route_res,
            )
            return assertion, route_res.cost_usd + bind_cost

        if sr is not None:
            bindings, arg_meta, unmapped, bind_cost = self._bind_state_roles(local_ctx, mention, sr)
            assertion = ExtractedAssertionV1(
                assertion_id=mention.mention_id,
                target_span=mention.target_span,
                canonical_id=sr.relation_id,
                canonical_kind="state_relation",
                top_kind=route_res.top_kind,
                scope=route_res.scope,
                related_state_ids=(),
                bindings=bindings,
                argument_metadata=arg_meta,
                unmapped_modifiers=unmapped,
                route_result=route_res,
            )
            return assertion, route_res.cost_usd + bind_cost

        # Fallback: selected_id == "NONE" or unknown
        unmapped = tuple(
            UnmappedModifierV1(
                role_hint=a.role_hint,
                text=a.text,
                ref_mention_id=a.ref_mention_id,
                reason="no_canonical_roles",
            )
            for a in mention.arguments
        )
        assertion = ExtractedAssertionV1(
            assertion_id=mention.mention_id,
            target_span=mention.target_span,
            canonical_id="NONE",
            canonical_kind="none",
            top_kind=route_res.top_kind,
            scope=route_res.scope,
            related_state_ids=(),
            bindings=(),
            unmapped_modifiers=unmapped,
            route_result=route_res,
        )
        return assertion, route_res.cost_usd

    def extract(self, text: str) -> ExtractedGraphV1:
        """Decompose `text`, route all mentions via Jev + SUMO, bind canonical roles, and validate."""
        t0 = time.perf_counter()
        if not text or not text.strip():
            return ExtractedGraphV1(text=text, assertions=(), latency_s=0.0)

        decomp = self.decomposer(text)
        _validate_mentions(decomp.mentions)
        if not decomp.mentions:
            return ExtractedGraphV1(
                text=text,
                assertions=(),
                decomposer_model=decomp.model,
                decomposer_cost_usd=decomp.cost_usd,
                jev_cost_usd=0.0,
                total_cost_usd=decomp.cost_usd,
                latency_s=round(time.perf_counter() - t0, 4),
            )

        if len(decomp.mentions) == 1 or self.max_workers == 1:
            pairs = [self._process_mention(text, m) for m in decomp.mentions]
        else:
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(decomp.mentions))) as pool:
                futs = [pool.submit(self._process_mention, text, m) for m in decomp.mentions]
                pairs = [f.result() for f in futs]

        assertions = tuple(a for a, _ in pairs)
        jev_cost = round(sum(c for _, c in pairs), 6)
        total_cost = round(decomp.cost_usd + jev_cost, 6)
        return ExtractedGraphV1(
            text=text,
            assertions=assertions,
            decomposer_model=decomp.model,
            decomposer_cost_usd=decomp.cost_usd,
            jev_cost_usd=jev_cost,
            total_cost_usd=total_cost,
            latency_s=round(time.perf_counter() - t0, 4),
        )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: `python -m linguistic_core \"<text>\"` or `linguistic-core \"<text>\"`."""
    import argparse
    from pathlib import Path

    from linguistic_core.packaged_assets import installed_pack_dir, installed_sumo_db_path

    parser = argparse.ArgumentParser(description="Extract a multi-event/state semantic graph from English text.")
    parser.add_argument("text", help="Sentence or multi-sentence passage to extract.")
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=None,
        help="Path to v2 pack directory (defaults to bundled 0.5.0 pack).",
    )
    parser.add_argument(
        "--sumo-db",
        type=Path,
        default=None,
        help="Path to sumo_plus.db (defaults to bundled SUMO SQLite database).",
    )
    parser.add_argument("--model", default=DEFAULT_DECOMPOSER_MODEL)
    parser.add_argument("--json", action="store_true", help="Emit full JSON instead of a readable summary.")
    args = parser.parse_args(argv)

    pack_dir = args.pack_dir or installed_pack_dir("0.5.0")
    sumo_db = args.sumo_db or installed_sumo_db_path()
    lc = LinguisticCoreV2.load(pack_dir, verify_hashes=True)
    router = JevSumoRouter.from_pack(lc, sumo_db)
    extractor = MultiEventExtractor(lc, router, decomposer=OpenRouterMentionDecomposer(model=args.model))
    graph = extractor.extract(args.text)
    if args.json:
        print(graph.model_dump_json(indent=2))
    else:
        for a in graph.assertions:
            scope_s = f"{a.scope.polarity}/{a.scope.modality}/{a.scope.aspect}"
            binds = ", ".join(
                f"{b.role_definition_id.split('.')[-1]}->{b.filler.filler_id}"
                + (" (event)" if b.filler.filler_kind == "relation_assertion" else "")
                for b in a.bindings
            )
            print(f"[{a.assertion_id}] {a.target_span!r} -> {a.canonical_id} ({scope_s}) | {binds}")
        print(f"Total: {len(graph.assertions)} assertions | cost=${graph.total_cost_usd:.5f} | {graph.latency_s:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
