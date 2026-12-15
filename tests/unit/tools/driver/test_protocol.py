"""Protocolo do driver: uma mensagem JSON por linha entre o cliente e o app.

Cenários:
- uma mensagem codificada vira uma única linha e volta igual ao decodificar, com acentos;
- linha que não é JSON, ou que não é um objeto, é recusada com a mensagem para o usuário;
- pedido, sucesso e falha têm o formato que o servidor e o cliente esperam.
"""

import pytest

from tools.driver.protocol import (Command, DriverError, decode, encode,
                                   failure, request, success)


class TestProtocol:
    def test_message_round_trips_as_one_line(self):
        # Given
        message = request(Command.SET, id="screen.name", value="Açaí\ncom quebra")

        # When
        line = encode(message)

        # Then
        assert line.endswith(b"\n") and line.count(b"\n") == 1
        assert decode(line.strip()) == message

    @pytest.mark.parametrize("line", [b"isto nao e json", b"[1, 2]", b'"texto"'])
    def test_invalid_line_is_refused(self, line: bytes):
        # When / Then
        with pytest.raises(DriverError, match="Mensagem inválida"):
            decode(line)

    def test_response_shapes(self):
        # When / Then
        assert request(Command.CLICK, id="a") == {"command": "click", "arguments": {"id": "a"}}
        assert success(pending=0) == {"ok": True, "data": {"pending": 0}}
        assert failure("falhou") == {"ok": False, "error": "falhou"}
