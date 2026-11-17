"""Componente "Gerenciamento de Estado" (Tabela I).

Concentra as chaves de `st.session_state` usadas para manter coerentes os
fluxos de entrega [INT01 → INT03], de retirada [INT01 → INT04] e a sessão
administrativa [RF009 → INT05].
"""

from __future__ import annotations

import streamlit as st

from .models import Morador
from .services import GerenciadorDados

CHAVE_OPERADOR = "operador"
CHAVE_DESTINATARIOS = "destinatarios"
CHAVE_ORIGEM_BUSCA = "origem_busca"
CHAVE_ID_ENTREGA = "id_entrega"
CHAVE_MENSAGEM = "sent_message"
CHAVE_AVISO = "aviso"
CHAVE_FLUXO = "fluxo"
CHAVE_RETIRANTE = "retirante"
CHAVE_LOGADO = "is_logged_in"  # nome exigido pelo [RF009]

FLUXO_ENTREGA = "entrega"
FLUXO_RETIRADA = "retirada"

PAGINA_PRINCIPAL = "main_page.py"
PAGINA_CONFIRMACAO = "pages/confirm_page.py"
PAGINA_RETIRADA = "pages/ret_selection_page.py"
PAGINA_LOGIN = "pages/login_page.py"
PAGINA_ADMIN = "pages/admin_page.py"

_PROXIMA_PAGINA = {FLUXO_ENTREGA: PAGINA_CONFIRMACAO, FLUXO_RETIRADA: PAGINA_RETIRADA}


def configurar_pagina(titulo: str) -> None:
    """[NF001] Layout enxuto de balcão, com a barra lateral recolhida."""
    st.set_page_config(
        page_title=f"Entregas H8 — {titulo}",
        page_icon="📦",
        layout="centered",
        initial_sidebar_state="collapsed",
    )


def gerenciador() -> GerenciadorDados:
    """Instância do serviço de acesso ao Google Sheets."""
    return GerenciadorDados()


# ----------------------------------------------------------------------
# Operador do balcão
# ----------------------------------------------------------------------
def definir_operador(nome: str | None) -> None:
    st.session_state[CHAVE_OPERADOR] = nome


def operador() -> str | None:
    return st.session_state.get(CHAVE_OPERADOR)


# ----------------------------------------------------------------------
# Fluxo corrente: entrega ou retirada
# ----------------------------------------------------------------------
def iniciar_fluxo(fluxo: str, retirante: str | None = None) -> None:
    """Registra qual operação foi escolhida na tela principal [INT01]."""
    if fluxo not in _PROXIMA_PAGINA:
        raise ValueError(f"Fluxo desconhecido: {fluxo}")
    st.session_state[CHAVE_FLUXO] = fluxo
    st.session_state[CHAVE_RETIRANTE] = retirante if fluxo == FLUXO_RETIRADA else None


def fluxo() -> str:
    return st.session_state.get(CHAVE_FLUXO) or FLUXO_ENTREGA


def retirante() -> str | None:
    """[RF007] Nome de quem está no balcão retirando a encomenda."""
    return st.session_state.get(CHAVE_RETIRANTE)


def pagina_seguinte() -> str:
    """Tela para onde a busca de destinatário leva, conforme o fluxo."""
    return _PROXIMA_PAGINA[fluxo()]


# ----------------------------------------------------------------------
# Destinatários selecionados na busca
# ----------------------------------------------------------------------
def definir_destinatarios(moradores: list[Morador], origem: str) -> None:
    """Guarda o resultado da busca e descarta um ID gerado em fluxo anterior."""
    st.session_state[CHAVE_DESTINATARIOS] = moradores
    st.session_state[CHAVE_ORIGEM_BUSCA] = origem
    st.session_state.pop(CHAVE_ID_ENTREGA, None)


def destinatarios() -> list[Morador]:
    return st.session_state.get(CHAVE_DESTINATARIOS, [])


def origem_busca() -> str:
    return st.session_state.get(CHAVE_ORIGEM_BUSCA, "")


def limpar_fluxo_entrega() -> None:
    """Encerra o fluxo corrente (entrega ou retirada), preservando operador e login."""
    for chave in (CHAVE_DESTINATARIOS, CHAVE_ORIGEM_BUSCA, CHAVE_ID_ENTREGA, CHAVE_FLUXO, CHAVE_RETIRANTE):
        st.session_state.pop(chave, None)


limpar_fluxo = limpar_fluxo_entrega


# ----------------------------------------------------------------------
# Identificador da encomenda em cadastro
# ----------------------------------------------------------------------
def definir_id_entrega(identificador: str) -> None:
    st.session_state[CHAVE_ID_ENTREGA] = identificador


def id_entrega() -> str | None:
    return st.session_state.get(CHAVE_ID_ENTREGA)


# ----------------------------------------------------------------------
# Feedback transiente (crítica de interface nº 3)
# ----------------------------------------------------------------------
def registrar_mensagem(mensagem: str) -> None:
    st.session_state[CHAVE_MENSAGEM] = mensagem


def consumir_mensagem() -> str | None:
    """Lê e reseta a mensagem de sucesso, mantendo a tela limpa no ciclo seguinte."""
    return st.session_state.pop(CHAVE_MENSAGEM, None)


def registrar_aviso(aviso: str) -> None:
    """Alerta não bloqueante (ex.: entrega gravada, mas e-mail não enviado)."""
    st.session_state[CHAVE_AVISO] = aviso


def consumir_aviso() -> str | None:
    return st.session_state.pop(CHAVE_AVISO, None)


# ----------------------------------------------------------------------
# Guardas de navegação
# ----------------------------------------------------------------------
def exigir_operador() -> str:
    """Protege as telas internas contra acesso direto sem operador selecionado."""
    atual = operador()
    if not atual:
        st.switch_page(PAGINA_PRINCIPAL)
    return atual  # type: ignore[return-value]


# ----------------------------------------------------------------------
# Sessão administrativa [RF009]
# ----------------------------------------------------------------------
def logado() -> bool:
    return bool(st.session_state.get(CHAVE_LOGADO, False))


def autenticar() -> None:
    st.session_state[CHAVE_LOGADO] = True


def sair() -> None:
    st.session_state[CHAVE_LOGADO] = False


def exigir_login() -> None:
    """Redireciona ao formulário de senha quando a sessão não está autenticada."""
    if not logado():
        st.switch_page(PAGINA_LOGIN)
