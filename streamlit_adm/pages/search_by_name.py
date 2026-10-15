"""[RF002] Cadastro de Entrega por Nome do Morador — modalidade "Buscar por nome".

Componente "Busca de Destinatário" (Tabela I).
"""

from __future__ import annotations

import streamlit as st

from src import estado


def main() -> None:
    estado.configurar_pagina("Busca por nome")
    operador = estado.exigir_operador()

    st.title("Buscar por nome")
    st.caption(f"Operador: {operador}")

    gerenciador = estado.gerenciador()
    with st.spinner("Carregando dados..."):
        moradores = gerenciador.listar_moradores()

    if not moradores:
        st.error("Nenhum morador cadastrado na planilha `moradores`.")
        _botao_voltar()
        return

    nomes = sorted({morador.nome for morador in moradores})
    nome = st.selectbox(
        "Nome do morador",
        options=nomes,
        index=None,
        placeholder="Digite ou selecione o nome da etiqueta",
        help="A busca ignora acentos e pontuação.",
    )

    # [NF010] A localização usa a forma canônica do nome (sem acentos).
    selecionados = gerenciador.buscar_por_nome(nome) if nome else []

    if nome and not selecionados:
        st.warning(
            "Nome não localizado. Utilize a busca por apartamento ou confira "
            "a lista geral de moradores."
        )

    coluna_voltar, coluna_buscar = st.columns(2)
    with coluna_voltar:
        _botao_voltar()
    with coluna_buscar:
        # Crítica de interface nº 1: habilitado somente após seleção válida.
        if st.button(
            "Buscar",
            type="primary",
            use_container_width=True,
            disabled=not selecionados,
        ):
            estado.definir_destinatarios(selecionados, origem="nome")
            st.switch_page("pages/confirm_page.py")


def _botao_voltar() -> None:
    if st.button("Voltar", use_container_width=True):
        estado.limpar_fluxo_entrega()
        st.switch_page("main_page.py")


main()
