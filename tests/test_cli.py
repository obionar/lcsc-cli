"""Offline tests for the LCSC parts client (fixtures only)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from importlib.machinery import SourceFileLoader
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "lcsc-cli"

if "lcsc_cli" not in sys.modules:  # idempotent loader
    _loader = SourceFileLoader("lcsc_cli", str(SCRIPT))
    _spec = importlib.util.spec_from_loader("lcsc_cli", _loader)
    lcsc_cli = importlib.util.module_from_spec(_spec)
    sys.modules["lcsc_cli"] = lcsc_cli
    _loader.exec_module(lcsc_cli)
import lcsc_cli
from lcsc_cli import *

client = lcsc_cli


FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def raw_list(name: str):
    r = load(name)["result"]
    return r.get("exactMatchResult") or []


def lcsc_part(**overrides) -> dict:
    part = {
        "code": "C1",
        "mpn": "PART-1",
        "description": "Synthetic part",
        "manufacturer": "Example",
        "package": "0603",
        "category": "Resistors",
        "stock": 100,
        "price_1": 0.1,
        "min_order": 1,
        "url": "https://www.lcsc.com/product-detail/C1.html",
        "tier": "lcsc",
        "datasheet": None,
    }
    part.update(overrides)
    return part


def jlc_part(**overrides) -> dict:
    part = {
        "code": "C2",
        "mpn": "PART-1",
        "stock": 50,
        "tier": "basic",
        "price_1": 0.2,
    }
    part.update(overrides)
    return part


class TestNormalize(unittest.TestCase):
    def test_basic_record(self):
        raw = next(
            p
            for p in raw_list("search_ams1117.json")
            if p.get("productCode") == "C6186"
        )
        part = client.normalize(raw)
        self.assertEqual(part["code"], "C6186")
        self.assertIn("AMS1117-3.3", part["mpn"])
        self.assertEqual(part["package"], "SOT-223")
        self.assertEqual(part["manufacturer"], "Advanced Monolithic Systems")
        self.assertGreater(part["stock"], 1000)
        self.assertIsNotNone(part["price_1"])
        self.assertTrue(part["url"].startswith("https://www.lcsc.com/product-detail/"))
        self.assertEqual(part["tier"], "lcsc")
        self.assertAlmostEqual(part["price_1"], 0.2039)

    def test_missing_fields_degrade(self):
        part = client.normalize({})
        self.assertIsNone(part["code"])
        self.assertEqual(part["stock"], 0)
        self.assertIsNone(part["price_1"])

    def test_malformed_stock(self):
        client.take_warnings()
        part = client.normalize({"productCode": "C1", "stockNumber": "many"})
        self.assertEqual(part["stock"], 0)
        self.assertTrue(
            any("non-numeric stockNumber" in w for w in client.take_warnings())
        )

    def test_infinite_stock_and_minimum_degrade_without_crashing(self):
        client.take_warnings()
        part = client.normalize(
            {"productCode": "C1", "stockNumber": float("inf"), "minBuyNumber": float("inf")}
        )
        self.assertEqual(part["stock"], 0)
        self.assertIsNone(part["min_order"])

    def test_non_finite_price_and_terminal_controls_are_sanitized(self):
        part = client.normalize(
            {
                "productCode": "C3",
                "productModel": "SAFE\x1b[31m",
                "productPriceList": [{"ladder": 1, "usdPrice": "NaN"}],
            }
        )
        self.assertIsNone(part["price_1"])
        self.assertNotIn("\x1b", part["mpn"])

    def test_boolean_stock_and_minimum_are_not_treated_as_one(self):
        client.take_warnings()
        part = client.normalize(
            {"productCode": "C4", "stockNumber": True, "minBuyNumber": False}
        )

        self.assertEqual(part["stock"], 0)
        self.assertIsNone(part["min_order"])


class TestSearch(unittest.TestCase):
    def test_parses_fixture(self):
        with mock.patch.object(
            client,
            "_request",
            return_value={"total": 53, "list": raw_list("search_ams1117.json")},
        ):
            total, parts = client.search("AMS1117-3.3")
        self.assertEqual(total, 53)
        codes = {p["code"] for p in parts}
        self.assertIn("C6186", codes)
        self.assertIn("C347222", codes)

    def test_page_size_capped(self):
        captured = {}

        def fake(body, timeout):
            captured.update(body)
            return {"total": 0, "list": []}

        with mock.patch.object(client, "_request", side_effect=fake):
            client.search("x", page_size=999)
        self.assertLessEqual(captured["pageSize"], 50)

    def test_non_object_api_record_is_rejected(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(
            {
                "code": 200,
                "result": {"totalCount": 1, "exactMatchResult": ["bad"]},
            }
        ).encode()
        with (
            mock.patch.object(client.urllib.request, "urlopen", return_value=response),
            self.assertRaisesRegex(client.PayloadError, "non-object"),
        ):
            client._request_once({}, 1)


class TestErrorHandling(unittest.TestCase):
    def test_network_retries_then_payload_not_retried(self):
        calls = {"net": 0, "payload": 0}

        def side(body, timeout):
            if calls["net"] < 2:
                calls["net"] += 1
                raise client.NetworkError("t")
            return {"total": 0, "list": []}

        with (
            mock.patch.object(client.time, "sleep"),
            mock.patch.object(client, "_request_once", side_effect=side),
        ):
            client._request({})
        self.assertEqual(calls["net"], 2)

        def boom(body, timeout):
            calls["payload"] += 1
            raise client.PayloadError("schema")

        with (
            mock.patch.object(client, "_request_once", side_effect=boom),
            self.assertRaises(client.PayloadError),
        ):
            client._request({})
        self.assertEqual(calls["payload"], 1)

    def test_non_retryable_http_error_is_not_retried(self):
        error = client.urllib.error.HTTPError(client.API_URL, 404, "missing", {}, None)
        self.addCleanup(error.close)
        with (
            mock.patch.object(
                client.urllib.request, "urlopen", side_effect=error
            ) as request,
            self.assertRaises(client.HttpError),
        ):
            client._request({})
        request.assert_called_once()


class TestCanaries(unittest.TestCase):
    def test_pass(self):
        ok = (53, [{"code": "C6186", "stock": 700000}])
        with mock.patch.object(client, "search", return_value=ok):
            status, _checks = client.run_canaries(timeout=0.1)
        self.assertEqual(status, "PASS")

    def test_fail(self):
        with mock.patch.object(client, "search", side_effect=client.ApiError("down")):
            status, _ = client.run_canaries(timeout=0.1)
        self.assertEqual(status, "FAIL")


class TestCompanion(unittest.TestCase):
    def test_no_exact_result_is_available_false_not_an_error(self):
        completed = mock.Mock(returncode=1, stdout="[]\n", stderr="")
        with (
            mock.patch.object(client, "JLC_CLI", "/tool"),
            mock.patch.object(client.subprocess, "run", return_value=completed),
        ):
            parts, status, error = client.jlc_search("PART-1")

        self.assertEqual(parts, [])
        self.assertEqual(status, "ok")
        self.assertIsNone(error)

    def test_companion_failure_is_unknown_with_error_reason(self):
        completed = mock.Mock(returncode=2, stdout="", stderr="API down\x1b[31m")
        with (
            mock.patch.object(client, "JLC_CLI", "/tool"),
            mock.patch.object(client.subprocess, "run", return_value=completed),
            mock.patch("sys.stderr", new_callable=StringIO) as errors,
        ):
            parts, status, error = client.jlc_search("PART-1")

        self.assertEqual(parts, [])
        self.assertEqual(status, "error")
        self.assertIn("API down", error)
        self.assertNotIn("\x1b", errors.getvalue())

    def test_companion_accepts_unified_info_envelope(self):
        completed = mock.Mock(
            returncode=0,
            stdout=json.dumps({"command": "info", "count": 1, "returned": 1,
                               "items": [jlc_part()], "next": None}),
            stderr="",
        )
        with (
            mock.patch.object(client, "JLC_CLI", "/tool"),
            mock.patch.object(client.subprocess, "run", return_value=completed),
        ):
            parts, status, error = client.jlc_search("PART-1")

        self.assertEqual(status, "ok")
        self.assertIsNone(error)
        self.assertEqual(parts[0]["mpn"], "PART-1")

    def test_companion_uses_exact_info_with_long_enough_timeout(self):
        completed = mock.Mock(returncode=0, stdout=json.dumps([jlc_part()]), stderr="")
        with (
            mock.patch.object(client, "JLC_CLI", "/tool"),
            mock.patch.object(client.subprocess, "run", return_value=completed) as run,
        ):
            client.jlc_search("PART-1")

        command = run.call_args.args[0]
        self.assertIn("info", command)
        self.assertGreaterEqual(run.call_args.kwargs["timeout"], 120)


class TestCommands(unittest.TestCase):
    def test_compare_rejects_substring_and_fuzzy_false_positives(self):
        unrelated_lcsc = lcsc_part(mpn="ABC-123")
        unrelated_jlc = jlc_part(mpn="ABC-123")
        with (
            mock.patch.object(client, "search", return_value=(1, [unrelated_lcsc])),
            mock.patch.object(
                client, "jlc_search", return_value=([unrelated_jlc], "ok", None)
            ),
            mock.patch("sys.stdout", new_callable=StringIO) as output,
        ):
            result = client.main(["--json", "compare", "ABC"])

        data = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(data["command"], "compare")
        self.assertFalse(data["meta"]["jlc_assembly"]["available"])
        self.assertEqual(data["items"], [])

    def test_compare_companion_failure_is_unknown_and_warn_exit(self):
        with (
            mock.patch.object(client, "search", return_value=(0, [])),
            mock.patch.object(client, "jlc_search", return_value=([], "error", "down")),
            mock.patch("sys.stdout", new_callable=StringIO) as output,
        ):
            result = client.main(["--json", "compare", "PART-1"])

        data = json.loads(output.getvalue())
        self.assertEqual(result, 1)
        self.assertIsNone(data["meta"]["jlc_assembly"]["available"])
        self.assertEqual(data["meta"]["jlc_assembly"]["status"], "error")

    def test_compare_cap_reports_unknown_instead_of_false_negative(self):
        page = [lcsc_part(code=f"C{i}", mpn=f"PART-{i}") for i in range(50)]
        with (
            mock.patch.object(client, "search", return_value=(200, page)),
            mock.patch.object(client, "jlc_search", return_value=([], "ok", None)),
            mock.patch("sys.stderr", new_callable=StringIO) as errors,
        ):
            result = client.main(["--json", "compare", "TARGET"])

        self.assertEqual(result, 2)
        self.assertIn("availability unknown", errors.getvalue())

    def test_compare_exact_match_is_available(self):
        with (
            mock.patch.object(client, "search", return_value=(1, [lcsc_part()])),
            mock.patch.object(
                client, "jlc_search", return_value=([jlc_part()], "ok", None)
            ),
            mock.patch("sys.stdout", new_callable=StringIO) as output,
        ):
            result = client.main(["--json", "compare", "part-1"])

        data = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertTrue(data["meta"]["jlc_assembly"]["available"])
        lcsc_items = [item for item in data["items"] if item["catalog"] == "lcsc"]
        self.assertEqual(lcsc_items[0]["part"]["mpn"], "PART-1")

    def test_search_surfaces_warnings_on_stderr(self):
        raw = {"productCode": "C1", "stockNumber": "many"}
        with (
            mock.patch.object(
                client, "_request", return_value={"total": 1, "list": [raw]}
            ),
            mock.patch("sys.stdout", new_callable=StringIO),
            mock.patch("sys.stderr", new_callable=StringIO) as errors,
        ):
            result = client.main(["search", "part", "-n", "1"])

        self.assertEqual(result, 0)
        self.assertIn("warning:", errors.getvalue())

    def test_check_json_uses_unified_envelope(self):
        checks = [{"name": "synthetic", "ok": True}]
        with (
            mock.patch.object(client, "run_canaries", return_value=("PASS", checks)),
            mock.patch("sys.stdout", new_callable=StringIO) as out,
        ):
            result = client.main(["--json", "check"])

        payload = json.loads(out.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(payload["command"], "check")
        self.assertEqual(payload["items"], checks)
        self.assertEqual(payload["meta"]["status"], "PASS")

    def test_negative_limit_is_rejected(self):
        with self.assertRaises(SystemExit):
            client.main(["search", "part", "-n", "-1"])

    def test_limit_above_api_page_size_is_rejected(self):
        with self.assertRaises(SystemExit):
            client.main(["search", "part", "-n", "51"])

    def test_generic_keyword_shows_category_hints(self):
        fake = {
            "total": 9674,
            "list": [],
            "suggestions": [
                {"category": "Chip Resistor - Surface Mount", "products": 4747},
            ],
        }
        with (
            mock.patch.object(client, "_request", return_value=fake),
            mock.patch("sys.stdout", new_callable=StringIO) as out,
        ):
            result = client.main(["search", "10k resistor"])

        self.assertEqual(result, 0)
        text = out.getvalue()
        self.assertIn("no exact match", text)
        self.assertIn("Chip Resistor - Surface Mount", text)
        self.assertIn("4,747", text)

    def test_generic_keyword_json_carries_suggestions(self):
        fake = {
            "total": 9674,
            "list": [],
            "suggestions": [
                {"category": "Resistors", "products": 10},
            ],
        }
        with (
            mock.patch.object(client, "_request", return_value=fake),
            mock.patch("sys.stdout", new_callable=StringIO) as out,
        ):
            result = client.main(["--json", "search", "10k"])

        self.assertEqual(result, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["items"], [])
        self.assertEqual(payload["meta"]["suggestions"][0]["category"], "Resistors")

    def test_exact_keyword_json_uses_same_object_shape(self):
        fake = {
            "total": 1,
            "list": raw_list("search_ams1117.json")[:1],
            "suggestions": [],
        }
        with (
            mock.patch.object(client, "_request", return_value=fake),
            mock.patch("sys.stdout", new_callable=StringIO) as out,
        ):
            result = client.main(["--json", "search", "AMS1117-3.3", "-n", "1"])

        self.assertEqual(result, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(set(payload), {"command", "count", "returned", "items", "next", "meta"})
        self.assertIsInstance(payload["items"], list)
        self.assertTrue(payload["items"])
        self.assertEqual(payload["meta"]["suggestions"], [])


if __name__ == "__main__":
    unittest.main()
