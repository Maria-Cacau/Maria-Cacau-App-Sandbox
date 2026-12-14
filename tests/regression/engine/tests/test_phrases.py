import unittest

import support  # noqa: F401
import page
import plan
from phrases import Dictionary, PhraseError


ENTAO = 'Quando abro o app\nEntão o total é 3'


def build() -> Dictionary:
    d = Dictionary()
    d.type('n', r'\d+', int, '3')
    d.type('txt', r'[^"]+', sample='texto')
    d.choice('estado', {'fica desativado': 'desativado', 'desativado': 'desativado', 'some': 'oculto'})

    @d.entao('o total é {n:n}', alias=('vejo {n:n} no total',))
    def total(ctx, n):
        """Lê o total."""
        ctx.check('total', n, 3)

    @d.entao('o total de entregas é {n:n}')
    def entregas(ctx, n):
        """Lê o total de entregas."""
        ctx.check('total', n, 3)

    @d.entao('a situação mostra "{t:txt}"[ e Enviar {e:estado}]')
    def situacao(ctx, t, e=None):
        """Lê a situação."""
        ctx.check(t, e, 1)

    @d.quando('clico em Consultar')
    def consultar(ctx):
        """Consulta."""

    @d.quando('abro o app')
    def abrir(ctx):
        """Abre."""

    return d


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.d = build()

    def one(self, kind, text):
        actions = self.d.resolve(kind, text)
        return [(a['pattern'].id.split('.')[-1], a['params']) for a in actions]

    def test_a_line_is_matched_whole_not_by_a_piece(self):
        self.assertEqual(self.one('então', 'o total é 2'), [('total', {'n': 2})])
        self.assertRaises(PhraseError, self.d.resolve, 'então', 'o total é 25 e 80')  # "é 2" is not "é 25"
        self.assertRaises(PhraseError, self.d.resolve, 'então', 'o total é 2 e mais uma promessa')

    def test_an_alias_is_the_same_phrase_with_other_words(self):
        self.assertEqual(self.one('então', 'vejo 7 no total'), [('total', {'n': 7})])

    def test_an_optional_stretch_gives_none_when_absent_and_the_meaning_when_present(self):
        self.assertEqual(self.one('então', 'a situação mostra "Pronto"'), [('situacao', {'t': 'Pronto', 'e': None})])
        self.assertEqual(self.one('então', 'a situação mostra "Pronto" e Enviar fica desativado'), [('situacao', {'t': 'Pronto', 'e': 'desativado'})])

    def test_typographic_quotes_and_no_break_spaces_from_notion_are_normalized(self):
        self.assertEqual(self.one('então', 'a situação mostra “Pronto” e Enviar some'), [('situacao', {'t': 'Pronto', 'e': 'oculto'})])

    def test_known_phrases_joined_by_e_or_e_depois_are_the_actions_of_one_line(self):
        self.assertEqual([a[0] for a in self.one('quando', 'abro o app e clico em Consultar')], ['abrir', 'consultar'])
        self.assertEqual([a[0] for a in self.one('quando', 'abro o app e depois clico em Consultar')], ['abrir', 'consultar'])

    def test_the_same_words_under_another_keyword_are_another_phrase(self):
        self.assertRaises(PhraseError, self.d.resolve, 'dado', 'o total é 2')

    def test_an_unknown_phrase_lists_the_three_closest_of_the_same_keyword(self):
        with self.assertRaises(PhraseError) as caught:
            self.d.resolve('então', 'o total de pedidos é 5')
        message = str(caught.exception)
        self.assertIn('frase desconhecida (então): "o total de pedidos é 5"', message)
        self.assertEqual(message.count('\n  - '), 3)
        self.assertLess(message.index('o total é {n:n}'), message.index('a situação mostra'))
        self.assertNotIn('clico em Consultar', message)

    def test_every_bad_line_of_a_scenario_is_listed_with_its_number_in_one_go(self):
        lines, problems = self.d.read('Dado abro o app\nQuando clico em Consultar\nEntão o total é 3\nE o que é isso\nE outra coisa')
        self.assertEqual(len(lines), 2)  # 'Dado abro o app' is a Quando phrase: unknown as a Dado
        self.assertEqual([p.split(':')[0] for p in problems], ['linha 1', 'linha 4', 'linha 5'])

    def test_a_scenario_cannot_start_with_e_or_without_a_keyword(self):
        self.assertIn('não pode começar com "E"', self.d.read('E o total é 3')[1][0])
        self.assertIn('não começa com Dado', self.d.read('Se o total é 3')[1][0])


class RegistrationTests(unittest.TestCase):
    def test_a_value_the_function_never_uses_is_a_promise_nothing_checks(self):
        d = Dictionary()
        d.type('n', r'\d+', int)

        def register():
            @d.entao('o total é {n:n}')
            def total(ctx, n):
                """Lê."""
                ctx.check('x', 1, 1)
        self.assertRaisesRegex(ValueError, "is never used", register)

    def test_a_wording_without_a_value_needs_the_function_to_have_a_default(self):
        d = Dictionary()
        d.type('n', r'\d+', int)

        def register():
            @d.entao('o total é {n:n}', alias=('o total',))
            def total(ctx, n):
                """Lê."""
                ctx.check('x', n, 1)
        self.assertRaisesRegex(ValueError, 'must give it a default', register)

    def test_two_functions_with_the_same_name_in_a_module_are_refused(self):
        d = Dictionary()

        def register():
            for _ in range(2):
                @d.quando('abro')
                def abrir(ctx):
                    """Abre."""
        self.assertRaisesRegex(ValueError, 'two phrases are called', register)


class PageTests(unittest.TestCase):
    def test_the_page_lists_every_phrase_with_its_example_what_it_does_and_its_other_wordings(self):
        text = page.render(build())
        self.assertIn('| Então o total é <n> | Então o total é 3 | Lê o total. | Então vejo <n> no total |', text)
        self.assertIn('| Quando abro o app | Quando abro o app | Abre. |  |', text)
        self.assertIn('| <estado> |', text)

    def test_the_example_of_a_phrase_leaves_the_optional_stretch_out(self):
        self.assertEqual(build().sample('a situação mostra "{t:txt}"[ e Enviar {e:estado}]'), 'a situação mostra "texto"')


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.d = build()

    def test_a_scenario_starts_fresh_if_a_phrase_needs_it_and_from_the_one_state_the_phrases_name_otherwise(self):
        d = Dictionary()
        for name, start in (('a', 'launch'), ('b', 'products-empty'), ('c', 'deliveries-empty'), ('e', None)):
            d.quando(name, start=start, id=name)(lambda ctx: None)
        self.assertEqual(plan.derive(d.read('Quando a\nE b')[0])[0]['start'], 'launch')
        self.assertEqual(plan.derive(d.read('Quando b\nE e')[0])[0]['start'], 'products-empty')
        self.assertEqual(plan.derive(d.read('Quando e')[0])[0]['start'], 'launch')
        self.assertIn('estados de início diferentes', plan.derive(d.read('Quando b\nE c')[0])[1][0])

    def test_two_different_worlds_in_one_scenario_are_a_problem_and_the_same_world_twice_is_not(self):
        d = Dictionary()
        one, two = plan.World(('1',), lambda: ({}, 'x')), plan.World(('2',), lambda: ({}, 'y'))
        for name, world in (('a', one), ('b', one), ('c', two)):
            d.quando(name, world=world, id=name)(lambda ctx: None)
        self.assertEqual(plan.derive(d.read('Quando a\nE b')[0])[1], [])
        self.assertIn('mundos simulados diferentes', plan.derive(d.read('Quando a\nE c')[0])[1][0])

    def test_a_world_that_is_a_function_of_the_values_says_when_it_does_not_know_them(self):
        d = Dictionary()
        d.type('txt', r'[^"]+')
        sheets = {'A': plan.World(('A',), lambda: ({}, 'x'))}
        d.dado('que "{a:txt}" existe', start='launch', world=lambda p: sheets[p['a']], id='existe')(lambda ctx, a: None)
        self.assertEqual(plan.derive(d.read('Dado que "A" existe')[0])[1], [])
        self.assertIn("'B'", plan.derive(d.read('Dado que "B" existe')[0])[1][0])

    def test_the_dialogs_the_phrases_promise_are_collected_once(self):
        d = Dictionary()
        d.type('txt', r'[^"]+')
        d.entao('aparece "{t:txt}"', dialog=lambda p: p['t'], id='aparece')(lambda ctx, t: None)
        self.assertEqual(plan.derive(d.read('Então aparece "Erro DS1"\nE aparece "Erro DS1"\nE aparece "Outro"')[0])[0]['dialogs'], ['Erro DS1', 'Outro'])

    def test_a_scenario_with_an_unknown_phrase_fails_unless_its_id_is_accepted_and_then_it_is_only_listed(self):
        scenarios = [{'id': 'T-1', 'title': 'a', 'text': ENTAO}, {'id': 'T-2', 'title': 'b', 'text': 'Quando faço o impossível'}]
        report = plan.check(scenarios, self.d, [])
        self.assertTrue(report['failing'])
        self.assertEqual([c['id'] for c in report['covered']], ['T-1'])
        self.assertIn('linha 1: frase desconhecida (quando)', report['problems'][0]['why'][0])
        accepted = plan.check(scenarios, self.d, ['T-2'])
        self.assertEqual((accepted['failing'], [m['id'] for m in accepted['missing']]), (False, ['T-2']))
        self.assertEqual([c['id'] for c in plan.check(scenarios[:1], self.d, ['T-1'])['covered']], ['T-1'])  # accepted but matched: it runs

    def test_a_scenario_with_no_line_or_no_entao_checks_nothing_and_is_a_problem_even_when_every_phrase_is_known(self):
        scenarios = [{'id': 'T-1', 'title': 'empty', 'text': ''}, {'id': 'T-2', 'title': 'no then', 'text': 'Quando abro o app\nE clico em Consultar'},
                     {'id': 'T-3', 'title': 'fine', 'text': ENTAO}]
        report = plan.check(scenarios, self.d, [])
        self.assertEqual([p['id'] for p in report['problems']], ['T-1', 'T-2'])
        self.assertIn('nenhuma linha', report['problems'][0]['why'][0])
        self.assertIn('nenhuma linha Então', report['problems'][1]['why'][0])
        self.assertEqual(([c['id'] for c in report['covered']], report['failing']), (['T-3'], True))

    def test_references_of_a_scenario_that_is_gone_are_listed_and_never_a_failure(self):
        import pathlib
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('T-1', 'T-77'):
                (pathlib.Path(tmp) / name).mkdir()
            report = plan.check([{'id': 'T-1', 'title': 'a', 'text': ENTAO}], self.d, [], pathlib.Path(tmp))
        self.assertEqual((report['unused_references'], report['failing']), (['T-77'], False))
        self.assertIn('T-77', plan.markdown(report))


if __name__ == '__main__':
    unittest.main()
