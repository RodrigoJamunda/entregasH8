"""Fixtures compartilhadas da suíte de testes do Entregas H8.

Implementa as mitigações da Seção 8 do Plano de Testes:
- Google Sheets real nos testes  -> conexão substituída por unittest.mock
- random não determinístico      -> random.randint mockado quando necessário
- datetime.now() no construtor   -> momento fixo / freezegun
- cache @st.cache_data           -> cache limpo no teardown
- st.session_state compartilhado -> dicionário novo em cada teste
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

# Os módulos do app importam `src.*` a partir de streamlit_adm/ (ver README).
RAIZ_APP = Path(__file__).resolve().parents[1] / "streamlit_adm"
sys.path.insert(0, str(RAIZ_APP))

from src.services import gerenciador_dados as gd  # noqa: E402
from src.services.autenticador import Autenticador  # noqa: E402

MORADORES = pd.DataFrame(
    [
        {"ID": 1, "Nome": "Abílio Souza", "Bloco": "A", "Apartamento": 101, "Vaga": "A", "Email": "abilio@gmail.com"},
        {"ID": 2, "Nome": "Filipe Oliveira", "Bloco": "B", "Apartamento": 204, "Vaga": "A", "Email": "filipe@gmail.com"},
        {"ID": 3, "Nome": "João Pedro Lima", "Bloco": "B", "Apartamento": 204, "Vaga": "B", "Email": "joao@gmail.com"},
        {"ID": 4, "Nome": "Maria Conceição", "Bloco": "A", "Apartamento": 1001, "Vaga": "C", "Email": "maria@gmail.com"},
    ]
)

FUNCIONARIOS = pd.DataFrame([{"ID": 2, "Nome": "Carlos"}, {"ID": 1, "Nome": "Admin"}])

ENTREGAS = pd.DataFrame(
    [
        {"ID": "FIO28100001", "Destinatario": "Filipe Oliveira", "Recebido por": "Admin", "Retirado por": "", "Data": "28/10/2026 14:30:00"},
        {"ID": "JOL29100002", "Destinatario": "João Pedro Lima", "Recebido por": "Admin", "Retirado por": "João Pedro Lima", "Data": "29/10/2026 09:00:00"},
        {"ID": "FIO30100003", "Destinatario": "Filipe Oliveira, João Pedro Lima", "Recebido por": "Carlos", "Retirado por": "", "Data": "30/10/2026 10:15:00"},
        {"ID": "", "Destinatario": "", "Recebido por": "", "Retirado por": "", "Data": ""},
    ]
)

# Senha de teste do [RF009]; o hash é calculado uma vez por sessão (600.000 iterações).
SENHA_ADMIN = "senha-de-teste-123"
SALT_ADMIN = "00112233445566778899aabbccddeeff"


@pytest.fixture(scope="session")
def segredo_admin():
    hash_senha = Autenticador(SALT_ADMIN, "").hash_senha(SENHA_ADMIN)
    return {"salt": SALT_ADMIN, "hash_senha": hash_senha, "iteracoes": 600_000}


@pytest.fixture
def conexao_mock():
    """Conexão GSheets falsa: `read` devolve a aba pedida e `update` grava nela."""
    abas = {
        gd.PLANILHA_MORADORES: MORADORES.copy(),
        gd.PLANILHA_FUNCIONARIOS: FUNCIONARIOS.copy(),
        gd.PLANILHA_ENTREGAS: ENTREGAS.copy(),
    }
    conexao = MagicMock(name="GSheetsConnection")
    conexao.read.side_effect = lambda worksheet, ttl=0: abas[worksheet].copy()

    def _update(worksheet, data):
        abas[worksheet] = data.copy()

    conexao.update.side_effect = _update
    conexao.abas = abas
    return conexao


@pytest.fixture
def gerenciador(conexao_mock, monkeypatch):
    """GerenciadorDados ligado à conexão falsa; cache limpo antes e depois."""
    monkeypatch.setattr(gd, "_conectar", lambda: conexao_mock)
    gd._ler_planilha.clear()
    yield gd.GerenciadorDados(conexao=conexao_mock)
    gd._ler_planilha.clear()


@pytest.fixture
def sessao(monkeypatch):
    """st.session_state isolado por teste e st.switch_page espionado."""
    import streamlit as st

    estado_falso: dict = {}
    monkeypatch.setattr(st, "session_state", estado_falso)
    switch = MagicMock(name="switch_page")
    monkeypatch.setattr(st, "switch_page", switch)
    return estado_falso, switch
