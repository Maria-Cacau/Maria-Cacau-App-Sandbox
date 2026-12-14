"""Validate (no LLM): expected values vs what UI Automation read, images vs references, unexpected dialogs.

Usage: validate.py <scenarios.json> <coverage.json> <regression dir> <references dir> <evidence dir>
Copies the regression folders into the evidence dir, adds ref-NN.png/diff-NN.png where an image differs from
its reference, and writes results.json. The exit code is always 0 here; verdict.py turns results into red/green."""

import json
import pathlib
import shutil
import sys

import compare
import expected


def check_expectations(scenario: dict, run: dict) -> tuple[list[dict], list[str]]:
    """One row per expected value: covered and equal, wrong, or covered by no check (a failure)."""
    parsed = expected.parse(scenario['text'])
    rows, problems = [], []
    steps = run['steps']
    if len(steps) != len(parsed['lines']):
        problems.append(f'o cenário tem {len(parsed["lines"])} linhas mas a execução registrou {len(steps)} passos')
    for item in parsed['expectations']:
        reads = steps[item['line']].get('reads', {}) if item['line'] < len(steps) else {}
        if item['key'] not in reads:
            row = {**item, 'read': None, 'status': 'nenhuma verificação cobre este valor'}
        elif reads[item['key']] == item['value']:
            row = {**item, 'read': reads[item['key']], 'status': 'ok'}
        else:
            row = {**item, 'read': reads[item['key']], 'status': 'valor lido diferente do esperado'}
        rows.append(row)
        if row['status'] != 'ok':
            problems.append(f'esperado {item["key"]} = {item["value"]!r}: {row["status"]} (lido {row["read"]!r})')
    for index in parsed['unparsed']:
        problems.append(f'a linha {index + 1} ({parsed["lines"][index]["text"]!r}) promete algo, mas nenhum valor esperado foi reconhecido nela')
    return rows, problems


def check_steps(scenario_id: str, run: dict, references: pathlib.Path, folder: pathlib.Path) -> list[dict]:
    rows = []
    for step in run['steps']:
        shot = folder / step['shot']
        reference = references / scenario_id / step['shot']
        result = compare.compare_files(reference, shot, step.get('masks', []), folder / f'diff-{step["shot"]}')
        if not result['identical'] and reference.is_file():
            shutil.copy(reference, folder / f'ref-{step["shot"]}')
        problems = []
        if not step['ok']:
            problems.append(f'o passo falhou durante a execução: {step.get("error", "")}')
        if not result['ok']:
            problems.append(f'imagem: {result["why"]}')
        if step.get('dialogs'):
            problems.append(f'diálogo inesperado: {step["dialogs"]}')
        rows.append({'n': step['n'], 'keyword': step['keyword'], 'text': step['text'], 'shot': step['shot'], 'reads': step.get('reads', {}),
                     'image': result, 'dialogs': step.get('dialogs', []), 'ok': not problems, 'problems': problems,
                     'seconds': step.get('seconds', 0)})
    return rows


def validate_scenario(entry: dict, scenario: dict, regression: pathlib.Path, references: pathlib.Path, evidence: pathlib.Path) -> dict:
    result = {'id': entry['id'], 'title': scenario['title'], 'test': entry['test'], 'ok': False, 'problems': [], 'expectations': [], 'steps': []}
    source = regression / entry['id']
    if not (source / 'scenario.json').is_file():
        result['problems'].append('o job Regression não gerou evidência para este cenário')
        return result
    folder = evidence / entry['id']
    shutil.copytree(source, folder, dirs_exist_ok=True)
    run = json.loads((folder / 'scenario.json').read_text(encoding='utf-8'))
    result['seconds'] = run.get('seconds', 0)
    result['has_gif'] = (folder / 'run.gif').is_file()
    if run.get('text_hash') != scenario['text_hash']:
        result['problems'].append('a execução usou um texto de cenário diferente do validado')
    result['expectations'], expectation_problems = check_expectations(scenario, run)
    result['problems'] += expectation_problems
    result['steps'] = check_steps(entry['id'], run, references, folder)
    result['problems'] += [f'passo {s["n"]}: {p}' for s in result['steps'] for p in s['problems']]
    result['ok'] = not result['problems']
    return result


def main(scenarios_file: str, coverage_file: str, regression: str, references: str, evidence: str) -> int:
    data = json.loads(pathlib.Path(scenarios_file).read_text(encoding='utf-8'))
    coverage = json.loads(pathlib.Path(coverage_file).read_text(encoding='utf-8'))
    by_id = {s['id']: s for s in data['scenarios']}
    out = pathlib.Path(evidence)
    out.mkdir(parents=True, exist_ok=True)
    results = [validate_scenario(entry, by_id[entry['id']], pathlib.Path(regression), pathlib.Path(references), out) for entry in coverage['covered']]
    summary = {'source': data['source'], 'generated': data.get('generated', ''), 'results': results, 'missing': coverage['missing'],
               'problems': coverage['problems'], 'allow_missing': coverage['allow_missing'], 'ok': all(r['ok'] for r in results) and bool(results)}
    (out / 'results.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for r in results:
        print('PASS' if r['ok'] else 'FAIL', r['id'], r['title'])
        for p in r['problems']:
            print('   -', p)
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
