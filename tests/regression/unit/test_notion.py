import unittest

import support  # noqa: F401
import notion


def block(kind, text=''):
    return {'type': kind, kind: {'rich_text': [{'plain_text': text}] if text else []}}


class NotionParsingTests(unittest.TestCase):
    def test_takes_only_the_scenario_section(self):
        blocks = [block('heading_2', 'Fluxo'), {'type': 'image', 'image': {}}, block('heading_2', 'Cenário'), block('paragraph', 'Dado  que  a'),
                  block('paragraph', 'Quando b'), block('heading_2', 'Teste'), block('paragraph', 'tests/x.py')]
        self.assertEqual(notion.scenario_text(blocks), 'Dado que a\nQuando b')

    def test_hash_ignores_cosmetic_whitespace_but_not_words(self):
        self.assertEqual(notion.text_hash('Dado  a\n\nQuando b '), notion.text_hash('Dado a\nQuando b'))
        self.assertNotEqual(notion.text_hash('Dado a'), notion.text_hash('Dado b'))

    def test_scenario_from_page(self):
        page = {'properties': {'ID': {'unique_id': {'prefix': 'MCBDD', 'number': 2}}, 'Cenário': {'title': [{'plain_text': 'Consultar'}]}},
                'last_edited_time': '2026-12-14T04:32:00.000Z'}
        scenario = notion.scenario_from_page(page, [block('heading_2', 'Cenário'), block('paragraph', 'Dado a')])
        self.assertEqual((scenario['id'], scenario['title'], scenario['text']), ('MCBDD-2', 'Consultar', 'Dado a'))
        self.assertEqual(scenario['text_hash'], notion.text_hash('Dado a'))

    def test_read_all_follows_pagination(self):
        calls = []

        def call(method, path, body):
            calls.append(path)
            if method == 'POST':
                page = lambda n: {'id': f'p{n}', 'last_edited_time': 't', 'properties': {'ID': {'unique_id': {'prefix': 'MCBDD', 'number': n}}, 'Cenário': {'title': [{'plain_text': 't'}]}}}
                return {'results': [page(2)], 'has_more': True, 'next_cursor': 'c'} if 'start_cursor' not in body else {'results': [page(1)], 'has_more': False}
            return {'results': [block('heading_2', 'Cenário'), block('paragraph', 'Dado a')], 'has_more': False}

        self.assertEqual([s['id'] for s in notion.read_all(call)], ['MCBDD-1', 'MCBDD-2'])


if __name__ == '__main__':
    unittest.main()
