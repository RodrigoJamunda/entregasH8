"""[RF006] Tratamento de exceções com alerta por e-mail.

O context manager `monitorar` captura exceções em operações críticas,
envia um e-mail de diagnóstico para a equipe de suporte e re-levanta a
exceção original para que a UI possa exibir a mensagem ao operador.
"""

from __future__ import annotations

import smtplib
import traceback
from contextlib import contextmanager
from email.message import EmailMessage
from typing import Iterator

import streamlit as st

from .. import demo


@contextmanager
def monitorar(operacao: str) -> Iterator[None]:
    """Envolve uma operação crítica com alerta por e-mail em caso de falha."""
    try:
        yield
    except Exception:
        _enviar_alerta(operacao, traceback.format_exc())
        raise


def _enviar_alerta(operacao: str, detalhes: str) -> None:
    """Envia e-mail de diagnóstico para a equipe de suporte.

    Falhas no envio são silenciosas — o alerta nunca impede o fluxo principal.
    """
    try:
        if demo.ativo():
            return
        segredos = st.secrets
        if "suporte" not in segredos or "destinatarios" not in segredos["suporte"]:
            return
        destinatarios = list(segredos["suporte"]["destinatarios"])
        if not destinatarios:
            return
        remetente = segredos["email"]["remetente"]
        senha = segredos["email"]["senha_app"]

        msg = EmailMessage()
        msg["Subject"] = f"[EntregasH8] Erro em {operacao}"
        msg["From"] = remetente
        msg["To"] = ", ".join(destinatarios)
        msg.set_content(
            f"Operação: {operacao}\n\n{detalhes}"
        )

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as servidor:
            servidor.login(remetente, senha)
            servidor.send_message(msg)
    except Exception:
        pass
