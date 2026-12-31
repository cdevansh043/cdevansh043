"""Tests for scripts/changes.py change detection."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import changes  # noqa: E402
from tests.helpers import for_all  # noqa: E402

ALPHABET = "abcdefghijklmnopqrstuvwxyz ABCDEFGH0123456789"


def _body(rng):
    return "".join(rng.choice(ALPHABET) for _ in range(rng.randint(1, 40)))


def _stamp(rng):
    return "%04d-%02d-%02d" % (rng.randint(2020, 2099), rng.randint(1, 12),
                               rng.randint(1, 28))


def _time(rng):
    return "%s %02d:%02d UTC" % (_stamp(rng), rng.randint(0, 23),
                                 rng.randint(0, 59))


def _render(body, ts, day):
    """Build a file containing every timestamp shape around a body."""
    return (
        f"# Title\n{body}\n"
        f"<!--UPDATED:start-->\nLast sync {ts}\n<!--UPDATED:end-->\n"
        f'{{"updated_at": "{ts}",\n "updated_date": "{day}",\n "x": 1}}\n'
        f"<text>quote  ·  LAST SYNC: {ts}</text>\n"
        f"<text>● 10 REPOS · 211 COMMITS/YR · {day}</text>\n"
    )


class TestChangeProperties(unittest.TestCase):
    def test_property_8_timestamps_never_count_as_a_change(self):
        """Feature: profile-improvements, Property 8: Timestamps never count
        as a change.

        **Validates: Requirements 8.1**
        """
        def gen(rng):
            return (_body(rng), _time(rng), _stamp(rng), _time(rng), _stamp(rng))

        def prop(v):
            body, t1, d1, t2, d2 = v
            self.assertFalse(changes.has_substantive_change(
                _render(body, t1, d1), _render(body, t2, d2)))

        for_all(gen, prop, n=200)

    def test_property_9_real_edits_are_detected(self):
        """Feature: profile-improvements, Property 9: Real edits are detected.

        **Validates: Requirements 8.2**
        """
        def gen(rng):
            return (_body(rng), _time(rng), _stamp(rng), _body(rng))

        def prop(v):
            body, ts, day, extra = v
            old = _render(body, ts, day)
            new = _render(body + " " + extra + "!", ts, day)
            self.assertTrue(changes.has_substantive_change(old, new))

        for_all(gen, prop, n=200)


class TestChangeExamples(unittest.TestCase):
    def test_readme_updated_block(self):
        a = "Intro\n<!--UPDATED:start-->\n2026-01-01 10:00 UTC\n<!--UPDATED:end-->\nEnd\n"
        b = "Intro\n<!--UPDATED:start-->\n2026-02-02 11:30 UTC\n<!--UPDATED:end-->\nEnd\n"
        self.assertFalse(changes.has_substantive_change(a, b))
        self.assertTrue(changes.has_substantive_change(a, b.replace("End", "Fin")))

    def test_telemetry_json(self):
        a = '{\n  "updated_at": "2026-01-01 10:00 UTC",\n  "updated_date": "2026-01-01",\n  "followers": 1\n}'
        b = a.replace("2026-01-01 10:00", "2026-05-05 23:59").replace(
            '"2026-01-01"', '"2026-05-05"')
        self.assertFalse(changes.has_substantive_change(a, b))
        self.assertTrue(changes.has_substantive_change(a, a.replace("1\n}", "2\n}")))

    def test_footer_last_sync(self):
        a = "<text>BOX BOX  ·  LAST SYNC: 2026-01-01 10:00 UTC</text>"
        b = "<text>BOX BOX  ·  LAST SYNC: 2026-03-03 04:05 UTC</text>"
        self.assertFalse(changes.has_substantive_change(a, b))
        self.assertTrue(changes.has_substantive_change(a, b.replace("BOX BOX", "BOX")))

    def test_header_date(self):
        a = "<text>● 10 REPOS · 211 COMMITS/YR · 2026-01-01</text>"
        b = "<text>● 10 REPOS · 211 COMMITS/YR · 2026-06-30</text>"
        self.assertFalse(changes.has_substantive_change(a, b))
        self.assertTrue(changes.has_substantive_change(a, b.replace("211", "212")))


if __name__ == "__main__":
    unittest.main()
