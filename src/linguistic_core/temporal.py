"""ADR-0045: Bi-temporal interval normalization built on off-the-shelf `dateparser`.

Normalizes explicit years, month-year spans, open/closed ranges (`since 2019`,
`until 2023`, `from 2019 to 2022`), and relative expressions (`last year`, `yesterday`)
anchored to a document's `published_at` reference time into canonical ISO-8601
`TemporalIntervalV1(valid_at, invalid_at)` bounds.
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

import dateparser
from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from linguistic_core.multi_event_extractor import ExtractedAssertionV1

_MONTH_NAMES = (
    "january|february|march|april|may|june|july|august|september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)
_MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

_ISO_DATE_RE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})\s*$")
_DECADE_RE = re.compile(r"^\s*(?:in\s+(?:the\s+)?|during\s+(?:the\s+)?)?(\d{3})0s\s*$", flags=re.IGNORECASE)
_YEAR_ONLY_RE = re.compile(r"^\s*(?:in\s+|during\s+|circa\s+|around\s+)?(\d{4})\s*$", flags=re.IGNORECASE)
_MONTH_YEAR_RE = re.compile(
    rf"^\s*(?:in\s+|during\s+)?({_MONTH_NAMES})\.?\s*,?\s*(\d{{4}})\s*$",
    flags=re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"^\s*(?:from\s+|between\s+)?(.+?)\s+(?:to|through|until|and|-|–|—)\s+(.+?)\s*$",
    flags=re.IGNORECASE,
)
_SINCE_RE = re.compile(r"^\s*(?:since|from|starting\s+(?:in|on)?)\s+(.+?)\s*$", flags=re.IGNORECASE)
_AFTER_RE = re.compile(r"^\s*after\s+(.+?)\s*$", flags=re.IGNORECASE)
_UNTIL_RE = re.compile(r"^\s*(?:until|through|up\s+to|by)\s+(.+?)\s*$", flags=re.IGNORECASE)
_BEFORE_RE = re.compile(r"^\s*(?:before|prior\s+to)\s+(.+?)\s*$", flags=re.IGNORECASE)
_BARE_DURATION_RE = re.compile(r"^\s*(?:for\s+)?\d+\s+(?:days?|weeks?|months?|years?)\s*$", flags=re.IGNORECASE)
_REL_YEAR_RE = re.compile(r"\b(last|this|next)\s+year\b", flags=re.IGNORECASE)
_REL_MONTH_RE = re.compile(r"\b(last|this|next)\s+month\b", flags=re.IGNORECASE)
_AMBIGUOUS_SINGLE_WORDS = frozenset({"may", "march", "sat", "sun", "mon", "tue", "wed", "thu", "fri", "now"})
_TEMPORAL_ROLE_HINTS = frozenset({"time", "temporal", "date", "when", "argm-tmp", "tmp", "year", "period", "duration"})


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TemporalIntervalV1(_Strict):
    """Real-world validity window (`valid_at` .. `invalid_at`) in canonical ISO-8601 `YYYY-MM-DD`."""

    valid_at: str | None = None
    invalid_at: str | None = None
    raw_text: str = ""

    def is_bounded(self) -> bool:
        return self.valid_at is not None or self.invalid_at is not None


def _coerce_reference_dt(reference_time: str | datetime | None) -> datetime | None:
    if reference_time is None:
        return None
    if isinstance(reference_time, datetime):
        return reference_time
    parsed = dateparser.parse(str(reference_time).strip())
    return parsed


def _year_bounds(year: int) -> tuple[str, str]:
    return f"{year:04d}-01-01", f"{year:04d}-12-31"


def _month_bounds(year: int, month: int) -> tuple[str, str]:
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last_day:02d}"


def _parse_single_span(
    text: str,
    *,
    ref_dt: datetime | None,
) -> tuple[str, str] | None:
    raw = text.strip()
    if not raw:
        return None
    if raw.lower() in _AMBIGUOUS_SINGLE_WORDS:
        return None

    m_iso = _ISO_DATE_RE.match(raw)
    if m_iso:
        iso = f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"
        return iso, iso

    m_dec = _DECADE_RE.match(raw)
    if m_dec:
        start_y = int(m_dec.group(1)) * 10
        if 1000 <= start_y <= 2990:
            return f"{start_y:04d}-01-01", f"{start_y + 9:04d}-12-31"

    m_year = _YEAR_ONLY_RE.match(raw)
    if m_year:
        y = int(m_year.group(1))
        if 1000 <= y <= 2999:
            return _year_bounds(y)

    m_my = _MONTH_YEAR_RE.match(raw)
    if m_my:
        month = _MONTH_MAP[m_my.group(1).lower()]
        year = int(m_my.group(2))
        if 1000 <= year <= 2999:
            return _month_bounds(year, month)

    m_ry = _REL_YEAR_RE.search(raw)
    if m_ry:
        if ref_dt is None:
            return None
        delta = {"last": -1, "this": 0, "next": 1}[m_ry.group(1).lower()]
        return _year_bounds(ref_dt.year + delta)

    m_rm = _REL_MONTH_RE.search(raw)
    if m_rm:
        if ref_dt is None:
            return None
        delta = {"last": -1, "this": 0, "next": 1}[m_rm.group(1).lower()]
        total_m = (ref_dt.year * 12 + (ref_dt.month - 1)) + delta
        return _month_bounds(total_m // 12, (total_m % 12) + 1)

    # Never turn bare durations ("5 years", "for 3 months") into wall-clock past dates
    if _BARE_DURATION_RE.match(raw):
        return None

    # Determinism guard: without an explicit reference_time, NEVER anchor relative or year-less
    # expressions ("yesterday", "March 15", "2 days ago") to the current system clock!
    has_explicit_year = bool(re.search(r"\b(?:1[0-9]{3}|2[0-9]{3})\b", raw))
    if ref_dt is None and not has_explicit_year:
        return None

    settings: dict[str, object] = {
        "STRICT_PARSING": ref_dt is None,
        "PREFER_DATES_FROM": "past",
        "RETURN_AS_TIMEZONE_AWARE": False,
    }
    if ref_dt is not None:
        settings["RELATIVE_BASE"] = ref_dt.replace(tzinfo=None)
    # Require at least one digit or clear temporal keyword so arbitrary nouns don't trigger dateparser
    if not re.search(r"\d|\b(yesterday|today|tomorrow|ago|last|next|january|february|march|april|june|july|august|september|october|november|december)\b", raw, flags=re.IGNORECASE):
        return None
    dt = dateparser.parse(raw, settings=settings)  # type: ignore[arg-type]
    if dt is None:
        return None
    iso = dt.strftime("%Y-%m-%d")
    return iso, iso


def parse_temporal_interval(
    text: str,
    *,
    reference_time: str | datetime | None = None,
) -> TemporalIntervalV1 | None:
    """Parse natural-language time text into a canonical `TemporalIntervalV1` using `dateparser`."""
    raw = text.strip()
    if not raw:
        return None
    ref_dt = _coerce_reference_dt(reference_time)

    # 1. Explicit closed ranges ("from 2019 to 2022", "between March 2020 and May 2021")
    m_range = _RANGE_RE.match(raw)
    if m_range:
        left = _parse_single_span(m_range.group(1), ref_dt=ref_dt)
        right = _parse_single_span(m_range.group(2), ref_dt=ref_dt)
        if left and right and left[0] <= right[1]:
            return TemporalIntervalV1(valid_at=left[0], invalid_at=right[1], raw_text=raw)

    # 2. Lower-bounded open ranges ("since 2019" inclusive vs. "after 2023" exclusive)
    m_after = _AFTER_RE.match(raw)
    if m_after:
        span = _parse_single_span(m_after.group(1), ref_dt=ref_dt)
        if span:
            end_dt = datetime.strptime(span[1], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            next_day = (end_dt + timedelta(days=1)).strftime("%Y-%m-%d")
            return TemporalIntervalV1(valid_at=next_day, invalid_at=None, raw_text=raw)

    m_since = _SINCE_RE.match(raw)
    if m_since:
        span = _parse_single_span(m_since.group(1), ref_dt=ref_dt)
        if span:
            return TemporalIntervalV1(valid_at=span[0], invalid_at=None, raw_text=raw)

    # 3. Upper-bounded open ranges ("until 2023", "before 2023")
    m_before = _BEFORE_RE.match(raw)
    if m_before:
        span = _parse_single_span(m_before.group(1), ref_dt=ref_dt)
        if span:
            # Exclusive upper bound approximated as day before start of span
            start_dt = datetime.strptime(span[0], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            prev_day = (start_dt - timedelta(days=1)).strftime("%Y-%m-%d")
            return TemporalIntervalV1(valid_at=None, invalid_at=prev_day, raw_text=raw)

    m_until = _UNTIL_RE.match(raw)
    if m_until:
        span = _parse_single_span(m_until.group(1), ref_dt=ref_dt)
        if span:
            return TemporalIntervalV1(valid_at=None, invalid_at=span[1], raw_text=raw)

    # 4. Single date, month, year, or relative expression
    span = _parse_single_span(raw, ref_dt=ref_dt)
    if span:
        return TemporalIntervalV1(valid_at=span[0], invalid_at=span[1], raw_text=raw)
    return None


def intervals_overlap(
    a: TemporalIntervalV1 | None,
    b: TemporalIntervalV1 | None,
) -> bool:
    """Return True if two validity intervals overlap (or if either is unbounded/unknown)."""
    if a is None or b is None:
        return True
    if not a.is_bounded() or not b.is_bounded():
        return True
    if a.invalid_at is not None and b.valid_at is not None and a.invalid_at < b.valid_at:
        return False
    if b.invalid_at is not None and a.valid_at is not None and b.invalid_at < a.valid_at:
        return False
    return True


def extract_assertion_interval(
    assertion: ExtractedAssertionV1,
    *,
    reference_time: str | datetime | None = None,
) -> TemporalIntervalV1 | None:
    """Resolve an assertion's real-world validity interval from explicit fields or temporal modifiers."""
    if assertion.valid_at is not None or assertion.invalid_at is not None:
        return TemporalIntervalV1(
            valid_at=assertion.valid_at,
            invalid_at=assertion.invalid_at,
            raw_text="explicit",
        )
    for mod in assertion.unmapped_modifiers:
        hint = mod.role_hint.strip().lower()
        if any(k in hint for k in _TEMPORAL_ROLE_HINTS):
            iv = parse_temporal_interval(mod.text, reference_time=reference_time)
            if iv is not None:
                return iv
    return None
