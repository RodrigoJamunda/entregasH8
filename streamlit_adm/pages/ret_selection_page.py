"""[INT04] Tela de Seleção de Retiradas.

Componente "Registro de Retiradas" (Tabela I).

[RF007] Lista as encomendas ainda não retiradas dos destinatários buscados.
[RF008] Grava o nome do retirante nas encomendas marcadas.
"""

from __future__ import annotations

import streamlit as st

from src import estado
from src.utils.erros import monitorar


def main() -> None:
    estado.configurar_pagina("Retirada")
    operador = estado.exigir_operador()

    retirante = estado.retirante()
    destinatarios = estado.destinatarios()
    if estado.fluxo() != estado.FLUXO_RETIRADA or not retirante or not destinatarios:
        st.switch_page(estado.PAGINA_PRINCIPAL)
        return

    st.title(f"Retirada por {retirante}")
    nomes = [morador.nome for morador in destinatarios]
    st.caption(f"Operador: {operador} · Destinatário(s): {', '.join(nomes)}")

    gerenciador = estado.gerenciador()
    with st.spinner("Carregando dados..."):
        pendentes = gerenciador.buscar_pendentes(nomes)

    marcadas = []
    if not pendentes:
        # Fluxo de exceção do RF007: lista vazia e botão desabilitado.
        st.info("Nenhuma encomenda pendente de retirada para este destinatário.")
    else:
        st.markdown("Marque as encomendas entregues no balcão:")
        for entrega in pendentes:
            rotulo = f"**{entrega.id}** · recebida em {entrega.data:%d/%m/%Y %H:%M}"
            if len(entrega.destinatarios) > 1 or entrega.destinatario not in nomes:
                rotulo += f" · para {entrega.destinatario}"
            if st.checkbox(rotulo, key=f"retirada_{entrega.id}"):
                marcadas.append(entrega)

    coluna_voltar, coluna_cadastrar = st.columns(2)
    with coluna_voltar:
        if st.button("Voltar", use_container_width=True):
            estado.limpar_fluxo()
            st.switch_page(estado.PAGINA_PRINCIPAL)
    with coluna_cadastrar:
        # [RF008] passo 2: habilitado assim que ao menos um item é marcado.
        if st.button("Cadastrar", type="primary", use_container_width=True, disabled=not marcadas):
            _registrar(gerenciador, marcadas, retirante)


def _registrar(gerenciador, marcadas, retirante: str) -> None:
    try:
        for entrega in marcadas:
            entrega.confirmar_retirada(retirante)
        with st.spinner("Registrando retirada..."):
            with monitorar("registrar_retirada"):
                gravadas = gerenciador.registrar_retirada([e.id for e in marcadas], retirante)
    except Exception as erro:  # noqa: BLE001 - falha de rede/planilha não pode derrubar o balcão
        st.error(f"Não foi possível registrar a retirada: {erro}")
        return

    estado.limpar_fluxo()
    ids = ", ".join(e.id for e in marcadas)
    estado.registrar_mensagem(f"Retirada registrada: {gravadas} encomenda(s) entregue(s) a {retirante} ({ids}).")
    if gravadas < len(marcadas):
        estado.registrar_aviso(
            f"{len(marcadas) - gravadas} encomenda(s) já constavam como retiradas e foram mantidas como estavam."
        )
    st.switch_page(estado.PAGINA_PRINCIPAL)


main()
