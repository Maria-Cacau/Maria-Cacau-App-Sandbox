"""Planilha de teste no Google: preenche com os pedidos fictícios do app, confere e devolve ao estado inicial.

Importar o app fora do ambiente de teste abriria a pasta de dados real, então o ambiente é fixado aqui, antes de
qualquer import dele."""

import os

os.environ["MC_ENVIRONMENT"] = "test"
