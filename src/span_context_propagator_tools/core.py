"""Serialize and deserialize W3C Trace Context and Baggage headers.

Trace Context is a single ``traceparent`` header with four dash-separated
fields. Baggage is a comma-separated list of ``key=value`` pairs, where the
value is percent-encoded.

Design decisions:

* ``TraceContext`` is a frozen dataclass so it can be used as a dict key and
  compared by value. The ``flags`` field is a single byte (0-255).

* ``parse_traceparent`` returns ``None`` for malformed input rather than
  raising. Header parsing sits on the hot path of every request; a malformed
  header should not crash the request handler. Callers that want strictness
  can check for ``None``.

* ``parse_baggage`` is deliberately lenient about whitespace around commas
  because real proxies add it, but strict about the ``key=value`` shape.

* Baggage values are percent-encoded using ``urllib.parse.quote`` with a safe
  set of ``-._~`` (the W3C baggage spec allows a wider set, but this is the
  conservative intersection that round-trips cleanly).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, unquote

__all__ = [
    "TraceContext",
    "Baggage",
    "parse_traceparent",
    "format_traceparent",
    "parse_baggage",
    "format_baggage",
]


# traceparent: version-traceid-spanid-flags
# version and flags are 2 hex digits; traceid is 32; spanid is 16.
_TRACEPARENT_RE = re.compile(
    r"^(?P<version>[0-9a-f]{2})-"
    r"(?P<trace_id>[0-9a-f]{32})-"
    r"(?P<span_id>[0-9a-f]{16})-"
    r"(?P<flags>[0-9a-f]{2})$"
)

# A baggage key is a token: no whitespace, no '=', no ','.
_BAGGAGE_KEY_RE = re.compile(r"^[^\s=,]+$")


@dataclass(frozen=True)
class TraceContext:
    """A parsed W3C Trace Context.

    ``trace_id`` and ``span_id`` are stored as lowercase hex strings of
    length 32 and 16 respectively. ``flags`` is an integer 0-255.
    """

    trace_id: str
    span_id: str
    flags: int = 0

    def __post_init__(self) -> None:
        if len(self.trace_id) != 32 or not all(c in "0123456789abcdef" for c in self.trace_id):
            raise ValueError("trace_id must be 32 lowercase hex characters")
        if len(self.span_id) != 16 or not all(c in "0123456789abcdef" for c in self.span_id):
            raise ValueError("span_id must be 16 lowercase hex characters")
        if not (0 <= self.flags <= 255):
            raise ValueError("flags must be between 0 and 255")


@dataclass(frozen=True)
class Baggage:
    """An ordered collection of baggage key/value pairs.

    Order is preserved because some backends care about it, and because it
    makes round-trip tests deterministic.
    """

    entries: Tuple[Tuple[str, str], ...]

    def __init__(self, entries: Optional[List[Tuple[str, str]]] = None) -> None:
        object.__setattr__(self, "entries", tuple(entries or ()))

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        for k, v in self.entries:
            if k == key:
                return v
        return default

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self):
        return iter(self.entries)


def parse_traceparent(header: str) -> Optional[TraceContext]:
    """Parse a ``traceparent`` header value.

    Returns ``None`` for any malformed input, including all-zero trace or
    span IDs (which the spec forbids).
    """
    if not header:
        return None
    m = _TRACEPARENT_RE.match(header.strip())
    if m is None:
        return None
    trace_id = m.group("trace_id")
    span_id = m.group("span_id")
    # The spec forbids all-zero IDs.
    if trace_id == "0" * 32 or span_id == "0" * 16:
        return None
    return TraceContext(trace_id=trace_id, span_id=span_id, flags=int(m.group("flags"), 16))


def format_traceparent(ctx: TraceContext) -> str:
    """Format a ``TraceContext`` back into a traceparent header value."""
    return f"00-{ctx.trace_id}-{ctx.span_id}-{ctx.flags:02x}"


def parse_baggage(header: str) -> Baggage:
    """Parse a ``baggage`` header value.

    Malformed segments are skipped rather than raising; a bad entry from one
    hop should not drop the rest of the baggage.
    """
    entries: List[Tuple[str, str]] = []
    if not header:
        return Baggage(entries)
    for segment in header.split(","):
        segment = segment.strip()
        if not segment:
            continue
        if "=" not in segment:
            continue
        key, _, value = segment.partition("=")
        key = key.strip()
        value = value.strip()
        if not _BAGGAGE_KEY_RE.match(key):
            continue
        entries.append((key, unquote(value)))
    return Baggage(entries)


def format_baggage(baggage: Baggage) -> str:
    """Format a ``Baggage`` into a header value.

    Values are percent-encoded so that commas and equals signs inside a value
    do not break the header structure.
    """
    parts = []
    for key, value in baggage.entries:
        parts.append(f"{key}={quote(value, safe='-._~')}")
    return ",".join(parts)
