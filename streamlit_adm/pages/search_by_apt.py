"""[RF001]/[RF007] Busca de destinatário por apartamento e vaga.

Componente "Busca de Destinatário" (Tabela I). Serve aos dois fluxos: no de
entrega leva à confirmação [INT03]; no de retirada, à seleção de encomendas
pendentes [INT04].
"""

from __future__ import annotations

import streamlit as st

from src import estado

TODAS_AS_VAGAS = "Buscar todas as vagas"


def main() -> None:
    estado.configurar_pagina("Busca por apartamento")
    operador = estado.exigir_operador()

    retirada = estado.fluxo() == estado.FLUXO_RETIRADA
    st.title("Retirada — buscar por apartamento" if retirada else "Buscar por apartamento")
    st.caption(f"Operador: {operador}" + (f" · Retirante: {estado.retirante()}" if retirada else ""))

    gerenciador = estado.gerenciador()
    with st.spinner("Carregando dados..."):
        apartamentos = gerenciador.listar_apartamentos()

    if not apartamentos:
        st.error("Nenhum morador cadastrado na planilha `moradores`.")
        _botao_voltar()
        return

    apartamento = st.selectbox(
        "Apartamento",
        options=apartamentos,
        index=None,
        placeholder="Selecione o bloco e o número",
    )

    moradores = gerenciador.buscar_morador(apartamento) if apartamento else []
    vaga = None
    todas_as_vagas = False

    if apartamento:
        if not moradores:
            st.warning("Nenhum morador vinculado a este apartamento.")
        else:
            # Fluxo secundário: etiqueta ilegível quanto à vaga.
            todas_as_vagas = st.checkbox(TODAS_AS_VAGAS)
            opcoes_vagas = [morador.vaga for morador in moradores]
            vaga = st.selectbox(
                "Vaga",
                options=opcoes_vagas,
                index=None,
                placeholder="Selecione a vaga do destinatário",
                disabled=todas_as_vagas,
                format_func=lambda v: f"{v} — {_nome_da_vaga(moradores, v)}",
            )

    selecionados = [m for m in moradores if todas_as_vagas or (vaga and m.vaga == vaga)]

    coluna_voltar, coluna_buscar = st.columns(2)
    with coluna_voltar:
        _botao_voltar()
    with coluna_buscar:
        # Crítica de interface nº 1: 'Buscar' só habilita com destinatário definido.
        if st.button(
            "Buscar",
            type="primary",
            use_container_width=True,
            disabled=not selecionados,
        ):
            estado.definir_destinatarios(selecionados, origem="apartamento")
            st.switch_page(estado.pagina_seguinte())


def _nome_da_vaga(moradores, vaga: str) -> str:
    return next((m.nome for m in moradores if m.vaga == vaga), "")


def _botao_voltar() -> None:
    if st.button("Voltar", use_container_width=True):
        estado.limpar_fluxo()
        st.switch_page(estado.PAGINA_PRINCIPAL)


main()
