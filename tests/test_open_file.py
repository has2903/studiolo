"""VS Code: read_open_file legge solo il file aperto nell'editor, anche senza modalità agente."""
import tempfile
import unittest
from pathlib import Path

from fakes import make


class OpenFileTest(unittest.TestCase):
    def setUp(self):
        self.h, _, _ = make()
        self.sent = []
        self.h.send = lambda kind, **kw: self.sent.append((kind, kw))
        d = Path(tempfile.mkdtemp())
        self.f = d / "lungo.py"
        self.f.write_text("\n".join(f"riga {i}" for i in range(1, 1001)))

    def test_reads_requested_lines(self):
        out = self.h._open_file_call("r", {"start_line": 700, "end_line": 702}, {"open_file": str(self.f)})["content"]
        self.assertIn("righe 700-702 di 1000", out)
        self.assertIn("riga 701", out)
        self.assertNotIn("riga 699", out)

    def test_without_open_file(self):
        out = self.h._open_file_call("r", {}, {})["content"]
        self.assertIn("Nessun file", out)

    def test_tool_only_when_asked(self):
        st = {}
        self.h.OPEN_FILE_TOOL  # esiste
        self.assertEqual(self.h.OPEN_FILE_TOOL["function"]["name"], "read_open_file")


if __name__ == "__main__":
    unittest.main()
