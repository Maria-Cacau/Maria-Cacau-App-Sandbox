"""Cifra dos segredos gravados em arquivo.

No Windows o DPAPI amarra o conteúdo ao usuário logado: o arquivo só abre na mesma conta e
máquina, sem chave para guardar ou vazar. Fora do Windows (uso de desenvolvimento) não há
equivalente sem dependência nova, então o conteúdo segue em claro e a proteção fica no
`chmod 600` do arquivo. `ctypes.wintypes` só é importado dentro do caminho Windows para o módulo
continuar importável no macOS/Linux.
"""

import ctypes
import sys
from abc import ABC, abstractmethod

_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class FileCipher(ABC):
    @abstractmethod
    def encrypt(self, data: bytes) -> bytes: ...

    @abstractmethod
    def decrypt(self, data: bytes) -> bytes: ...


class DPAPICipher(FileCipher):
    """Windows apenas. Sem entropia extra e sem `LOCAL_MACHINE`: o escopo é o usuário atual."""

    def encrypt(self, data: bytes) -> bytes:
        return self._transform(data, protect=True)

    def decrypt(self, data: bytes) -> bytes:
        return self._transform(data, protect=False)

    def _transform(self, data: bytes, protect: bool) -> bytes:
        from ctypes import wintypes

        class _DataBlob(ctypes.Structure):
            _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]

        crypt32  = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32

        buffer  = ctypes.create_string_buffer(data, len(data))
        source  = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        result  = _DataBlob()
        convert = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData

        ok = convert(
            ctypes.byref(source), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(result),
        )
        if not ok:
            raise ctypes.WinError()

        try:
            return ctypes.string_at(result.pbData, result.cbData)
        finally:
            kernel32.LocalFree(result.pbData)


class PlainCipher(FileCipher):
    """Identidade — só para macOS/Linux em desenvolvimento; o arquivo mantém `chmod 600`."""

    def encrypt(self, data: bytes) -> bytes:
        return data

    def decrypt(self, data: bytes) -> bytes:
        return data


def default_cipher() -> FileCipher:
    return DPAPICipher() if sys.platform == 'win32' else PlainCipher()
