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


def build():
    pkg = json.loads((HERE / "package.json").read_text())
    out = HERE / f"studiolo-{pkg['version']}.vsix"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("extension.vsixmanifest", manifest(pkg))
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        for f in FILES:
            z.write(HERE / f, "extension/" + f)
        z.writestr("extension/build.json", json.dumps({"folder": str(HERE.parent)}))
    return out


def install(vsix):
    if shutil.which("code"):
        cmd = ["code"]
    elif shutil.which("flatpak") and subprocess.run(["flatpak", "info", "com.visualstudio.code"],
                                                     capture_output=True).returncode == 0:
        cmd = ["flatpak", "run", "com.visualstudio.code"]
    else:
        sys.exit("VS Code non trovato (né il comando code né il Flatpak com.visualstudio.code)")
    subprocess.run(cmd + ["--install-extension", str(vsix), "--force"], check=True)


if __name__ == "__main__":
    v = build()
    print(v)
    if "--install" in sys.argv:
        install(v)
