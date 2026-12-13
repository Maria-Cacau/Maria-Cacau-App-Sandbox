"""Builds the POC app with Nuitka --standalone for one version.

usage: build.py <version> <out-root>   (prints the .dist folder)
"""

import os
import subprocess
import sys
from pathlib import Path

version, out_root = sys.argv[1], Path(sys.argv[2]).resolve()
work = out_root / f"src-{version}"
work.mkdir(parents=True, exist_ok=True)
source = work / "McUpdatePoc.py"
source.write_text(Path(__file__).with_name("probe_app.py").read_text(encoding="utf-8").replace("__VERSION__", version), encoding="utf-8")

cmd = [
    sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads", "--enable-plugin=pyqt6",
    "--windows-console-mode=disable", "--output-filename=McUpdatePoc", f"--output-dir={out_root / f'build-{version}'}",
    f"--windows-product-version={version}.0", f"--windows-file-version={version}.0", "--windows-product-name=McUpdatePoc",
    "--windows-company-name=Maria Cacau", "--windows-file-description=McUpdatePoc", str(source),
]
subprocess.run(cmd, check=True, env={**os.environ, "PYTHONUNBUFFERED": "1"})
print(next((out_root / f"build-{version}").glob("*.dist")))
