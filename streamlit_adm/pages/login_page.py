"""[RF009] Autenticação Administrativa Segura — formulário de senha mestra.

Componente "Autenticação" (Tabela I). A verificação usa PBKDF2-HMAC-SHA256
com 600.000 iterações [NF007]; salt e hash ficam no secrets.toml [NF008].
"""

from __future__ import annotations

import streamlit as st

from src import estado
from src.services import Autenticador


def main() -> None:
    estado.configurar_pagina("Login")
    if estado.logado():
        st.switch_page(estado.PAGINA_ADMIN)

    st.title("Acesso administrativo")

    try:
        autenticador = Autenticador.de_segredos()
    except Exception:  # noqa: BLE001 - seção [admin] ausente ou inválida
        st.error("Autenticação não configurada: preencha a seção [admin] do secrets.toml.")
        _botao_voltar()
        return

    with st.form("login", clear_on_submit=True):
        senha = st.text_input("Senha mestra", type="password")
        enviado = st.form_submit_button("Avançar", type="primary", use_container_width=True)

    if enviado:
        with st.spinner("Verificando..."):
            valida = autenticador.verificar_senha(senha)
        if valida:
            estado.autenticar()
            st.switch_page(estado.PAGINA_ADMIN)
        else:
            st.error("Senha incorreta!")

    _botao_voltar()


def _botao_voltar() -> None:
    if st.button("Voltar", use_container_width=True):
        st.switch_page(estado.PAGINA_PRINCIPAL)


main()
