"""Regression: runs every covered scenario's test against the installed app and writes one folder per scenario.

Usage: run.py <installer> <scenarios.json> <coverage.json> <tests.py dir> <out dir>
MCBDD-n/ gets scenario.json, one PNG per step (app window only) and run.gif (app window only)."""

import importlib
import json
import pathlib
import sys
import time

import app as driver
import expected


class Context:
    """What a test sees: the app, the expected values of its scenario, and `step`, called once per scenario line."""

    def __init__(self, app: driver.App, scenario: dict, parsed: dict, folder: pathlib.Path) -> None:
        self.app, self.parsed, self.folder, self.scenario = app, parsed, folder, scenario
        self.steps: list[dict] = []

    def value(self, key: str):
        return next(e['value'] for e in self.parsed['expectations'] if e['key'] == key)

    def step(self, action, mask_ids: tuple[str, ...] = ()) -> None:
        """Runs `action(app)` (returns the dict of values read through UI Automation), then captures the window."""
        index = len(self.steps)
        line = self.parsed['lines'][index]
        started, reads, error = time.time(), {}, ''
        try:
            reads = action(self.app) or {}
        except Exception as exc:
            error = repr(exc)[:400]
        try:
            masks = [self.app.rect_of(i) for i in mask_ids]
        except Exception as exc:
            masks, error = [], error or f'mask: {exc!r}'[:400]
        name = f'{index + 1:02d}.png'
        size = self.app.shot(self.folder / name)
        self.steps.append({'n': index + 1, 'keyword': line['keyword'], 'text': line['text'], 'shot': name, 'ok': not error, 'error': error,
                           'seconds': round(time.time() - started, 2), 'reads': reads, 'masks': masks, 'size': list(size),
                           'dialogs': self.app.dialogs()})
        print('PASS' if not error else 'FAIL', self.scenario['id'], line['keyword'], line['text'], reads, error, flush=True)


def run_scenario(entry: dict, scenario: dict, tests, out: pathlib.Path) -> None:
    folder = out / entry['id']
    folder.mkdir(parents=True, exist_ok=True)
    parsed = expected.parse(scenario['text'])
    app = driver.App()
    started = time.time()
    recorder, ctx, fatal = None, None, ''
    try:
        app.launch()
        recorder = driver.Recorder(app.bounds)
        recorder.start()
        ctx = Context(app, scenario, parsed, folder)
        getattr(tests, entry['test'])(ctx)
        if len(ctx.steps) != len(parsed['lines']):
            fatal = f'the test recorded {len(ctx.steps)} steps for {len(parsed["lines"])} scenario lines'
    except Exception as exc:
        fatal = repr(exc)[:400]
        print('ERROR', entry['id'], fatal, flush=True)
    finally:
        if recorder:
            recorder.save(folder / 'run.gif')
        app.kill()
    record = {'id': entry['id'], 'title': scenario['title'], 'test': entry['test'], 'text': scenario['text'], 'text_hash': scenario['text_hash'],
              'seconds': round(time.time() - started, 1), 'fatal': fatal, 'steps': ctx.steps if ctx else []}
    if fatal and record['steps']:
        record['steps'][-1]['ok'], record['steps'][-1]['error'] = False, record['steps'][-1]['error'] or fatal
    (folder / 'scenario.json').write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')


def main(installer: str, scenarios_file: str, coverage_file: str, tests_dir: str, out: str) -> int:
    sys.path.insert(0, tests_dir)
    tests = importlib.import_module('scenario_tests')
    by_id = {s['id']: s for s in json.loads(pathlib.Path(scenarios_file).read_text(encoding='utf-8'))['scenarios']}
    covered = json.loads(pathlib.Path(coverage_file).read_text(encoding='utf-8'))['covered']
    driver.install(pathlib.Path(installer))
    for entry in covered:
        run_scenario(entry, by_id[entry['id']], tests, pathlib.Path(out))
    done = list(pathlib.Path(out).glob('*/scenario.json'))
    print(f'{len(done)} of {len(covered)} scenarios produced evidence')
    return 0 if len(done) == len(covered) else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
