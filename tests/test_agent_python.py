"""Comandi dell'agente: python e pip sono quelli dell'interprete scelto nelle Impostazioni."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

import fakes  # noqa: F401
import agent_tools as A


class AgentUsesChosenPython(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "bash")
    def test_python_on_path(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = A.run_command(d, 'python3 -c "import sys; print(sys.executable)"', python=sys.executable)
            self.assertEqual(rc, 0)
            self.assertEqual(Path(out.strip().splitlines()[-1]).parent, Path(sys.executable).parent)


if __name__ == "__main__":
    unittest.main()
