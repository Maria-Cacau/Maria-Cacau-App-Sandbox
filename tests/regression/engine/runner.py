"""Regression: runs every covered scenario against the installed app, line by line, and writes one folder per scenario.

MCBDD-n/ gets scenario.json, one PNG per step (app window only, never marked) and run.gif (window, a ring
at each click and the current step text). installer.json records which installer file was installed."""

import hashlib
import importlib
import json
import pathlib
import shutil
import subprocess
import threading
import time

import layout
import overlay
import plan

SAMPLE_SECONDS = 0.15
SLOW_ACTION_SECONDS = 5.0  # an action slower than this is named in the log, so the log shows where a step spends its time


class RunError(RuntimeError):
    pass


def load_driver():
    return importlib.import_module('winapp')


def file_sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def source_tree() -> str:
    """The tree of the checkout that was built. On a pull request the checkout is the merge of head and base, so the head SHA
    alone does not say what was compiled; the tree does, whatever the commit that carries it."""
    return subprocess.run(['git', 'rev-parse', 'HEAD^{tree}'], capture_output=True, text=True, check=True).stdout.strip()


def installer_record(folder: pathlib.Path, expected_sha: str, env: dict, tree: str = '') -> tuple[pathlib.Path, dict]:
    """The single installer of the folder, checked against the sha256 the Build job reported."""
    files = sorted(folder.glob('*.exe'))
    if len(files) != 1:
        raise RunError(f'expected exactly one installer .exe in {folder}, found {len(files)}')
    if not expected_sha:
        raise RunError('the Build job reported no installer sha256, so the installed file cannot be proven to be the built one')
    actual = file_sha256(files[0])
    if actual != expected_sha.lower():
        raise RunError(f'installer sha256 is {actual}, Build reported {expected_sha}: the artifact is not the built file')
    return files[0], {'file': files[0].name, 'sha256': actual, 'size': files[0].stat().st_size, 'version': env.get('VERSION', ''),
                      'artifact': env.get('INSTALLER_ARTIFACT', ''), 'run_id': env.get('GITHUB_RUN_ID', ''),
                      'repository': env.get('GITHUB_REPOSITORY', ''), 'commit': env.get('HEAD_SHA', ''), 'tree': tree}


def decide(open_app: bool, previous_clean: bool, start: str) -> tuple[str, str]:
    """('launch' | 'reset', why): restart the app only when the scenario cannot begin from the open one."""
    if not open_app:
        return 'launch', 'primeiro cenário'
    if start == 'launch':
        return 'launch', 'o cenário começa com o app recém-aberto'
    if not previous_clean:
        return 'launch', 'o cenário anterior deixou o app em estado desconhecido'
    return 'reset', f'aproveitou o app aberto, de volta a {start}'


def resolve_masks(app, items) -> list[list[int]]:
    """Rectangles to hide in the capture. An item is a control id; `?id` (only when the control is on the screen); or a function
    of the app that returns one rectangle, a list of them, or None (what moves by itself, like a date inside a sentence)."""
    present = app.ids() if any(isinstance(i, str) and i.startswith('?') for i in items) else set()
    rects: list[list[int]] = []
    for item in items:
        if callable(item):
            found = item(app)
            rects += [] if not found else (found if isinstance(found[0], (list, tuple)) else [found])
        elif not item.startswith('?') or item[1:] in present:
            rects.append(app.rect_of(item.removeprefix('?')))
    return rects


class Context:
    """What a phrase sees: the app, a memory that lasts the scenario, `check` to record what it compared, and `snap` / `claim` for a
    moment the end of its step no longer shows. The runner calls `run_line` once per scenario line."""

    def __init__(self, app, scenario: dict, lines: list[dict], promised: list[str], folder: pathlib.Path, masks: tuple = (), dialog_masks: tuple = ()) -> None:
        self.app, self.scenario, self.lines, self.promised, self.folder = app, scenario, lines, list(promised), folder
        self.masks, self.dialog_masks = tuple(masks), tuple(dialog_masks)
        self.steps: list[dict] = []
        self.mem: dict = {}
        self.checks: list[dict] = []
        self.snaps: dict[str, dict] = {}
        self.more = False  # another action of the same line comes after the one running

    def check(self, label: str, expected, read, ok: bool | None = None) -> None:
        """One comparison: what the scenario says against what the app showed. `ok` is the verdict when equality is not it."""
        ok = (expected == read) if ok is None else ok
        self.checks.append({'label': label, 'expected': shown(expected), 'read': shown(read), 'ok': bool(ok)})

    def current_masks(self) -> list[list[int]]:
        return resolve_masks(self.app, self.masks + (self.dialog_masks if self.app.dialogs() else ()))

    def snap(self, key: str) -> None:
        """Keeps the screen as it is now. It becomes an extra image of the step only if a later line `claim`s it and the end of
        its step shows something else (the action went on)."""
        file = f'.snap-{key}.png'
        size = self.app.shot(self.folder / file)
        self.snaps[key] = {'file': file, 'step': len(self.steps), 'more': self.more, 'masks': self.current_masks(), 'size': list(size)}

    def claim(self, key: str, name: str) -> None:
        snap = self.snaps.pop(key, None)
        if not snap or not snap['more'] or snap['step'] >= len(self.steps):
            return
        shot = f'{snap["step"] + 1:02d}-{name}.png'
        shutil.move(self.folder / snap['file'], self.folder / shot)
        self.steps[snap['step']]['photos'].append({'shot': shot, 'masks': snap['masks'], 'size': snap['size']})

    def run_line(self, index: int) -> None:
        """Runs the actions of a line (each returns the values it read, for the report), then captures the window."""
        line = self.lines[index]
        if self.app.recorder:
            self.app.recorder.caption = f'{line["keyword"]} {line["text"]}'
        started, reads, error, self.checks = time.time(), {}, '', []
        try:
            for position, action in enumerate(line['actions']):
                self.more = position < len(line['actions']) - 1
                action_started = time.time()
                reads |= action['pattern'].handler(self, **action['params']) or {}
                if time.time() - action_started >= SLOW_ACTION_SECONDS:
                    print(f'SLOW {self.scenario["id"]} {action["pattern"].id}: {time.time() - action_started:.1f} s', flush=True)
        except Exception as exc:
            error = repr(exc)[:400]
        try:
            masks = self.current_masks()
        except Exception as exc:
            masks, error = [], error or f'mask: {exc!r}'[:400]
        failed = next((c for c in self.checks if not c['ok']), None)
        if failed and not error:
            error = f'{failed["label"]}: a tela mostra {failed["read"]!r}, o cenário diz {failed["expected"]!r}'
        name = f'{index + 1:02d}.png'
        size = self.app.shot(self.folder / name)
        promise = next((a['pattern'].dialog(a['params']) for a in line['actions'] if a['pattern'].dialog), '')
        self.steps.append({'n': index + 1, 'keyword': line['keyword'], 'kind': line['kind'], 'text': line['text'], 'shot': name, 'ok': not error, 'error': error,
                           'seconds': round(time.time() - started, 2), 'reads': {**{c['label']: c['read'] for c in self.checks}, **reads}, 'checks': self.checks,
                           'masks': masks, 'size': list(size), 'dialogs': self.app.dialogs(), 'expected_dialog': promise, 'allowed_dialogs': self.promised, 'photos': []})
        print('PASS' if not error else 'FAIL', self.scenario['id'], line['keyword'], line['text'], self.steps[-1]['reads'], error, flush=True)


def shown(value):
    """A value as the report prints it: numbers, text and booleans as they are, anything else as compact JSON."""
    return value if value is None or isinstance(value, (bool, int, float, str)) else json.dumps(value, ensure_ascii=False)


class Sampler:
    """Runs the overlay recorder on a thread, one sample every fraction of a second."""

    def __init__(self, recorder: overlay.Recorder) -> None:
        self.recorder, self.stop_flag = recorder, threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def _run(self) -> None:
        while not self.stop_flag.is_set():
            try:
                self.recorder.tick()
            except Exception:
                pass
            time.sleep(SAMPLE_SECONDS)

    def finish(self, path: pathlib.Path) -> None:
        self.stop_flag.set()
        self.thread.join(10)
        self.recorder.save(path, time.time())


class Session:
    """Owns the open app across scenarios: launches it, or resets it to the state a scenario declares."""

    def __init__(self, driver, states: dict) -> None:
        self.driver, self.states = driver, states
        self.app = None
        self.previous_clean = False

    def prepare(self, start: str, environment=None) -> str:
        if start != 'launch' and start not in self.states:
            raise RunError(f'the scenario starts from {start!r}, but the app declares no reset state with that name')
        action, why = decide(self.app is not None, self.previous_clean, start)
        if environment is not None:
            action, why = 'launch', 'o cenário prepara o próprio ambiente'
        if action == 'reset':
            try:
                self.states[start](self.app)
                return why
            except Exception as exc:
                action, why = 'launch', f'não voltou a {start} ({exc!r:.200}): app reaberto'
        if self.app is not None:
            self.app.kill()
        env, ready = environment() if environment else (None, None)
        self.app = self.driver.App()
        self.app.launch(env, ready)
        if start != 'launch':  # a fresh app is on the screen it opens at: bring it to the state the scenario begins from
            self.states[start](self.app)
        return f'app aberto: {why}'

    def finish(self, clean: bool) -> None:
        self.previous_clean = clean

    def close(self) -> None:
        if self.app is not None:
            self.app.kill()


def run_scenario(scenario: dict, dictionary, out: pathlib.Path, session: Session) -> None:
    folder = out / scenario['id']
    folder.mkdir(parents=True, exist_ok=True)
    lines, problems = dictionary.read(scenario['text'])
    wanted, more = plan.derive(lines) if not problems else ({'start': 'launch', 'world': None, 'dialogs': []}, [])
    environment = wanted['world'].prepare if wanted['world'] else None
    started = time.time()
    sampler, ctx, fatal, how = None, None, '; '.join(problems + more), ''
    try:
        if fatal:
            raise RunError(fatal)
        how = session.prepare(wanted['start'], environment)
        app = session.app
        app.recorder = overlay.Recorder(app.grab, app.window_size, time.time)
        sampler = Sampler(app.recorder)
        sampler.start()
        ctx = Context(app, scenario, lines, wanted['dialogs'], folder, dictionary.masks, dictionary.dialog_masks)
        for index in range(len(lines)):
            ctx.run_line(index)
        if getattr(environment, 'check', None):
            environment.check()  # what the world says about the run (for instance a request nobody answered)
    except Exception as exc:
        fatal = repr(exc)[:400]
        print('ERROR', scenario['id'], fatal, flush=True)
    finally:
        if sampler:
            sampler.finish(folder / 'run.gif')
        if session.app is not None:
            session.app.recorder = None
            try:
                session.app.close_dialogs()
            except Exception as exc:  # an app that never opened its window has no dialog to close, and the next scenario must still run
                print(f'no dialog closed after {scenario["id"]}: {exc!r}', flush=True)
        for leftover in folder.glob('.snap-*.png'):
            leftover.unlink()
    steps = ctx.steps if ctx else []
    if fatal and steps:
        steps[-1]['ok'], steps[-1]['error'] = False, steps[-1]['error'] or fatal
    session.finish(not fatal and all(s['ok'] for s in steps) and environment is None)
    record = {'id': scenario['id'], 'title': scenario['title'], 'text': scenario['text'], 'text_hash': scenario['text_hash'],
              'start': wanted['start'], 'session': how, 'seconds': round(time.time() - started, 1), 'fatal': fatal, 'steps': steps}
    (folder / 'scenario.json').write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')


def run_all(driver, installer: pathlib.Path, scenarios: dict, covered: list[dict], dictionary, out: pathlib.Path) -> int:
    by_id = {s['id']: s for s in scenarios['scenarios']}
    driver.install(installer)
    session = Session(driver, dictionary.states)
    try:
        for entry in covered:
            run_scenario(by_id[entry['id']], dictionary, out, session)
    finally:
        session.close()
    done = list(out.glob('*/scenario.json'))
    print(f'{len(done)} of {len(covered)} scenarios produced evidence')
    return 0 if len(done) == len(covered) else 1


def job(env: dict) -> int:
    root = pathlib.Path('.')
    out = root / 'regression'
    out.mkdir(exist_ok=True)
    installer, record = installer_record(root / 'installer', env.get('INSTALLER_SHA256', ''), env, source_tree())
    (out / 'installer.json').write_text(json.dumps(record, indent=1) + '\n', encoding='utf-8')
    driver = load_driver()
    scenarios = layout.read_json(root / 'scenarios' / 'scenarios.json')
    covered = layout.read_json(root / 'scenarios' / 'coverage.json')['covered']
    return run_all(driver, installer, scenarios, covered, layout.dictionary(pathlib.Path(env['TESTS_DIR'])), out)
