# span_context_propagator_tools

Serializes and deserializes ``trace_id``, ``span_id``, and ``flags`` into and
from W3C Trace Context and Baggage header formats.

```python
from span_context_propagator_tools import (
    TraceContext,
    Baggage,
    parse_traceparent,
    format_traceparent,
    parse_baggage,
    format_baggage,
)

ctx = parse_traceparent("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01")
assert ctx.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
assert ctx.span_id == "00f067aa0ba902b7"
assert ctx.flags == 1
assert format_traceparent(ctx) == "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"

bag = parse_baggage("userId=alice,serverNode=DF%2028")
assert bag.get("userId") == "alice"
assert bag.get("serverNode") == "DF 28"
assert format_baggage(bag) == "userId=alice,serverNode=DF%2028"

new_bag = Baggage([("note", "a,b")])
assert format_baggage(new_bag) == "note=a%2Cb"
```

## Why this exists

Propagating trace context across service boundaries means parsing two header
formats that look simple and are not. The ``traceparent`` header has a fixed
shape with hex-only fields and two forbidden all-zero IDs. The ``baggage``
header is a comma-separated list whose values may contain commas and equals
signs, so parsing naively with ``split(",")`` loses data.

The trade-off here is leniency on input and strictness on output. Malformed
``traceparent`` values return ``None`` instead of raising, because a bad header
from one hop should not take down a request handler. Malformed baggage entries
are skipped individually so the rest of the list survives. On the way out,
values are percent-encoded conservatively (safe set ``-._~``) so that the
result always round-trips through ``parse_baggage``.

The awkward edge you will hit: baggage keys are not percent-encoded, so a key
containing a space or a comma cannot be represented. The parser rejects such
keys rather than silently mangling them. If you need those characters in a
key, encode them in your own layer before building the header.

## API

- ``TraceContext(trace_id, span_id, flags=0)`` — frozen dataclass; validates
  that ``trace_id`` is 32 lowercase hex characters, ``span_id`` is 16 lowercase
  hex characters, and ``flags`` is 0-255.
- ``parse_traceparent(header)`` — returns ``TraceContext`` or ``None``.
- ``format_traceparent(ctx)`` — returns the header string.
- ``Baggage(entries=None)`` — frozen dataclass holding an ordered list of
  ``(key, value)`` pairs. ``get(key, default=None)``, ``__len__``, and
  ``__iter__`` are provided.
- ``parse_baggage(header)`` — returns ``Baggage``; never raises.
- ``format_baggage(baggage)`` — returns the header string.
