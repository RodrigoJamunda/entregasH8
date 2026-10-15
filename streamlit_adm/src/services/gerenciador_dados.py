"""Serviço `GerenciadorDados` (Figura 2 — Diagrama de classes).

Componente "Acesso a Dados": centraliza toda a comunicação com o
Google Sheets — leitura, escrita e cache — para as planilhas `moradores`,
`entregas` e `funcionarios`.

"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

from ..models import entrega as entrega_mod
from ..models import funcionario as funcionario_mod
from ..models import morador as morador_mod
from ..models.entrega import Entrega
from ..models.funcionario import Funcionario
from ..models.morador import Morador
from ..utils.texto import normalizar

PLANILHA_MORADORES = "moradores"
PLANILHA_ENTREGAS = "entregas"
PLANILHA_FUNCIONARIOS = "funcionarios"

# [NF006] Estratégia de caching: a base de moradores/funcionários é estática ao
# longo do semestre, portanto as leituras ficam em cache por 10 minutos e só são
# invalidadas explicitamente após uma escrita.
TTL_CACHE_SEGUNDOS = 600


@st.cache_data(ttl=TTL_CACHE_SEGUNDOS, show_spinner=False)
def _ler_planilha(worksheet: str, colunas: tuple[str, ...]) -> pd.DataFrame:
    """Lê uma planilha do Google Sheets e devolve um DataFrame normalizado."""
    conexao = _conectar()
    dados = conexao.read(worksheet=worksheet, ttl=0)
    return _sanear(dados, colunas)


def _conectar() -> GSheetsConnection:
    """Abre (ou reaproveita) a conexão gerenciada com o Google Sheets.

    [NF008] As credenciais da conta de serviço residem em `.streamlit/secrets.toml`.
    """
    return st.connection("gsheets", type=GSheetsConnection)


def _sanear(dados: pd.DataFrame, colunas: tuple[str, ...]) -> pd.DataFrame:
    """Descarta linhas totalmente vazias e garante a presença de todas as colunas."""
    if dados is None or dados.empty:
        return pd.DataFrame(columns=list(colunas))
    saneado = dados.dropna(how="all").copy()
    for coluna in colunas:
        if coluna not in saneado.columns:
            saneado[coluna] = ""
    return saneado[list(colunas)].fillna("")


class GerenciadorDados:
    """Fachada de acesso ao banco de dados hospedado no Google Sheets."""

    def __init__(self, conexao: GSheetsConnection | None = None) -> None:
        self.conexao: GSheetsConnection = conexao or _conectar()

    # ------------------------------------------------------------------
    # Consultas — moradores
    # ------------------------------------------------------------------
    def listar_moradores(self) -> list[Morador]:
        """Devolve todos os moradores cadastrados (leitura servida pelo cache)."""
        tabela = _ler_planilha(PLANILHA_MORADORES, morador_mod.COLUNAS)
        moradores = [Morador.de_linha(linha) for linha in tabela.to_dict("records")]
        return [morador for morador in moradores if morador.nome]

    def listar_apartamentos(self) -> list[str]:
        """Lista ordenada de apartamentos (ex.: 'A-101'), para o seletor do [RF001]."""
        apartamentos = {morador.apartamento_completo for morador in self.listar_moradores()}
        return sorted(apartamentos, key=_chave_apartamento)

    def buscar_morador(self, apt: str, vaga: str | None = None) -> list[Morador]:
        """[RF001] Localiza os moradores de um apartamento, opcionalmente por vaga.

        `apt` é a identificação no formato 'BLOCO-NUMERO' (ex.: 'B-204'). Quando
        `vaga` é omitida, devolve todos os residentes do apartamento ("Buscar
        todas as vagas").
        """
        alvo = normalizar(apt)
        encontrados = [
            morador
            for morador in self.listar_moradores()
            if normalizar(morador.apartamento_completo) == alvo
        ]
        if vaga:
            vaga_alvo = normalizar(vaga)
            encontrados = [m for m in encontrados if normalizar(m.vaga) == vaga_alvo]
        return sorted(encontrados, key=lambda m: (m.vaga, m.nome))

    def buscar_por_nome(self, nome: str) -> list[Morador]:
        """[RF002] Localiza moradores pelo nome.

        [NF010] A comparação é feita sobre a forma canônica (sem acentos e sem
        pontuação); retorna primeiro as correspondências exatas.
        """
        alvo = normalizar(nome)
        if not alvo:
            return []
        moradores = self.listar_moradores()
        exatos = [m for m in moradores if normalizar(m.nome) == alvo]
        if exatos:
            return exatos
        return [m for m in moradores if alvo in normalizar(m.nome)]

    # ------------------------------------------------------------------
    # Consultas — funcionários e entregas
    # ------------------------------------------------------------------
    def listar_funcionarios(self) -> list[Funcionario]:
        """Devolve os funcionários habilitados a operar o sistema."""
        tabela = _ler_planilha(PLANILHA_FUNCIONARIOS, funcionario_mod.COLUNAS)
        funcionarios = [Funcionario.de_linha(linha) for linha in tabela.to_dict("records")]
        return sorted((f for f in funcionarios if f.nome), key=lambda f: f.id)

    def listar_entregas(self) -> list[Entrega]:
        """Devolve todas as entregas registradas na base."""
        tabela = _ler_planilha(PLANILHA_ENTREGAS, entrega_mod.COLUNAS)
        entregas = [Entrega.de_linha(linha) for linha in tabela.to_dict("records")]
        return [item for item in entregas if item.id]

    # ------------------------------------------------------------------
    # Escrita
    # ------------------------------------------------------------------
    def registrar_entrega(self, e: Entrega) -> Entrega:
        """Grava uma nova encomenda na planilha `entregas` e invalida o cache."""
        atual = _sanear(
            self.conexao.read(worksheet=PLANILHA_ENTREGAS, ttl=0), entrega_mod.COLUNAS
        )
        nova_linha = pd.DataFrame([e.para_linha()], columns=list(entrega_mod.COLUNAS))
        atualizado = pd.concat([atual, nova_linha], ignore_index=True)
        self.conexao.update(worksheet=PLANILHA_ENTREGAS, data=atualizado)
        self.limpar_cache()
        return e

    @staticmethod
    def limpar_cache() -> None:
        """Descarta o cache de leitura para refletir o novo estado da base."""
        _ler_planilha.clear()


def _chave_apartamento(apartamento: str) -> tuple[str, int]:
    """Ordena 'A-101' antes de 'A-1001' comparando bloco e número separadamente."""
    bloco, _, numero = apartamento.partition("-")
    try:
        return (bloco, int(numero))
    except ValueError:
        return (bloco, 0)
