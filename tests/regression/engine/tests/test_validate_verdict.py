import json
import pathlib
import re
import tempfile
import unittest
from unittest import mock

import compare
import evidence
import numpy as np
import support  # noqa: F401
import validate
import verdict
from PIL import Image

TEXT = 'Dado que a\nQuando b\nEntão vejo 3 pedidos e 80 itens'
CHECKS = [{'label': 'Pedidos', 'expected': 3, 'read': 3, 'ok': True}, {'label': 'Itens a expedir', 'expected': 80, 'read': 80, 'ok': True}]


def write_run(root, checks=CHECKS, image_value=250, ok=True, dialogs=()):
    folder = root / 'reg' / 'T-9'
    folder.mkdir(parents=True)
    steps = []
    for n, (keyword, kind, text) in enumerate([('Dado', 'dado', 'que a'), ('Quando', 'quando', 'b'), ('Então', 'então', 'vejo 3 pedidos e 80 itens')], 1):
        Image.fromarray(np.full((40, 60, 3), image_value if n == 3 else 250, np.uint8)).save(folder / f'{n:02d}.png')
        found = checks if n in (1, 3) else []
        steps.append({'n': n, 'keyword': keyword, 'kind': kind, 'text': text, 'shot': f'{n:02d}.png', 'ok': ok, 'error': '', 'checks': found,
                      'reads': {c['label']: c['read'] for c in found}, 'masks': [], 'dialogs': list(dialogs) if n == 3 else []})
    (folder / 'scenario.json').write_text(json.dumps({'text_hash': 'h', 'steps': steps, 'session': 'launched'}))
    refs = root / 'refs' / 'T-9'
    refs.mkdir(parents=True)
    for n in (1, 2, 3):
        Image.fromarray(np.full((40, 60, 3), 250, np.uint8)).save(refs / f'{n:02d}.png')


def run(root):
    return validate.validate_scenario({'id': 'T-9', 'title': 't', 'text': TEXT, 'text_hash': 'h'}, root / 'reg', root / 'refs', root / 'ev')


class ValidateTests(unittest.TestCase):
    def check(self, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root, **kwargs)
            return run(root)

    def edit_step(self, root, n, **changes):
        path = root / 'reg' / 'T-9' / 'scenario.json'
        data = json.loads(path.read_text())
        data['steps'][n - 1].update(changes)
        path.write_text(json.dumps(data))

    def test_masks_that_hide_most_of_the_image_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            self.edit_step(root, 3, masks=[[0, 0, 60, 40]], size=[60, 40])
            result = run(root)
            self.assertFalse(result['ok'])
            self.assertIn('máscaras escondem 100%', str(result['problems']))

    def test_small_masks_are_fine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            self.edit_step(root, 3, masks=[[0, 0, 10, 10]], size=[60, 40])
            self.assertTrue(run(root)['ok'])

    def test_a_missing_png_is_a_failure_of_the_scenario_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            (root / 'reg' / 'T-9' / '03.png').unlink()
            result = run(root)
            self.assertFalse(result['ok'])
            self.assertIn('não foi gravada', str(result['problems']))

    def test_an_extra_photo_is_compared_with_its_own_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            Image.fromarray(np.full((40, 60, 3), 250, np.uint8)).save(root / 'reg' / 'T-9' / '03-falha.png')
            self.edit_step(root, 3, photos=[{'shot': '03-falha.png', 'masks': [], 'size': [60, 40]}])
            self.assertIn('sem imagem de referência', str(run(root)['problems']))
            Image.fromarray(np.full((40, 60, 3), 250, np.uint8)).save(root / 'refs' / 'T-9' / '03-falha.png')
            self.assertTrue(run(root)['ok'])
            Image.fromarray(np.full((40, 60, 3), 100, np.uint8)).save(root / 'reg' / 'T-9' / '03-falha.png')
            self.assertIn('03-falha.png', str(run(root)['problems']))

    def test_everything_matches(self):
        self.assertTrue(self.check()['ok'])

    def test_rows_are_one_per_comparison_the_step_made(self):
        result = self.check()
        self.assertEqual([e['label'] for e in result['expectations']], ['Pedidos', 'Itens a expedir', 'Pedidos', 'Itens a expedir'])
        self.assertEqual([r['label'] for r in result['steps'][2]['reads']], ['Pedidos', 'Itens a expedir'])

    def test_a_given_or_then_line_that_compared_nothing_promised_something_no_check_covers(self):
        result = self.check(checks=[])
        self.assertFalse(result['ok'])
        self.assertIn('a linha 1', str(result['problems']))
        self.assertIn('a linha 3', str(result['problems']))
        self.assertNotIn('a linha 2', str(result['problems']))  # a Quando line may compare nothing

    def test_a_run_of_another_text_than_the_one_validated_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            result = validate.validate_scenario({'id': 'T-9', 'title': 't', 'text': TEXT, 'text_hash': 'edited'}, root / 'reg', root / 'refs', root / 'ev')
        self.assertFalse(result['ok'])
        self.assertIn('texto de cenário diferente', str(result['problems']))

    def test_wrong_read_value_fails(self):
        result = self.check(checks=[{'label': 'Pedidos', 'expected': 3, 'read': 4, 'ok': False}])
        self.assertFalse(result['ok'])
        self.assertIn('valor lido diferente', str(result['problems']))

    def test_altered_image_fails_and_leaves_reference_and_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root, image_value=0)
            self.assertFalse(run(root)['ok'])
            self.assertTrue((root / 'ev' / 'T-9' / 'ref-03.png').is_file())
            self.assertTrue((root / 'ev' / 'T-9' / 'diff-03.png').is_file())
            self.assertFalse((root / 'ev' / 'T-9' / 'ref-01.png').exists())

    def test_missing_reference_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            (root / 'refs' / 'T-9' / '02.png').unlink()
            self.assertIn('sem imagem de referência', str(run(root)['problems']))

    def test_the_steps_without_a_reference_share_one_line(self):
        for gone, line in (((1, 2, 3), 'passos 1 a 3: '), ((1, 3), 'passos 1 e 3: '), ((2,), 'passo 2: imagem: ')):
            with self.subTest(gone), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                write_run(root)
                for n in gone:
                    (root / 'refs' / 'T-9' / f'{n:02d}.png').unlink()
                self.assertEqual(run(root)['problems'], [line + compare.NO_REFERENCE])

    def test_a_different_error_never_joins_the_missing_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            for n in (1, 2, 3):
                (root / 'refs' / 'T-9' / f'{n:02d}.png').unlink()
            self.edit_step(root, 1, ok=False, error='erro um')
            self.edit_step(root, 3, ok=False, error='erro dois')
            self.assertEqual(run(root)['problems'], ['passo 1: o passo falhou durante a execução: erro um', 'passo 3: o passo falhou durante a execução: erro dois',
                                                     f'passos 1 a 3: {compare.NO_REFERENCE}'])

    def test_the_same_error_in_two_steps_keeps_one_line_for_each(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            for n in (1, 2):
                self.edit_step(root, n, ok=False, error='a janela fechou')
            self.assertEqual(run(root)['problems'], [f'passo {n}: o passo falhou durante a execução: a janela fechou' for n in (1, 2)])

    def test_a_wrong_value_the_step_already_tells_is_not_repeated_and_the_others_stay(self):
        wrong = [{'label': 'Pedidos', 'expected': 3, 'read': 4, 'ok': False}, {'label': 'Itens a expedir', 'expected': 80, 'read': 79, 'ok': False}]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root)
            self.edit_step(root, 3, ok=False, error=validate.mismatch(wrong[0]), checks=wrong)
            self.assertEqual(run(root)['problems'], ['esperado Itens a expedir = 80: valor lido diferente do esperado (lido 79)',
                                                     'passo 3: o passo falhou durante a execução: Pedidos: a tela mostra 4, o cenário diz 3'])

    def test_unexpected_dialog_fails(self):
        self.assertFalse(self.check(dialogs=['Erro | falhou'])['ok'])

    def test_a_step_that_failed_while_running_fails(self):
        self.assertFalse(self.check(ok=False)['ok'])

    def test_missing_run_folder_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            result = validate.validate_scenario({'id': 'T-9', 'title': 't', 'text': TEXT, 'text_hash': 'h'}, root / 'reg', root / 'refs', root / 'ev')
            self.assertFalse(result['ok'])


def results(ok=True, installer=True, missing=(), allowed=(), problems=(), unused=()):
    return {'results': [{'id': 'A', 'title': 'a', 'ok': ok, 'steps': [], 'problems': []}], 'installer': {'file': 'x.exe', 'sha256': 'abc'} if installer else None,
            'missing': list(missing), 'allowed_missing': list(allowed), 'problems': list(problems), 'unused_references': list(unused)}


class VerdictTests(unittest.TestCase):
    def test_green_when_all_scenarios_pass(self):
        self.assertTrue(verdict.verdict(results())[0])

    def test_a_failed_scenario_is_red(self):
        self.assertFalse(verdict.verdict(results(ok=False))[0])

    def test_no_scenario_is_red(self):
        self.assertFalse(verdict.verdict({**results(), 'results': []})[0])

    def test_no_installer_record_is_red(self):
        self.assertIn('installer', verdict.verdict(results(installer=False))[1])

    def test_an_uncovered_scenario_passes_only_when_its_id_is_on_the_allowed_list(self):
        missing = [{'id': 'B', 'title': 'b'}, {'id': 'C', 'title': 'c'}]
        self.assertTrue(verdict.verdict(results(missing=missing, allowed=['B', 'C']))[0])
        self.assertFalse(verdict.verdict(results(missing=missing, allowed=['B']))[0])

    def test_references_of_a_scenario_that_is_gone_are_reported_and_never_red(self):
        self.assertTrue(verdict.verdict(results(unused=['T-9']))[0])

    def test_a_scenario_with_an_unknown_phrase_is_red_even_with_the_allowed_list(self):
        self.assertFalse(verdict.verdict(results(problems=[{'id': 'B'}]))[0])


def needs(**overrides):
    base = {name: {'result': 'success', 'outputs': {}} for name in ('scenarios', 'build', 'regression', 'validate', 'approval')}
    base['scenarios']['outputs'] = {'release': 'true'}
    for name, value in overrides.items():
        base[name] = {**base[name], **({'result': value} if isinstance(value, str) else value)}
    return base


class ResultTests(unittest.TestCase):
    def test_release_with_everything_green(self):
        self.assertTrue(verdict.result(needs())[0])

    def test_release_with_a_skipped_job_is_red(self):
        self.assertFalse(verdict.result(needs(approval='skipped'))[0])

    def test_release_with_a_failed_job_is_red(self):
        self.assertFalse(verdict.result(needs(validate='failure', approval='skipped'))[0])

    def test_not_a_release_finishes_green_with_everything_skipped(self):
        skipped = {name: {'result': 'skipped', 'outputs': {}} for name in ('build', 'regression', 'validate', 'approval')}
        self.assertTrue(verdict.result({'scenarios': {'result': 'success', 'outputs': {'release': 'false'}}, **skipped})[0])

    def test_a_scenarios_job_that_does_not_say_release_or_not_is_red_never_a_silent_green(self):
        self.assertFalse(verdict.result({**needs(), 'scenarios': {'result': 'success', 'outputs': {}}})[0])

    def test_scenarios_failing_is_always_red(self):
        self.assertFalse(verdict.result(needs(scenarios={'result': 'failure', 'outputs': {}}))[0])


class EvidenceTests(unittest.TestCase):
    def test_sums_list_every_file_but_themselves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'a.txt').write_text('a')
            (root / 'sub').mkdir()
            (root / 'sub' / 'b.txt').write_text('b')
            self.assertEqual(evidence.sums(root), 2)
            self.assertEqual(sorted(line.split('  ')[1] for line in (root / 'SHA256SUMS').read_text().splitlines()), ['a.txt', 'sub/b.txt'])
            self.assertEqual(evidence.sums(root), 2)

    def test_sums_end_every_line_with_a_line_feed_and_use_forward_slashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'sub').mkdir()
            (root / 'sub' / 'b.txt').write_text('b')
            written = []
            original = pathlib.Path.write_text

            def spy(path, data, *args, **kwargs):
                written.append(kwargs)
                return original(path, data, *args, **kwargs)

            with mock.patch.object(pathlib.Path, 'write_text', spy):
                evidence.sums(root)
            raw = (root / 'SHA256SUMS').read_bytes()
            self.assertNotIn(b'\r', raw)
            self.assertTrue(raw.endswith(b'  sub/b.txt\n'))
            # Linux text mode never makes a CR, so the spy is what fails there if newline='\n' is dropped.
            self.assertEqual(written[-1].get('newline'), '\n')

    def evidence_dir(self, root, **data):
        folder = root / 'A'
        folder.mkdir()
        Image.fromarray(np.full((4, 6, 3), 200, np.uint8)).save(folder / '01.png')
        Image.fromarray(np.full((4, 6, 3), 90, np.uint8)).save(folder / 'run.gif')
        step = {'n': 1, 'keyword': 'Dado', 'text': 'a', 'shot': '01.png', 'reads': [], 'image': {'identical': True, 'changed': 0, 'tile': 0}, 'ok': True, 'problems': [], 'seconds': 1}
        base = results()
        base['results'][0].update(steps=[step], expectations=[], text='Dado a', test='t', seconds=2, has_gif=True)
        (root / 'results.json').write_text(json.dumps({**base, 'version': '6.0.0', 'source': 'notion-api', 'generated': 't', 'commit': 'abc', **data}))

    def test_report_is_an_index_plus_one_self_contained_page_per_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.evidence_dir(root, missing=[{'id': 'T-9', 'title': 'x</script>'}])
            index = evidence.report(root)
            page = index.read_text(encoding='utf-8')
            self.assertEqual(index.name, 'index.html')
            self.assertIn('T-9', page)
            self.assertNotIn('x</script>', page)  # the data cannot close the script tag
            self.assertIn('essenciais sem teste', page)
            self.assertIn('${esc(r.id)}.html', page)  # the index links each scenario page
            scenario = (root / 'A.html').read_text(encoding='utf-8')
            self.assertIn('data:image/gif;base64,', scenario)
            self.assertIn('data:image/png;base64,', scenario)
            self.assertNotIn('src="01.png"', scenario)
            self.assertFalse((root / 'report.html').exists())
            for placeholder in ('__RESULTS__', '__ASSETS__'):
                self.assertNotIn(placeholder, scenario + page)

    def embedded(self, page, name):
        """The JSON a page carries in its <script id=name>."""
        return json.loads(re.search(rf'<script id="{name}" type="application/json">(.*?)</script>', page.read_text(encoding='utf-8'), re.S)[1])

    def reported(self, *scenarios, **data):
        """The index data and each scenario page data of a report with these (id, screen, ok)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rows = [{**results()['results'][0], 'id': i, 'screen': screen, 'ok': ok} for i, screen, ok in scenarios]
            (root / 'results.json').write_text(json.dumps({**results(), 'results': rows, **data}))
            index = self.embedded(evidence.report(root), 'results')
            return index, {i: self.embedded(root / f'{i}.html', 'results') for i, _, _ in scenarios}

    def test_the_bundle_carries_every_page_in_one_file_outside_the_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'evidence'
            root.mkdir()
            self.evidence_dir(root, missing=[{'id': 'T-9', 'title': 'x</script>'}])
            evidence.report(root)
            before = evidence.sums(root)
            out = evidence.bundle(root)
            self.assertEqual(out, root.parent / 'evidencias-6.0.0.html')
            self.assertEqual(self.embedded(out, 'pages'), {name: (root / name).read_text(encoding='utf-8') for name in ('index.html', 'A.html')})
            self.assertEqual(evidence.sums(root), before)

    def test_the_report_lists_failed_scenarios_first_then_the_screens_in_order(self):
        index, _ = self.reported(('1', 'Nova', True), ('2', 'Meta', True), ('3', 'Produtos', True), ('4', 'Meta', False), ('5', 'Produtos', True))
        self.assertEqual([r['id'] for r in index['results']], ['4', '3', '5', '2', '1'])

    def test_each_scenario_page_knows_its_neighbours_in_the_order_of_the_list(self):
        _, pages = self.reported(('1', 'Produtos', True), ('2', 'Abertura', True), ('3', 'Meta', False))
        self.assertEqual({i: (p['previous'], p['next']) for i, p in pages.items()}, {'3': (None, '2'), '2': ('3', '1'), '1': ('2', None)})
        self.assertEqual([r['id'] for r in pages['2']['results']], ['2'])

    def test_the_report_shows_the_verdict_and_not_only_the_scenarios(self):
        self.assertTrue(self.reported(('1', '', True))[0]['approved'])
        self.assertFalse(self.reported(('1', '', True), missing=[{'id': '9', 'title': 'x', 'screen': ''}])[0]['approved'])

    def test_the_photos_of_a_step_go_into_the_page_with_their_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.evidence_dir(root)
            data = json.loads((root / 'results.json').read_text())
            data['results'][0]['steps'][0]['photos'] = [{'shot': '01-falha.png', 'image': {'ok': False, 'identical': False, 'changed': 9}}]
            (root / 'results.json').write_text(json.dumps(data))
            for name in ('01-falha.png', 'ref-01-falha.png', 'diff-01-falha.png'):
                (root / 'A' / name).write_bytes(b'x')
            evidence.report(root)
            self.assertEqual(set(self.embedded(root / 'A.html', 'assets')), {'run.gif', '01.png', '01-falha.png', 'ref-01-falha.png', 'diff-01-falha.png'})

    def test_the_pages_carry_the_stylesheet_and_fetch_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.evidence_dir(root)
            for page in (evidence.report(root), root / 'A.html'):
                text = page.read_text(encoding='utf-8')
                self.assertIn('font-variant-numeric', text)
                self.assertNotIn('__STYLE__', text)
                self.assertNotRegex(text, r'@font-face|@import|url\(|<link|src="http')

    def test_replacement_templates_change_the_look_without_the_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.evidence_dir(root)
            templates = root / 'other'
            templates.mkdir()
            (templates / 'index.html').write_text('<p>other index</p><script>__RESULTS__</script>')
            (templates / 'scenario.html').write_text('<p>other scenario</p><script>__RESULTS__ __ASSETS__</script>')
            evidence.report(root, templates)
            self.assertIn('other index', (root / 'index.html').read_text())
            self.assertIn('other scenario', (root / 'A.html').read_text())
            (templates / 'scenario.html').write_text('no placeholder')
            with self.assertRaises(ValueError):
                evidence.report(root, templates)

    def test_summary_lists_uncovered_scenarios_and_the_installer_hash(self):
        text = evidence.summary({**results(missing=[{'id': 'B', 'title': 'bee'}]), 'source': 'notion-api'})
        self.assertIn('B — bee', text)
        self.assertIn('sha256 abc', text)


if __name__ == '__main__':
    unittest.main()
