"""Opzioni degli strumenti: predefinite se vuote o sbagliate, sempre nei limiti; ogni opzione ha un predefinito."""
import types
import unittest

from fakes import C  # noqa: F401  (prepara l'import di studiolo come negli altri test)
import studiolo


class ToolOptsTest(unittest.TestCase):
    def opt(self, settings, key):
        return studiolo.Studio.opt(types.SimpleNamespace(settings=settings), key)

    def test_defaults_and_limits(self):
        self.assertEqual(self.opt({}, "max_tokens"), 12288)
        self.assertEqual(self.opt({"max_tokens": None}, "max_tokens"), 12288)
        self.assertEqual(self.opt({"max_tokens": 30000}, "max_tokens"), 30000)
        self.assertEqual(self.opt({"plan_steps": 99}, "plan_steps"), 20)
        self.assertEqual(self.opt({"web_k": "boh"}, "web_k"), 6)
        self.assertEqual(self.opt({"run_timeout": 1}, "run_timeout"), 5)
        self.assertEqual(self.opt({"autofix_max": 0}, "autofix_max"), 0)

    def test_every_option_is_in_defaults(self):
        for k, (d, lo, hi) in studiolo.TOOL_OPTS.items():
            self.assertEqual(studiolo.DEFAULTS[k], d)
            self.assertTrue(lo <= d <= hi, k)


if __name__ == "__main__":
    unittest.main()
