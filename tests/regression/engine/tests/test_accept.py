import contextlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import support  # noqa: F401
import cli
from accept import run_origin


def run_dir(root: pathlib.Path) -> pathlib.Path:
    run = root / 'run'
    if run.exists():
        return run
    for scenario in ('T-1', 'T-2'):
        (run / scenario).mkdir(parents=True)
        (run / scenario / 'scenario.json').write_text(json.dumps({'id': scenario}))
        (run / scenario / '01.png').write_bytes(scenario.encode())
        (run / scenario / 'run.gif').write_bytes(b'gif')
    (run / 'installer.json').write_text('{}')
    return run


def accept(root: pathlib.Path, branch: str = 'release/6.0.0', repository: str = 'o/r', workflow: str = '.github/workflows/regression.yml', **env) -> tuple[int, str]:
    out = io.StringIO()
    base = {'HEAD_REF': 'release/6.0.0', 'RUN_DIR': str(run_dir(root)), 'TESTS_DIR': str(root / 'tests'), 'RUN_ID': '7', 'GH_TOKEN': 't', 'GITHUB_REPOSITORY': 'o/r'}
    with contextlib.redirect_stdout(out), mock.patch('accept.run_origin', return_value={'branch': branch, 'repository': repository, 'workflow': workflow}):
        code = cli.main(['cli.py', 'accept'], {**base, **env})
    return code, out.getvalue()


class AcceptJobTests(unittest.TestCase):
    def test_a_scenario_with_a_failed_step_is_refused_and_nothing_is_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            run = run_dir(root)
            (run / 'T-2' / 'scenario.json').write_text(json.dumps({'id': 'T-2', 'fatal': '', 'steps': [{'n': 1, 'ok': True}, {'n': 2, 'ok': False}]}))
            code, output = accept(root)
            self.assertEqual(code, 1)
            self.assertIn('T-2 did not pass', output)
            self.assertFalse((root / 'tests' / 'references').exists())

    def test_a_scenario_that_ended_with_a_fatal_error_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = run_dir(pathlib.Path(tmp))
            (run / 'T-1' / 'scenario.json').write_text(json.dumps({'id': 'T-1', 'fatal': 'RuntimeError()', 'steps': []}))
            self.assertEqual(accept(pathlib.Path(tmp))[0], 1)

    def test_the_extra_photos_of_a_step_are_accepted_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            run = run_dir(root)
            (run / 'T-1' / '02-falha.png').write_bytes(b'photo')
            self.assertEqual(accept(root)[0], 0)
            self.assertEqual((root / 'tests' / 'references' / 'T-1' / '02-falha.png').read_bytes(), b'photo')

    def test_copies_only_the_step_images_of_every_scenario_into_the_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            code, _ = accept(root)
            self.assertEqual(code, 0)
            self.assertEqual((root / 'tests' / 'references' / 'T-2' / '01.png').read_bytes(), b'T-2')
            self.assertFalse((root / 'tests' / 'references' / 'T-1' / 'run.gif').exists())

    def test_ids_limit_the_scenarios(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.assertEqual(accept(root, IDS='T-2')[0], 0)
            self.assertFalse((root / 'tests' / 'references' / 'T-1').exists())
            self.assertTrue((root / 'tests' / 'references' / 'T-2').exists())

    def test_references_dir_moves_the_accepted_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.assertEqual(accept(root, REFERENCES_DIR=str(root / 'wiki' / 'references'))[0], 0)
            self.assertTrue((root / 'wiki' / 'references' / 'T-2' / '01.png').is_file())
            self.assertFalse((root / 'tests' / 'references').exists())

    def test_a_run_of_another_branch_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            code, text = accept(root, branch='release/5.9.0')
            self.assertEqual(code, 1)
            self.assertIn("is of the branch 'release/5.9.0'", text)
            self.assertFalse((root / 'tests').exists())

    def test_a_run_of_another_repository_is_refused_even_with_the_same_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            code, text = accept(root, repository='fork/r')
            self.assertEqual(code, 1)
            self.assertIn("repository 'fork/r'", text)
            self.assertFalse((root / 'tests').exists())

    def test_a_run_of_another_workflow_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            code, text = accept(root, workflow='.github/workflows/other.yml')
            self.assertEqual(code, 1)
            self.assertIn("workflow '.github/workflows/other.yml'", text)
            self.assertFalse((root / 'tests').exists())

    def test_the_origin_of_a_run_is_read_from_github(self):
        run = {'head_branch': 'release/6.0.0', 'head_repository': {'full_name': 'o/r'}, 'path': '.github/workflows/regression.yml@refs/pull/7/merge'}
        answer = io.BytesIO(json.dumps(run).encode())
        seen = []

        def opener(request, timeout):
            seen.append((request.full_url, request.get_header('Authorization')))
            return contextlib.closing(answer)

        self.assertEqual(run_origin('tok', 'o/r', '7', opener), {'branch': 'release/6.0.0', 'repository': 'o/r', 'workflow': '.github/workflows/regression.yml'})
        self.assertEqual(seen, [('https://api.github.com/repos/o/r/actions/runs/7', 'Bearer tok')])

    def test_a_branch_that_is_not_a_release_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            code, text = accept(root, HEAD_REF='develop')
            self.assertEqual(code, 1)
            self.assertIn('not a release branch', text)
            self.assertFalse((root / 'tests').exists())

    def test_an_artifact_without_scenarios_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'run').mkdir()
            code, text = accept(root)
            self.assertEqual(code, 1)
            self.assertIn('no scenario folder to accept', text)


if __name__ == '__main__':
    unittest.main()
