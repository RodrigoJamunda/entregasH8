"""ST-ADM-* — Testes de sistema do painel administrativo [RF010/RF011/RF012/RF006].

Usa modo demonstração (ENTREGAS_DEMO=1) com AppTest.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest, element_tree

from src import demo
from src.services import gerenciador_dados as gd
from test_fluxos import MAIN, botao, seguir, _get_widget_state_tolerante, _indices_corrigido


@pytest.fixture
def admin_demo(monkeypatch):
    """Navega até o painel de administração em modo demo."""
    monkeypatch.setenv("ENTREGAS_DEMO", "1")
    monkeypatch.setattr(element_tree.ButtonGroup, "indices", property(_indices_corrigido))
    monkeypatch.setattr(element_tree, "get_widget_state", _get_widget_state_tolerante)
    demo.reiniciar()
    gd._ler_planilha.clear()
    at = AppTest.from_file(MAIN, default_timeout=30)
    at.run()

    botao(at, "LOGIN").click().run()
    seguir(at, "pages/login_page.py")
    at.text_input[0].input(demo.SENHA_ADMIN)
    at.button(key="FormSubmitter:login-Avançar").click().run()
    assert at.title[0].value == "Painel de Administração"

    yield at

    demo.reiniciar()
    gd._ler_planilha.clear()


def test_st_adm_01_painel_carrega_sem_erros(admin_demo):
    assert not admin_demo.exception


def test_st_adm_02_metricas_visiveis(admin_demo):
    metricas = admin_demo.metric
    assert len(metricas) >= 3


def test_st_adm_03_tabs_presentes(admin_demo):
    at = admin_demo
    assert not at.exception
    assert len(at.tabs) > 0


def test_st_adm_04_botoes_navegacao(admin_demo):
    rotulos = [b.label for b in admin_demo.button]
    assert "Voltar à portaria" in rotulos
    assert "Sair" in rotulos


@pytest.fixture
def gerenciador_demo(monkeypatch):
    """GerenciadorDados em modo demo, sem AppTest."""
    monkeypatch.setenv("ENTREGAS_DEMO", "1")
    demo.reiniciar()
    gd._ler_planilha.clear()
    yield gd.GerenciadorDados(conexao=demo.PLANILHA)
    demo.reiniciar()
    gd._ler_planilha.clear()


def test_st_adm_05_adicionar_funcionario_via_service_demo(gerenciador_demo):
    """[RF010] Testa adição de funcionário diretamente via service em modo demo."""
    nomes_antes = {f.nome for f in gerenciador_demo.listar_funcionarios()}
    gerenciador_demo.adicionar_funcionario("Teste Sistema")
    nomes_depois = {f.nome for f in gerenciador_demo.listar_funcionarios()}
    assert "Teste Sistema" in nomes_depois - nomes_antes


def test_st_adm_06_remover_funcionario_via_service_demo(gerenciador_demo):
    """[RF010] Testa remoção de funcionário diretamente via service em modo demo."""
    gerenciador_demo.adicionar_funcionario("ParaRemover")
    assert gerenciador_demo.remover_funcionario(3) is True
    nomes = {f.nome for f in gerenciador_demo.listar_funcionarios()}
    assert "ParaRemover" not in nomes


def test_st_adm_07_exportar_xlsx_via_service_demo(gerenciador_demo):
    """[RF011] Testa exportação Excel diretamente via service em modo demo."""
    import openpyxl
    from io import BytesIO

    dados = gerenciador_demo.exportar_entregas_xlsx()
    wb = openpyxl.load_workbook(BytesIO(dados))
    ws = wb.active
    assert ws.max_row >= 2


def test_st_adm_08_limpeza_sem_dados_antigos_demo(gerenciador_demo):
    """[RF012] Dados demo são recentes; limpeza não remove nada."""
    from datetime import datetime, timedelta

    limite = datetime.now() - timedelta(days=180)
    removidas = gerenciador_demo.limpar_entregas_antigas(limite)
    assert removidas == 0
