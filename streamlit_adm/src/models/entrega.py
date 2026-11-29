"""Entidade de domínio `Entrega` (Figura 2 — Diagrama de classes).

"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import TYPE_CHECKING, Any, Iterable, Mapping

FUSO_BRASILIA = timezone(timedelta(hours=-3))


def agora() -> datetime:
    """Horário corrente em Brasília (GMT-3), sem tzinfo para compatibilidade com a planilha."""
    return datetime.now(FUSO_BRASILIA).replace(tzinfo=None)

from ..utils.texto import normalizar

if TYPE_CHECKING:  # evita dependência circular em tempo de execução
    from ..services.gerenciador_dados import GerenciadorDados

# Nomes das colunas da planilha `entregas` (Tabela III).
COL_ID = "ID"
COL_DESTINATARIO = "Destinatario"
COL_RECEBIDO_POR = "Recebido por"
COL_RETIRADO_POR = "Retirado por"
COL_DATA = "Data"

COLUNAS = (COL_ID, COL_DESTINATARIO, COL_RECEBIDO_POR, COL_RETIRADO_POR, COL_DATA)

FORMATO_DATA = "%d/%m/%Y %H:%M:%S"
SEPARADOR_DESTINATARIOS = ", "

# Sorteios aleatórios antes de recorrer à varredura determinística do sufixo.
_TENTATIVAS_SORTEIO = 100


@dataclass
class Entrega:
    id: str
    destinatario: str
    recebido_por: str
    retirado_por: str | None = None
    data: datetime = field(default_factory=agora)

    # ------------------------------------------------------------------
    # [RF004] Geração de código identificador único de encomenda
    # ------------------------------------------------------------------
    @staticmethod
    def iniciais(destinatario: str) -> str:
        """Extrai as iniciais do primeiro destinatário, conforme o [RF004].

        Nomes com duas palavras: duas primeiras letras do primeiro nome mais a
        inicial do último. Nomes longos: iniciais dos dois primeiros nomes e do
        último.
        """
        primeiro = destinatario.split(SEPARADOR_DESTINATARIOS)[0]
        partes = normalizar(primeiro).split()
        if not partes:
            return "XXX"
        if len(partes) == 1:
            return partes[0][:3].ljust(3, "X")
        if len(partes) == 2:
            return f"{partes[0][:2]}{partes[1][0]}"
        return f"{partes[0][0]}{partes[1][0]}{partes[-1][0]}"

    @staticmethod
    def gerar_id(
        destinatario: str,
        ids_existentes: Iterable[str] = (),
        momento: datetime | None = None,
    ) -> str:
        """Gera o identificador unívoco da encomenda (ex.: 'FMA28094912').

        Formato: iniciais do destinatário + dia e mês correntes (DDMM) +
        sufixo pseudoaleatório de 4 dígitos. [NF004] O sufixo é resorteado
        enquanto houver colisão com a base de entregas já registradas.
        """
        momento = momento or agora()
        prefixo = f"{Entrega.iniciais(destinatario)}{momento:%d%m}"
        ocupados = {str(identificador).strip().upper() for identificador in ids_existentes}

        for _ in range(_TENTATIVAS_SORTEIO):
            candidato = f"{prefixo}{random.randint(0, 9999):04d}"
            if candidato not in ocupados:
                return candidato

        # Salvaguarda: esgotadas as tentativas aleatórias, varre a faixa completa
        # para não devolver um identificador duplicado.
        for sufixo in range(10_000):
            candidato = f"{prefixo}{sufixo:04d}"
            if candidato not in ocupados:
                return candidato
        raise RuntimeError(
            f"Não foi possível gerar um ID único para o prefixo {prefixo}."
        )

    # ------------------------------------------------------------------
    # Persistência
    # ------------------------------------------------------------------
    def registrar(self, gerenciador: "GerenciadorDados") -> "Entrega":
        """Persiste a encomenda na base de entregas (Google Sheets)."""
        return gerenciador.registrar_entrega(self)

    def confirmar_retirada(self, retirado_por: str) -> "Entrega":
        """[RF008] Marca a encomenda como retirada por `retirado_por`.

        A gravação na planilha é feita por `GerenciadorDados.registrar_retirada`,
        que atualiza todas as encomendas selecionadas numa única escrita.
        """
        nome = (retirado_por or "").strip()
        if not nome:
            raise ValueError("Informe quem está retirando a encomenda.")
        if self.retirado_por:
            raise ValueError(f"A encomenda {self.id} já foi retirada por {self.retirado_por}.")
        self.retirado_por = nome
        return self

    @property
    def destinatarios(self) -> list[str]:
        """Lista de nomes do campo `Destinatário` (pode conter mais de um nome)."""
        return [nome.strip() for nome in self.destinatario.split(SEPARADOR_DESTINATARIOS) if nome.strip()]

    def para_linha(self) -> dict[str, Any]:
        """Serializa a entrega como uma linha da planilha `entregas`."""
        return {
            COL_ID: self.id,
            COL_DESTINATARIO: self.destinatario,
            COL_RECEBIDO_POR: self.recebido_por,
            COL_RETIRADO_POR: self.retirado_por or "",
            COL_DATA: self.data.strftime(FORMATO_DATA),
        }

    @classmethod
    def de_linha(cls, linha: Mapping[str, Any]) -> "Entrega":
        """Constrói uma `Entrega` a partir de uma linha da planilha `entregas`."""
        retirado_por = str(linha.get(COL_RETIRADO_POR, "") or "").strip()
        return cls(
            id=str(linha.get(COL_ID, "")).strip(),
            destinatario=str(linha.get(COL_DESTINATARIO, "")).strip(),
            recebido_por=str(linha.get(COL_RECEBIDO_POR, "")).strip(),
            retirado_por=retirado_por or None,
            data=para_datetime(linha.get(COL_DATA)),
        )


def para_datetime(valor: Any) -> datetime:
    """Converte o campo `Data` da planilha para `datetime`, tolerando formatos vazios."""
    if isinstance(valor, datetime):
        return valor
    texto = str(valor or "").strip()
    for formato in (FORMATO_DATA, "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            continue
    return datetime.min
