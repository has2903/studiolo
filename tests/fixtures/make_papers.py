"""Crea i PDF di prova per test_papers.py (articoli finti con titolo, autori, DOI o arXiv). Uso: python make_papers.py
(con matplotlib). I PDF prodotti sono già nella cartella fixtures/papers."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42      # TrueType, come nei PDF veri: con Type3 pypdfium2 (Windows, macOS) unisce le righe
import matplotlib.pyplot as plt  # noqa: E402

PAPERS = {
    "scaricato (1).pdf": ("", ["Attention Is All You Need for Robotic Grasping", "Mario Rossi, Lucia Bianchi",
                               "Politecnico di Milano", "arXiv:2105.01234v2", "", "Abstract. We study transformers for grasping."]),
    "tro2019.pdf": ("Optimal Torque Control of Serial Manipulators",
                    ["Proceedings of Robotics 2019", "Optimal Torque Control of Serial Manipulators", "J. Smith and K. Lee",
                     "doi: 10.1109/TRO.2019.2912345", "", "Abstract. A torque controller for manipulators."]),
    "copia di tro.pdf": ("Microsoft Word - bozza3.docx",
                         ["Proceedings of Robotics 2019", "Optimal Torque Control of Serial Manipulators", "J. Smith and K. Lee",
                          "doi: 10.1109/TRO.2019.2912345", "", "Abstract. An optimal torque controller for manipulators."]),
}
out = Path(__file__).parent / "papers"
out.mkdir(exist_ok=True)
for name, (title, lines) in PAPERS.items():
    fig = plt.figure(figsize=(8.27, 11.69))
    for i, line in enumerate(lines):
        fig.text(0.1, 0.92 - i * 0.04, line, fontsize=12)
    fig.savefig(out / name, metadata={"Title": title} if title else {})
    plt.close(fig)
print(sorted(p.name for p in out.iterdir()))
