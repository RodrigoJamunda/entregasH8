"""[RF002]/[RF007] Busca de destinatário por nome.

Componente "Busca de Destinatário" (Tabela I). Serve aos dois fluxos: no de
entrega leva à confirmação [INT03]; no de retirada, à seleção de encomendas
pendentes [INT04].
"""

from __future__ import annotations

import streamlit as st

from src import componentes, estado


def main() -> None:
    estado.configurar_pagina("Busca por nome")
    operador = estado.exigir_operador()

    retirada = estado.fluxo() == estado.FLUXO_RETIRADA
    st.title("Retirada — buscar por nome" if retirada else "Buscar por nome")
    st.caption(f"Operador: {operador}" + (f" · Retirante: {estado.retirante()}" if retirada else ""))

    gerenciador = estado.gerenciador()
    with st.spinner("Carregando dados..."):
        moradores = gerenciador.listar_moradores()

    if not moradores:
        st.error("Nenhum morador cadastrado na planilha `moradores`.")
        _botao_voltar()
        return

    # [NF010] Busca que ignora acentos e pontuação (ver src/componentes.py).
    escolhido = componentes.seletor_morador(
        gerenciador,
        "Nome do destinatário" if retirada else "Nome do morador",
        chave="destinatario",
        placeholder="Digite o nome da etiqueta",
    )
    selecionados = [escolhido] if escolhido else []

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
            st.switch_page(estado.pagina_seguinte())


def _botao_voltar() -> None:
    if st.button("Voltar", use_container_width=True):
        estado.limpar_fluxo()
        st.switch_page(estado.PAGINA_PRINCIPAL)


main()
