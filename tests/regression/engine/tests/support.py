import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parent
FIXTURES = HERE / 'fixtures'
sys.path.insert(0, str(ENGINE))
