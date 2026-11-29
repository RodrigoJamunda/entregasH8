"""[INT03] Tela de Confirmação de Entrega.

Componente "Confirmação e Persistência" (Tabela I): revisa os dados do
destinatário, exibe o ID gerado pelo [RF004], grava a encomenda na planilha
`entregas` e dispara a notificação por e-mail [RF005].
"""

from __future__ import annotations

import streamlit as st

from src import estado
from src.models import Entrega, Morador
from src.models.entrega import SEPARADOR_DESTINATARIOS
from src.services import Notificador
from src.utils.erros import monitorar


def main() -> None:
    estado.configurar_pagina("Confirmação da entrega")
    operador = estado.exigir_operador()

    destinatarios = estado.destinatarios()
    if not destinatarios or estado.fluxo() != estado.FLUXO_ENTREGA:
        st.switch_page(estado.PAGINA_PRINCIPAL)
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
            estado.limpar_fluxo()
            st.switch_page(estado.PAGINA_PRINCIPAL)
    with coluna_confirmar:
        if st.button("Enviar notificação", type="primary", use_container_width=True):
            _persistir_e_notificar(gerenciador, identificador, destinatarios, operador)


def _persistir_e_notificar(gerenciador, identificador: str, destinatarios: list[Morador], operador: str) -> None:
    """Grava a encomenda, avisa os moradores e devolve o operador à tela inicial.

    Crítica de interface nº 2: o spinner 'Enviando...' cobre a gravação e o
    envio. A gravação é idempotente [NF004], então um segundo clique não gera
    linha duplicada. Se o e-mail falhar, a entrega continua registrada (o
    pacote está fisicamente na ADM) e o operador é avisado.
    """
    nomes = SEPARADOR_DESTINATARIOS.join(morador.nome for morador in destinatarios)
    entrega = Entrega(id=identificador, destinatario=nomes, recebido_por=operador)
    with st.spinner("Enviando..."):
        try:
            with monitorar("registrar_entrega"):
                entrega.registrar(gerenciador)
        except Exception as erro:  # noqa: BLE001 - falha de rede/planilha não pode derrubar o balcão
            st.error(f"Não foi possível cadastrar a entrega: {erro}")
            return
        falhas = _notificar(destinatarios, entrega)

    estado.limpar_fluxo()
    avisados = len(destinatarios) - len(falhas)
    estado.registrar_mensagem(
        f"Entrega {identificador} cadastrada para {nomes}. "
        f"E-mail enviado a {avisados} de {len(destinatarios)} destinatário(s)."
    )
    if falhas:
        detalhes = "; ".join(f"{morador.nome} ({erro})" for morador, erro in falhas)
        estado.registrar_aviso(f"A entrega foi gravada, mas o e-mail não chegou a: {detalhes}")
    st.switch_page(estado.PAGINA_PRINCIPAL)


def _notificar(destinatarios: list[Morador], entrega: Entrega) -> list[tuple[Morador, Exception]]:
    """[RF005] Dispara os e-mails; nunca lança exceção para a tela."""
    try:
        notificador = Notificador.de_segredos()
    except Exception as erro:  # noqa: BLE001 - secrets ausentes ou incompletos
        motivo = RuntimeError(f"configuração de e-mail ausente no secrets.toml: {erro}")
        return [(morador, motivo) for morador in destinatarios]
    try:
        return notificador.notificar(destinatarios, entrega)
    except Exception as erro:  # noqa: BLE001
        return [(morador, erro) for morador in destinatarios]


main()
