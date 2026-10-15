"""[INT03] Tela de Confirmação de Entrega.

Componente "Confirmação e Persistência" (Tabela I): revisa os dados do
destinatário, exibe o ID gerado pelo [RF004] e grava a encomenda na planilha
`entregas` do Google Sheets.

O disparo da notificação por e-mail [RF005] será incorporado na etapa seguinte
do Incremento 1 e, por isso, não faz parte desta tela nesta entrega.
"""

from __future__ import annotations

import streamlit as st

from src import estado
from src.models import Entrega
from src.models.entrega import SEPARADOR_DESTINATARIOS


def main() -> None:
    estado.configurar_pagina("Confirmação da entrega")
    operador = estado.exigir_operador()

    destinatarios = estado.destinatarios()
    if not destinatarios:
        st.switch_page("main_page.py")
        return

    gerenciador = estado.gerenciador()
    nomes = SEPARADOR_DESTINATARIOS.join(morador.nome for morador in destinatarios)

    # [RF004]/[NF004] O ID é gerado uma única vez por fluxo e conferido contra a
    # base para garantir unicidade estrita.
    identificador = estado.id_entrega()
    if not identificador:
        ids_existentes = [entrega.id for entrega in gerenciador.listar_entregas()]
        identificador = Entrega.gerar_id(nomes, ids_existentes)
        estado.definir_id_entrega(identificador)

    st.title("Confirmar entrega")
    st.caption(f"Operador: {operador}")

    for morador in destinatarios:
        st.divider()
        st.markdown(f"**Nome completo:** {morador.nome}")
        st.markdown(f"**Bloco do H8:** {morador.bloco}")
        st.markdown(f"**Apartamento:** {morador.apartamento}")
        st.markdown(f"**Vaga:** {morador.vaga}")
        # [NF002] E-mail mascarado para evitar leitura indevida no balcão.
        st.markdown(f"**E-mail:** {morador.email_mascarado}")

    st.divider()
    st.subheader(f"ID da entrega: `{identificador}`")

    coluna_cancelar, coluna_confirmar = st.columns(2)
    with coluna_cancelar:
        if st.button("Cancelar", use_container_width=True):
            estado.limpar_fluxo_entrega()
            st.switch_page("main_page.py")
    with coluna_confirmar:
        if st.button("Cadastrar entrega", type="primary", use_container_width=True):
            _persistir(gerenciador, identificador, nomes, operador)


def _persistir(gerenciador, identificador: str, nomes: str, operador: str) -> None:
    """Grava a encomenda na base e devolve o operador à tela inicial.

    Crítica de interface nº 2: o spinner bloqueia a tela durante a escrita,
    impedindo cadastros duplicados por múltiplos cliques.
    """
    entrega = Entrega(id=identificador, destinatario=nomes, recebido_por=operador)
    try:
        with st.spinner("Cadastrando entrega..."):
            entrega.registrar(gerenciador)
    except Exception as erro:  # noqa: BLE001 - falha de rede/planilha não pode derrubar o balcão
        st.error(f"Não foi possível cadastrar a entrega: {erro}")
        return

    estado.limpar_fluxo_entrega()
    estado.registrar_mensagem(f"Entrega {identificador} cadastrada para {nomes}.")
    st.switch_page("main_page.py")


main()
