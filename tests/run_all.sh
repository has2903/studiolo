#!/bin/sh
# Tutte le prove: logica (modello finto, niente GPU) e interfaccia (WebView mai mostrata).
cd "$(dirname "$0")" || exit 1
python3 -m unittest discover -s . -p 'test_*.py' || exit 1
python3 ui/run_ui.py
