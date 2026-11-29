"""Serviço `GerenciadorDados` (Figura 2 — Diagrama de classes).

Componente "Acesso a Dados": centraliza toda a comunicação com o
Google Sheets — leitura, escrita e cache — para as planilhas `moradores`,
`entregas` e `funcionarios`.

"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Iterable

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

from .. import demo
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
    No modo demonstração (ENTREGAS_DEMO=1), usa planilhas de exemplo em memória.
    """
    if demo.ativo():
        return demo.PLANILHA  # type: ignore[return-value]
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

    def buscar_pendentes(self, nomes: Iterable[str]) -> list[Entrega]:
        """[RF007] Encomendas ainda não retiradas endereçadas a algum dos nomes.

        Uma entrega coletiva ("Buscar todas as vagas") guarda vários nomes no
        campo Destinatário; ela aparece para qualquer um deles. A comparação é
        feita nome a nome, na forma canônica [NF010], para que "Ana" não
        encontre as encomendas de "Mariana".
        """
        alvos = {normalizar(nome) for nome in nomes} - {""}
        if not alvos:
            return []
        pendentes = [
            entrega
            for entrega in self.listar_entregas()
            if not entrega.retirado_por
            and alvos & {normalizar(nome) for nome in entrega.destinatarios}
        ]
        return sorted(pendentes, key=lambda entrega: entrega.data)

    # ------------------------------------------------------------------
    # Escrita
    # ------------------------------------------------------------------
    def _ler_entregas_atualizadas(self) -> pd.DataFrame:
        """Leitura sem cache, usada imediatamente antes de qualquer escrita."""
        return _sanear(self.conexao.read(worksheet=PLANILHA_ENTREGAS, ttl=0), entrega_mod.COLUNAS)

    def registrar_entrega(self, e: Entrega) -> Entrega:
        """Grava uma nova encomenda na planilha `entregas` e invalida o cache.

        [NF004] A gravação é idempotente: se a mesma encomenda (mesmo ID e mesmo
        destinatário) já estiver na planilha, por exemplo por um segundo clique
        em "Enviar notificação", nada é gravado de novo. Um ID igual com outro
        destinatário é uma colisão e interrompe a operação.
        """
        atual = self._ler_entregas_atualizadas()
        ids = atual[entrega_mod.COL_ID].astype(str).str.strip()
        mesmos = atual[ids == e.id]
        if not mesmos.empty:
            self.limpar_cache()
            destinatarios = set(mesmos[entrega_mod.COL_DESTINATARIO].astype(str).str.strip())
            if destinatarios == {e.destinatario}:
                return e
            raise ValueError(f"O ID {e.id} já pertence a outra encomenda. Gere um novo ID.")
        nova_linha = pd.DataFrame([e.para_linha()], columns=list(entrega_mod.COLUNAS))
        atualizado = pd.concat([atual, nova_linha], ignore_index=True)
        self.conexao.update(worksheet=PLANILHA_ENTREGAS, data=atualizado)
        self.limpar_cache()
        return e

    def registrar_retirada(self, ids: str | Iterable[str], retirado_por: str) -> int:
        """[RF008] Grava o nome do retirante na coluna 'Retirado por'.

        Só altera linhas ainda pendentes: se outra tela já deu baixa em alguma
        encomenda, ela é preservada. Devolve quantas linhas foram atualizadas.
        """
        retirado_por = (retirado_por or "").strip()
        if not retirado_por:
            raise ValueError("Informe quem está retirando a encomenda.")
        alvo_ids = {ids.strip()} if isinstance(ids, str) else {str(i).strip() for i in ids}
        atual = self._ler_entregas_atualizadas()
        selecionadas = atual[entrega_mod.COL_ID].astype(str).str.strip().isin(alvo_ids)
        pendentes = atual[entrega_mod.COL_RETIRADO_POR].astype(str).str.strip() == ""
        alvo = selecionadas & pendentes
        quantidade = int(alvo.sum())
        if quantidade:
            atual.loc[alvo, entrega_mod.COL_RETIRADO_POR] = retirado_por
            self.conexao.update(worksheet=PLANILHA_ENTREGAS, data=atual)
        self.limpar_cache()
        return quantidade

    # ------------------------------------------------------------------
    # RF010 — Gestão de funcionários
    # ------------------------------------------------------------------
    def _ler_funcionarios_atualizados(self) -> pd.DataFrame:
        return _sanear(self.conexao.read(worksheet=PLANILHA_FUNCIONARIOS, ttl=0), funcionario_mod.COLUNAS)

    def adicionar_funcionario(self, nome: str) -> Funcionario:
        """[RF010] Cadastra um novo funcionário na planilha `funcionarios`."""
        nome = (nome or "").strip()
        if not nome:
            raise ValueError("O nome do funcionário não pode ser vazio.")
        atual = self._ler_funcionarios_atualizados()
        nomes_existentes = {normalizar(n) for n in atual[funcionario_mod.COL_NOME].astype(str).str.strip() if n.strip()}
        if normalizar(nome) in nomes_existentes:
            raise ValueError(f"Já existe um funcionário com o nome '{nome}'.")
        ids = atual[funcionario_mod.COL_ID].astype(str).str.strip()
        ids_int = [int(float(i)) for i in ids if i]
        proximo_id = max(ids_int, default=0) + 1
        novo = Funcionario(id=proximo_id, nome=nome)
        nova_linha = pd.DataFrame([novo.para_linha()], columns=list(funcionario_mod.COLUNAS))
        atualizado = pd.concat([atual, nova_linha], ignore_index=True)
        self.conexao.update(worksheet=PLANILHA_FUNCIONARIOS, data=atualizado)
        self.limpar_cache()
        return novo

    def remover_funcionario(self, funcionario_id: int) -> bool:
        """[RF010] Remove um funcionário pelo ID."""
        atual = self._ler_funcionarios_atualizados()
        ids = atual[funcionario_mod.COL_ID].apply(lambda v: int(float(str(v).strip())) if str(v).strip() else 0)
        mascara = ids != funcionario_id
        if mascara.all():
            return False
        atualizado = atual[mascara].reset_index(drop=True)
        self.conexao.update(worksheet=PLANILHA_FUNCIONARIOS, data=atualizado)
        self.limpar_cache()
        return True

    # ------------------------------------------------------------------
    # RF011 — Exportação de entregas em Excel
    # ------------------------------------------------------------------
    def exportar_entregas_xlsx(self) -> bytes:
        """[RF011] Gera um arquivo Excel (.xlsx) com todas as entregas."""
        entregas = self.listar_entregas()
        if not entregas:
            raise ValueError("Não há entregas para exportar.")
        linhas = [e.para_linha() for e in entregas]
        df = pd.DataFrame(linhas, columns=list(entrega_mod.COLUNAS))
        buf = BytesIO()
        df.to_excel(buf, index=False, engine="openpyxl")
        return buf.getvalue()

    # ------------------------------------------------------------------
    # RF012 — Limpeza periódica de dados
    # ------------------------------------------------------------------
    def limpar_entregas_antigas(self, antes_de: datetime) -> int:
        """[RF012] Remove entregas anteriores à data informada."""
        atual = self._ler_entregas_atualizadas()
        if atual.empty:
            return 0
        ids = atual[entrega_mod.COL_ID].astype(str).str.strip()
        tem_id = ids != ""
        datas = atual[entrega_mod.COL_DATA].apply(entrega_mod.para_datetime)
        antigas = tem_id & (datas < antes_de)
        removidas = int(antigas.sum())
        if removidas:
            atualizado = atual[~antigas].reset_index(drop=True)
            self.conexao.update(worksheet=PLANILHA_ENTREGAS, data=atualizado)
            self.limpar_cache()
        return removidas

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
