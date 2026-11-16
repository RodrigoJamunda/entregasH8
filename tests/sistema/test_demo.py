"""Modo demonstração (ENTREGAS_DEMO=1): roda sem planilha, sem Gmail e sem secrets."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from src import demo
from src.services import gerenciador_dados as gd
from test_fluxos import MAIN, botao, clicar_buscar, concluir, iniciar, seguir, _get_widget_state_tolerante, _indices_corrigido
from streamlit.testing.v1 import element_tree


@pytest.fixture
def app_demo(monkeypatch):
    monkeypatch.setenv("ENTREGAS_DEMO", "1")
    monkeypatch.setattr(element_tree.ButtonGroup, "indices", property(_indices_corrigido))
    monkeypatch.setattr(element_tree, "get_widget_state", _get_widget_state_tolerante)
    demo.reiniciar()
    gd._ler_planilha.clear()
    at = AppTest.from_file(MAIN, default_timeout=30)  # sem secrets
    at.run()
    yield at
    demo.reiniciar()
    gd._ler_planilha.clear()


def test_demo_01_aviso_na_tela_inicial(app_demo):
    assert not app_demo.exception
    assert "Modo demonstração" in app_demo.info[0].value


def test_demo_02_entrega_mostra_email_na_tela(app_demo):
    iniciar(app_demo, "Entrega", "Buscar por nome")
    app_demo.text_input(key="campo_destinatario_texto").input("lucia").run()
    clicar_buscar(app_demo)
    concluir(app_demo, "Enviar notificação")
    assert not app_demo.exception
    assert "E-mail enviado a 1 de 1" in app_demo.success[0].value
    assert [e["para"] for e in demo.EMAILS] == ["lucia@exemplo.com"]
    assert "Olá, Lúcia!" in demo.EMAILS[0]["html"]


def test_demo_03_login_com_senha_de_demonstracao(app_demo):
    botao(app_demo, "LOGIN").click().run()
    seguir(app_demo, "pages/login_page.py")
    app_demo.text_input[0].input(demo.SENHA_ADMIN)
    app_demo.button(key="FormSubmitter:login-Avançar").click().run()
    assert not app_demo.exception
    assert app_demo.title[0].value == "Painel de Administração"


def test_demo_04_desligado_por_padrao(monkeypatch):
    monkeypatch.delenv("ENTREGAS_DEMO", raising=False)
    assert demo.ativo() is False
    monkeypatch.setenv("ENTREGAS_DEMO", "0")
    assert demo.ativo() is False
