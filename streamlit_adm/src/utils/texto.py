"""Rotinas de tratamento de texto compartilhadas pela aplicação.

[NF010] Normalização canônica de strings (Unicode NFD): toda busca textual
passa por `normalizar`, de modo que "Abílio" e "Abilio" resultem na mesma
chave de comparação.
"""

from __future__ import annotations

import re
import unicodedata

_PONTUACAO = re.compile(r"[^\w\s]", flags=re.UNICODE)
_ESPACOS = re.compile(r"\s+")


def remover_acentos(texto: str) -> str:
    """Decompõe o texto em NFD e descarta os diacríticos (acentos, cedilhas)."""
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def normalizar(texto: str) -> str:
    """Devolve a forma canônica de busca: sem acentos, sem pontuação, maiúscula."""
    if texto is None:
        return ""
    sem_acentos = remover_acentos(str(texto))
    sem_pontuacao = _PONTUACAO.sub(" ", sem_acentos)
    return _ESPACOS.sub(" ", sem_pontuacao).strip().upper()


def contem(texto: str, trecho: str) -> bool:
    """Verifica se `trecho` ocorre em `texto` sob a forma normalizada."""
    return normalizar(trecho) in normalizar(texto)
