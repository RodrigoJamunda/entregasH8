"""Entidade de domínio `Morador` 
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

# Nomes das colunas da planilha `moradores` (Tabela II).
COL_ID = "ID"
COL_NOME = "Nome"
COL_BLOCO = "Bloco"
COL_APARTAMENTO = "Apartamento"
COL_VAGA = "Vaga"
COL_EMAIL = "Email"

COLUNAS = (COL_ID, COL_NOME, COL_BLOCO, COL_APARTAMENTO, COL_VAGA, COL_EMAIL)


@dataclass(frozen=True)
class Morador:
    id: int
    nome: str
    bloco: str
    apartamento: int
    vaga: str
    email: str

    @property
    def apartamento_completo(self) -> str:
        """Identificação do apartamento no formato usado nos seletores (ex.: 'B-204')."""
        return f"{self.bloco}-{self.apartamento}"

    @property
    def email_mascarado(self) -> str:
        """[NF002] Mascaramento do e-mail para exibição no balcão (ex.: f****@gmail.com)."""
        email = (self.email or "").strip()
        if "@" not in email:
            return "***"
        usuario, _, dominio = email.partition("@")
        if not usuario:
            return f"***@{dominio}"
        # Máscara de tamanho fixo: não revela o comprimento do usuário.
        return f"{usuario[0]}****@{dominio}"

    @classmethod
    def de_linha(cls, linha: Mapping[str, Any]) -> "Morador":
        """Constrói um `Morador` a partir de uma linha da planilha `moradores`."""
        return cls(
            id=_para_int(linha.get(COL_ID)),
            nome=str(linha.get(COL_NOME, "")).strip(),
            bloco=str(linha.get(COL_BLOCO, "")).strip().upper(),
            apartamento=_para_int(linha.get(COL_APARTAMENTO)),
            vaga=str(linha.get(COL_VAGA, "")).strip().upper(),
            email=str(linha.get(COL_EMAIL, "")).strip(),
        )


def _para_int(valor: Any) -> int:
    """Converte valores vindos da planilha (str, float, vazio) para inteiro."""
    try:
        return int(float(str(valor).strip()))
    except (TypeError, ValueError):
        return 0
