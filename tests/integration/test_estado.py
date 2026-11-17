"""IT-EST-* — src/estado.py (st.session_state isolado por teste)."""

from src import estado
from src.models import Morador

MORADOR = Morador(1, "Filipe Oliveira", "B", 204, "A", "filipe@gmail.com")


def test_it_est_01_definir_e_ler_operador(sessao):
    estado.definir_operador("Admin")
    assert estado.operador() == "Admin"


def test_it_est_02_definir_destinatarios_limpa_id(sessao):
    estado.definir_id_entrega("FIO28101234")
    estado.definir_destinatarios([MORADOR], origem="nome")
    assert estado.id_entrega() is None
    assert estado.destinatarios() == [MORADOR]


def test_it_est_03_limpar_fluxo_preserva_operador(sessao):
    estado.definir_operador("Admin")
    estado.definir_destinatarios([MORADOR], origem="apartamento")
    estado.definir_id_entrega("FIO28101234")
    estado.limpar_fluxo_entrega()
    assert estado.operador() == "Admin"
    assert estado.destinatarios() == [] and estado.origem_busca() == "" and estado.id_entrega() is None


def test_it_est_04_mensagem_leitura_unica(sessao):
    estado.registrar_mensagem("Entrega cadastrada")
    assert estado.consumir_mensagem() == "Entrega cadastrada"
    assert estado.consumir_mensagem() is None


def test_it_est_05_exigir_operador_redireciona(sessao):
    _, switch_page = sessao
    estado.exigir_operador()
    switch_page.assert_called_once_with("main_page.py")


# ----------------------------------------------------------------------
# Fluxo de retirada e sessão administrativa (Plano v1.1)
# ----------------------------------------------------------------------
def test_it_est_06_fluxo_retirada_define_proxima_pagina(sessao):
    estado.iniciar_fluxo(estado.FLUXO_RETIRADA, retirante="João Pedro Lima")
    assert estado.retirante() == "João Pedro Lima"
    assert estado.pagina_seguinte() == "pages/ret_selection_page.py"


def test_it_est_07_fluxo_entrega_e_padrao(sessao):
    assert estado.pagina_seguinte() == "pages/confirm_page.py"
    estado.iniciar_fluxo(estado.FLUXO_ENTREGA, retirante="ignorado")
    assert estado.retirante() is None


def test_it_est_08_limpar_fluxo_preserva_login(sessao):
    estado.autenticar()
    estado.iniciar_fluxo(estado.FLUXO_RETIRADA, retirante="João")
    estado.limpar_fluxo()
    assert estado.logado() and estado.retirante() is None and estado.fluxo() == estado.FLUXO_ENTREGA


def test_it_est_09_exigir_login_redireciona(sessao):
    _, switch_page = sessao
    estado.exigir_login()
    switch_page.assert_called_once_with("pages/login_page.py")
    estado.autenticar()
    estado.exigir_login()
    assert switch_page.call_count == 1
    estado.sair()
    assert not estado.logado()


def test_it_est_10_aviso_leitura_unica(sessao):
    estado.registrar_aviso("e-mail falhou")
    assert estado.consumir_aviso() == "e-mail falhou"
    assert estado.consumir_aviso() is None
