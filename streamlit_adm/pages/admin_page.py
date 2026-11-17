"""[INT05] Painel de Administração (área restrita).

Componente "Painel Administrativo" (Tabela I): visão geral das entregas.
Acesso somente após a autenticação do [RF009]. Gestão de funcionários
[RF010], exportação [RF011] e limpeza de histórico [RF012] entram nos
próximos incrementos.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import estado
from src.models.entrega import COLUNAS


def main() -> None:
    estado.configurar_pagina("Administração")
    estado.exigir_login()

    st.title("Painel de Administração")

    gerenciador = estado.gerenciador()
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

    st.caption("Gestão de funcionários, exportação em planilha e limpeza de histórico: próximos incrementos.")

    coluna_voltar, coluna_sair = st.columns(2)
    with coluna_voltar:
        if st.button("Voltar à portaria", use_container_width=True):
            st.switch_page(estado.PAGINA_PRINCIPAL)
    with coluna_sair:
        if st.button("Sair", use_container_width=True):
            estado.sair()
            st.switch_page(estado.PAGINA_PRINCIPAL)


main()
