"""Componente "Gerenciamento de Estado" (Tabela I).

Concentra as chaves de `st.session_state` usadas para manter o fluxo de
cadastro de entregas coerente entre as telas [INT01] e [INT03].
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
# Destinatários selecionados no fluxo de entrega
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
    """Encerra o fluxo corrente de cadastro, preservando o operador logado."""
    for chave in (CHAVE_DESTINATARIOS, CHAVE_ORIGEM_BUSCA, CHAVE_ID_ENTREGA):
        st.session_state.pop(chave, None)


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


def exigir_operador() -> str:
    """Protege as telas internas contra acesso direto sem operador selecionado."""
    atual = operador()
    if not atual:
        st.switch_page("main_page.py")
    return atual  # type: ignore[return-value]
