import unittest


class ImportTests(unittest.TestCase):
    def test_package_and_testing_import(self):
        import maria_cacau_backend
        import maria_cacau_backend.testing

        self.assertTrue(maria_cacau_backend.__doc__)


if __name__ == "__main__":
    unittest.main()
