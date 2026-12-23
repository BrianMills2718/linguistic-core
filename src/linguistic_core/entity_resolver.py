"""ADR-0044 / ADR-0045 / ADR-0046: Reversible SQLite Entity Resolver, Bi-Temporal Bounds, Syndication Dedup, and Hybrid Candidate Generation.

Implements four cleanly separated layers on top of `MultiEventExtractor` and `compare_graphs()`:
1. **Immutable observations & hybrid retrieval:** raw `documents`, `assertions`, `mentions`, and
   attributed `mention_properties` stored in SQLite (`:memory:` or file path) with built-in FTS5
   BM25 name search plus optional `sqlite-vec` + `fastembed` (ONNX CPU, zero PyTorch) vector KNN
   search and event-first role candidate pairing (`generate_candidate_pairs()`).
2. **Reversible identity decisions (`same` / `different` / `uncertain`):** append-only table
   with explicit supersession, functional-property conflict blocking, anti-bridge clustering,
   and constrained clustering (never merging across an active `different` verdict).
3. **Directed entity relations (`lc.state:part_of`, `lc.state:owned_by`, `lc.state:employer`, ...):**
   stored independently of identity so a proper part (`AARO`) can simultaneously be `different`
   from and `lc.state:part_of` its parent (`Department of Defense`).
4. **Generic/quantified concept relations (`equivalent` / `subset` / `superset` / `overlap` / `disjoint`):**
   keeps quantified descriptions (`"any extraterrestrial materials program"`) out of individual
   entity clustering while enabling graded quantifier-aware comparison in `compare_graphs()`.
"""

from __future__ import annotations

import itertools
import json
import re
import sqlite3
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Literal

from datasketch import MinHash, MinHashLSH
from pydantic import BaseModel, ConfigDict

from linguistic_core.jev_sumo_router import OpenRouterJevClient
from linguistic_core.multi_event_extractor import (
    ArgumentMetadataV1,
    ExtractedAssertionV1,
    ExtractedGraphV1,
    QuantifierKind,
    ReferenceKind,
)
from linguistic_core.temporal import (
    TemporalIntervalV1,
    extract_assertion_interval,
    intervals_overlap,
)

if TYPE_CHECKING:
    from linguistic_core.v2_query import LinguisticCoreV2

EmbedFn = Callable[[list[str]], list[list[float]]]
DEFAULT_VECTOR_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_VECTOR_DIM = 384
_FASTEMBED_CACHE: dict[str, Any] = {}

IdentityVerdict = Literal["same", "different", "uncertain"]
ConceptRelation = Literal["equivalent", "subset", "superset", "overlap", "disjoint", "unknown"]

_FUNCTIONAL_RELATIONS = frozenset(
    {
        "lc.state:date_of_birth",
        "lc.state:place_of_birth",
        "lc.state:inception",
    }
)
_DISAMBIGUATING_ATTRIBUTES = frozenset(
    {
        "lc.state:occupation",
        "lc.state:employer",
        "lc.state:educated_at",
        "lc.state:country_of_citizenship",
    }
)
_TIME_VARYING_ATTRIBUTES = frozenset(
    {
        "lc.state:employer",
        "lc.state:occupation",
        "lc.state:member_of",
        "lc.state:owned_by",
    }
)
_MINHASH_NUM_PERM = 128
_MINHASH_SHINGLE_WORDS = 5
_MINHASH_MIN_TOKENS = 8
_DIRECTED_RELATIONS = frozenset(
    {
        "lc.state:part_of",
        "lc.state:has_part",
        "lc.state:owned_by",
        "lc.state:employer",
        "lc.state:member_of",
        "lc.state:followed_by",
        "lc.state:follows",
    }
)
_STOP_WORDS = frozenset({"a", "an", "the", "of", "in", "on", "at", "for", "to", "inc", "corp", "ltd", "llc"})
_PRONOUNS = frozenset(
    {
        "i", "me", "my", "he", "him", "his", "she", "her", "hers",
        "it", "its", "they", "them", "their", "we", "us", "our",
        "this", "that", "these", "those",
    }
)
_ACRONYM_PAREN_RE = re.compile(r"\b([A-Z][A-Za-z0-9\-]+(?:\s+(?:of|for|the|and|on|in|[A-Z][A-Za-z0-9\-]+)){1,7})\s*\(([A-Z]{2,8})\)")
_REV_ACRONYM_RE = re.compile(r"\b([A-Z]{2,8})\s*\(([A-Z][A-Za-z0-9\-]+(?:\s+(?:of|for|the|and|on|in|[A-Z][A-Za-z0-9\-]+)){1,7})\)")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _build_doc_minhash(text: str, *, num_perm: int = _MINHASH_NUM_PERM) -> MinHash | None:
    """Compute a 5-word shingle MinHash signature via `datasketch` for syndication deduplication."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if len(tokens) < _MINHASH_MIN_TOKENS:
        return None
    shingles = {
        " ".join(tokens[i : i + _MINHASH_SHINGLE_WORDS])
        for i in range(len(tokens) - _MINHASH_SHINGLE_WORDS + 1)
    }
    if not shingles:
        return None
    mh = MinHash(num_perm=num_perm)
    for sh in sorted(shingles):
        mh.update(sh.encode("utf-8"))
    return mh


def normalize_mention_text(text: str) -> str:
    """Lowercase, strip punctuation/articles/corporate suffixes for blocking & key lookup."""
    toks = [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP_WORDS]
    return " ".join(toks) if toks else text.strip().lower()


def _is_bare_pronoun(text: str) -> bool:
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return bool(toks) and all(t in _PRONOUNS for t in toks)


def extract_explicit_acronyms(text: str) -> tuple[tuple[str, str], ...]:
    """Extract text-grounded acronym pairs like 'Department of Defense (DoD)' or 'AARO (All-domain...)'."""
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for m in _ACRONYM_PAREN_RE.finditer(text):
        long_form, short_form = m.group(1).strip(), m.group(2).strip()
        pair = (short_form, long_form)
        if pair not in seen:
            seen.add(pair)
            found.append(pair)
    for m in _REV_ACRONYM_RE.finditer(text):
        short_form, long_form = m.group(1).strip(), m.group(2).strip()
        pair = (short_form, long_form)
        if pair not in seen:
            seen.add(pair)
            found.append(pair)
    return tuple(found)


def _pack_vector(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *(float(x) for x in vec))


def _default_fastembed_fn(model_name: str = DEFAULT_VECTOR_MODEL) -> EmbedFn:
    """Lazy-load an ONNX CPU `fastembed.TextEmbedding` singleton (requires `linguistic-core[vector]`)."""
    try:
        from fastembed import TextEmbedding
    except ImportError as exc:
        raise ImportError(
            "Vector candidate retrieval requires optional extra `linguistic-core[vector]` "
            "(install `sqlite-vec` and `fastembed`)."
        ) from exc

    model = _FASTEMBED_CACHE.get(model_name)
    if model is None:
        model = TextEmbedding(model_name=model_name)
        _FASTEMBED_CACHE[model_name] = model

    def _embed(texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return [vec.tolist() for vec in model.embed(texts)]

    return _embed


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CandidatePairV1(_Strict):
    """Deduplicated entity or concept candidate pair proposed for adjudication (never auto-merged)."""

    text_a: str
    context_a: str
    text_b: str
    context_b: str
    kind: Literal["individual", "concept"] = "individual"
    channels: tuple[str, ...] = ()
    score: float = 0.0


class EntityRelationEdgeV1(_Strict):
    subject_key: str
    relation_id: str
    object_key: str
    doc_id: str
    evidence: str = ""
    valid_at: str | None = None
    invalid_at: str | None = None
    created_at: str = ""
    expired_at: str | None = None


class ResolutionSnapshotV1(_Strict):
    """Frozen, deterministic entity & concept resolution snapshot consumed read-only by `compare_graphs()`."""

    version_id: int = 1
    cluster_by_doc_mention: dict[tuple[str, str], str] = {}
    cluster_by_norm: dict[str, str] = {}
    local_antecedents: dict[tuple[str, str], str] = {}
    local_antecedents_by_assertion: dict[tuple[str, str, str], str] = {}
    entity_relations: tuple[EntityRelationEdgeV1, ...] = ()
    concept_relations: dict[tuple[str, str], ConceptRelation] = {}
    blocked_merges: tuple[tuple[str, str, str], ...] = ()
    assertion_intervals: dict[tuple[str, str], TemporalIntervalV1] = {}
    syndication_groups: dict[str, str] = {}
    independent_source_count: int = 0

    def get_assertion_interval(self, doc_id: str | None, assertion_id: str) -> TemporalIntervalV1 | None:
        if doc_id is None:
            return None
        return self.assertion_intervals.get((doc_id, assertion_id))

    def resolve_local_text(
        self,
        text: str,
        *,
        doc_id: str | None = None,
        assertion_id: str | None = None,
    ) -> str:
        """Resolve a verified document-local antecedent (assertion-scoped first, then unambiguous doc-wide)."""
        if doc_id is not None:
            key = text.strip().lower()
            if assertion_id is not None:
                scoped = self.local_antecedents_by_assertion.get((doc_id, assertion_id, key))
                if scoped:
                    return scoped
            ant = self.local_antecedents.get((doc_id, key))
            if ant:
                return ant
        return text

    def resolve_entity_id(self, text: str, *, doc_id: str | None = None) -> str | None:
        resolved = self.resolve_local_text(text, doc_id=doc_id)
        if _is_bare_pronoun(resolved):
            return None
        norm = normalize_mention_text(resolved)
        if not norm:
            return None
        if doc_id is not None:
            hit = self.cluster_by_doc_mention.get((doc_id, norm))
            if hit is not None:
                return hit
        return self.cluster_by_norm.get(norm)

    def entities_match(
        self,
        a: str,
        b: str,
        *,
        doc_a: str | None = None,
        doc_b: str | None = None,
    ) -> bool:
        ea = self.resolve_entity_id(a, doc_id=doc_a)
        eb = self.resolve_entity_id(b, doc_id=doc_b)
        return ea is not None and eb is not None and ea == eb

    def concept_relation(self, a: str, b: str) -> ConceptRelation:
        na = normalize_mention_text(a)
        nb = normalize_mention_text(b)
        if not na or not nb:
            return "unknown"
        if na == nb:
            return "equivalent"
        direct = self.concept_relations.get((na, nb))
        if direct is not None:
            return direct
        rev = self.concept_relations.get((nb, na))
        if rev == "subset":
            return "superset"
        if rev == "superset":
            return "subset"
        if rev is not None:
            return rev
        return "unknown"

    def is_related(
        self,
        a: str,
        b: str,
        *,
        relation_id: str = "lc.state:part_of",
        doc_a: str | None = None,
        doc_b: str | None = None,
        directed: bool = True,
    ) -> bool:
        ea = self.resolve_entity_id(a, doc_id=doc_a) or normalize_mention_text(a)
        eb = self.resolve_entity_id(b, doc_id=doc_b) or normalize_mention_text(b)
        for edge in self.entity_relations:
            if edge.relation_id != relation_id:
                continue
            es = self.cluster_by_norm.get(edge.subject_key, edge.subject_key)
            eo = self.cluster_by_norm.get(edge.object_key, edge.object_key)
            if es == ea and eo == eb:
                return True
            if not directed and es == eb and eo == ea:
                return True
        return False


class JevEntityAdjudicator:
    """Optional batched Jev adjudicator for ambiguous entity pairs and generic/quantified concepts."""

    def __init__(self, client: OpenRouterJevClient | None = None) -> None:
        self.client = client or OpenRouterJevClient()

    def adjudicate_identity_pairs(
        self,
        pairs: list[tuple[str, str, str, str]],
        *,
        min_prob: float = 0.65,
    ) -> tuple[list[tuple[str, str, IdentityVerdict, float, Literal["none", "a_part_of_b", "b_part_of_a"]]], float]:
        """Adjudicate `(text_a, ctx_a, text_b, ctx_b)` pairs in batched Jev `choose_many()` calls.

        Returns `(results, total_cost_usd)` where each result is
        `(text_a, text_b, identity_verdict, confidence, part_of_direction)`.
        """
        if not pairs:
            return [], 0.0
        criteria = {
            "SAME": "Both expressions refer to the exact same specific person, organization, project, or individual entity.",
            "A_PART_OF_B": "They are DIFFERENT entities, and A is an organizational unit, office, personnel, or component inside B (e.g., A='AARO', B='Department of Defense').",
            "B_PART_OF_A": "They are DIFFERENT entities, and B is an organizational unit, office, personnel, or component inside A (e.g., A='the U.S.', B='Roswell Army Air Field personnel').",
            "DIFFERENT": "They refer to two distinct, separate entities with no part-whole relation (or homonyms with conflicting facts).",
            "UNCERTAIN": "There is not enough context to decide reliably whether they are the same or different.",
        }
        results: list[tuple[str, str, IdentityVerdict, float, Literal["none", "a_part_of_b", "b_part_of_a"]]] = []
        total_cost = 0.0
        chunk_size = 10
        for start in range(0, len(pairs), chunk_size):
            chunk = pairs[start : start + chunk_size]
            state_lines = ["Compare each pair of entity mentions in their original contexts:"]
            questions: dict[str, tuple[str, dict[str, str]]] = {}
            for idx, (ta, ca, tb, cb) in enumerate(chunk):
                state_lines.append(
                    f"[Pair {idx}] A={ta!r} (context: {ca[:240]!r}) | B={tb!r} (context: {cb[:240]!r})"
                )
                questions[f"p_{idx}"] = (
                    f"For Pair {idx}: Do A={ta!r} and B={tb!r} refer to the SAME specific individual/organization, "
                    f"is A_PART_OF_B, is B_PART_OF_A, are they DIFFERENT, or is it UNCERTAIN?",
                    criteria,
                )
            answers, cost, _lat = self.client.choose_many(state="\n".join(state_lines), questions=questions)
            total_cost += cost
            for idx, (ta, _ca, tb, _cb) in enumerate(chunk):
                ans = answers[f"p_{idx}"]
                prob = float(ans.probabilities.get(ans.choice, 0.0))
                if prob < min_prob or ans.choice == "UNCERTAIN":
                    results.append((ta, tb, "uncertain", prob, "none"))
                elif ans.choice == "SAME":
                    results.append((ta, tb, "same", prob, "none"))
                elif ans.choice == "A_PART_OF_B":
                    results.append((ta, tb, "different", prob, "a_part_of_b"))
                elif ans.choice == "B_PART_OF_A":
                    results.append((ta, tb, "different", prob, "b_part_of_a"))
                else:
                    results.append((ta, tb, "different", prob, "none"))
        return results, round(total_cost, 6)

    def adjudicate_concept_pairs(
        self,
        pairs: list[tuple[str, str, str, str]],
        *,
        min_prob: float = 0.60,
    ) -> tuple[list[tuple[str, str, ConceptRelation, float]], float]:
        """Adjudicate generic/quantified noun-phrase pairs `(text_a, ctx_a, text_b, ctx_b)`."""
        if not pairs:
            return [], 0.0
        criteria = {
            "EQUIVALENT": "Both phrases describe the same category or class of things in these passages.",
            "SUBSET": "Phrase A describes a narrower/more specific case inside Phrase B's broader category (e.g., 'a secret UFO retrieval program' inside 'any extraterrestrial reverse-engineering programs').",
            "SUPERSET": "Phrase A describes a broader category that contains Phrase B as a narrower case.",
            "OVERLAP": "The two categories substantially overlap in what they refer to in these passages (e.g., 'UFO programs' and 'UAP technologies').",
            "DISJOINT": "The two phrases describe unrelated or non-overlapping topics/categories (e.g., 'Soviet nuclear tests' vs 'verifiable information').",
            "UNKNOWN": "Insufficient context to tell whether the categories overlap.",
        }
        results: list[tuple[str, str, ConceptRelation, float]] = []
        total_cost = 0.0
        chunk_size = 10
        for start in range(0, len(pairs), chunk_size):
            chunk = pairs[start : start + chunk_size]
            state_lines = ["Classify the semantic category relation between each pair of noun phrases:"]
            questions: dict[str, tuple[str, dict[str, str]]] = {}
            for idx, (ta, ca, tb, cb) in enumerate(chunk):
                state_lines.append(
                    f"[Pair {idx}] A={ta!r} (context: {ca[:220]!r}) | B={tb!r} (context: {cb[:220]!r})"
                )
                questions[f"c_{idx}"] = (
                    f"For Pair {idx}: How does the category/description A={ta!r} relate to B={tb!r}?",
                    criteria,
                )
            answers, cost, _lat = self.client.choose_many(state="\n".join(state_lines), questions=questions)
            total_cost += cost
            for idx, (ta, _ca, tb, _cb) in enumerate(chunk):
                ans = answers[f"c_{idx}"]
                prob = float(ans.probabilities.get(ans.choice, 0.0))
                rel_map: dict[str, ConceptRelation] = {
                    "EQUIVALENT": "equivalent",
                    "SUBSET": "subset",
                    "SUPERSET": "superset",
                    "OVERLAP": "overlap",
                    "DISJOINT": "disjoint",
                    "UNKNOWN": "unknown",
                }
                rel: ConceptRelation = rel_map.get(ans.choice, "unknown") if prob >= min_prob else "unknown"
                results.append((ta, tb, rel, prob))
        return results, round(total_cost, 6)


class EntityResolver:
    """Reversible SQLite-backed entity & concept resolver (ADR-0044 / ADR-0045 / ADR-0046).

    Supports both ephemeral (`database=":memory:"`) and persistent (`database="corpus.sqlite"`)
    mode with identical semantics: immutable observations, Graphiti-style 4-timestamp bi-temporal
    bounds (`valid_at`, `invalid_at`, `created_at`, `expired_at`), `datasketch` MinHash LSH
    syndication deduplication, append-only decisions with supersession, anti-bridge constrained
    clustering, and frozen `ResolutionSnapshotV1` output.
    """

    def __init__(
        self,
        database: str | Path = ":memory:",
        *,
        syndication_threshold: float = 0.55,
        enable_vectors: bool = False,
        embed_fn: EmbedFn | None = None,
        vector_model: str = DEFAULT_VECTOR_MODEL,
        vector_dim: int = DEFAULT_VECTOR_DIM,
    ) -> None:
        self.database = str(database)
        self.syndication_threshold = float(syndication_threshold)
        self.enable_vectors = bool(enable_vectors)
        self.vector_model = vector_model
        self.vector_dim = int(vector_dim)
        self._embed_fn: EmbedFn | None = embed_fn
        self._conn = sqlite3.connect(self.database)
        self._conn.row_factory = sqlite3.Row
        self._version = 0
        self._lsh = MinHashLSH(threshold=self.syndication_threshold, num_perm=_MINHASH_NUM_PERM)
        self._doc_syndication_group: dict[str, str] = {}
        if self.enable_vectors:
            try:
                self._load_sqlite_vec()
                if self._embed_fn is None:
                    self._embed_fn = _default_fastembed_fn(self.vector_model)
            except Exception:
                self._conn.close()
                raise
        self._init_schema()
        self._rebuild_lsh_index()

    def _load_sqlite_vec(self) -> None:
        try:
            import sqlite_vec
        except ImportError as exc:
            raise ImportError(
                "Vector candidate retrieval requires optional extra `linguistic-core[vector]` "
                "(install `sqlite-vec` and `fastembed`)."
            ) from exc
        self._conn.enable_load_extension(True)
        try:
            sqlite_vec.load(self._conn)
        finally:
            self._conn.enable_load_extension(False)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "EntityResolver":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _ensure_columns(self, table: str, columns: dict[str, str]) -> None:
        cur = self._conn.cursor()
        existing = {str(r["name"]) for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        for col, col_type in columns.items():
            if col not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                source_label TEXT NOT NULL,
                text TEXT NOT NULL,
                published_at TEXT,
                syndication_group_id TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS assertions (
                doc_id TEXT NOT NULL,
                assertion_id TEXT NOT NULL,
                canonical_id TEXT NOT NULL,
                polarity TEXT NOT NULL,
                valid_at TEXT,
                invalid_at TEXT,
                created_at TEXT NOT NULL,
                expired_at TEXT,
                PRIMARY KEY (doc_id, assertion_id)
            );
            CREATE TABLE IF NOT EXISTS mentions (
                mention_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                assertion_id TEXT NOT NULL,
                role_def_id TEXT NOT NULL,
                surface_text TEXT NOT NULL,
                normalized_text TEXT NOT NULL,
                reference_kind TEXT NOT NULL,
                quantifier TEXT NOT NULL,
                antecedent_text TEXT,
                type_hints_json TEXT NOT NULL,
                context_snippet TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS mentions_fts USING fts5(
                mention_id UNINDEXED,
                surface_text,
                context_snippet
            );
            CREATE TABLE IF NOT EXISTS entity_mentions (
                entity_row_id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT NOT NULL,
                normalized_text TEXT NOT NULL,
                display_text TEXT NOT NULL,
                reference_kind TEXT NOT NULL,
                context_snippet TEXT NOT NULL,
                UNIQUE(doc_id, normalized_text)
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS entities_fts USING fts5(
                entity_row_id UNINDEXED,
                display_text,
                normalized_text
            );
            CREATE TABLE IF NOT EXISTS mention_properties (
                prop_id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT NOT NULL,
                subject_norm TEXT NOT NULL,
                relation_id TEXT NOT NULL,
                value_text TEXT NOT NULL,
                assertion_id TEXT NOT NULL,
                valid_at TEXT,
                invalid_at TEXT,
                created_at TEXT,
                expired_at TEXT
            );
            CREATE TABLE IF NOT EXISTS identity_decisions (
                decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_a TEXT NOT NULL,
                key_b TEXT NOT NULL,
                verdict TEXT NOT NULL,
                confidence REAL NOT NULL,
                method TEXT NOT NULL,
                evidence TEXT NOT NULL,
                superseded_by INTEGER,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS entity_relations (
                rel_id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_key TEXT NOT NULL,
                relation_id TEXT NOT NULL,
                object_key TEXT NOT NULL,
                doc_id TEXT NOT NULL,
                evidence TEXT NOT NULL,
                valid_at TEXT,
                invalid_at TEXT,
                created_at TEXT,
                expired_at TEXT
            );
            CREATE TABLE IF NOT EXISTS concept_decisions (
                cid INTEGER PRIMARY KEY AUTOINCREMENT,
                concept_a TEXT NOT NULL,
                concept_b TEXT NOT NULL,
                relation TEXT NOT NULL,
                confidence REAL NOT NULL,
                method TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        # Forward-migrate existing ADR-0044 SQLite databases safely
        self._ensure_columns("documents", {"published_at": "TEXT", "syndication_group_id": "TEXT"})
        self._ensure_columns(
            "mention_properties",
            {"valid_at": "TEXT", "invalid_at": "TEXT", "created_at": "TEXT", "expired_at": "TEXT"},
        )
        self._ensure_columns(
            "entity_relations",
            {"valid_at": "TEXT", "invalid_at": "TEXT", "created_at": "TEXT", "expired_at": "TEXT"},
        )
        if self.enable_vectors:
            cur.execute(
                f"CREATE VIRTUAL TABLE IF NOT EXISTS mention_vectors "
                f"USING vec0(embedding float[{self.vector_dim}] distance_metric=cosine)"
            )
        self._conn.commit()

    def _rebuild_lsh_index(self) -> None:
        cur = self._conn.cursor()
        for r in cur.execute("SELECT doc_id, text, syndication_group_id FROM documents ORDER BY created_at, doc_id").fetchall():
            doc_id = str(r["doc_id"])
            group_id = str(r["syndication_group_id"] or f"story_{doc_id}")
            self._doc_syndication_group[doc_id] = group_id
            mh = _build_doc_minhash(str(r["text"]))
            if mh is not None and doc_id not in self._lsh:
                self._lsh.insert(doc_id, mh)

    def _assign_syndication_group(self, doc_id: str, text: str) -> str:
        mh = _build_doc_minhash(text)
        if doc_id in self._lsh:
            self._lsh.remove(doc_id)
        group_id = f"story_{doc_id}"
        if mh is not None:
            matches = [m for m in self._lsh.query(mh) if m != doc_id]
            if matches:
                # Deterministic oldest/lowest group ID
                group_id = sorted(self._doc_syndication_group.get(m, f"story_{m}") for m in matches)[0]
            self._lsh.insert(doc_id, mh)
        self._doc_syndication_group[doc_id] = group_id
        return group_id

    def ingest_graph(
        self,
        doc_id: str,
        graph: ExtractedGraphV1,
        *,
        source_label: str = "",
        published_at: str | None = None,
    ) -> int:
        """Append immutable observations (mentions, temporal intervals, acronyms, properties) from `graph`."""
        now = _now_iso()
        cur = self._conn.cursor()
        synd_group = self._assign_syndication_group(doc_id, graph.text)
        cur.execute(
            "INSERT OR REPLACE INTO documents(doc_id, source_label, text, published_at, syndication_group_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (doc_id, source_label or doc_id, graph.text, published_at, synd_group, now),
        )

        # Extract text-grounded acronyms (e.g., "Department of Defense (DoD)", "National Basketball Association (NBA)")
        for short_f, long_f in extract_explicit_acronyms(graph.text):
            self.record_identity_decision(
                short_f,
                long_f,
                "same",
                confidence=0.98,
                method="explicit_text_acronym",
                evidence=f"doc={doc_id}: explicit parenthetical acronym",
            )
            combined = f"{long_f} {short_f}"
            self.record_identity_decision(
                combined,
                short_f,
                "same",
                confidence=0.98,
                method="explicit_text_acronym",
                evidence=f"doc={doc_id}: combined parenthetical acronym",
            )
            self.record_identity_decision(
                combined,
                long_f,
                "same",
                confidence=0.98,
                method="explicit_text_acronym",
                evidence=f"doc={doc_id}: combined parenthetical acronym",
            )

        # Remove any stale FTS5 rows for this doc_id before re-inserting so re-ingest never duplicates FTS entries
        cur.execute(
            "DELETE FROM mentions_fts WHERE mention_id IN (SELECT mention_id FROM mentions WHERE doc_id = ?)",
            (doc_id,),
        )

        inserted = 0
        for a in graph.assertions:
            meta_by_key: dict[tuple[str, str], ArgumentMetadataV1] = {
                (m.role_definition_id, m.surface_text): m for m in a.argument_metadata
            }
            ctx = a.route_result.sentence or graph.text[:240]
            interval = extract_assertion_interval(a, reference_time=published_at)
            valid_at = interval.valid_at if interval else None
            invalid_at = interval.invalid_at if interval else None

            # Record bi-temporal assertion metadata (never auto-expires competing sources!)
            cur.execute(
                "INSERT OR REPLACE INTO assertions("
                "doc_id, assertion_id, canonical_id, polarity, valid_at, invalid_at, created_at, expired_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
                (doc_id, a.assertion_id, a.canonical_id, a.scope.polarity, valid_at, invalid_at, now),
            )

            # Record raw attributed properties from persistent state assertions
            if a.canonical_kind == "state_relation" and a.scope.polarity == "affirmed" and len(a.bindings) >= 2:
                refs = [b for b in a.bindings if b.filler.filler_kind == "reference"]
                if len(refs) >= 2:
                    subj_txt = refs[0].filler.filler_id
                    obj_txt = refs[1].filler.filler_id
                    subj_meta = meta_by_key.get((refs[0].role_definition_id, subj_txt))
                    if subj_meta and subj_meta.antecedent_text:
                        subj_txt = subj_meta.antecedent_text
                    if not _is_bare_pronoun(subj_txt):
                        subj_norm = normalize_mention_text(subj_txt)
                        cur.execute(
                            "INSERT INTO mention_properties("
                            "doc_id, subject_norm, relation_id, value_text, assertion_id, valid_at, invalid_at, created_at, expired_at"
                            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                            (doc_id, subj_norm, a.canonical_id, obj_txt.strip(), a.assertion_id, valid_at, invalid_at, now),
                        )
                        if a.canonical_id in _DIRECTED_RELATIONS and not _is_bare_pronoun(obj_txt):
                            self.record_entity_relation(
                                subj_txt,
                                a.canonical_id,
                                obj_txt,
                                doc_id=doc_id,
                                evidence=f"{a.assertion_id}:{a.target_span}",
                                valid_at=valid_at,
                                invalid_at=invalid_at,
                            )

            for idx, b in enumerate(a.bindings):
                if b.filler.filler_kind != "reference":
                    continue
                surf = b.filler.filler_id.strip()
                if not surf:
                    continue
                meta = meta_by_key.get((b.role_definition_id, surf))
                rk: ReferenceKind = meta.reference_kind if meta else "unknown"
                qk: QuantifierKind = meta.quantifier if meta else "unknown"
                ant = meta.antecedent_text if meta else None
                hints = list(meta.type_hints) if meta else []
                mid = f"{doc_id}:{a.assertion_id}:{idx}"
                norm = normalize_mention_text(ant or surf)
                cur.execute(
                    "INSERT OR REPLACE INTO mentions("
                    "mention_id, doc_id, assertion_id, role_def_id, surface_text, normalized_text, "
                    "reference_kind, quantifier, antecedent_text, type_hints_json, context_snippet"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (mid, doc_id, a.assertion_id, b.role_definition_id, surf, norm, rk, qk, ant, json.dumps(hints), ctx),
                )
                cur.execute(
                    "INSERT INTO mentions_fts(mention_id, surface_text, context_snippet) VALUES (?, ?, ?)",
                    (mid, surf, ctx),
                )
                inserted += 1

        # Deduplicated per-(doc_id, normalized_text) entity index for name-weighted BM25 + optional sqlite-vec KNN
        pending_vec_rows: list[tuple[int, str]] = []
        seen_entity_norms: set[str] = set()
        for a in graph.assertions:
            meta_by_key = {(m.role_definition_id, m.surface_text): m for m in a.argument_metadata}
            ctx = a.route_result.sentence or graph.text[:240]
            for b in a.bindings:
                if b.filler.filler_kind != "reference":
                    continue
                surf = b.filler.filler_id.strip()
                if not surf:
                    continue
                meta = meta_by_key.get((b.role_definition_id, surf))
                rk_e: ReferenceKind = meta.reference_kind if meta else "unknown"
                ant_e = meta.antecedent_text if meta else None
                disp = (ant_e or surf).strip()
                if _is_bare_pronoun(disp):
                    continue
                norm_e = normalize_mention_text(disp)
                if not norm_e or norm_e in seen_entity_norms:
                    continue
                seen_entity_norms.add(norm_e)
                existing = cur.execute(
                    "SELECT entity_row_id FROM entity_mentions WHERE doc_id = ? AND normalized_text = ?",
                    (doc_id, norm_e),
                ).fetchone()
                if existing is not None:
                    continue
                cur.execute(
                    "INSERT INTO entity_mentions(doc_id, normalized_text, display_text, reference_kind, context_snippet) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (doc_id, norm_e, disp, rk_e, ctx),
                )
                row_id = int(cur.lastrowid or 0)
                cur.execute(
                    "INSERT INTO entities_fts(entity_row_id, display_text, normalized_text) VALUES (?, ?, ?)",
                    (row_id, disp, norm_e),
                )
                if self.enable_vectors and rk_e not in ("generic", "quantified"):
                    pending_vec_rows.append((row_id, f"{disp} | {ctx[:220]}"))

        if self.enable_vectors and pending_vec_rows and self._embed_fn is not None:
            vecs = self._embed_fn([txt for _, txt in pending_vec_rows])
            for (row_id, _txt), vec in zip(pending_vec_rows, vecs):
                cur.execute(
                    "INSERT INTO mention_vectors(rowid, embedding) VALUES (?, ?)",
                    (row_id, _pack_vector(vec)),
                )

        self._conn.commit()
        return inserted

    def record_property(
        self,
        doc_id: str,
        subject_text: str,
        relation_id: str,
        value_text: str,
        *,
        assertion_id: str = "manual",
        valid_at: str | None = None,
        invalid_at: str | None = None,
    ) -> None:
        """Record an attributed structured property on a raw mention (e.g. `lc.state:date_of_birth`)."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO mention_properties("
            "doc_id, subject_norm, relation_id, value_text, assertion_id, valid_at, invalid_at, created_at, expired_at"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
            (
                doc_id,
                normalize_mention_text(subject_text),
                relation_id,
                value_text.strip(),
                assertion_id,
                valid_at,
                invalid_at,
                _now_iso(),
            ),
        )
        self._conn.commit()

    def record_identity_decision(
        self,
        text_a: str,
        text_b: str,
        verdict: IdentityVerdict,
        *,
        confidence: float = 1.0,
        method: str = "manual",
        evidence: str = "",
        supersede_previous: bool = False,
    ) -> int:
        """Append an identity verdict (`same` / `different` / `uncertain`); optionally supersede earlier rows."""
        ka, kb = sorted((normalize_mention_text(text_a), normalize_mention_text(text_b)))
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO identity_decisions(key_a, key_b, verdict, confidence, method, evidence, superseded_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL, ?)",
            (ka, kb, verdict, float(confidence), method, evidence, _now_iso()),
        )
        new_id = int(cur.lastrowid or 0)
        if supersede_previous and new_id:
            cur.execute(
                "UPDATE identity_decisions SET superseded_by = ? "
                "WHERE key_a = ? AND key_b = ? AND decision_id != ? AND superseded_by IS NULL",
                (new_id, ka, kb, new_id),
            )
        self._conn.commit()
        return new_id

    def record_entity_relation(
        self,
        subject_text: str,
        relation_id: str,
        object_text: str,
        *,
        doc_id: str = "",
        evidence: str = "",
        valid_at: str | None = None,
        invalid_at: str | None = None,
    ) -> None:
        """Record a directed entity relation (e.g. `lc.state:part_of`) independently of identity."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO entity_relations("
            "subject_key, relation_id, object_key, doc_id, evidence, valid_at, invalid_at, created_at, expired_at"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
            (
                normalize_mention_text(subject_text),
                relation_id,
                normalize_mention_text(object_text),
                doc_id,
                evidence,
                valid_at,
                invalid_at,
                _now_iso(),
            ),
        )
        self._conn.commit()

    def record_concept_relation(
        self,
        concept_a: str,
        concept_b: str,
        relation: ConceptRelation,
        *,
        confidence: float = 1.0,
        method: str = "manual",
    ) -> None:
        """Record a semantic category relation between generic/quantified noun phrases."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO concept_decisions(concept_a, concept_b, relation, confidence, method, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (normalize_mention_text(concept_a), normalize_mention_text(concept_b), relation, float(confidence), method, _now_iso()),
        )
        self._conn.commit()

    def search_candidates_bm25(self, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """Retrieve candidate mentions via built-in SQLite FTS5 BM25 ranking."""
        toks = [t for t in re.findall(r"[a-zA-Z0-9]+", query) if t.lower() not in _STOP_WORDS and len(t) >= 2]
        if not toks:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in toks[:8])
        cur = self._conn.cursor()
        rows = cur.execute(
            "SELECT m.mention_id, m.doc_id, m.surface_text, m.normalized_text, m.reference_kind, "
            "m.context_snippet, bm25(mentions_fts) AS score "
            "FROM mentions_fts JOIN mentions m ON mentions_fts.mention_id = m.mention_id "
            "WHERE mentions_fts MATCH ? ORDER BY score LIMIT ?",
            (fts_query, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def search_entities_bm25(
        self,
        query: str,
        *,
        limit: int = 8,
        doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve deduplicated entity mentions via name-weighted SQLite FTS5 BM25 (ADR-0046)."""
        toks = [t for t in re.findall(r"[a-zA-Z0-9]+", query) if t.lower() not in _STOP_WORDS and len(t) >= 2]
        if not toks:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in toks[:8])
        cur = self._conn.cursor()
        rows = cur.execute(
            "SELECT e.entity_row_id, e.doc_id, e.normalized_text, e.display_text, e.reference_kind, "
            "e.context_snippet, bm25(entities_fts) AS score "
            "FROM entities_fts JOIN entity_mentions e ON entities_fts.entity_row_id = e.entity_row_id "
            "WHERE entities_fts MATCH ? ORDER BY score LIMIT ?",
            (fts_query, limit * 3 if doc_ids else limit),
        ).fetchall()
        out = [dict(r) for r in rows if doc_ids is None or str(r["doc_id"]) in doc_ids]
        return out[:limit]

    def search_candidates_vector(
        self,
        query_text: str,
        *,
        limit: int = 6,
        max_distance: float = 0.45,
        doc_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve semantically close entity mentions via `sqlite-vec` cosine KNN (ADR-0046)."""
        if not self.enable_vectors or self._embed_fn is None:
            return []
        vecs = self._embed_fn([query_text])
        if not vecs:
            return []
        q_blob = _pack_vector(vecs[0])
        k_fetch = max(limit * 4, 16) if doc_ids else max(limit, 8)
        cur = self._conn.cursor()
        rows = cur.execute(
            "SELECT v.rowid AS entity_row_id, v.distance, e.doc_id, e.normalized_text, e.display_text, "
            "e.reference_kind, e.context_snippet "
            "FROM mention_vectors v JOIN entity_mentions e ON v.rowid = e.entity_row_id "
            "WHERE v.embedding MATCH ? AND k = ? ORDER BY v.distance",
            (q_blob, k_fetch),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            dist = float(r["distance"])
            if dist > max_distance:
                continue
            if doc_ids is not None and str(r["doc_id"]) not in doc_ids:
                continue
            out.append(dict(r))
            if len(out) >= limit:
                break
        return out

    def generate_candidate_pairs(
        self,
        *,
        doc_ids: set[str] | None = None,
        graphs: dict[str, ExtractedGraphV1] | None = None,
        lc: LinguisticCoreV2 | None = None,
        bm25_top_k: int = 5,
        vector_top_k: int = 4,
        max_vector_distance: float = 0.35,
        include_same_doc: bool = True,
    ) -> list[CandidatePairV1]:
        """Hybrid 3-channel candidate generator (ADR-0046): BM25 name + sqlite-vec KNN + event-first role pairing.

        Never auto-merges: returns deduplicated `CandidatePairV1` items for `JevEntityAdjudicator` or review.
        """
        cur = self._conn.cursor()
        snap = self.resolve()
        rows = cur.execute(
            "SELECT entity_row_id, doc_id, normalized_text, display_text, reference_kind, context_snippet "
            "FROM entity_mentions ORDER BY entity_row_id"
        ).fetchall()
        ind_rows = [
            dict(r)
            for r in rows
            if str(r["reference_kind"]) not in ("generic", "quantified")
            and (doc_ids is None or str(r["doc_id"]) in doc_ids)
        ]

        # Key -> (text_a, ctx_a, text_b, ctx_b, kind, set(channels), best_score)
        bucket: dict[tuple[str, str, str], list[Any]] = {}

        def _add(
            ta: str,
            ca: str,
            tb: str,
            cb: str,
            *,
            kind: Literal["individual", "concept"],
            channel: str,
            score: float,
        ) -> None:
            na, nb = normalize_mention_text(ta), normalize_mention_text(tb)
            if not na or not nb or na == nb or _is_bare_pronoun(ta) or _is_bare_pronoun(tb):
                return
            if na <= nb:
                key = (kind, na, nb)
                pair_vals = (ta, ca, tb, cb)
            else:
                key = (kind, nb, na)
                pair_vals = (tb, cb, ta, ca)
            if key not in bucket:
                bucket[key] = [*pair_vals, kind, {channel}, float(score)]
            else:
                bucket[key][5].add(channel)
                bucket[key][6] = max(float(bucket[key][6]), float(score))

        # Channel 1: Name-weighted BM25 across deduplicated entity mentions
        for row in ind_rows:
            d_a = str(row["doc_id"])
            n_a = str(row["normalized_text"])
            disp_a = str(row["display_text"])
            ctx_a = str(row["context_snippet"])
            for hit in self.search_entities_bm25(disp_a, limit=bm25_top_k + 2, doc_ids=doc_ids):
                d_b = str(hit["doc_id"])
                n_b = str(hit["normalized_text"])
                if not include_same_doc and d_a == d_b:
                    continue
                if n_a == n_b or str(hit["reference_kind"]) in ("generic", "quantified"):
                    continue
                if snap.entities_match(disp_a, str(hit["display_text"]), doc_a=d_a, doc_b=d_b):
                    continue
                _add(
                    disp_a,
                    ctx_a,
                    str(hit["display_text"]),
                    str(hit["context_snippet"]),
                    kind="individual",
                    channel="bm25_name",
                    score=1.0,
                )

        # Channel 2: Optional sqlite-vec cosine KNN over context-aware FastEmbed vectors
        if self.enable_vectors and self._embed_fn is not None and ind_rows:
            for row in ind_rows:
                d_a = str(row["doc_id"])
                n_a = str(row["normalized_text"])
                disp_a = str(row["display_text"])
                ctx_a = str(row["context_snippet"])
                rid_a = int(row["entity_row_id"])
                # Query using the already-stored vector blob for rid_a (zero redundant embedding calls!)
                vec_row = cur.execute("SELECT embedding FROM mention_vectors WHERE rowid = ?", (rid_a,)).fetchone()
                if vec_row is None:
                    continue
                k_fetch = max(vector_top_k * 4, 16) if doc_ids else max(vector_top_k + 4, 8)
                v_hits = cur.execute(
                    "SELECT v.rowid AS entity_row_id, v.distance, e.doc_id, e.normalized_text, e.display_text, "
                    "e.reference_kind, e.context_snippet "
                    "FROM mention_vectors v JOIN entity_mentions e ON v.rowid = e.entity_row_id "
                    "WHERE v.embedding MATCH ? AND k = ? ORDER BY v.distance",
                    (vec_row["embedding"], k_fetch),
                ).fetchall()
                added_v = 0
                for vh in v_hits:
                    if int(vh["entity_row_id"]) == rid_a:
                        continue
                    dist = float(vh["distance"])
                    if dist > max_vector_distance:
                        continue
                    d_b = str(vh["doc_id"])
                    if doc_ids is not None and d_b not in doc_ids:
                        continue
                    if not include_same_doc and d_a == d_b:
                        continue
                    n_b = str(vh["normalized_text"])
                    if n_a == n_b or str(vh["reference_kind"]) in ("generic", "quantified"):
                        continue
                    if snap.entities_match(disp_a, str(vh["display_text"]), doc_a=d_a, doc_b=d_b):
                        continue
                    _add(
                        disp_a,
                        ctx_a,
                        str(vh["display_text"]),
                        str(vh["context_snippet"]),
                        kind="individual",
                        channel="vector_knn",
                        score=round(max(0.0, 1.0 - dist), 4),
                    )
                    added_v += 1
                    if added_v >= vector_top_k:
                        break

        # Channel 3: Event-first candidate role pairing via `propose_event_pairs()` (ADR-0048 separation!)
        if graphs is not None and lc is not None:
            from linguistic_core.graph_compare import propose_event_pairs

            slugs = sorted(k for k in graphs if doc_ids is None or k in doc_ids)
            for sa, sb in itertools.combinations(slugs, 2):
                ga, gb = graphs[sa], graphs[sb]
                by_a = {a.assertion_id: a for a in ga.assertions}
                by_b = {b.assertion_id: b for b in gb.assertions}
                for item in propose_event_pairs(lc, ga, gb, resolution=snap, doc_a_id=sa, doc_b_id=sb):
                    if item.shared_frame in ("Statement", "Text_creation", "Communication"):
                        continue
                    aa, ab = by_a[item.assertion_a_id], by_b[item.assertion_b_id]
                    meta_a = {m.surface_text: m for m in aa.argument_metadata}
                    meta_b = {m.surface_text: m for m in ab.argument_metadata}
                    ctx_a = aa.route_result.sentence or ga.text[:200]
                    ctx_b = ab.route_result.sentence or gb.text[:200]
                    for r in item.aligned_roles:
                        if r.filler_match or r.filler_a.startswith("event:") or r.filler_b.startswith("event:"):
                            continue
                        fa = snap.resolve_local_text(r.filler_a, doc_id=sa)
                        fb = snap.resolve_local_text(r.filler_b, doc_id=sb)
                        rk_a = meta_a[r.filler_a].reference_kind if r.filler_a in meta_a else "unknown"
                        rk_b = meta_b[r.filler_b].reference_kind if r.filler_b in meta_b else "unknown"
                        ckind: Literal["individual", "concept"] = (
                            "concept" if (rk_a in ("generic", "quantified") or rk_b in ("generic", "quantified")) else "individual"
                        )
                        _add(fa, ctx_a, fb, ctx_b, kind=ckind, channel="event_role", score=0.9)

        return [
            CandidatePairV1(
                text_a=v[0],
                context_a=v[1],
                text_b=v[2],
                context_b=v[3],
                kind=v[4],
                channels=tuple(sorted(v[5])),
                score=float(v[6]),
            )
            for _k, v in sorted(bucket.items(), key=lambda kv: (-float(kv[1][6]), kv[0]))
        ]

    def _property_conflict(
        self,
        nodes_a: set[tuple[str, str]],
        nodes_b: set[tuple[str, str]],
        props_by_doc_norm: dict[tuple[str, str], dict[str, list[tuple[str, TemporalIntervalV1 | None]]]],
        *,
        allow_disambiguator_guard: bool = True,
    ) -> str | None:
        """Return conflict reason if cluster A and B conflict on functional or uncorroborated disambiguating attributes."""
        vals_a: dict[str, list[tuple[str, TemporalIntervalV1 | None]]] = {}
        for dn in nodes_a:
            for rel, entries in props_by_doc_norm.get(dn, {}).items():
                vals_a.setdefault(rel, []).extend(entries)
        vals_b: dict[str, list[tuple[str, TemporalIntervalV1 | None]]] = {}
        for dn in nodes_b:
            for rel, entries in props_by_doc_norm.get(dn, {}).items():
                vals_b.setdefault(rel, []).extend(entries)

        shared_rels = sorted(set(vals_a) & set(vals_b))
        # 1. Hard functional-property conflict (e.g. conflicting date_of_birth)
        for rel in shared_rels:
            if rel not in _FUNCTIONAL_RELATIONS:
                continue
            sa = {v for v, _ in vals_a[rel]}
            sb = {v for v, _ in vals_b[rel]}
            if sa and sb and not (sa & sb):
                return f"functional_conflict:{rel}({sorted(sa)[0]}!={sorted(sb)[0]})"

        if not allow_disambiguator_guard:
            return None

        # 2. Disambiguating attribute conflict (e.g. surgeon vs software engineer) when no corroborating property matches
        has_corroboration = any(
            bool({v for v, _ in vals_a[r]} & {v for v, _ in vals_b[r]})
            for r in shared_rels
        )
        if not has_corroboration:
            for rel in shared_rels:
                if rel not in _DISAMBIGUATING_ATTRIBUTES:
                    continue
                # Time-varying attributes (e.g. employer) only conflict if their time windows overlap
                overlapping_diff: tuple[str, str] | None = None
                for va, iva in vals_a[rel]:
                    for vb, ivb in vals_b[rel]:
                        if va == vb:
                            continue
                        if rel in _TIME_VARYING_ATTRIBUTES and not intervals_overlap(iva, ivb):
                            continue
                        overlapping_diff = (va, vb)
                        break
                    if overlapping_diff is not None:
                        break
                if overlapping_diff is not None:
                    return f"disjoint_attribute_guard:{rel}({overlapping_diff[0]}!={overlapping_diff[1]})"
        return None

    def resolve(self) -> ResolutionSnapshotV1:
        """Recompute constrained entity clusters from immutable mentions & active decisions.

        Enforces ADR-0044 & ADR-0045 guarantees:
        - Never mutates raw mentions or auto-expires competing sources.
        - Blocks automatic merges on conflicting functional properties or uncorroborated disjoint
          disambiguating attributes (respecting bi-temporal non-overlap for time-varying attributes).
        - Prevents low-information bare-name mentions from bridging incompatible homonym clusters.
        - Never transitively merges across an active `different` verdict.
        """
        self._version += 1
        cur = self._conn.cursor()

        # 1. Load immutable mentions & document-local antecedents (assertion-scoped + unambiguous doc-wide)
        local_ants_candidates: dict[tuple[str, str], set[str]] = {}
        local_ants_by_assertion: dict[tuple[str, str, str], str] = {}
        doc_norm_nodes: set[tuple[str, str]] = set()
        mention_rows = cur.execute(
            "SELECT doc_id, assertion_id, surface_text, normalized_text, reference_kind, antecedent_text FROM mentions"
        ).fetchall()
        for r in mention_rows:
            doc_id = str(r["doc_id"])
            aid = str(r["assertion_id"])
            surf = str(r["surface_text"])
            norm = str(r["normalized_text"])
            rk = str(r["reference_kind"])
            ant = r["antecedent_text"]
            if ant:
                key = surf.strip().lower()
                local_ants_by_assertion[(doc_id, aid, key)] = str(ant)
                local_ants_candidates.setdefault((doc_id, key), set()).add(str(ant))
            if rk in ("generic", "quantified"):
                continue
            if _is_bare_pronoun(ant or surf) or not norm:
                continue
            doc_norm_nodes.add((doc_id, norm))
        # Only expose doc-wide fallback when a pronoun/surface has ONE unambiguous antecedent in the doc
        local_ants: dict[tuple[str, str], str] = {
            k: next(iter(vals)) for k, vals in local_ants_candidates.items() if len(vals) == 1
        }

        # 2. Load raw mention-level properties (with bi-temporal bounds)
        props_by_doc_norm: dict[tuple[str, str], dict[str, list[tuple[str, TemporalIntervalV1 | None]]]] = {}
        for r in cur.execute(
            "SELECT doc_id, subject_norm, relation_id, value_text, valid_at, invalid_at "
            "FROM mention_properties WHERE expired_at IS NULL"
        ).fetchall():
            dn = (str(r["doc_id"]), str(r["subject_norm"]))
            iv = (
                TemporalIntervalV1(valid_at=r["valid_at"], invalid_at=r["invalid_at"])
                if (r["valid_at"] or r["invalid_at"])
                else None
            )
            props_by_doc_norm.setdefault(dn, {}).setdefault(str(r["relation_id"]), []).append(
                (str(r["value_text"]).strip().lower(), iv)
            )
            doc_norm_nodes.add(dn)

        # 3. Load active (non-superseded) identity decisions
        active_same: list[tuple[float, str, str, str]] = []
        active_diff: set[tuple[str, str]] = set()
        for r in cur.execute(
            "SELECT key_a, key_b, verdict, confidence, method FROM identity_decisions WHERE superseded_by IS NULL"
        ).fetchall():
            ka, kb = sorted((str(r["key_a"]), str(r["key_b"])))
            verdict = str(r["verdict"])
            if verdict == "same":
                active_same.append((float(r["confidence"]), ka, kb, str(r["method"])))
            elif verdict == "different":
                active_diff.add((ka, kb))

        # 4. Initialize one cluster per (doc_id, normalized_text) so homonyms stay split unless safe
        sorted_nodes = sorted(doc_norm_nodes)
        node_to_cid: dict[tuple[str, str], int] = {n: i for i, n in enumerate(sorted_nodes)}
        clusters: dict[int, set[tuple[str, str]]] = {i: {n} for i, n in enumerate(sorted_nodes)}
        blocked: list[tuple[str, str, str]] = []

        def _can_merge(
            c1: int,
            c2: int,
            *,
            allow_disambiguator_guard: bool,
        ) -> str | None:
            m1, m2 = clusters[c1], clusters[c2]
            for _, k1 in m1:
                for _, k2 in m2:
                    if tuple(sorted((k1, k2))) in active_diff:
                        return "explicit_different_conflict"
            return self._property_conflict(
                m1,
                m2,
                props_by_doc_norm,
                allow_disambiguator_guard=allow_disambiguator_guard,
            )

        def _try_merge(
            n1: tuple[str, str],
            n2: tuple[str, str],
            reason: str,
            *,
            allow_disambiguator_guard: bool = True,
        ) -> bool:
            c1, c2 = node_to_cid[n1], node_to_cid[n2]
            if c1 == c2:
                return True
            conflict = _can_merge(c1, c2, allow_disambiguator_guard=allow_disambiguator_guard)
            if conflict is not None:
                if conflict == "explicit_different_conflict":
                    blocked.append((n1[1], n2[1], f"explicit_different_conflict({reason})"))
                else:
                    blocked.append((f"{n1[0]}:{n1[1]}", f"{n2[0]}:{n2[1]}", conflict))
                return False
            keep, drop = (c1, c2) if c1 < c2 else (c2, c1)
            for node in clusters[drop]:
                node_to_cid[node] = keep
            clusters[keep].update(clusters[drop])
            del clusters[drop]
            return True

        # 4a. Same-name merges with anti-bridge protection:
        #     (i) Merge attributed mentions first so conflicting homonyms separate cleanly.
        #     (ii) Only attach low-information bare mentions if there is at most ONE compatible cluster.
        by_norm: dict[str, list[tuple[str, str]]] = {}
        for dn in sorted_nodes:
            by_norm.setdefault(dn[1], []).append(dn)

        for norm, dns in sorted(by_norm.items()):
            attributed = [dn for dn in dns if props_by_doc_norm.get(dn)]
            bare = [dn for dn in dns if not props_by_doc_norm.get(dn)]

            # Step (i): pairwise merge compatible attributed mentions
            for i in range(len(attributed)):
                for j in range(i + 1, len(attributed)):
                    _try_merge(attributed[i], attributed[j], f"same_norm:{norm}", allow_disambiguator_guard=True)

            # Collect distinct attributed clusters for this normalized name
            attr_cids = sorted({node_to_cid[dn] for dn in attributed})
            if len(attr_cids) >= 2:
                # Multiple incompatible attributed clusters exist (e.g. surgeon vs software engineer):
                # refuse to let bare zero-attribute mentions bridge them!
                for bnode in bare:
                    blocked.append((f"{bnode[0]}:{norm}", f"clusters={len(attr_cids)}", f"ambiguous_bridge:{norm}"))
            elif len(attr_cids) == 1:
                anchor = attributed[0]
                for bnode in bare:
                    _try_merge(anchor, bnode, f"same_norm:{norm}", allow_disambiguator_guard=True)
            else:
                # All bare mentions with no conflicts
                for i in range(len(bare) - 1):
                    _try_merge(bare[0], bare[i + 1], f"same_norm:{norm}", allow_disambiguator_guard=True)

        # 4b. Apply explicit active `same` decisions in descending confidence order
        for conf, ka, kb, method in sorted(active_same, key=lambda x: (-x[0], x[1], x[2])):
            nodes_a = by_norm.get(ka, [])
            nodes_b = by_norm.get(kb, [])
            if not nodes_a or not nodes_b:
                continue
            for na in nodes_a:
                for nb in nodes_b:
                    # Explicit `same` decisions still respect hard functional conflicts and explicit `different`
                    _try_merge(na, nb, f"{method}:{conf:.2f}", allow_disambiguator_guard=False)

        # 5. Materialize deterministic frozen entity IDs
        cid_to_eid: dict[int, str] = {}
        for idx, cid in enumerate(sorted(clusters), start=1):
            cid_to_eid[cid] = f"ent_{idx:04d}"

        cluster_by_doc_mention: dict[tuple[str, str], str] = {
            dn: cid_to_eid[cid] for dn, cid in node_to_cid.items()
        }
        norm_to_eids: dict[str, set[str]] = {}
        for (_, norm), eid in cluster_by_doc_mention.items():
            norm_to_eids.setdefault(norm, set()).add(eid)
        cluster_by_norm: dict[str, str] = {
            norm: next(iter(eids)) for norm, eids in norm_to_eids.items() if len(eids) == 1
        }
        for _conf, ka, kb, _method in sorted(active_same, key=lambda x: (-x[0], x[1], x[2])):
            if (ka, kb) in active_diff:
                continue
            ea = cluster_by_norm.get(ka)
            eb = cluster_by_norm.get(kb)
            if ea and not eb:
                cluster_by_norm[kb] = ea
            elif eb and not ea:
                cluster_by_norm[ka] = eb

        # 6. Load directed entity relations, concept decisions, assertion intervals, and syndication groups
        rel_edges = tuple(
            EntityRelationEdgeV1(
                subject_key=str(r["subject_key"]),
                relation_id=str(r["relation_id"]),
                object_key=str(r["object_key"]),
                doc_id=str(r["doc_id"]),
                evidence=str(r["evidence"]),
                valid_at=r["valid_at"],
                invalid_at=r["invalid_at"],
                created_at=str(r["created_at"] or ""),
                expired_at=r["expired_at"],
            )
            for r in cur.execute(
                "SELECT subject_key, relation_id, object_key, doc_id, evidence, valid_at, invalid_at, created_at, expired_at "
                "FROM entity_relations WHERE expired_at IS NULL"
            ).fetchall()
        )
        concept_map: dict[tuple[str, str], ConceptRelation] = {}
        for r in cur.execute("SELECT concept_a, concept_b, relation FROM concept_decisions ORDER BY cid").fetchall():
            concept_map[(str(r["concept_a"]), str(r["concept_b"]))] = str(r["relation"])  # type: ignore[assignment]

        assertion_intervals: dict[tuple[str, str], TemporalIntervalV1] = {}
        for r in cur.execute(
            "SELECT doc_id, assertion_id, valid_at, invalid_at FROM assertions WHERE expired_at IS NULL"
        ).fetchall():
            if r["valid_at"] or r["invalid_at"]:
                assertion_intervals[(str(r["doc_id"]), str(r["assertion_id"]))] = TemporalIntervalV1(
                    valid_at=r["valid_at"],
                    invalid_at=r["invalid_at"],
                )

        synd_groups: dict[str, str] = {}
        for r in cur.execute("SELECT doc_id, syndication_group_id FROM documents").fetchall():
            doc_id = str(r["doc_id"])
            synd_groups[doc_id] = str(r["syndication_group_id"] or f"story_{doc_id}")

        return ResolutionSnapshotV1(
            version_id=self._version,
            cluster_by_doc_mention=cluster_by_doc_mention,
            cluster_by_norm=cluster_by_norm,
            local_antecedents=local_ants,
            local_antecedents_by_assertion=local_ants_by_assertion,
            entity_relations=rel_edges,
            concept_relations=concept_map,
            blocked_merges=tuple(blocked),
            assertion_intervals=assertion_intervals,
            syndication_groups=synd_groups,
            independent_source_count=len(set(synd_groups.values())),
        )
