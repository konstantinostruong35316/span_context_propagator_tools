"""Tests for span_context_propagator_tools.core.

Run with::

    PYTHONPATH=src python -m unittest discover -s tests
"""

import unittest

from span_context_propagator_tools import (
    Baggage,
    TraceContext,
    format_baggage,
    format_traceparent,
    parse_baggage,
    parse_traceparent,
)


class TestTraceContext(unittest.TestCase):
    def test_round_trip(self):
        header = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        ctx = parse_traceparent(header)
        self.assertIsNotNone(ctx)
        self.assertEqual(ctx.trace_id, "4bf92f3577b34da6a3ce929d0e0e4736")
        self.assertEqual(ctx.span_id, "00f067aa0ba902b7")
        self.assertEqual(ctx.flags, 1)
        self.assertEqual(format_traceparent(ctx), header)

    def test_flags_zero(self):
        ctx = parse_traceparent("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00")
        self.assertIsNotNone(ctx)
        self.assertEqual(ctx.flags, 0)

    def test_all_zero_trace_id_rejected(self):
        self.assertIsNone(
            parse_traceparent("00-" + "0" * 32 + "-00f067aa0ba902b7-01")
        )

    def test_all_zero_span_id_rejected(self):
        self.assertIsNone(
            parse_traceparent("00-4bf92f3577b34da6a3ce929d0e0e4736-" + "0" * 16 + "-01")
        )

    def test_malformed_headers_return_none(self):
        bad = [
            "",
            "garbage",
            "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7",  # missing flags
            "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01-extra",
            "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-zz",
            "00-4BF92F3577B34DA6A3CE929D0E0E4736-00f067aa0ba902b7-01",  # uppercase
            "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-1",  # 1 digit
        ]
        for header in bad:
            with self.subTest(header=header):
                self.assertIsNone(parse_traceparent(header))

    def test_whitespace_is_tolerated(self):
        ctx = parse_traceparent(
            "  00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01  "
        )
        self.assertIsNotNone(ctx)
        self.assertEqual(ctx.flags, 1)

    def test_invalid_construction(self):
        with self.assertRaises(ValueError):
            TraceContext(trace_id="short", span_id="00f067aa0ba902b7")
        with self.assertRaises(ValueError):
            TraceContext(trace_id="4bf92f3577b34da6a3ce929d0e0e4736", span_id="short")
        with self.assertRaises(ValueError):
            TraceContext(
                trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
                span_id="00f067aa0ba902b7",
                flags=256,
            )


class TestBaggage(unittest.TestCase):
    def test_round_trip(self):
        header = "userId=alice,serverNode=DF%2028"
        b = parse_baggage(header)
        self.assertEqual(b.get("userId"), "alice")
        self.assertEqual(b.get("serverNode"), "DF 28")
        self.assertEqual(format_baggage(b), header)

    def test_get_missing_returns_default(self):
        b = parse_baggage("a=1")
        self.assertIsNone(b.get("missing"))
        self.assertEqual(b.get("missing", "fallback"), "fallback")

    def test_empty_header(self):
        b = parse_baggage("")
        self.assertEqual(len(b), 0)
        self.assertEqual(format_baggage(b), "")

    def test_malformed_segments_are_skipped(self):
        b = parse_baggage("good=1, =bad, noequals, =, bad key=2, also_good=3")
        self.assertEqual(b.get("good"), "1")
        self.assertEqual(b.get("also_good"), "3")
        self.assertEqual(len(b), 2)

    def test_value_with_comma_is_encoded(self):
        b = Baggage([("note", "a,b")])
        encoded = format_baggage(b)
        self.assertEqual(encoded, "note=a%2Cb")
        self.assertEqual(parse_baggage(encoded).get("note"), "a,b")

    def test_value_with_equals_is_encoded(self):
        b = Baggage([("expr", "a=b")])
        encoded = format_baggage(b)
        self.assertEqual(encoded, "expr=a%3Db")
        self.assertEqual(parse_baggage(encoded).get("expr"), "a=b")

    def test_whitespace_around_entries(self):
        b = parse_baggage("  a=1 ,  b=2  ")
        self.assertEqual(b.get("a"), "1")
        self.assertEqual(b.get("b"), "2")

    def test_order_preserved(self):
        b = parse_baggage("z=1,a=2,m=3")
        self.assertEqual([k for k, _ in b], ["z", "a", "m"])

    def test_iteration(self):
        b = Baggage([("a", "1"), ("b", "2")])
        self.assertEqual(list(b), [("a", "1"), ("b", "2")])


if __name__ == "__main__":
    unittest.main()
