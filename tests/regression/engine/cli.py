"""Entry point of the release regression: `python tests/regression/engine/cli.py <command>`. Inputs come from environment variables.

  selftest    the unit tests of this engine (stdlib unittest, pinned requirements-linux.txt)
  scenarios   Scenarios job: scope, pre-merge wait, Notion read, every line matched against the phrases
  resolution  sets the display size (Windows)
  run         Regression job: installs and drives the app (Windows)
  validate    Validate job, part 1: results.json, index.html and one page per scenario, the report in one file, SHA256SUMS, job summary
  verdict     Validate job, part 2: red when the evidence is not good
  result      Result job
  phrases     writes PHRASES.md, the list of phrases the tests understand, from the dictionary of the app (a test keeps it current)
  accept      python cli.py accept <run dir> <references dir> [ids...]   (by hand)
              python cli.py accept                                        (Accept references job: RUN_DIR, RUN_ID, TESTS_DIR, IDS, HEAD_REF)"""

import json
import os
import pathlib
import sys

REGRESSION_WORKFLOW = '.github/workflows/regression.yml'
COMMANDS = ('selftest', 'scenarios', 'resolution', 'run', 'validate', 'verdict', 'result', 'accept', 'phrases')


def selftest() -> int:
    import unittest

    here = pathlib.Path(__file__).resolve().parent / 'tests'
    result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(here), top_level_dir=str(here)))
    return 0 if result.wasSuccessful() else 1


def phrases_job() -> int:
    import layout
    import page

    tests = pathlib.Path(__file__).resolve().parent.parent
    (tests / 'PHRASES.md').write_text(page.render(layout.dictionary(tests)), encoding='utf-8')
    print(f'{tests / "PHRASES.md"} written')
    return 0


def validate_job(env: dict) -> int:
    import evidence
    import layout
    import validate

    root = pathlib.Path('.')
    tests = pathlib.Path(env['TESTS_DIR'])
    summary = validate.validate_all(layout.read_json(root / 'scenarios' / 'scenarios.json'), layout.read_json(root / 'scenarios' / 'coverage.json'),
                                    root / 'regression', tests, root / 'evidence', env.get('VERSION', ''), env)
    evidence.report(root / 'evidence')
    print(f'Report in one file: {evidence.bundle(root / "evidence")}')
    print(f'SHA256SUMS: {evidence.sums(root / "evidence")} files')
    text = evidence.summary(summary)
    print(text)
    if env.get('GITHUB_STEP_SUMMARY'):
        with open(env['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
            out.write(text + '\n')
    return 0


def verdict_job(env: dict) -> int:
    import verdict

    ok, message = verdict.verdict(verdict.read_results(pathlib.Path('evidence')))
    print(message)
    return 0 if ok else 1


def result_job(env: dict) -> int:
    import verdict

    ok, message = verdict.result(json.loads(env['NEEDS']))
    print(message)
    return 0 if ok else 1


def accept_job(env: dict) -> int:
    """Accept references job: only on a release branch, so a stray dispatch cannot rewrite the references of another branch."""
    import accept
    import layout
    import scope

    decision = scope.decide(env.get('HEAD_REF', ''), env.get('RELEASE_PREFIX', 'release/'))
    if not decision['release']:
        print(f'::error::{env.get("HEAD_REF", "")!r} is not a release branch: run this workflow on the release branch whose pull request is under review')
        return 1
    ids = env.get('IDS', '').replace(',', ' ').split()
    try:
        origin = accept.run_origin(env.get('GH_TOKEN', ''), env.get('GITHUB_REPOSITORY', ''), env.get('RUN_ID', ''))
        if origin['branch'] != env['HEAD_REF']:  # the images of a run of another branch are not the ones this release was tested with
            raise accept.AcceptError(f'run {env["RUN_ID"]} is of the branch {origin["branch"]!r}, not of {env["HEAD_REF"]!r}: accept a run of this release')
        if origin['repository'] != env['GITHUB_REPOSITORY']:  # a fork can have a branch of the same name
            raise accept.AcceptError(f'run {env["RUN_ID"]} is of the repository {origin["repository"]!r}, not of {env["GITHUB_REPOSITORY"]!r}')
        if origin['workflow'] != REGRESSION_WORKFLOW:  # any other workflow's artifact is not a regression run
            raise accept.AcceptError(f'run {env["RUN_ID"]} is of the workflow {origin["workflow"]!r}, not of the regression ({REGRESSION_WORKFLOW})')
        done = accept.accept(pathlib.Path(env['RUN_DIR']), layout.references(pathlib.Path(env['TESTS_DIR']), env), ids)
    except accept.AcceptError as error:
        print(f'::error::{error}')
        return 1
    print(f'accepted {len(done)} scenarios: {", ".join(done)}' if done else '::error::no scenario folder to accept in the run artifact')
    return 0 if done else 1


def main(argv: list[str], env: dict | None = None) -> int:
    env = dict(os.environ if env is None else env)
    if len(argv) < 2 or argv[1] not in COMMANDS:
        print(__doc__)
        return 2
    command = argv[1]
    if command == 'selftest':
        return selftest()
    if command == 'scenarios':
        import stage
        return stage.run(env)
    if command == 'resolution':
        import resolution
        return resolution.main()
    if command == 'run':
        import runner
        return runner.job(env)
    if command == 'validate':
        return validate_job(env)
    if command == 'phrases':
        return phrases_job()
    if command == 'verdict':
        return verdict_job(env)
    if command == 'result':
        return result_job(env)
    if len(argv) < 4:
        return accept_job(env)
    import accept
    done = accept.accept(pathlib.Path(argv[2]), pathlib.Path(argv[3]), argv[4:])
    print(f'accepted {len(done)} scenarios: {", ".join(done)}' if done else 'nothing to accept')
    return 0 if done else 1


if __name__ == '__main__':
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    sys.exit(main(sys.argv))
