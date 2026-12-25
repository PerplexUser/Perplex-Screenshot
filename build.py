#!/usr/bin/python3
"""Build a .deb and a self-contained source archive without root privileges."""

from datetime import datetime, timezone
from pathlib import Path
import math
import os
import shutil
import stat
import subprocess
import tempfile
import zipfile

from perplex_screenshot import VERSION

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
NAME = "perplex-screenshot"
EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH",
            datetime(2026, 12, 25, tzinfo=timezone.utc).timestamp()))
MODULE = ROOT / "perplex_screenshot"
RUNTIME = [ROOT / NAME, *sorted(MODULE.glob("*.py")), *sorted(MODULE.glob("assets/*.svg"))]
DOCS = [ROOT / "README.md", ROOT / "INSTALL-DE.md", *sorted((ROOT / "docs").glob("*.png"))]
SOURCES = [*RUNTIME, *DOCS, ROOT / "build.py", *sorted((ROOT / "packaging").glob("*")),
           *sorted((ROOT / "tests").glob("test_*.py"))]


def copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    dest.chmod(0o755 if source.name == NAME else 0o644)


def build_deb(folder):
    app = folder / "usr/share" / NAME
    for src in RUNTIME:
        copy(src, app / src.relative_to(ROOT))
    bin_dir = folder / "usr/bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / NAME).symlink_to(f"../share/{NAME}/{NAME}")
    desktop = NAME + ".desktop"
    copy(ROOT / "packaging" / desktop, folder / "usr/share/applications" / desktop)
    icon = NAME + ".svg"
    copy(MODULE / "assets" / icon, folder / "usr/share/icons/hicolor/scalable/apps" / icon)
    doc = folder / "usr/share/doc" / NAME
    copy(ROOT / "packaging/copyright", doc / "copyright")
    for src in DOCS:
        copy(src, doc / src.relative_to(ROOT))
    size = sum(max(1, math.ceil(path.lstat().st_size / 1024)) for path in folder.rglob("*"))
    meta = folder / "DEBIAN"
    meta.mkdir()
    template = (ROOT / "packaging/control.in").read_text(encoding="utf-8")
    (meta / "control").write_text(template.format(version=VERSION, size=size), encoding="utf-8")
    (meta / "control").chmod(0o644)
    for path in [folder, *folder.rglob("*")]:
        if path.is_dir():
            path.chmod(0o755)
        os.utime(path, (EPOCH, EPOCH), follow_symlinks=False)
    package = OUT / f"{NAME}_{VERSION}_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(folder),
                    str(package)], env=dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH)), check=True)
    return package


def build_sources():
    archive = OUT / f"{NAME}-{VERSION}-source.zip"
    timestamp = datetime.fromtimestamp(EPOCH, tz=timezone.utc).timetuple()[:6]
    with zipfile.ZipFile(archive, "w") as output:
        for path in sorted(SOURCES):
            rel = path.relative_to(ROOT).as_posix()
            entry = zipfile.ZipInfo(f"{NAME}-{VERSION}/{rel}", timestamp)
            entry.create_system = 3
            mode = 0o755 if path.name in (NAME, "build.py") else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            output.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED,
                            compresslevel=9)
    return archive


def main():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        print(build_deb(Path(directory)))
    print(build_sources())


if __name__ == "__main__":
    main()
