"""Accepts new reference images: copies the PNGs of a Regression run into the app's references folder.

    gh run download <run id> -n regression -D /tmp/regression-run
    python cli.py accept /tmp/regression-run <references dir> [MCBDD-2 ...]

Then commit on a branch and open a PR: a person reviews the image diff there. References must come from the CI
machine (the run's own artifact), never from a developer PC. Without ids, every scenario folder is accepted."""

import json
import pathlib
import shutil
import urllib.error
import urllib.request


class AcceptError(RuntimeError):
    pass


def run_origin(token: str, repository: str, run_id: str, opener=urllib.request.urlopen) -> dict[str, str]:
    """Where a workflow run came from, through the GitHub REST API (needs actions: read): its branch, the repository of that
    branch (a fork's run has the same branch name) and the workflow file (`path` may carry an `@ref` suffix)."""
    request = urllib.request.Request(f'https://api.github.com/repos/{repository}/actions/runs/{run_id}',
                                     headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
    try:
        with opener(request, timeout=30) as answer:
            run = json.load(answer)
            return {'branch': run['head_branch'], 'repository': run['head_repository']['full_name'], 'workflow': run['path'].split('@')[0]}
    except urllib.error.HTTPError as error:
        raise AcceptError(f'GitHub refused the lookup of run {run_id} (HTTP {error.code})') from None


def accept(run: pathlib.Path, references: pathlib.Path, ids: list[str]) -> list[str]:
    folders = sorted(p for p in run.iterdir() if p.is_dir() and (p / 'scenario.json').is_file() and (not ids or p.name in ids))
    for folder in folders:  # the images of a scenario that failed show a screen the test did not expect: never a reference
        record = json.loads((folder / 'scenario.json').read_text(encoding='utf-8'))
        failed = [step['n'] for step in record.get('steps', []) if not step['ok']]
        if record.get('fatal') or failed:
            raise AcceptError(f'{folder.name} did not pass (failed steps {failed}, error {record.get("fatal", "")[:120]!r}): its images are not accepted')
    for folder in folders:
        target = references / folder.name
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        for png in sorted(folder.glob('[0-9][0-9]*.png')):
            shutil.copy(png, target / png.name)
    return [p.name for p in folders]
