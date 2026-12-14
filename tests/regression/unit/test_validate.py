import json
import pathlib
import tempfile
import unittest

import numpy as np
from PIL import Image

import support  # noqa: F401
import validate

TEXT = 'Dado que a\nQuando b\nEntão vejo 3 pedidos e 80 itens'


def write_run(root, reads_then, image_value=250, ok=True, dialogs=()):
    folder = root / 'reg' / 'MCBDD-9'
    folder.mkdir(parents=True)
    steps = []
    for n, (keyword, text) in enumerate([('Dado', 'que a'), ('Quando', 'b'), ('Então', 'vejo 3 pedidos e 80 itens')], 1):
        Image.fromarray(np.full((40, 60, 3), image_value if n == 3 else 250, np.uint8)).save(folder / f'{n:02d}.png')
        steps.append({'n': n, 'keyword': keyword, 'text': text, 'shot': f'{n:02d}.png', 'ok': ok, 'error': '', 'reads': reads_then if n == 3 else {},
                      'masks': [], 'dialogs': list(dialogs) if n == 3 else []})
    (folder / 'scenario.json').write_text(json.dumps({'text_hash': 'h', 'steps': steps}))
    refs = root / 'refs' / 'MCBDD-9'
    refs.mkdir(parents=True)
    for n in (1, 2, 3):
        Image.fromarray(np.full((40, 60, 3), 250, np.uint8)).save(refs / f'{n:02d}.png')


def run(root):
    entry = {'id': 'MCBDD-9', 'test': 'test_x'}
    return validate.validate_scenario(entry, {'title': 't', 'text': TEXT, 'text_hash': 'h'}, root / 'reg', root / 'refs', root / 'ev')


class ValidateTests(unittest.TestCase):
    def check(self, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root, **kwargs)
            return run(root)

    def test_everything_matches(self):
        self.assertTrue(self.check(reads_then={'orders': 3, 'items': 80})['ok'])

    def test_wrong_read_value_fails(self):
        result = self.check(reads_then={'orders': 4, 'items': 80})
        self.assertFalse(result['ok'])
        self.assertIn('valor lido diferente', str(result['problems']))

    def test_expected_value_no_check_covers_fails(self):
        result = self.check(reads_then={'orders': 3})
        self.assertFalse(result['ok'])
        self.assertIn('nenhuma verificação cobre', str(result['problems']))

    def test_altered_image_fails_and_leaves_reference_and_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write_run(root, reads_then={'orders': 3, 'items': 80}, image_value=0)
            result = run(root)
            self.assertFalse(result['ok'])
            self.assertTrue((root / 'ev' / 'MCBDD-9' / 'ref-03.png').is_file())
            self.assertTrue((root / 'ev' / 'MCBDD-9' / 'diff-03.png').is_file())
            self.assertFalse((root / 'ev' / 'MCBDD-9' / 'ref-01.png').exists())

    def test_unexpected_dialog_fails(self):
        self.assertFalse(self.check(reads_then={'orders': 3, 'items': 80}, dialogs=['Erro | falhou'])['ok'])

    def test_a_step_that_failed_while_running_fails(self):
        self.assertFalse(self.check(reads_then={'orders': 3, 'items': 80}, ok=False)['ok'])

    def test_missing_run_folder_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            result = validate.validate_scenario({'id': 'MCBDD-9', 'test': 't'}, {'title': 't', 'text': TEXT, 'text_hash': 'h'}, root / 'reg', root / 'refs', root / 'ev')
            self.assertFalse(result['ok'])


if __name__ == '__main__':
    unittest.main()
