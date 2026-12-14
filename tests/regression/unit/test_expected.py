import unittest

import support  # noqa: F401
import expected

MCBDD_2 = ('Dado que estou em Produtos, com o período de 07/12/2026 a 13/12/2026\nQuando clico em Consultar\n'
           'Então os cards mostram 3 pedidos, 80 itens e 3 produtos')
MCBDD_3 = ('Dado que pedidos diferentes do período têm Pirulito (20 e 5) e Trufa (10 e 15)\nQuando consulto de 07/12/2026 a 13/12/2026\n'
           'Então a tabela mostra Bombom 30, Pirulito 25 e Trufa 25\nE o total geral é 80')


def pairs(text):
    return [(e['key'], e['value'], e['line']) for e in expected.parse(text)['expectations']]


class ExpectedValuesTests(unittest.TestCase):
    def test_period_and_counts(self):
        self.assertEqual(pairs(MCBDD_2), [('date_start', '07/12/2026', 0), ('date_end', '13/12/2026', 0),
                                          ('orders', 3, 2), ('items', 80, 2), ('products', 3, 2)])

    def test_table_rows_and_total(self):
        self.assertEqual(pairs(MCBDD_3), [('date_start', '07/12/2026', 1), ('date_end', '13/12/2026', 1),
                                          ('product:Bombom', 30, 2), ('product:Pirulito', 25, 2), ('product:Trufa', 25, 2), ('total', 80, 3)])

    def test_flags(self):
        text = 'Dado que x\nQuando abro o app\nEntão a janela aparece autenticada, com a planilha ativa\nE Produtos está no estado vazio'
        self.assertEqual(pairs(text), [('authenticated', True, 2), ('sheet_active', True, 2), ('empty_state', True, 3)])

    def test_singular_nouns(self):
        self.assertEqual(pairs('Dado a\nQuando b\nEntão vejo 1 pedido, 1 item e 1 produto'), [('orders', 1, 2), ('items', 1, 2), ('products', 1, 2)])

    def test_e_inherits_the_previous_keyword(self):
        parsed = expected.parse('Dado a\nE b\nQuando c\nEntão d\nE e')
        self.assertEqual([x['effective'] for x in parsed['lines']], ['Dado', 'Dado', 'Quando', 'Então', 'Então'])

    def test_then_line_without_a_recognized_value_is_reported(self):
        parsed = expected.parse('Dado a\nQuando b\nEntão nenhum aviso aparece')
        self.assertEqual(parsed['expectations'], [])
        self.assertEqual(parsed['unparsed'], [2])

    def test_counts_in_a_given_line_are_not_expectations(self):
        self.assertEqual(pairs('Dado que há 5 pedidos\nQuando abro\nEntão vejo 2 pedidos'), [('orders', 2, 2)])

    def test_line_without_keyword_is_rejected(self):
        with self.assertRaises(ValueError):
            expected.parse('Dado a\nalguma coisa')


if __name__ == '__main__':
    unittest.main()
