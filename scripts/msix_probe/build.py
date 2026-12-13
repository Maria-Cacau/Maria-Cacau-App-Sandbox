"""Builds a target with Nuitka --standalone using the flags of the production build.

usage: build.py <probe|app> <repo-root>   (prints the .dist folder and exe name to GITHUB_OUTPUT)
"""

import importlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

target, root = sys.argv[1], Path(sys.argv[2]).resolve()
out = root / "dist"
common = [
    sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads", "--show-progress",
    "--enable-plugin=pyqt6", "--windows-console-mode=disable", "--include-package-data=tzdata",
    # Console is disabled, so route stderr to a path outside the package to read it afterwards.
    "--force-stderr-spec=C:/Users/Public/mcprobe/{PROGRAM_BASE}-stderr-{PID}.txt",
    f"--output-dir={out}",
]

if target == "probe":
    name = "McProbe"
    cmd = common + [f"--output-filename={name}", str(Path(__file__).with_name("probe_app.py"))]
    cwd = root
else:
    sys.path.insert(0, str(root))
    module = importlib.import_module("maria_cacau")
    name = module.__app_name__
    version = f"{module.__version__}.0"
    cmd = common + [
        f"--windows-icon-from-ico={module.__icon_win__}",
        f"--windows-product-name={name}", f"--windows-product-version={version}",
        f"--windows-file-version={version}", f"--windows-company-name={module.__company__}",
        f"--windows-file-description={module.__description__}", f"--copyright={module.__copyright__}",
        "--include-data-dir=maria_cacau/assets=maria_cacau/assets",
        "--include-data-files=pyproject.toml=pyproject.toml",
        f"--output-filename={name}", "maria_cacau",
    ]
    if importlib.util.find_spec("mc_designsystem"):
        cmd.insert(-2, "--include-package-data=mc_designsystem")
    cwd = root

env = {**os.environ, "PYTHONUNBUFFERED": "1"}
subprocess.run(cmd, cwd=cwd, env=env, check=True)

dist = next(out.glob("*.dist"))
print(f"dist={dist}\nexe={name}.exe")
with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
    f.write(f"dist={dist}\nexe={name}.exe\n")
