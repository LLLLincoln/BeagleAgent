"""Build a Windows x64 one-file desktop package from the public source tree."""
import argparse
import ast
import hashlib
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
NAME = "BeagleAgent-Windows-x64"
ASSETS = (
    "web/studio.html", "web/studio.css", "web/studio.js", "web/desk.css",
    "web/index.html", "web/style.css", "web/app.js", "web/workspace.js", "web/beagle.svg",
    "server2/phone09.shots.js", "server2/phone09.shots.css",
    "plan.schema.json", "reply.schema.json", "LICENSE",
)


def resources(work):
    from PIL import Image
    from resvg_py import svg_to_bytes
    from PyInstaller.utils.win32 import versioninfo as vi

    version = next(node.value.value for node in ast.parse((ROOT / "desktop.py").read_text("utf-8")).body
                   if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "VERSION")
    if f"BeagleAgent {version} " not in (ROOT / "web/studio.html").read_text("utf-8"):
        raise ValueError("Version mismatch between launcher and web UI")
    values = tuple(map(int, version.split("."))) + (0,)
    fields = {
        "CompanyName": "BeagleAgent contributors", "FileDescription": "BeagleAgent desktop launcher",
        "FileVersion": version, "InternalName": "BeagleAgent", "OriginalFilename": NAME + ".exe",
        "ProductName": "BeagleAgent", "ProductVersion": version, "LegalCopyright": "BeagleAgent contributors (MIT)",
    }
    meta = vi.VSVersionInfo(ffi=vi.FixedFileInfo(filevers=values, prodvers=values), kids=[
        vi.StringFileInfo([vi.StringTable("040904b0", [vi.StringStruct(k, v) for k, v in fields.items()])]),
        vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])]),
    ])
    (work / "version.txt").write_text(str(meta), encoding="utf-8")
    image = svg_to_bytes(svg_path=str(ROOT / "web/beagle.svg"), width=256, height=256,
                         skip_system_fonts=True)
    with Image.open(BytesIO(image)) as icon:
        icon.save(work / "beagle.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
        icon.resize((58, 58), Image.Resampling.LANCZOS).save(work / "beagle.png")
    notice = (ROOT / "qrcodegen.py").read_text("utf-8").split("\n\n", 1)[0]
    (work / "NOTICE-QR.txt").write_text(notice, encoding="utf-8")


def build(output):
    if sys.platform != "win32" or sysconfig.get_platform() != "win-amd64":
        raise SystemExit("Use Windows with x64 Python.")
    work = output / "work"
    release = output / "release"
    work.mkdir(parents=True, exist_ok=True)
    release.mkdir(parents=True, exist_ok=True)
    resources(work)
    cmd = [sys.executable, "-I", "-B", "-m", "PyInstaller", "--onefile", "--windowed",
           "--noupx", "--noconfirm", "--log-level", "WARN", "--name", NAME,
           "--workpath", str(work), "--distpath", str(release), "--specpath", str(work),
           "--icon", str(work / "beagle.ico"), "--version-file", str(work / "version.txt")]
    for rel in ASSETS:
        path = ROOT / rel
        if path.resolve() != path or not path.is_file():
            raise ValueError("Expected a regular release resource: " + rel)
        cmd.extend(["--add-data", f"{path}:{Path(rel).parent}"])
    for path in (work / "beagle.png", work / "NOTICE-QR.txt", Path(sys.base_prefix) / "LICENSE.txt"):
        cmd.extend(["--add-data", f"{path}:."])
    cmd.append(str(ROOT / "desktop.py"))
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "cache"), PYTHONDONTWRITEBYTECODE="1")
    subprocess.run(cmd, check=True, cwd=ROOT, env=env)
    exe = release / (NAME + ".exe")
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    (release / "SHA256SUMS.txt").write_text(f"{digest}  {exe.name}\n", encoding="ascii", newline="\n")
    print(exe, exe.stat().st_size, "bytes", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "build-windows")
    build(parser.parse_args().output.resolve())
