import json
import pathlib
import sys
import tempfile
import unittest

import support  # noqa: F401
import fake_app
import runner
import validate
import layout
import plan
from phrases import Dictionary

TESTS = support.FIXTURES / 'app-tests'
DICTIONARY = layout.dictionary(TESTS)
SCENARIOS = {
    'T-1': {'id': 'T-1', 'title': 'opens', 'text_hash': 'h1',
            'text': 'Dado que o app abre configurado\nQuando abro o app\nEntão a barra mostra o app configurado\nE Produtos está vazio'},
    'T-2': {'id': 'T-2', 'title': 'cards', 'text_hash': 'h2',
            'text': 'Dado que o período é de 07/12/2026 a 13/12/2026\nQuando clico em Consultar\nEntão os cards trazem 3 pedidos, 80 itens e 3 produtos'},
    'T-3': {'id': 'T-3', 'title': 'table', 'text_hash': 'h3',
            'text': 'Dado que a planilha tem Pirulito (20 e 5)\nQuando consulto o período 07/12/2026 a 13/12/2026\n'
                    'Então a tabela traz Bombom 30, Pirulito 25 e Trufa 25\nE a soma da tabela é 80'},
}


class FakeDriver:
    App = fake_app.App

    @staticmethod
    def install(path): pass


class DecideTests(unittest.TestCase):
    def test_first_scenario_launches(self):
        self.assertEqual(runner.decide(False, True, 'products-empty')[0], 'launch')

    def test_a_scenario_that_needs_a_fresh_launch_restarts(self):
        self.assertEqual(runner.decide(True, True, 'launch')[0], 'launch')

    def test_an_unclean_previous_scenario_restarts(self):
        self.assertEqual(runner.decide(True, False, 'products-empty')[0], 'launch')

    def test_same_state_after_a_clean_scenario_resets_instead_of_restarting(self):
        self.assertEqual(runner.decide(True, True, 'products-empty'), ('reset', 'aproveitou o app aberto, de volta a products-empty'))


class InstallerRecordTests(unittest.TestCase):
    def make(self, tmp, names=('MC Consultas-6.0.0-setup.exe',)):
        for name in names:
            (pathlib.Path(tmp) / name).write_bytes(b'installer')
        return pathlib.Path(tmp)

    def test_matching_sha_gives_the_record(self):
        sha = '1' * 64
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make(tmp)
            sha = runner.file_sha256(next(folder.glob('*.exe')))
            path, record = runner.installer_record(folder, sha.upper(), {'VERSION': '6.0.0', 'INSTALLER_ARTIFACT': 'installer', 'GITHUB_RUN_ID': '7'})
            self.assertEqual((path.name, record['sha256'], record['version'], record['artifact'], record['run_id']), (path.name, sha, '6.0.0', 'installer', '7'))

    def test_the_record_keeps_the_built_tree_next_to_the_head_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make(tmp)
            sha = runner.file_sha256(next(folder.glob('*.exe')))
            _, record = runner.installer_record(folder, sha, {'HEAD_SHA': 'a' * 40}, 'b' * 40)
            self.assertEqual((record['commit'], record['tree']), ('a' * 40, 'b' * 40))

    def test_source_tree_is_the_tree_of_the_checkout(self):
        self.assertRegex(runner.source_tree(), r'^[0-9a-f]{40}$')

    def test_a_different_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(runner.RunError, 'not the built file'):
                runner.installer_record(self.make(tmp), 'a' * 64, {})

    def test_no_reported_sha_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(runner.RunError, 'reported no installer sha256'):
                runner.installer_record(self.make(tmp), '', {})

    def test_zero_or_two_installers_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(runner.RunError):
                runner.installer_record(pathlib.Path(tmp), 'a', {})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(runner.RunError):
                runner.installer_record(self.make(tmp, ('a.exe', 'b.exe')), 'a', {})


def covered(ids):
    return [{'id': i} for i in ids]


def toy(**phrases) -> Dictionary:
    """A dictionary of one phrase per keyword, each a function of the test, for the runner to run."""
    dictionary = Dictionary()
    for kind, (template, handler, options) in phrases.items():
        dictionary.phrase(kind, template, id=template, **options)(handler)
    return dictionary


def one_line_scenario(text='Quando faço'):
    return {'id': 'T-X', 'title': 't', 'text': text, 'text_hash': 'h'}


class RunWithFakeAppTests(unittest.TestCase):
    """The fixture dictionary and the real runner against a fake app, then the real validation."""

    def run_all(self, tmp, ids, scenarios=SCENARIOS):
        fake_app.LAUNCHES.clear()
        fake_app.CLICKS.clear()
        out = pathlib.Path(tmp) / 'regression'
        status = runner.run_all(FakeDriver, pathlib.Path('x.exe'), {'scenarios': list(scenarios.values())}, covered(ids), DICTIONARY, out)
        return status, out

    def references(self, out, tmp):
        refs = pathlib.Path(tmp) / 'refs'
        for folder in out.iterdir():
            (refs / folder.name).mkdir(parents=True)
            for png in folder.glob('*.png'):
                (refs / folder.name / png.name).write_bytes(png.read_bytes())
        return refs

    def test_three_scenarios_run_validate_and_reuse_the_open_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, out = self.run_all(tmp, ['T-1', 'T-2', 'T-3'])
            self.assertEqual(status, 0)
            self.assertEqual(len(fake_app.LAUNCHES), 1)  # only T-1 needs a launch; the other two reset the open app
            sessions = [json.loads((out / i / 'scenario.json').read_text(encoding='utf-8'))['session'] for i in ('T-1', 'T-2', 'T-3')]
            self.assertEqual([s.split(':')[0] for s in sessions], ['app aberto', 'aproveitou o app aberto, de volta a products-empty', 'aproveitou o app aberto, de volta a products-empty'])
            refs = self.references(out, tmp)
            for scenario_id in ('T-1', 'T-2', 'T-3'):
                result = validate.validate_scenario(SCENARIOS[scenario_id], out, refs, pathlib.Path(tmp) / 'ev')
                self.assertEqual(result['problems'], [], scenario_id)
            record = json.loads((out / 'T-2' / 'scenario.json').read_text(encoding='utf-8'))
            self.assertEqual(record['steps'][2]['reads'], {'Pedidos': 3, 'Itens': 80, 'Produtos': 3})
            self.assertTrue((out / 'T-2' / 'run.gif').is_file())

    def test_clicks_go_through_the_app_so_the_recorder_can_draw_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_all(tmp, ['T-2'])
            self.assertIn('products.query', fake_app.CLICKS)

    def test_a_scenario_that_begins_from_a_state_finds_it_after_a_fresh_launch_too(self):
        reached = []
        session = runner.Session(FakeDriver, {'products-empty': reached.append})
        session.prepare('launch')
        session.finish(False)  # the one before failed: the app is restarted, and still has to be put in the state
        self.assertTrue(session.prepare('products-empty').startswith('app aberto'))
        self.assertEqual(len(reached), 1)

    def test_a_failed_reset_restarts_the_app(self):
        fake_app.LAUNCHES.clear()
        calls = []

        def reset(app):
            calls.append(1)
            if len(calls) == 1:
                raise ZeroDivisionError

        session = runner.Session(FakeDriver, {'products-empty': reset})
        self.assertTrue(session.prepare('launch').startswith('app aberto'))
        session.finish(True)
        self.assertIn('não voltou', session.prepare('products-empty'))
        self.assertEqual(len(fake_app.LAUNCHES), 2)

    def test_a_scenario_with_its_own_world_launches_the_app_on_it_and_is_followed_by_a_restart(self):
        prepared = lambda: ({'A': '1'}, 'Credenciais não configuradas')  # noqa: E731
        dictionary = toy(quando=('faço', lambda ctx: ctx.check('x', 1, 1), {'world': plan.World(('w',), prepared)}))
        with tempfile.TemporaryDirectory() as tmp:
            fake_app.LAUNCHES.clear()
            session = runner.Session(FakeDriver, {})
            runner.run_scenario(one_line_scenario('Quando faço'), dictionary, pathlib.Path(tmp), session)
            runner.run_scenario(one_line_scenario('Quando faço'), dictionary, pathlib.Path(tmp), session)
            self.assertEqual(fake_app.LAUNCHES, [({'A': '1'}, 'Credenciais não configuradas')] * 2)

    def test_what_the_world_checks_after_the_run_can_fail_it(self):
        def check():
            raise RuntimeError('a request nobody answered')

        prepared = lambda: ({}, 'ready')  # noqa: E731
        prepared.check = check
        dictionary = toy(quando=('faço', lambda ctx: None, {'world': plan.World(('w',), prepared)}))
        with tempfile.TemporaryDirectory() as tmp:
            runner.run_scenario(one_line_scenario(), dictionary, pathlib.Path(tmp), runner.Session(FakeDriver, {}))
            record = json.loads((pathlib.Path(tmp) / 'T-X' / 'scenario.json').read_text(encoding='utf-8'))
        self.assertIn('a request nobody answered', record['fatal'])

    def test_a_wrong_expected_value_in_the_scenario_text_fails_the_step_and_the_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = dict(SCENARIOS['T-2'], text=SCENARIOS['T-2']['text'].replace('3 pedidos', '4 pedidos'))
            _, out = self.run_all(tmp, ['T-2'], {'T-2': wrong})
            record = json.loads((out / 'T-2' / 'scenario.json').read_text(encoding='utf-8'))
            self.assertFalse(record['steps'][2]['ok'])
            result = validate.validate_scenario(wrong, out, self.references(out, tmp), pathlib.Path(tmp) / 'ev')
            self.assertFalse(result['ok'])
            self.assertEqual(result['problems'], ['passo 3: o passo falhou durante a execução: Pedidos: a tela mostra 3, o cenário diz 4'])

    def test_a_scenario_with_an_unknown_phrase_does_not_run_and_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = dict(SCENARIOS['T-2'], text=SCENARIOS['T-2']['text'].replace('clico em Consultar', 'aperto Consultar'))
            runner.run_scenario(bad, DICTIONARY, pathlib.Path(tmp), runner.Session(FakeDriver, DICTIONARY.states))
            record = json.loads((pathlib.Path(tmp) / 'T-2' / 'scenario.json').read_text(encoding='utf-8'))
        self.assertIn('frase desconhecida', record['fatal'])
        self.assertEqual(record['steps'], [])

    def test_a_launch_that_fails_costs_that_scenario_only_and_the_next_one_still_runs(self):
        class NoWindow(fake_app.App):  # the app never showed a window: there is nothing to close in it
            def launch(self, env=None, ready=None):
                raise RuntimeError('the app window did not appear in 60 s')

            def close_dialogs(self):
                raise AttributeError("'NoneType' object has no attribute 'handle'")

        apps = [NoWindow, fake_app.App]

        class Driver:
            App = staticmethod(lambda: apps.pop(0)())

            @staticmethod
            def install(path): pass

        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / 'regression'
            status = runner.run_all(Driver, pathlib.Path('x.exe'), {'scenarios': list(SCENARIOS.values())}, covered(['T-1', 'T-2']), DICTIONARY, out)
            records = {i: json.loads((out / i / 'scenario.json').read_text(encoding='utf-8')) for i in ('T-1', 'T-2')}
        self.assertEqual(status, 0)
        self.assertIn('did not appear', records['T-1']['fatal'])
        self.assertEqual((records['T-2']['fatal'], [s['ok'] for s in records['T-2']['steps']]), ('', [True, True, True]))

    def test_an_undeclared_start_state_fails_the_scenario_with_a_message(self):
        with self.assertRaisesRegex(runner.RunError, 'declares no reset'):
            runner.Session(FakeDriver, {}).prepare('somewhere')

    def test_a_step_is_masked_by_the_masks_of_the_dictionary_only_where_the_control_is_on_the_screen(self):
        dictionary = toy(quando=('faço', lambda ctx: None, {}))
        dictionary.masks = ('?products.screen_marker', '?products.not_there', lambda app: [5, 6, 7, 8], lambda app: None)
        lines, _ = dictionary.read('Quando faço')
        ctx = runner.Context(fake_app.App(), {'id': 'T-X'}, lines, [], pathlib.Path(tempfile.mkdtemp()), dictionary.masks)
        ctx.run_line(0)
        self.assertEqual(ctx.steps[0]['masks'], [[1, 2, 30, 20], [5, 6, 7, 8]])

    def test_dialog_masks_apply_only_while_a_dialog_is_open(self):
        app = fake_app.App()
        lines, _ = toy(quando=('faço', lambda ctx: None, {})).read('Quando faço')
        ctx = runner.Context(app, {'id': 'T-X'}, lines, ['Erro'], pathlib.Path(tempfile.mkdtemp()), (), ('?products.screen_marker',))
        ctx.run_line(0)
        app.open_dialogs = ['Erro DS18 | x']
        ctx.run_line(0)
        self.assertEqual([s['masks'] for s in ctx.steps], [[], [[1, 2, 30, 20]]])

    def test_a_dialog_the_scenario_promises_is_not_a_problem_and_another_one_is(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / 'regression'
            self.run_all(tmp, ['T-2'])
            record = json.loads((out / 'T-2' / 'scenario.json').read_text(encoding='utf-8'))
            refs = self.references(out, tmp)

            def problems(dialogs, promised, allowed=()):
                record['steps'][0].update(dialogs=dialogs, expected_dialog=promised, allowed_dialogs=list(allowed))
                (out / 'T-2' / 'scenario.json').write_text(json.dumps(record), encoding='utf-8')
                return validate.validate_scenario(SCENARIOS['T-2'], out, refs, pathlib.Path(tmp) / f'ev{len(dialogs)}{bool(promised)}{len(allowed)}')['problems']

            self.assertEqual(problems(['Erro DS06 | Falha'], 'Erro DS06'), [])
            self.assertEqual(problems(['Erro DS06 | Falha'], '', ['Erro DS06']), [])  # a later line promises it: open earlier is fine
            self.assertTrue(any('inesperado' in p for p in problems(['Outro'], 'Erro DS06')))
            self.assertTrue(any('não estava aberto' in p for p in problems([], 'Erro DS06')))
            self.assertTrue(any('inesperado' in p for p in problems(['Erro DS06'], '')))

    def test_the_whole_chain_ends_in_a_green_verdict_with_the_installer_and_the_phrases_in_the_evidence(self):
        import evidence
        import verdict
        with tempfile.TemporaryDirectory() as tmp:
            _, out = self.run_all(tmp, ['T-1', 'T-2'])
            (out / 'installer.json').write_text(json.dumps({'file': 'setup.exe', 'sha256': 'ab' * 32, 'artifact': 'installer', 'run_id': '1'}))
            tests = pathlib.Path(tmp) / 'tests'
            tests.mkdir()
            self.references(out, tmp).rename(tests / 'references')
            coverage = {'covered': covered(['T-1', 'T-2']), 'missing': [{'id': 'T-4', 'title': 'x', 'why': ['y']}], 'problems': [], 'unused_references': ['T-77'],
                        'allowed_missing': ['T-4']}
            ev = pathlib.Path(tmp) / 'evidence'
            summary = validate.validate_all({'source': 'notion-api', 'scenarios': [{**s, 'screen': f'tela de {s["id"]}', 'url': f'https://notion.test/{s["id"]}'} for s in SCENARIOS.values()] + [
                {'id': 'T-4', 'title': 'x', 'screen': 'tela de T-4'}]}, coverage, out, tests, ev, '6.0.0', {})
            self.assertEqual([r['screen'] for r in summary['results'] + summary['missing']], ['tela de T-1', 'tela de T-2', 'tela de T-4'])
            self.assertEqual([r['url'] for r in summary['results']], ['https://notion.test/T-1', 'https://notion.test/T-2'])
            evidence.report(ev)
            evidence.sums(ev)
            self.assertEqual(summary['installer']['sha256'], 'ab' * 32)
            self.assertTrue((ev / 'installer.json').is_file() and (ev / 'index.html').is_file() and (ev / 'T-1.html').is_file() and (ev / 'T-2.html').is_file())
            self.assertTrue(verdict.verdict(verdict.read_results(ev))[0])
            self.assertIn('installer.json', (ev / 'SHA256SUMS').read_text())


class SnapAndClaimTests(unittest.TestCase):
    """A moment the end of its step no longer shows becomes an extra image only when a later line says it reads it."""

    def run_lines(self):
        def search(ctx):
            ctx.snap('a')

        dictionary = Dictionary()
        dictionary.type('n', r'\d+', int)
        dictionary.phrase('quando', 'busco', id='busco')(search)
        dictionary.phrase('quando', 'sigo', id='sigo')(lambda ctx: None)
        dictionary.phrase('então', 'confiro {k:n}', id='confiro')(lambda ctx, k: ctx.claim('a', 'foto'))
        lines, problems = dictionary.read('Quando busco e sigo\nEntão confiro 1')
        self.assertEqual(problems, [])
        app, folder = fake_app.App(), pathlib.Path(tempfile.mkdtemp())
        ctx = runner.Context(app, {'id': 'T-X'}, lines, [], folder)
        ctx.run_line(0)
        ctx.run_line(1)
        return ctx, folder

    def test_a_snap_that_the_line_goes_on_after_is_a_photo_when_a_later_line_claims_it(self):
        ctx, folder = self.run_lines()
        self.assertEqual([p['shot'] for p in ctx.steps[0]['photos']], ['01-foto.png'])
        self.assertTrue((folder / '01-foto.png').is_file() and not (folder / '.snap-a.png').exists())

    def test_the_last_action_of_a_line_leaves_no_photo_because_the_step_image_shows_it(self):
        dictionary = toy(quando=('busco', lambda ctx: ctx.snap('a'), {}))
        dictionary.phrase('então', 'confiro', id='confiro')(lambda ctx: ctx.claim('a', 'foto'))
        lines, _ = dictionary.read('Quando busco\nEntão confiro')
        ctx = runner.Context(fake_app.App(), {'id': 'T-X'}, lines, [], pathlib.Path(tempfile.mkdtemp()))
        ctx.run_line(0)
        ctx.run_line(1)
        self.assertEqual(ctx.steps[0]['photos'], [])


class ModuleBoundaryTests(unittest.TestCase):
    def test_the_windows_driver_is_not_imported_by_the_pure_modules(self):
        self.assertNotIn('winapp', sys.modules)


if __name__ == '__main__':
    unittest.main()
