"""[INT01] Tela Principal Operacional da aplicação da portaria.

Componente "Navegação e Sessão" (Tabela I): seleciona o funcionário de plantão
e direciona para a modalidade de busca do destinatário.

Escopo da Semana 1: cadastro de entrega por apartamento [RF001] e por nome
[RF002], com persistência no Google Sheets. As abas de retirada, o login
administrativo e a busca por câmera pertencem aos incrementos seguintes.
"""

from __future__ import annotations

import streamlit as st

from src import estado

MODALIDADES = {
    "Buscar por apartamento": "pages/search_by_apt.py",
    "Buscar por nome": "pages/search_by_name.py",
}


def main() -> None:
    estado.configurar_pagina("Portaria")
    estado.limpar_fluxo_entrega()

    st.title("📦 Entregas H8")
    st.caption("Sistema de Gestão e Notificação de Encomendas do H8")

    mensagem = estado.consumir_mensagem()
    if mensagem:
        st.success(mensagem)

    gerenciador = estado.gerenciador()
    with st.spinner("Carregando dados..."):
        funcionarios = gerenciador.listar_funcionarios()

    if not funcionarios:
        st.error(
            "Nenhum funcionário cadastrado na planilha `funcionarios`. "
            "Cadastre ao menos um operador para utilizar o sistema."
        )
        return

    nomes = [funcionario.nome for funcionario in funcionarios]
    atual = estado.operador()
    operador = st.selectbox(
        "Operador do balcão",
        options=nomes,
        index=nomes.index(atual) if atual in nomes else None,
        placeholder="Selecione o seu nome",
    )
    estado.definir_operador(operador)

    st.divider()

    st.subheader("Entrega")
    modalidade = st.pills(
        "Como deseja localizar o destinatário?",
        options=list(MODALIDADES),
        selection_mode="single",
    )

    # Crítica de interface nº 1: botão bloqueado enquanto faltar dado obrigatório.
    if st.button(
        "Avançar",
        type="primary",
        use_container_width=True,
        disabled=not (operador and modalidade),
    ):
        st.switch_page(MODALIDADES[modalidade])


main()
