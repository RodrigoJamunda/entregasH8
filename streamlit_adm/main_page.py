"""[INT01] Tela Principal Operacional da aplicação da portaria.

Componente "Navegação e Sessão" (Tabela I): seleciona o funcionário de plantão,
alterna entre as abas 'Entrega' e 'Retirada' e dá acesso ao login
administrativo [RF009].
"""

from __future__ import annotations

import streamlit as st

import streamlit.components.v1 as components

from src import componentes, demo, estado

ABA_ENTREGA = "Entrega"
ABA_RETIRADA = "Retirada"

MODALIDADES = {
    "Buscar por apartamento": "pages/search_by_apt.py",
    "Buscar por nome": "pages/search_by_name.py",
}


def main() -> None:
    estado.configurar_pagina("Portaria")
    estado.limpar_fluxo()

    coluna_titulo, coluna_login = st.columns([4, 1], vertical_alignment="center")
    with coluna_titulo:
        st.title("📦 Entregas H8")
    with coluna_login:
        # [RF009] Botão discreto no canto superior direito.
        if estado.logado():
            if st.button("PAINEL", use_container_width=True):
                st.switch_page(estado.PAGINA_ADMIN)
        elif st.button("LOGIN", use_container_width=True):
            st.switch_page(estado.PAGINA_LOGIN)
    st.caption("Sistema de Gestão e Notificação de Encomendas do H8")
    if demo.ativo():
        st.info(
            f"**Modo demonstração:** dados de exemplo, nada é gravado na planilha real e os "
            f"e-mails aparecem no fim desta tela. Senha do LOGIN: `{demo.SENHA_ADMIN}`."
        )

    mensagem = estado.consumir_mensagem()
    if mensagem:
        st.success(mensagem)
    aviso = estado.consumir_aviso()
    if aviso:
        st.warning(aviso)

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

    aba = st.pills("Operação", options=[ABA_ENTREGA, ABA_RETIRADA], default=ABA_ENTREGA,
                   selection_mode="single", label_visibility="collapsed")

    retirante = None
    if aba == ABA_ENTREGA:
        modalidade = st.pills(
            "Como deseja localizar o destinatário?",
            options=list(MODALIDADES),
            selection_mode="single",
            key="modalidade_entrega",
        )
        pronto = bool(operador and modalidade)
    elif aba == ABA_RETIRADA:
        # [RF007] passo 2: quem está no balcão (o morador ou um colega autorizado).
        retirante = componentes.seletor_morador(
            gerenciador,
            "Quem está retirando?",
            chave="retirante",
            placeholder="Digite o nome de quem está no balcão",
            aviso="Nome não localizado na lista de moradores.",
        )
        modalidade = st.pills(
            "Como deseja localizar o destinatário da encomenda?",
            options=list(MODALIDADES),
            selection_mode="single",
            key="modalidade_retirada",
        )
        pronto = bool(operador and retirante and modalidade)
    else:
        modalidade, pronto = None, False

    # Crítica de interface nº 1: botão bloqueado enquanto faltar dado obrigatório.
    if st.button("Avançar", type="primary", use_container_width=True, disabled=not pronto):
        if aba == ABA_RETIRADA:
            estado.iniciar_fluxo(estado.FLUXO_RETIRADA, retirante=retirante.nome)
        else:
            estado.iniciar_fluxo(estado.FLUXO_ENTREGA)
        st.switch_page(MODALIDADES[modalidade])

    if demo.ativo():
        _caixa_de_saida_demo()


def _caixa_de_saida_demo() -> None:
    """Modo demonstração: mostra os e-mails que teriam sido enviados."""
    st.divider()
    with st.expander(f"📧 E-mails enviados nesta demonstração ({len(demo.EMAILS)})", expanded=bool(demo.EMAILS)):
        if not demo.EMAILS:
            st.caption("Nenhum e-mail ainda. Cadastre uma entrega para ver o aviso que o morador recebe.")
        for email in demo.EMAILS[:5]:
            st.markdown(f"**{email['quando']}** · para `{email['para']}` · {email['assunto']}")
            components.html(email["html"], height=470, scrolling=True)


main()
