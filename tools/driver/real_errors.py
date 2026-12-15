"""Erros que o backend devolve quando o modo de dados reais recusa uma escrita."""

from maria_cacau.backend.errors import BackendError


class RealModeRefusedError(BackendError):
    http_status = 403


class SheetWriteRefusedError(RealModeRefusedError):
    code         = "RD01"
    user_message = "Modo de dados reais: a planilha é só leitura. A gravação foi recusada."
    dev_message  = "Real-data mode refuses any write to the spreadsheet."


class MetaSendRefusedError(RealModeRefusedError):
    code         = "RD02"
    user_message = "Modo de dados reais: o envio para a Meta está desligado. Nada foi enviado."
    dev_message  = "Real-data mode refuses any call to the Meta Conversions API."
