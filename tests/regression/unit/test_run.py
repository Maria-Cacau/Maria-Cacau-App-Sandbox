import json
import pathlib
import sys
import tempfile
import unittest

import support  # noqa: F401
import fake_app

sys.modules['app'] = fake_app
import run  # noqa: E402
import validate  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests' / 'regression'))
import scenario_tests  # noqa: E402

SNAPSHOT = {s['id']: s for s in json.loads((ROOT / 'tests' / 'regression' / 'unit' / 'fixture-snapshot.json').read_text(encoding='utf-8'))['scenarios']}
REGISTRY = json.loads((ROOT / 'tests' / 'regression' / 'unit' / 'fixture-registry.json').read_text(encoding='utf-8'))


class RunWithFakeAppTests(unittest.TestCase):
    """The real scenario tests and the real runner against a fake app, then the real validation."""

    def test_the_three_registered_scenarios_run_and_validate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / 'regression'
            for scenario_id, entry in REGISTRY.items():
                run.run_scenario({'id': scenario_id, 'test': entry['test']}, SNAPSHOT[scenario_id], scenario_tests, out)
            references = pathlib.Path(tmp) / 'refs'
            for folder in out.iterdir():
                (references / folder.name).mkdir(parents=True)
                for png in folder.glob('*.png'):
                    (references / folder.name / png.name).write_bytes(png.read_bytes())
            for scenario_id, entry in REGISTRY.items():
                result = validate.validate_scenario({'id': scenario_id, 'test': entry['test']}, SNAPSHOT[scenario_id], out, references, pathlib.Path(tmp) / 'ev')
                self.assertEqual(result['problems'], [], scenario_id)
            record = json.loads((out / 'MCBDD-2' / 'scenario.json').read_text(encoding='utf-8'))
            self.assertEqual(record['steps'][2]['reads'], {'orders': 3, 'items': 80, 'products': 3})
            self.assertEqual(record['steps'][0]['reads'], {'date_start': '07/12/2026', 'date_end': '13/12/2026'})

    def test_a_wrong_expected_value_in_the_scenario_text_fails_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / 'regression'
            wrong = dict(SNAPSHOT['MCBDD-2'], text=SNAPSHOT['MCBDD-2']['text'].replace('3 pedidos', '4 pedidos'))
            run.run_scenario({'id': 'MCBDD-2', 'test': REGISTRY['MCBDD-2']['test']}, wrong, scenario_tests, out)
            references = pathlib.Path(tmp) / 'refs' / 'MCBDD-2'
            references.mkdir(parents=True)
            for png in (out / 'MCBDD-2').glob('*.png'):
                (references / png.name).write_bytes(png.read_bytes())
            result = validate.validate_scenario({'id': 'MCBDD-2', 'test': 't'}, wrong, out, pathlib.Path(tmp) / 'refs', pathlib.Path(tmp) / 'ev')
            self.assertFalse(result['ok'])
            self.assertIn('orders', str(result['problems']))


if __name__ == '__main__':
    unittest.main()
