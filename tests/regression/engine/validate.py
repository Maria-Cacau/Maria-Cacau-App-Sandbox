"""Validate (no LLM): expected values vs what UI Automation read, images vs references, unexpected dialogs.

Copies the regression folders into the evidence dir, adds ref-NN.png/diff-NN.png where an image differs from
its reference, and writes results.json: the data of the report, with every label in the language of the screen.
The exit code is always 0 here; verdict.py turns results into red/green."""

import json
import pathlib
import shutil

import compare
import layout


def mismatch(check: dict) -> str:
    """What a step that read a wrong value says. A step names only the first wrong value it read."""
    return f'{check["label"]}: a tela mostra {check["read"]!r}, o cenário diz {check["expected"]!r}'


def listed(numbers: list[int]) -> str:
    if len(numbers) > 2 and numbers[-1] - numbers[0] == len(numbers) - 1:
        return f'{numbers[0]} a {numbers[-1]}'
    return f'{", ".join(map(str, numbers[:-1]))} e {numbers[-1]}'


def step_problems(steps: list[dict]) -> list[str]:
    """One line per problem. Only a missing reference image, the same task in every step, shares a line."""
    missing = f'imagem: {compare.NO_REFERENCE}'
    without = [s['n'] for s in steps if missing in s['problems']]
    if len(without) < 2:
        return [f'passo {s["n"]}: {p}' for s in steps for p in s['problems']]
    return [f'passo {s["n"]}: {p}' for s in steps for p in s['problems'] if p != missing] + [f'passos {listed(without)}: {compare.NO_REFERENCE}']


def check_expectations(scenario: dict, run: dict) -> tuple[list[dict], list[str]]:
    """One row per comparison a step made. A Dado or Então line that compared nothing is a failure: it promised something no
    check covers."""
    rows, problems = [], []
    steps = run['steps']
    lines = scenario['text'].splitlines()
    if len(steps) != len(lines):
        problems.append(f'o cenário tem {len(lines)} linhas mas a execução registrou {len(steps)} passos')
    for index, step in enumerate(steps):
        for item in step.get('checks', []):
            status = 'ok' if item['ok'] else 'valor lido diferente do esperado'
            rows.append({'key': item['label'], 'label': item['label'], 'value': item['expected'], 'read': item['read'], 'line': index, 'status': status})
            if not item['ok'] and (step['ok'] or step.get('error') != mismatch(item)):
                problems.append(f'esperado {item["label"]} = {item["expected"]!r}: {status} (lido {item["read"]!r})')
        if step.get('kind', 'quando') != 'quando' and not step.get('checks'):
            problems.append(f'a linha {index + 1} ({step["text"]!r}) promete algo, mas nenhuma verificação a cobre')
    return rows, problems


MASK_LIMIT = 0.12  # share of an image the masks may hide: a mask is a place the comparison does not look at


def compare_image(shot: pathlib.Path, reference: pathlib.Path, masks: list[list[int]], size: list[int], diff: pathlib.Path) -> tuple[dict, list[str]]:
    """The comparison result of one image and what is wrong with it."""
    if not shot.is_file():
        return {'ok': False, 'why': 'a imagem não foi gravada', 'identical': False, 'changed': -1, 'tile': -1, 'maxdelta': -1}, ['a imagem do passo não foi gravada']
    result = compare.compare_files(reference, shot, masks, diff)
    problems = [] if result['ok'] else [f'imagem: {result["why"]}']
    covered = float(compare.mask_array((size[1], size[0]), masks).mean()) if size and masks else 0.0
    if covered > MASK_LIMIT:
        problems.append(f'as máscaras escondem {covered:.0%} da imagem (limite {MASK_LIMIT:.0%})')
    return result, problems


def check_steps(scenario_id: str, run: dict, references: pathlib.Path, folder: pathlib.Path) -> list[dict]:
    rows = []
    for step in run['steps']:
        shot = folder / step['shot']
        reference = references / scenario_id / step['shot']
        result, problems = compare_image(shot, reference, step.get('masks', []), step.get('size', []), folder / f'diff-{step["shot"]}')
        if not result['identical'] and reference.is_file():
            shutil.copy(reference, folder / f'ref-{step["shot"]}')
        photos = []
        for photo in step.get('photos', []):
            photo_result, photo_problems = compare_image(folder / photo['shot'], references / scenario_id / photo['shot'], photo.get('masks', []), photo.get('size', []),
                                                         folder / f'diff-{photo["shot"]}')
            if not photo_result['identical'] and (references / scenario_id / photo['shot']).is_file():
                shutil.copy(references / scenario_id / photo['shot'], folder / f'ref-{photo["shot"]}')
            photos.append({'shot': photo['shot'], 'image': photo_result})
            problems += [f'{photo["shot"]}: {p}' for p in photo_problems]
        if not step['ok']:
            problems.append(f'o passo falhou durante a execução: {step.get("error", "")}')
        promised = step.get('expected_dialog', '')
        allowed = [promised, *step.get('allowed_dialogs', [])]
        unexpected = [d for d in step.get('dialogs', []) if not any(a and a in d for a in allowed)]
        if unexpected:
            problems.append(f'diálogo inesperado: {unexpected}')
        if promised and not any(promised in d for d in step.get('dialogs', [])):
            problems.append(f'o diálogo com "{promised}" não estava aberto')
        reads = [{'label': key, 'value': value} for key, value in step.get('reads', {}).items()]
        rows.append({'n': step['n'], 'keyword': step['keyword'], 'text': step['text'], 'shot': step['shot'], 'reads': reads,
                     'image': result, 'photos': photos, 'dialogs': step.get('dialogs', []), 'ok': not problems, 'problems': problems,
                     'seconds': step.get('seconds', 0)})
    return rows


def validate_scenario(scenario: dict, regression: pathlib.Path, references: pathlib.Path, evidence: pathlib.Path) -> dict:
    result = {'id': scenario['id'], 'title': scenario['title'], 'screen': scenario.get('screen', ''), 'url': scenario.get('url', ''), 'text': scenario['text'], 'ok': False, 'problems': [], 'expectations': [], 'steps': []}
    source = regression / scenario['id']
    if not (source / 'scenario.json').is_file():
        result['problems'].append('o job Regression não gerou evidência para este cenário')
        return result
    folder = evidence / scenario['id']
    shutil.copytree(source, folder, dirs_exist_ok=True)
    run = json.loads((folder / 'scenario.json').read_text(encoding='utf-8'))
    result['seconds'] = run.get('seconds', 0)
    result['session'] = run.get('session', '')
    result['has_gif'] = (folder / 'run.gif').is_file()
    if run.get('text_hash') != scenario['text_hash']:
        result['problems'].append('a execução usou um texto de cenário diferente do validado')
    result['expectations'], expectation_problems = check_expectations(scenario, run)
    result['problems'] += expectation_problems
    result['steps'] = check_steps(scenario['id'], run, references, folder)
    result['problems'] += step_problems(result['steps'])
    result['ok'] = not result['problems']
    return result


def validate_all(scenarios: dict, coverage: dict, regression: pathlib.Path, tests: pathlib.Path, evidence: pathlib.Path, version: str, env: dict) -> dict:
    by_id = {s['id']: s for s in scenarios['scenarios']}
    evidence.mkdir(parents=True, exist_ok=True)
    installer_file = regression / 'installer.json'
    installer = json.loads(installer_file.read_text(encoding='utf-8')) if installer_file.is_file() else None
    if installer:
        shutil.copy(installer_file, evidence / 'installer.json')
    phrases = pathlib.Path('scenarios') / 'phrases.md'
    if phrases.is_file():
        shutil.copy(phrases, evidence / 'phrases.md')
    results = [validate_scenario(by_id[entry['id']], regression, layout.references(tests, env), evidence) for entry in coverage['covered']]
    missing = [{**m, 'screen': by_id.get(m['id'], {}).get('screen', '')} for m in coverage['missing']]
    summary = {'version': version, 'commit': env.get('HEAD_SHA', ''), 'run_id': env.get('GITHUB_RUN_ID', ''),
               'source': scenarios['source'], 'generated': scenarios.get('generated', ''), 'installer': installer,
               'results': results, 'missing': missing, 'problems': coverage['problems'], 'unused_references': coverage.get('unused_references', []),
               'allowed_missing': coverage['allowed_missing'], 'ok': all(r['ok'] for r in results) and bool(results) and installer is not None}
    (evidence / 'results.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for r in results:
        print('PASS' if r['ok'] else 'FAIL', r['id'], r['title'])
        for p in r['problems']:
            print('   -', p)
    return summary
