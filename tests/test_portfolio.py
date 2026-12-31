"""Tests for the portfolio liveness check and badge in scripts/update_readme.py."""
import os
import shutil
import socket
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import update_readme as ur  # noqa: E402
from tests.helpers import for_all  # noqa: E402

TEMPLATE = os.path.join(os.path.dirname(__file__), "fixtures", "readme_template.md")
BADGE_MARK = "PORTFOLIO-LIVE"


class FakeResponse:
    def __init__(self, status):
        self.status = status
        self.closed = False

    def close(self):
        self.closed = True


def opener_for(status):
    return lambda url, timeout=None: FakeResponse(status)


def raising_opener(exc):
    def _open(url, timeout=None):
        raise exc

    return _open


def gen_scenario(rng):
    kind = rng.choice(["status", "status200", "timeout", "exception"])
    if kind == "status200":
        return ("status", 200)
    if kind == "status":
        return ("status", rng.choice([100, 201, 204, 301, 302, 400, 403, 404, 500, 502, 503, rng.randint(100, 599)]))
    if kind == "timeout":
        return ("exc", rng.choice([socket.timeout("timed out"), TimeoutError("t")]))
    return ("exc", rng.choice([
        urllib.error.URLError("unreachable"),
        urllib.error.HTTPError("u", 500, "err", {}, None),
        ConnectionResetError("reset"),
        OSError("os"),
        ValueError("bad"),
        RuntimeError("boom"),
    ]))


class PortfolioTests(unittest.TestCase):
    def _synced(self, live):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "README.md")
            shutil.copy(TEMPLATE, path)
            ur.sync_readme({"updated_at": "2025-06-01 00:00 UTC"}, [], live, path)
            with open(path, encoding="utf-8") as fh:
                return fh.read()

    # Feature: profile-improvements, Property 7
    # **Validates: Requirements 7.1, 7.2, 7.5**
    def test_property_badge_only_for_http_200(self):
        def prop(scenario):
            kind, value = scenario
            opener = opener_for(value) if kind == "status" else raising_opener(value)
            live = ur.check_portfolio("https://example.com", opener=opener)
            expected = kind == "status" and value == 200
            self.assertIs(live, expected)
            text = self._synced(live)
            self.assertEqual(BADGE_MARK in text, expected)

        for_all(gen_scenario, prop, n=200)

    def test_200_is_live_and_response_closed(self):
        resp = FakeResponse(200)
        self.assertTrue(ur.check_portfolio("u", opener=lambda url, timeout=None: resp))
        self.assertTrue(resp.closed)

    def test_badge_link_and_alt_text(self):
        badge = ur.format_portfolio_badge(True)
        self.assertIn(f'href="{ur.PORTFOLIO_URL}"', badge)
        self.assertIn('alt="Devansh portfolio site"', badge)
        self.assertEqual(ur.format_portfolio_badge(False), "")

    def test_synced_readme_has_badge_when_live_and_none_otherwise(self):
        live = self._synced(True)
        self.assertIn(ur.PORTFOLIO_URL, live)
        self.assertIn('alt="Devansh portfolio site"', live)
        self.assertNotIn("old portfolio badge", live)
        self.assertNotIn(BADGE_MARK, self._synced(False))


if __name__ == "__main__":
    unittest.main()
