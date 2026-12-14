"""The Scenarios job as one sequence: scope, wait for the pre-merge, read Notion live, match every line against the dictionary."""

import json
import os
import pathlib

import layout
import notion
import page
import plan
import premerge
import sandbox_proof
import scenarios
import scope


def write_outputs(path: str | None, values: dict) -> None:
    if path:
        with open(path, 'a', encoding='utf-8') as out:
            out.writelines(f'{key}={value}\n' for key, value in values.items())


def append_summary(path: str | None, text: str) -> None:
    if path:
        with open(path, 'a', encoding='utf-8') as out:
            out.write(text)


def job(env: dict, fetch=None, call=None) -> int:
    """Returns the exit code. `fetch` and `call` replace the GitHub and Notion transports in tests."""
    decision = scope.decide(env.get('HEAD_REF', ''), env.get('RELEASE_PREFIX', 'release/'))
    print(f'head={env.get("HEAD_REF", "")!r} prefix={env.get("RELEASE_PREFIX", "release/")!r} -> release={decision["release"]} version={decision["version"]!r}')
    write_outputs(env.get('GITHUB_OUTPUT'), {'release': str(decision['release']).lower(), 'version': decision['version']})
    if not decision['release']:
        return 0
    name = env.get('PREMERGE_CHECK', 'pipeline / Result')
    fetch = fetch or premerge.github_fetch(env['GH_TOKEN'], env['GITHUB_REPOSITORY'], env['HEAD_SHA'], name)
    premerge.wait(fetch, name, float(env.get('PREMERGE_TIMEOUT_MINUTES', '45')) * 60, float(env.get('PREMERGE_INTERVAL_SECONDS', '15')))

    tests = pathlib.Path(env['TESTS_DIR'])
    out = pathlib.Path('scenarios')
    data = scenarios.read(env.get('NOTION_TOKEN', ''), env.get('NOTION_DATA_SOURCE', ''), call)
    proof_only = sandbox_proof.apply(data, env, tests)
    scenarios.write(out / 'scenarios.json', data)
    dictionary = layout.dictionary(tests)
    report = plan.check(data['scenarios'], dictionary, env.get('ALLOWED_MISSING', '').replace(',', ' ').split(), layout.references(tests, env))
    (out / 'phrases.md').write_text(page.render(dictionary), encoding='utf-8')
    only = env.get('ONLY', '').replace(',', ' ').split() or proof_only
    if only:  # a run of a few scenarios while the phrases are written: the others are neither run nor reported
        report['covered'] = [c for c in report['covered'] if c['id'] in only]
    (out / 'coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    text = plan.markdown(report)
    print(text)
    append_summary(env.get('GITHUB_STEP_SUMMARY'), text)
    return 1 if report['failing'] else 0


def run(env: dict | None = None) -> int:
    env = dict(os.environ if env is None else env)
    try:
        return job(env)
    except (scope.ScopeError, premerge.PremergeError, notion.NotionError) as error:
        print(f'::error::{error}')
        return 1
