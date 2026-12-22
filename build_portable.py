"""Build offline desktop and classic compatibility editions."""
from pathlib import Path
import hashlib
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION = "0.3.0"


def package(label, backend):
    linux = backend == "linda"
    name = f"AngelAudioKeeper-{VERSION}-{label}"
    dest = ROOT / "dist" / (name + (".nvda-addon" if linux else ".zip"))
    dest.parent.mkdir(exist_ok=True)
    base = "globalPlugins/angelAudioKeeper/"
    entries = {base + "__init__.py": (ROOT / "portable/plugin.py").read_bytes(),
               base + "backend.py": (ROOT / f"portable/{backend}.py").read_bytes(),
               "LICENSE.txt": (ROOT / "LICENSE").read_bytes()}
    if linux:
        entries["manifest.ini"] = (ROOT / "portable/linda.ini").read_bytes()
        entries["doc/en/readme.html"] = (ROOT / "portable/linda.html").read_bytes()
    else:
        entries["INSTALL.txt"] = (ROOT / "portable/INSTALL.txt").read_bytes()
    for key, data in entries.items():
        if key.endswith(".py"):
            compile(data, key, "exec")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for key in sorted(entries):
            info = zipfile.ZipInfo(key, (2026, 1, 1, 0, 0, 0))
            z.writestr(info, entries[key], compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert {n: z.read(n) for n in z.namelist()} == entries
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    dest.with_suffix(dest.suffix + ".sha256").write_text(digest + "  " + dest.name + "\n", encoding="ascii")
    print(dest.name, digest)


if __name__ == "__main__":
    package("Linda", "linda")
    package("Classic-XP", "legacy")
