"""Strumenti esterni (MCP): configurazione, avvio di un server vero (stdio), strumenti per gemma, conferma prima
delle azioni che non sono di sola lettura, rifiuto, errori."""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import fakes
import mcp_client

SERVER = str(Path(__file__).parent / "fixtures" / "mcp_server.py")


def config(notes, **extra):
    return json.dumps({"mcpServers": {"prova": {"command": sys.executable, "args": [SERVER, str(notes)], **extra}}})


class Config(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(mcp_client.parse_config(""), {})
        self.assertIn("x", mcp_client.parse_config('{"x": {"url": "http://h/mcp"}}'))
        for bad in ("{", "[]", '{"mcpServers": {"x": {}}}'):
            with self.assertRaises(mcp_client.McpError):
                mcp_client.parse_config(bad)

    def test_names(self):
        self.assertEqual(mcp_client.tool_name("my server", "get.events"), "my_server_get_events")
        self.assertLessEqual(len(mcp_client.tool_name("a" * 50, "b" * 50)), 64)

    def test_result_text(self):
        r = {"content": [{"type": "text", "text": "ciao"}, {"type": "image", "data": "x"}]}
        self.assertEqual(mcp_client.result_text(r), "ciao\n[1 immagine/i nella risposta, non mostrate]")
        self.assertIn('"a": 1', mcp_client.result_text({"content": [], "structuredContent": {"a": 1}}))


class RealServer(unittest.TestCase):
    def setUp(self):
        self.notes = Path(tempfile.mkdtemp()) / "note.txt"
        self.h, self.events, _ = fakes.make()
        self.h.mcp = mcp_client.Manager()
        self.addCleanup(self.h.mcp.stop_all)
        self.h.settings["mcp"] = config(self.notes)

    def test_tools_reach_gemma(self):
        body = {"tools": []}
        self.h._mcp_prepare(body)
        names = [t["function"]["name"] for t in body["tools"]]
        self.assertEqual(names, ["prova_somma", "prova_annota"])
        self.assertIn("[prova] Somma", body["tools"][0]["function"]["description"])
        self.h._mcp_prepare(body)                         # una seconda volta: niente doppioni, stesso processo
        self.assertEqual(len(body["tools"]), 2)

    def test_readonly_runs_without_asking(self):
        self.h._mcp_prepare({})
        res = self.h._tool_call("r", {"function": {"name": "prova_somma", "arguments": {"a": 2, "b": 3}}}, {"stop": False})
        self.assertEqual(res["content"], "5")
        start = [p for k, p in self.events if k == "tool_start"][-1]
        self.assertNotIn("approve", start)
        self.assertEqual((start["tool"], start["server"], start["code"]), ("mcp", "prova", "somma"))

    def answer(self, st, choice, reason=""):
        def go():
            while "approve" not in st:
                time.sleep(0.02)
            st["approve"]["answer"] = {"choice": choice, "reason": reason}
            st["approve"]["event"].set()
        threading.Thread(target=go, daemon=True).start()

    def test_action_asks_first(self):
        self.h._mcp_prepare({})
        call = {"function": {"name": "prova_annota", "arguments": {"testo": "comprare il latte"}}}
        st = {"stop": False}
        self.answer(st, "no", "non ora")
        res = self.h._tool_call("r", call, st)
        self.assertIn("RIFIUTATO", res["content"])
        self.assertFalse(self.notes.exists())
        start = [p for k, p in self.events if k == "tool_start"][-1]
        self.assertEqual(start["approve"], "mcp")
        self.assertIn("comprare il latte", start["preview"])
        self.answer(st, "always")
        self.assertEqual(self.h._tool_call("r", call, st)["content"], "nota salvata")
        self.assertEqual(self.h._tool_call("r", call, st)["content"], "nota salvata")   # «sempre»: non chiede più
        self.assertEqual(self.notes.read_text().count("latte"), 2)

    def test_trusted_server(self):
        self.h.settings["mcp"] = config(self.notes, trust=True)
        self.h._mcp_prepare({})
        res = self.h._tool_call("r", {"function": {"name": "prova_annota", "arguments": {"testo": "x"}}}, {"stop": False})
        self.assertEqual(res["content"], "nota salvata")

    def test_broken_server(self):
        self.h.settings["mcp"] = json.dumps({"rotto": {"command": "programma-che-non-esiste-xyz"}})
        body = {}
        self.h._mcp_prepare(body)
        self.assertEqual(body["tools"], [])
        self.assertIn("rotto", [p for k, p in self.events if k == "toast"][-1]["text"])

    def test_test_button(self):
        out = mcp_client.Manager().test(mcp_client.parse_config(config(self.notes)))
        self.assertEqual([t["name"] for t in out["prova"]["tools"]], ["somma", "annota"])
        self.assertTrue(out["prova"]["tools"][0]["readonly"])

    def test_server_crash_is_an_error_not_a_hang(self):
        self.h._mcp_prepare({})
        self.h.mcp.servers["prova"].proc.kill()
        time.sleep(0.2)
        res = self.h._tool_call("r", {"function": {"name": "prova_somma", "arguments": {"a": 1, "b": 1}}}, {"stop": False})
        self.assertIn("Errore", res["content"])


if __name__ == "__main__":
    unittest.main()
