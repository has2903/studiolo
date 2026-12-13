"""Scrittura dell'agente senza nome del file: errore chiaro che il modello capisce, non "'' è una cartella"."""
import tempfile
import unittest

import fakes  # noqa: F401
import agent_tools as A


class WriteWithoutPath(unittest.TestCase):
    def test_empty_path(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(A.AgentError) as e:
                A.plan_write(d, "", "x = 1")
            self.assertIn("Manca il nome del file", str(e.exception))
            self.assertEqual(A.plan_write(d, "a.py", "x")[2], "x")


if __name__ == "__main__":
    unittest.main()
