import unittest

import support  # noqa: F401
import registry

SCENARIOS = [{'id': 'MCBDD-1', 'title': 'a', 'text_hash': 'sha256:1'}, {'id': 'MCBDD-2', 'title': 'b', 'text_hash': 'sha256:2'},
             {'id': 'MCBDD-3', 'title': 'c', 'text_hash': 'sha256:3'}]
TESTS = {'test_one', 'test_two'}


class RegistryTests(unittest.TestCase):
    def test_all_covered(self):
        report = registry.check(SCENARIOS[:2], {'MCBDD-1': {'test': 'test_one', 'hash': 'sha256:1'}, 'MCBDD-2': {'test': 'test_two', 'hash': 'sha256:2'}}, TESTS, False)
        self.assertEqual([c['id'] for c in report['covered']], ['MCBDD-1', 'MCBDD-2'])
        self.assertFalse(report['failing'])

    def test_missing_fails_unless_allowed(self):
        entries = {'MCBDD-1': {'test': 'test_one', 'hash': 'sha256:1'}}
        self.assertTrue(registry.check(SCENARIOS[:2], entries, TESTS, False)['failing'])
        allowed = registry.check(SCENARIOS[:2], entries, TESTS, True)
        self.assertFalse(allowed['failing'])
        self.assertEqual([m['id'] for m in allowed['missing']], ['MCBDD-2'])

    def test_changed_hash_is_a_problem_even_when_missing_is_allowed(self):
        report = registry.check(SCENARIOS[:1], {'MCBDD-1': {'test': 'test_one', 'hash': 'sha256:old'}}, TESTS, True)
        self.assertTrue(report['failing'])
        self.assertIn('changed', report['problems'][0]['why'])
        self.assertEqual(report['covered'], [])

    def test_registered_test_that_does_not_exist_is_a_problem(self):
        report = registry.check(SCENARIOS[:1], {'MCBDD-1': {'test': 'test_gone', 'hash': 'sha256:1'}}, TESTS, True)
        self.assertTrue(report['failing'])

    def test_orphan_entry_only_warns(self):
        report = registry.check(SCENARIOS[:1], {'MCBDD-1': {'test': 'test_one', 'hash': 'sha256:1'}, 'MCBDD-9': {'test': 'test_one', 'hash': 'x'}}, TESTS, False)
        self.assertEqual(report['orphans'], ['MCBDD-9'])
        self.assertFalse(report['failing'])

    def test_defined_tests_reads_function_names_without_importing(self):
        source = 'import not_installed\n\ndef test_a(ctx):\n    pass\n\ndef helper():\n    pass\n\nclass T:\n    def test_nested(self): pass\n'
        self.assertEqual(registry.defined_tests(source), {'test_a'})


if __name__ == '__main__':
    unittest.main()
