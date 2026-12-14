"""Where the app-specific part lives, under the tests folder of the repository (the folder that holds this engine).

  steps/           the dictionary of phrases (`steps/__init__.py` exports DICTIONARY) and the code each phrase runs
  references/      <scenario id>/NN.png and plan.json, the accepted images and what the text meant when they were accepted
"""

import importlib
import json
import pathlib
import sys


def read_json(path: pathlib.Path, default=None):
    if not path.is_file():
        if default is None:
            raise FileNotFoundError(f'{path} does not exist')
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def references(tests: pathlib.Path, env: dict) -> pathlib.Path:
    """The one place that says where the accepted images live: REFERENCES_DIR, or `references/` under the tests folder.
    Validate reads it and Accept writes it, so moving the images elsewhere is one input of the workflow."""
    return pathlib.Path(env['REFERENCES_DIR']) if env.get('REFERENCES_DIR') else tests / 'references'


def dictionary(tests: pathlib.Path):
    """The app's dictionary of phrases. Importing it brings no Windows module, so the Scenarios job reads it on Linux."""
    sys.path[:0] = [str(tests.resolve())]  # the app's own helper modules (screens, reading, netmock) sit next to `steps`
    return importlib.import_module('steps').DICTIONARY
