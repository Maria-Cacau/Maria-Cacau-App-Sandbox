"""Accepts new reference images: copies the PNGs of a Regression run into tests/regression/references/.

    gh run download <run id> -n regression -D /tmp/regression-run
    python scripts/regression/accept.py /tmp/regression-run [MCBDD-2 ...]

Then commit on a branch and open a PR: a person reviews the image diff there. References must come from the CI
machine (the run's own artifact), never from a developer PC. Without ids, every scenario folder is accepted."""

import pathlib
import shutil
import sys

REFERENCES = pathlib.Path(__file__).resolve().parents[2] / 'tests' / 'regression' / 'references'


def accept(run: pathlib.Path, ids: list[str], references: pathlib.Path = REFERENCES) -> list[str]:
    folders = sorted(p for p in run.glob('MCBDD-*') if p.is_dir() and (not ids or p.name in ids))
    for folder in folders:
        target = references / folder.name
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        for png in sorted(folder.glob('[0-9][0-9].png')):
            shutil.copy(png, target / png.name)
    return [p.name for p in folders]


if __name__ == '__main__':
    done = accept(pathlib.Path(sys.argv[1]), sys.argv[2:])
    print(f'accepted {len(done)} scenarios: {", ".join(done)}' if done else 'nothing to accept')
    sys.exit(0 if done else 1)
