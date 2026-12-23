import io
import json
import unittest
import urllib.error

import notion
import scenarios
import support  # noqa: F401


def block(kind, text=''):
    return {'type': kind, kind: {'rich_text': [{'plain_text': text}] if text else []}}


def page(n):
    return {'id': f'p{n}', 'last_edited_time': 't', 'properties': {'ID': {'unique_id': {'prefix': 'T', 'number': n}}, 'Cenário': {'title': [{'plain_text': 't'}]}}}


class ParsingTests(unittest.TestCase):
    def test_takes_only_the_scenario_section(self):
        blocks = [block('heading_2', 'Fluxo'), {'type': 'image', 'image': {}}, block('heading_2', 'Cenário'), block('paragraph', 'Dado  que  a'),
                  block('paragraph', 'Quando b'), block('heading_2', 'Teste'), block('paragraph', 'x')]
        self.assertEqual(notion.scenario_text(blocks), 'Dado que a\nQuando b')

    def test_a_line_that_would_be_dropped_fails_naming_the_scenario(self):
        indented = {**block('paragraph', 'Dado que a'), 'has_children': True}
        column = {'type': 'column_list', 'column_list': {}, 'has_children': True}
        unread = {'type': 'table', 'table': {'table_width': 2}}
        for under in (indented, column, unread, {**block('heading_2', 'Cenário'), 'has_children': True}):
            blocks = [block('heading_2', 'Fluxo'), block('heading_2', 'Cenário'), block('paragraph', 'Quando b'), under]
            with self.subTest(kind=under['type']), self.assertRaisesRegex(notion.NotionError, r"T-7 'Pedido atrasado'.*Cenário"):
                notion.scenario_from_page({**page(7), 'properties': {**page(7)['properties'], 'Cenário': {'title': [{'plain_text': 'Pedido atrasado'}]}}}, blocks)

    def test_a_block_with_blocks_outside_the_section_is_not_a_problem(self):
        blocks = [{**block('paragraph', 'Nota'), 'has_children': True}, {'type': 'column_list', 'column_list': {}},
                  block('heading_2', 'Cenário'), block('paragraph', 'Quando b'), block('heading_2', 'Teste'), {'type': 'table', 'table': {}}]
        self.assertEqual(notion.scenario_text(blocks), 'Quando b')

    def test_hash_ignores_cosmetic_whitespace_but_not_words(self):
        self.assertEqual(notion.text_hash('Dado  a\n\nQuando b '), notion.text_hash('Dado a\nQuando b'))
        self.assertNotEqual(notion.text_hash('Dado a'), notion.text_hash('Dado b'))

    def test_read_all_follows_pagination_and_sorts(self):
        def call(method, path, body):
            if method == 'POST':
                return {'results': [page(2)], 'has_more': True, 'next_cursor': 'c'} if 'start_cursor' not in body else {'results': [page(1)], 'has_more': False}
            return {'results': [block('heading_2', 'Cenário'), block('paragraph', 'Dado a')], 'has_more': False}

        self.assertEqual([s['id'] for s in notion.read_all(call, 'ds')], ['T-1', 'T-2'])

    def test_the_scenario_keeps_the_address_of_its_page(self):
        self.assertEqual(notion.scenario_from_page({**page(1), 'url': 'https://notion.test/1'}, [])['url'], 'https://notion.test/1')

    def screens(self, features, answer):
        """The screens read_all gives to one page per item of `features` (a feature id or None), and the feature pages it asked for."""
        asked = []

        def call(method, path, body):
            if method == 'POST':
                pages = [page(n) for n in range(1, len(features) + 1)]
                for item, feature in zip(pages, features):
                    item['properties']['Feature'] = {'type': 'relation', 'relation': [{'id': feature}] if feature else []}
                return {'results': pages, 'has_more': False}
            if path.startswith('/v1/pages/'):
                asked.append(path)
                return answer()
            return {'results': [], 'has_more': False}

        return [s['screen'] for s in notion.read_all(call, 'ds')], asked

    def test_the_screen_is_the_title_of_the_feature_page_read_once(self):
        feature = {'properties': {'Nome': {'type': 'title', 'title': [{'plain_text': 'Produtos'}]}}}
        self.assertEqual(self.screens(['f1', 'f1', None], lambda: feature), (['Produtos', 'Produtos', ''], ['/v1/pages/f1']))

    def test_a_feature_page_the_integration_cannot_read_does_not_fail_the_run(self):
        def denied():
            raise notion.NotionError('no access')

        self.assertEqual(self.screens(['f1'], denied)[0], [''])

    def test_the_query_filters_essential_and_active(self):
        seen = []

        def call(method, path, body):
            seen.append((path, body))
            return {'results': [], 'has_more': False}

        notion.read_all(call, 'abc')
        self.assertEqual(seen[0][0], '/v1/data_sources/abc/query')
        self.assertEqual({c['property'] for c in seen[0][1]['filter']['and']}, {'Essencial', 'Ativo'})


class Opener:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return io.StringIO(json.dumps(outcome))


def http(code):
    return urllib.error.HTTPError('u', code, 'm', {}, io.BytesIO(b'{"message":"secret detail"}'))


class TransportTests(unittest.TestCase):
    def call(self, *outcomes):
        opener = Opener(*outcomes)
        return notion.api_call('tok', opener, lambda s: None)('POST', '/v1/data_sources/x/query', {}), opener

    def test_sends_the_token_and_returns_the_answer(self):
        answer, opener = self.call({'ok': 1})
        self.assertEqual(answer, {'ok': 1})
        self.assertEqual(opener.requests[0].get_header('Authorization'), 'Bearer tok')

    def test_an_unreadable_base_says_it_must_be_shared_with_the_integration(self):
        for code in (403, 404):
            with self.assertRaises(notion.NotionError) as caught:
                self.call(http(code))
            self.assertIn('shared with the integration', str(caught.exception))
            self.assertNotIn('secret detail', str(caught.exception))

    def test_a_rejected_token_is_named(self):
        with self.assertRaisesRegex(notion.NotionError, 'rejected the token'):
            self.call(http(401))

    def test_transient_errors_retry_then_succeed(self):
        self.assertEqual(self.call(http(429), http(503), {'ok': 1})[0], {'ok': 1})

    def test_gives_up_after_the_retries(self):
        with self.assertRaisesRegex(notion.NotionError, 'HTTP 503'):
            self.call(*[http(503)] * 5)

    def test_network_failure_is_reported(self):
        with self.assertRaisesRegex(notion.NotionError, 'unreachable'):
            self.call(*[urllib.error.URLError('down')] * 5)


class ScenariosTests(unittest.TestCase):
    def test_empty_token_fails_with_a_message(self):
        with self.assertRaisesRegex(notion.NotionError, 'notion-token secret is empty'):
            scenarios.read('  ', 'ds')

    def test_no_scenario_at_all_is_an_error(self):
        with self.assertRaisesRegex(notion.NotionError, 'no essential, active scenario'):
            scenarios.read('tok', 'ds', lambda m, p, b: {'results': [], 'has_more': False})

    def test_reads_live(self):
        def call(method, path, body):
            return {'results': [page(1)], 'has_more': False} if method == 'POST' else {'results': [block('heading_2', 'Cenário'), block('paragraph', 'Dado a')], 'has_more': False}

        data = scenarios.read('tok', 'ds', call)
        self.assertEqual(data['source'], 'notion-api')
        self.assertEqual(data['scenarios'][0]['id'], 'T-1')


if __name__ == '__main__':
    unittest.main()
