import contextlib
import io
import json
import os
import pathlib
import re
import tempfile
import unittest

import support  # noqa: F401
import cli
import stage

SCENARIOS = [
    {'id': 'T-1', 'title': 'opens', 'text': 'Dado que o app abre configurado\nQuando abro o app\nEntão a barra mostra o app configurado'},
    {'id': 'T-2', 'title': 'cards', 'text': 'Dado que o período é de 07/12/2026 a 13/12/2026\nQuando clico em Consultar\nEntão os cards trazem 3 pedidos, 80 itens e 3 produtos'},
    {'id': 'T-3', 'title': 'table', 'text': 'Dado que o período é de 07/12/2026 a 13/12/2026\nQuando clico em Consultar\nEntão a soma da tabela é 80'},
    {'id': 'T-4', 'title': 'not yet', 'text': 'Dado que o app abre configurado\nQuando troco a lua\nEntão a lua é nova'},
    {'id': 'T-5', 'title': 'not yet either', 'text': 'Quando troco o sol'},
]
GREEN = [{'id': 1, 'status': 'completed', 'conclusion': 'success'}]
RED = [{'id': 1, 'status': 'completed', 'conclusion': 'failure'}]


def page(scenario):
    prefix, number = scenario['id'].split('-')
    return {'id': scenario['id'], 'last_edited_time': 't', 'properties': {'ID': {'unique_id': {'prefix': prefix, 'number': int(number)}}, 'Cenário': {'title': [{'plain_text': scenario['title']}]}}}


def notion_call(method, path, body, scenarios=SCENARIOS):
    if method == 'POST':
        return {'results': [page(s) for s in scenarios], 'has_more': False}
    scenario = next(s for s in scenarios if s['id'] == path.split('/')[3])
    paragraphs = [{'type': 'paragraph', 'paragraph': {'rich_text': [{'plain_text': line}]}} for line in scenario['text'].splitlines()]
    return {'results': [{'type': 'heading_2', 'heading_2': {'rich_text': [{'plain_text': 'Cenário'}]}}] + paragraphs, 'has_more': False}


class StageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        self.out = pathlib.Path(self.tmp.name) / 'github-output'
        silence = contextlib.redirect_stdout(io.StringIO())
        silence.__enter__()
        self.addCleanup(silence.__exit__, None, None, None)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def env(self, **kwargs):
        return {'HEAD_REF': 'release/6.0.0', 'RELEASE_PREFIX': 'release/', 'GITHUB_OUTPUT': str(self.out), 'TESTS_DIR': str(support.FIXTURES / 'app-tests'),
                'NOTION_TOKEN': 'tok', 'NOTION_DATA_SOURCE': 'ds', 'ALLOWED_MISSING': ' '.join(s['id'] for s in SCENARIOS if s['id'] not in ('T-1', 'T-2', 'T-3')), 'PREMERGE_TIMEOUT_MINUTES': '1', **kwargs}

    def test_a_pull_request_that_is_not_a_release_finishes_at_once_without_reading_anything(self):
        self.assertEqual(stage.job(self.env(HEAD_REF='feat/x', NOTION_TOKEN='')), 0)
        self.assertEqual(self.out.read_text(), 'release=false\nversion=\n')
        self.assertFalse(pathlib.Path('scenarios').exists())

    def test_a_release_reads_notion_and_writes_the_coverage(self):
        self.assertEqual(stage.job(self.env(), lambda: GREEN, notion_call), 0)
        self.assertEqual(self.out.read_text(), 'release=true\nversion=6.0.0\n')
        coverage = json.loads(pathlib.Path('scenarios/coverage.json').read_text())
        self.assertEqual([c['id'] for c in coverage['covered']], ['T-1', 'T-2', 'T-3'])
        self.assertEqual(len(coverage['missing']), len(SCENARIOS) - 3)
        self.assertEqual(json.loads(pathlib.Path('scenarios/scenarios.json').read_text())['source'], 'notion-api')
        self.assertIn('# Frases que o teste entende', pathlib.Path('scenarios/phrases.md').read_text(encoding='utf-8'))

    def test_an_uncovered_scenario_that_is_not_on_the_allowed_list_fails(self):
        self.assertEqual(stage.job(self.env(ALLOWED_MISSING=''), lambda: GREEN, notion_call), 1)
        listed = [s['id'] for s in SCENARIOS if s['id'] not in ('T-1', 'T-2', 'T-3')]
        self.assertEqual(stage.job(self.env(ALLOWED_MISSING=' '.join(listed[1:])), lambda: GREEN, notion_call), 1)

    def test_an_unknown_phrase_fails_the_job_and_names_the_scenario_the_line_and_the_closest_phrases(self):
        listed = [s['id'] for s in SCENARIOS if s['id'] not in ('T-1', 'T-2', 'T-3')]
        edited = [dict(s, text=s['text'].replace('clico em Consultar', 'aperto Consultar')) if s['id'] == 'T-2' else s for s in SCENARIOS]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = stage.job(self.env(ALLOWED_MISSING=' '.join(listed)), lambda: GREEN, lambda m, p, b: notion_call(m, p, b, edited))
        self.assertEqual(code, 1)
        self.assertRegex(out.getvalue(), r'FAILS T-2.*\n  - linha 2: frase desconhecida \(quando\)')
        self.assertEqual(out.getvalue().count('(ex.:'), 3)

    def test_a_failed_premerge_stops_before_notion_is_read(self):
        def never(*args):
            raise AssertionError('Notion must not be read')

        with self.assertRaises(stage.premerge.PremergeError):
            stage.job(self.env(), lambda: RED, never)

    def test_run_turns_the_known_errors_into_a_red_job_with_a_message(self):
        self.assertEqual(stage.run(self.env(HEAD_REF='release/soon')), 1)


class CliTests(unittest.TestCase):
    def test_result_command_reads_the_needs_json(self):
        needs = {'scenarios': {'result': 'success', 'outputs': {'release': 'false'}}, 'build': {'result': 'skipped', 'outputs': {}}}
        self.assertEqual(cli.main(['cli', 'result'], {'NEEDS': json.dumps(needs)}), 0)
        needs['build']['result'] = 'failure'
        self.assertEqual(cli.main(['cli', 'result'], {'NEEDS': json.dumps(needs)}), 1)

    def test_unknown_command_is_refused(self):
        self.assertEqual(cli.main(['cli', 'nope'], {}), 2)


class NothingApprovesTests(unittest.TestCase):
    """The Approval job is a person's decision: no file of the engine or the workflows of this repository may call the approval API."""

    def test_no_code_touches_deployment_reviews(self):
        root = support.ENGINE.parents[2]
        files = [p for p in support.ENGINE.rglob('*') if 'tests' not in p.relative_to(support.ENGINE).parts] + list((root / '.github' / 'workflows').glob('regression*.yml'))
        forbidden = re.compile(r'pending_deployments|deployment_protection_rule|deployments/\d+|/review', re.I)
        for path in (p for p in files if p.is_file() and p.suffix in ('.py', '.yml', '.html')):
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                self.assertIsNone(forbidden.search(line), f'{path.name}:{number} calls the approval API')


if __name__ == '__main__':
    unittest.main()
