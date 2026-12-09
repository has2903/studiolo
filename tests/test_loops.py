"""Il modello che richiama lo stesso strumento con gli stessi argomenti: dopo 2 volte non si esegue più, dopo 5 basta."""
import unittest

import fakes


class RepeatedCalls(unittest.TestCase):
    def test_same_call_is_cut(self):
        h, events, _ = fakes.make()
        executed = []
        call = {"function": {"name": "list_files", "arguments": {"path": "."}}}
        h._stream_once = lambda rid, body, st: ("", [call], {})
        h._tool_call = lambda rid, c, st, body=None: executed.append(c) or {"role": "tool", "content": "a.pdf"}
        body = {"messages": [{"role": "user", "content": "x"}]}
        h._rounds("r", body, {"stop": False}, 40)
        self.assertEqual(len(executed), 2)
        tool_msgs = [m for m in body["messages"] if m["role"] == "tool"]
        self.assertIn("stessi argomenti", tool_msgs[-1]["content"])
        self.assertEqual(len(tool_msgs), 5)           # poi il giro si ferma invece di arrivare a 40

    def test_different_calls_are_fine(self):
        h, events, _ = fakes.make()
        executed, n = [], iter(range(100))
        h._stream_once = lambda rid, body, st: ("", [{"function": {"name": "read_file", "arguments": {"path": f"{next(n)}.txt"}}}], {})
        h._tool_call = lambda rid, c, st, body=None: executed.append(c) or {"role": "tool", "content": "ok"}
        h._rounds("r", {"messages": [{"role": "user", "content": "x"}]}, {"stop": False}, 6)
        self.assertEqual(len(executed), 6)


if __name__ == "__main__":
    unittest.main()
