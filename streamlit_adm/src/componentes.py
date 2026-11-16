"""Componentes de interface reutilizados pelas telas da portaria."""

from __future__ import annotations

import streamlit as st

from .models import Morador
from .services import GerenciadorDados

AVISO_NAO_LOCALIZADO = (
    "Nome não localizado. Utilize a busca por apartamento ou confira a lista geral de moradores."
)


def _rotulo(morador: Morador) -> str:
    return f"{morador.nome} — {morador.apartamento_completo} / vaga {morador.vaga}"


def seletor_morador(
    gerenciador: GerenciadorDados,
    rotulo: str,
    chave: str,
    placeholder: str = "Digite o nome",
    aviso: str = AVISO_NAO_LOCALIZADO,
) -> Morador | None:
    """Campo de busca de morador por nome que ignora acentos e pontuação [NF010].

    O filtro interno do `st.selectbox` (Streamlit 1.43) não remove acentos:
    digitar "Abilio" não encontra "Abílio". Por isso o texto digitado passa por
    `GerenciadorDados.buscar_por_nome`, que compara na forma canônica, e os
    moradores encontrados são listados para o operador escolher.
    """
    texto = st.text_input(rotulo, key=f"campo_{chave}_texto", placeholder=placeholder,
                          help="A busca ignora acentos e pontuação.")
    if not texto.strip():
        return None
    candidatos = gerenciador.buscar_por_nome(texto)
    if not candidatos:
        st.warning(aviso)
        return None
    return st.radio(
        "Morador encontrado" if len(candidatos) == 1 else "Selecione o morador",
        options=candidatos,
        index=0 if len(candidatos) == 1 else None,
        format_func=_rotulo,
        key=f"campo_{chave}_escolha",
    )
