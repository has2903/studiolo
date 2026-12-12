"""Costruisce studiolo-<versione>.vsix senza Node né vsce (un .vsix è uno zip con un manifesto).

    python3 vscode/build_vsix.py            → vscode/studiolo-X.Y.Z.vsix
    python3 vscode/build_vsix.py --install  → e lo installa in VS Code (anche la versione Flatpak)

L'estensione ricorda la cartella di Studiolo da cui è stata costruita (build.json); si cambia con l'impostazione
studiolo.folder."""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
FILES = ["package.json", "extension.js", "README.md", "media/icon.png", "media/activity.svg", "media/logo.svg", "media/studiolo.woff"]


def manifest(pkg):
    e = {k: escape(str(pkg.get(k, ""))) for k in ("name", "publisher", "version", "displayName", "description")}
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{e['name']}" Version="{e['version']}" Publisher="{e['publisher']}"/>
    <DisplayName>{e['displayName']}</DisplayName>
    <Description xml:space="preserve">{e['description']}</Description>
    <Categories>AI,Chat</Categories>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{escape(pkg['engines']['vscode'])}"/>
    </Properties>
    <Icon>extension/media/icon.png</Icon>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/media/icon.png" Addressable="true"/>
  </Assets>
</PackageManifest>
"""


CONTENT_TYPES = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json"/>
  <Default Extension=".js" ContentType="application/javascript"/>
  <Default Extension=".md" ContentType="text/markdown"/>
  <Default Extension=".png" ContentType="image/png"/>
  <Default Extension=".svg" ContentType="image/svg+xml"/>
  <Default Extension=".woff" ContentType="font/woff"/>
  <Default Extension=".vsixmanifest" ContentType="text/xml"/>
</Types>
"""


def build(folder=None, cmd=None, data=None, out_dir=None):
    """folder: dove sono web/ e shell_vscode.py (di base, questa copia di Studiolo); cmd: per l'app impacchettata,
    come avviarla (["…/Studiolo.exe", "--vscode"]); data: la sua cartella dei dati."""
    pkg = json.loads((HERE / "package.json").read_text())
    out = Path(out_dir or HERE) / f"studiolo-{pkg['version']}.vsix"
    out.parent.mkdir(parents=True, exist_ok=True)
    info = {"folder": str(folder or HERE.parent)}
    if cmd:
        info["cmd"] = [str(c) for c in cmd]
    if data:
        info["data"] = str(data)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("extension.vsixmanifest", manifest(pkg))
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        for f in FILES:
            z.write(HERE / f, "extension/" + f)
        z.writestr("extension/build.json", json.dumps(info))
    return out


def editors():
    """Gli editor trovati su questo PC: [(nome, comando)]. VS Code prima, poi VSCodium."""
    found = []
    for name, exe in (("VS Code", "code"), ("VSCodium", "codium")):
        w = shutil.which(exe)
        if w:
            found.append((name, [w]))
    if sys.platform == "win32":
        import os
        loc, prog = os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")
        for name, c in (("VS Code", loc and Path(loc) / "Programs/Microsoft VS Code/bin/code.cmd"),
                        ("VS Code", prog and Path(prog) / "Microsoft VS Code/bin/code.cmd"),
                        ("VSCodium", loc and Path(loc) / "Programs/VSCodium/bin/codium.cmd")):
            if c and c.exists() and name not in [n for n, _ in found]:
                found.append((name, [str(c)]))
    elif sys.platform == "darwin":
        for app, name in (("Visual Studio Code.app", "VS Code"), ("VSCodium.app", "VSCodium")):
            for root in (Path("/Applications"), Path.home() / "Applications"):
                c = root / app / "Contents/Resources/app/bin" / ("code" if name == "VS Code" else "codium")
                if c.exists() and name not in [n for n, _ in found]:
                    found.append((name, [str(c)]))
    elif shutil.which("flatpak"):
        for app_id, name in (("com.visualstudio.code", "VS Code"), ("com.vscodium.codium", "VSCodium")):
            if name not in [n for n, _ in found] and subprocess.run(["flatpak", "info", app_id], capture_output=True).returncode == 0:
                found.append((name, ["flatpak", "run", app_id]))
    return found


def install(vsix, cmd=None):
    """Installa in un editor (di base il primo trovato). Ritorna il nome dell'editor."""
    if cmd is None:
        eds = editors()
        if not eds:
            raise RuntimeError("VS Code non trovato (né il comando code né VSCodium)")
        name, cmd = eds[0]
    else:
        name = "VS Code"
    kw = {"shell": True} if sys.platform == "win32" and str(cmd[0]).endswith(".cmd") else {}
    r = subprocess.run(list(cmd) + ["--install-extension", str(vsix), "--force"], capture_output=True, text=True, timeout=300, **kw)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "installazione non riuscita").strip()[-400:])
    return name


EXT_ID = "has2903.studiolo"


def _run(cmd, *args, timeout=120):
    kw = {"shell": True} if sys.platform == "win32" and str(cmd[0]).endswith(".cmd") else {}
    return subprocess.run(list(cmd) + list(args), capture_output=True, text=True, timeout=timeout, **kw)


def installed(cmd):
    """True se l'estensione di Studiolo è installata in quell'editor."""
    try:
        r = _run(cmd, "--list-extensions", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return EXT_ID in (r.stdout or "").lower().split()


def uninstall(cmd):
    r = _run(cmd, "--uninstall-extension", EXT_ID, timeout=120)
    if r.returncode != 0 and "not installed" not in (r.stderr + r.stdout).lower():
        raise RuntimeError((r.stderr or r.stdout or "disinstallazione non riuscita").strip()[-400:])


if __name__ == "__main__":
    v = build()
    print(v)
    if "--install" in sys.argv:
        try:
            print("installata in", install(v))
        except RuntimeError as e:
            sys.exit(str(e))
