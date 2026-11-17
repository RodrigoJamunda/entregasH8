"""ST-RF005-05 — envio real por SMTP sobre SSL, contra um servidor local.

Sobe um servidor SMTP de verdade (aiosmtpd) em 127.0.0.1 com SSL implícito,
como o smtp.gmail.com na porta 465, e autenticação por usuário e senha. O
Notificador conecta, faz login e transmite a mensagem; o teste confere o que
o servidor recebeu. Requer `aiosmtpd` e `trustme` (requirements-dev.txt).
"""

from __future__ import annotations

import smtplib
import socket
import ssl
from datetime import datetime
from email import message_from_bytes, policy

import pytest

aiosmtpd_controller = pytest.importorskip("aiosmtpd.controller")
aiosmtpd_smtp = pytest.importorskip("aiosmtpd.smtp")
trustme = pytest.importorskip("trustme")

from src.models import Entrega, Morador  # noqa: E402
from src.services.notificador import Notificador  # noqa: E402

USUARIO, SENHA = "bot.entregash8@gmail.com", "senha-de-app"


class Caixa:
    def __init__(self):
        self.recebidas = []

    async def handle_DATA(self, server, session, envelope):
        self.recebidas.append((envelope.mail_from, list(envelope.rcpt_tos), envelope.content))
        return "250 OK"


def _autenticar(server, session, envelope, mechanism, auth_data):
    ok = auth_data.login.decode() == USUARIO and auth_data.password.decode() == SENHA
    return aiosmtpd_smtp.AuthResult(success=ok, handled=False)


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def servidor():
    ca = trustme.CA()
    contexto_servidor = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ca.issue_cert("127.0.0.1").configure_cert(contexto_servidor)
    contexto_cliente = ssl.create_default_context()
    ca.configure_trust(contexto_cliente)

    caixa = Caixa()
    porta = _porta_livre()
    controlador = aiosmtpd_controller.Controller(
        caixa, hostname="127.0.0.1", port=porta, ssl_context=contexto_servidor,
        authenticator=_autenticar, auth_require_tls=False,
    )
    controlador.start()
    yield caixa, porta, contexto_cliente
    controlador.stop()


def _notificador(porta, contexto, senha=SENHA):
    return Notificador(USUARIO, senha, servidor_smtp="127.0.0.1", porta=porta,
                       horario_retirada="8h às 17h", contexto_ssl=contexto, timeout=5)


def test_st_rf005_05_envio_real_ssl(servidor):
    caixa, porta, contexto = servidor
    filipe = Morador(2, "Filipe Oliveira", "B", 204, "A", "filipe@gmail.com")
    joao = Morador(3, "João Pedro Lima", "B", 204, "B", "joao@gmail.com")
    entrega = Entrega("FIO16111234", "Filipe Oliveira, João Pedro Lima", "Admin", None, datetime(2026, 11, 16, 9, 30))

    falhas = _notificador(porta, contexto).notificar([filipe, joao], entrega)

    assert falhas == []
    assert [rcpt for _, rcpt, _ in caixa.recebidas] == [["filipe@gmail.com"], ["joao@gmail.com"]]
    mensagem = message_from_bytes(caixa.recebidas[0][2], policy=policy.default)
    assert mensagem.get_content_type() == "multipart/alternative"
    assert "FIO16111234" in mensagem["Subject"]
    html = mensagem.get_body(("html",)).get_content()
    assert "Olá, Filipe!" in html and "endereçada ao seu apartamento" in html


def test_st_rf005_06_senha_errada_e_recusada(servidor):
    caixa, porta, contexto = servidor
    filipe = Morador(2, "Filipe Oliveira", "B", 204, "A", "filipe@gmail.com")
    entrega = Entrega("FIO16111234", "Filipe Oliveira", "Admin")

    falhas = _notificador(porta, contexto, senha="errada").notificar([filipe], entrega)

    assert len(falhas) == 1 and caixa.recebidas == []
    assert isinstance(falhas[0][1], smtplib.SMTPAuthenticationError)


def test_st_rf005_07_certificado_nao_confiavel_e_recusado(servidor):
    """Sem confiar no certificado, o TLS falha: a conexão é de fato verificada."""
    caixa, porta, _ = servidor
    filipe = Morador(2, "Filipe Oliveira", "B", 204, "A", "filipe@gmail.com")
    notificador = Notificador(USUARIO, SENHA, servidor_smtp="127.0.0.1", porta=porta, timeout=5)

    falhas = notificador.notificar([filipe], Entrega("X", "Filipe Oliveira", "Admin"))

    assert len(falhas) == 1 and isinstance(falhas[0][1], ssl.SSLError)
    assert caixa.recebidas == []
