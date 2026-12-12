"""Impacchetta Studiolo con PyInstaller: Windows → dist/Studiolo/ (Studiolo.exe), macOS → dist/Studiolo.app.
Uso: python packaging/build.py   (dopo pip install -r requirements.txt pyinstaller)"""
import os
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
icon = ROOT / "packaging" / "icon.ico"
if sys.platform == "darwin":
    # icona .icns dalle immagini PNG (strumenti di macOS: sips e iconutil)
    iconset = ROOT / "build" / "Studiolo.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    for n in (16, 32, 128, 256, 512):
        for scale, suffix in ((1, ""), (2, "@2x")):
            subprocess.run(["sips", "-z", str(n * scale), str(n * scale), str(ROOT / "packaging/icon.png"),
                            "--out", str(iconset / f"icon_{n}x{n}{suffix}.png")], check=True, capture_output=True)
    icon = ROOT / "build" / "Studiolo.icns"
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icon)], check=True)

PyInstaller.__main__.run([
    str(ROOT / "studiolo.py"),
    "--name", "Studiolo",
    "--noconfirm", "--clean", "--windowed",
    "--icon", str(icon),
    "--add-data", f"{ROOT / 'web'}{os.pathsep}web",
    "--add-data", f"{ROOT / 'icon.svg'}{os.pathsep}.",
    "--add-data", f"{ROOT / 'vscode'}{os.pathsep}vscode",     # l'estensione, installata dal pulsante «Aggiungi a VS Code»
    "--hidden-import", "shell_webview",
    "--hidden-import", "shell_vscode", "--hidden-import", "studiolo",
    "--exclude-module", "shell_gtk", "--exclude-module", "gi",
    "--osx-bundle-identifier", "io.github.has2903.Studiolo",
    "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
])
