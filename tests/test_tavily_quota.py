"""Crediti Tavily rimasti: dalla risposta di /usage."""
import io
import json
import unittest
from unittest import mock

import web_tools


def fake(d):
    return mock.patch("urllib.request.urlopen", lambda req, timeout=0: io.BytesIO(json.dumps(d).encode()))


class QuotaTest(unittest.TestCase):
    def test_plan_limit(self):
        with fake({"key": {"usage": 8, "limit": None}, "account": {"current_plan": "Researcher", "plan_usage": 8, "plan_limit": 1000}}):
            self.assertEqual(web_tools.tavily_usage("tvly-x"), {"used": 8, "limit": 1000, "left": 992, "plan": "Researcher"})

    def test_key_limit_wins(self):
        with fake({"key": {"usage": 40, "limit": 50}, "account": {"plan_usage": 300, "plan_limit": 1000}}):
            self.assertEqual(web_tools.tavily_usage("tvly-x")["left"], 10)

    def test_unlimited_and_paygo(self):
        with fake({"key": {"usage": 5, "limit": None}, "account": {"plan_usage": 5, "plan_limit": None}}):
            self.assertIsNone(web_tools.tavily_usage("tvly-x")["left"])
        with fake({"key": {"usage": 1000}, "account": {"plan_usage": 1000, "plan_limit": 1000, "paygo_usage": 3, "paygo_limit": 100}}):
            self.assertEqual(web_tools.tavily_usage("tvly-x")["left"], 97)


if __name__ == "__main__":
    unittest.main()
