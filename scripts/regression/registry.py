"""Test registry: scenario id -> test -> text hash the test was written for.

An essential scenario with no test, or whose text changed after the test was written, is a problem."""

import ast
import json
import os
import pathlib
import sys


def defined_tests(source: str) -> set[str]:
    return {node.name for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}


def check(scenarios: list[dict], registry: dict, tests: set[str], allow_missing: bool) -> dict:
    """Classifies every essential scenario. `failing` is what makes the job red."""
    covered, problems, missing = [], [], []
    ids = {s['id'] for s in scenarios}
    for scenario in scenarios:
        entry = registry.get(scenario['id'])
        if entry is None:
            missing.append({'id': scenario['id'], 'title': scenario['title']})
        elif entry['test'] not in tests:
            problems.append({'id': scenario['id'], 'title': scenario['title'], 'why': f'registered test {entry["test"]} does not exist'})
        elif entry['hash'] != scenario['text_hash']:
            problems.append({'id': scenario['id'], 'title': scenario['title'],
                             'why': 'the scenario text changed after its test was written (hash differs)'})
        else:
            covered.append({'id': scenario['id'], 'title': scenario['title'], 'test': entry['test']})
    orphans = sorted(set(registry) - ids)
    failing = bool(problems) or (bool(missing) and not allow_missing)
    return {'covered': covered, 'problems': problems, 'missing': missing, 'orphans': orphans,
            'allow_missing': allow_missing, 'failing': failing}


def markdown(report: dict) -> str:
    rows = [f'### Scenarios: {len(report["covered"])} covered, {len(report["missing"])} not covered, {len(report["problems"])} problems', '']
    for problem in report['problems']:
        rows.append(f'- PROBLEM {problem["id"]} ({problem["title"]}): {problem["why"]}')
    if report['missing']:
        mode = 'allowed by allow-missing' if report['allow_missing'] else 'FAILS (allow-missing is false)'
        rows.append(f'- {len(report["missing"])} essential scenarios have no test ({mode})')
    for orphan in report['orphans']:
        rows.append(f'- warning: registry entry {orphan} is not an essential scenario any more')
    return '\n'.join(rows) + '\n'


def main(scenarios_file: str, registry_file: str, tests_file: str, out: str, allow_missing: str) -> int:
    scenarios = json.loads(pathlib.Path(scenarios_file).read_text(encoding='utf-8'))['scenarios']
    registry = json.loads(pathlib.Path(registry_file).read_text(encoding='utf-8'))
    tests = defined_tests(pathlib.Path(tests_file).read_text(encoding='utf-8'))
    report = check(scenarios, registry, tests, allow_missing.lower() == 'true')
    pathlib.Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(markdown(report))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
            summary.write(markdown(report))
    return 1 if report['failing'] else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
