"""[INT05] Painel de Administração (área restrita).

Componente "Painel Administrativo" (Tabela I): visão geral das entregas,
gestão de funcionários [RF010], exportação [RF011] e limpeza de
histórico [RF012]. Acesso somente após a autenticação do [RF009].
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from src import estado
from src.models.entrega import COLUNAS
from src.utils.erros import monitorar


def main() -> None:
    estado.configurar_pagina("Administração")
    estado.exigir_login()

    st.title("Painel de Administração")

    gerenciador = estado.gerenciador()

    aba_entregas, aba_funcionarios, aba_exportar, aba_limpeza = st.tabs(
        ["Entregas", "Funcionários", "Exportar", "Limpeza"]
    )

    with aba_entregas:
        _aba_entregas(gerenciador)

    with aba_funcionarios:
        _aba_funcionarios(gerenciador)

    with aba_exportar:
        _aba_exportar(gerenciador)

    with aba_limpeza:
        _aba_limpeza(gerenciador)

    coluna_voltar, coluna_sair = st.columns(2)
    with coluna_voltar:
        if st.button("Voltar à portaria", use_container_width=True):
            st.switch_page(estado.PAGINA_PRINCIPAL)
    with coluna_sair:
        if st.button("Sair", use_container_width=True):
            estado.sair()
            st.switch_page(estado.PAGINA_PRINCIPAL)


def _aba_entregas(gerenciador) -> None:
    with st.spinner("Carregando dados..."):
        entregas = gerenciador.listar_entregas()

    pendentes = sum(1 for e in entregas if not e.retirado_por)
    c1, c2, c3 = st.columns(3)
    c1.metric("Entregas registradas", len(entregas))
    c2.metric("Aguardando retirada", pendentes)
    c3.metric("Retiradas", len(entregas) - pendentes)

    if entregas:
        recentes = sorted(entregas, key=lambda e: e.data, reverse=True)
        tabela = pd.DataFrame([e.para_linha() for e in recentes], columns=list(COLUNAS))
        st.dataframe(tabela, hide_index=True, use_container_width=True)
    else:
        st.info("Nenhuma entrega registrada até o momento.")


def _aba_funcionarios(gerenciador) -> None:
    funcionarios = gerenciador.listar_funcionarios()
    if funcionarios:
        st.dataframe(
            pd.DataFrame([f.para_linha() for f in funcionarios]),
            hide_index=True,
            use_container_width=True,
        )

    st.subheader("Adicionar funcionário")
    with st.form("form_adicionar_funcionario"):
        nome = st.text_input("Nome do funcionário")
        if st.form_submit_button("Adicionar"):
            if nome.strip():
                with monitorar("adicionar_funcionario"):
                    try:
                        novo = gerenciador.adicionar_funcionario(nome)
                        st.success(f"Funcionário {novo.nome} (ID {novo.id}) adicionado.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            else:
                st.warning("Informe o nome do funcionário.")

    if funcionarios:
        st.subheader("Remover funcionário")
        opcoes = {f"{f.id} — {f.nome}": f.id for f in funcionarios}
        with st.form("form_remover_funcionario"):
            escolha = st.selectbox("Funcionário", options=list(opcoes.keys()))
            if st.form_submit_button("Remover"):
                with monitorar("remover_funcionario"):
                    if gerenciador.remover_funcionario(opcoes[escolha]):
                        st.success("Funcionário removido.")
                        st.rerun()
                    else:
                        st.error("Funcionário não encontrado.")


def _aba_exportar(gerenciador) -> None:
    st.subheader("Exportar entregas")
    st.write("Baixe um relatório Excel (.xlsx) com todas as entregas registradas.")
    try:
        dados = gerenciador.exportar_entregas_xlsx()
        st.download_button(
            "Baixar relatório (.xlsx)",
            data=dados,
            file_name="entregas_h8.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except ValueError:
        st.info("Não há entregas para exportar.")


def _aba_limpeza(gerenciador) -> None:
    st.subheader("Limpeza de histórico")
    st.write("Remova entregas anteriores a uma data limite.")
    dias = st.number_input(
        "Dias de retenção", min_value=1, value=180, step=30, key="dias_retencao"
    )
    _fuso = timezone(timedelta(hours=-3))
    data_limite = datetime.now(_fuso).replace(tzinfo=None) - timedelta(days=int(dias))
    st.caption(f"Entregas anteriores a {data_limite.strftime('%d/%m/%Y %H:%M')} serão removidas.")
    if st.button("Executar limpeza", key="btn_limpeza"):
        with monitorar("limpar_entregas"):
            removidas = gerenciador.limpar_entregas_antigas(data_limite)
        if removidas:
            st.success(f"{removidas} entrega(s) removida(s).")
            st.rerun()
        else:
            st.info("Nenhuma entrega encontrada no período informado.")


main()
