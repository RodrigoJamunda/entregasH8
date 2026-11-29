"""Entidade de domínio `Funcionario`
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


COL_ID = "ID"
COL_NOME = "Nome"

COLUNAS = (COL_ID, COL_NOME)


@dataclass(frozen=True)
class Funcionario:
    id: int
    nome: str

    @classmethod
    def de_linha(cls, linha: Mapping[str, Any]) -> "Funcionario":
        """Constrói um `Funcionario` a partir de uma linha da planilha `funcionarios`."""
        bruto = linha.get(COL_ID)
        try:
            identificador = int(float(str(bruto).strip()))
        except (TypeError, ValueError):
            identificador = 0
        return cls(id=identificador, nome=str(linha.get(COL_NOME, "")).strip())

    def para_linha(self) -> dict[str, Any]:
        """Serializa o funcionário como uma linha da planilha `funcionarios`."""
        return {COL_ID: self.id, COL_NOME: self.nome}
