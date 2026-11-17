"""UT-NOT-* — src/services/notificador.py — [RF005] (SMTP mockado)."""

import smtplib
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from src.models import Entrega, Morador
from src.services import notificador as notificador_mod
from src.services.notificador import Notificador, email_valido

FILIPE = Morador(2, "Filipe Oliveira", "B", 204, "A", "filipe@gmail.com")
JOAO = Morador(3, "João Pedro Lima", "B", 204, "B", "joao@gmail.com")
SEM_EMAIL = Morador(5, "Sem Email", "C", 301, "A", "")
ENTREGA = Entrega("FIO28101234", "Filipe Oliveira", "Admin", None, datetime(2026, 10, 28, 14, 30))


@pytest.fixture
def notificador():
    return Notificador(remetente="bot.entregash8@gmail.com", senha="senha-app", horario_retirada="8h às 17h")


@pytest.fixture
def smtp():
    """smtplib.SMTP_SSL falso; devolve a instância usada como conexão."""
    conexao = MagicMock(name="SMTP_SSL()")
    conexao.__enter__.return_value = conexao
    with patch.object(notificador_mod.smtplib, "SMTP_SSL", return_value=conexao) as classe:
        conexao.classe = classe
        yield conexao


def test_ut_not_01_mensagem_multipart_alternative(notificador):
    msg = notificador.montar_mensagem(FILIPE, ENTREGA)
    assert msg.get_content_type() == "multipart/alternative"
    tipos = [parte.get_content_type() for parte in msg.iter_parts()]
    assert tipos == ["text/plain", "text/html"]


def test_ut_not_02_cabecalhos(notificador):
    msg = notificador.montar_mensagem(FILIPE, ENTREGA)
    assert msg["To"] == "filipe@gmail.com"
    assert "bot.entregash8@gmail.com" in msg["From"]
    assert "FIO28101234" in msg["Subject"]


def test_ut_not_03_tags_preenchidas(notificador):
    """{primeiro_nome}, {tipo} e {dados} substituídos nas duas versões."""
    msg = notificador.montar_mensagem(FILIPE, ENTREGA)
    texto = msg.get_body(("plain",)).get_content()
    corpo = msg.get_body(("html",)).get_content()
    for parte in (texto, corpo):
        assert "Olá, Filipe!" in parte
        assert "FIO28101234" in parte
        assert "B / 204 / A" in parte
        assert "28/10/2026 às 14:30" in parte
        assert "8h às 17h" in parte
        assert "{" + "primeiro_nome}" not in parte and "{" + "dados}" not in parte
    assert "Roboto" in corpo


def test_ut_not_04_aviso_coletivo(notificador):
    msg = notificador.montar_mensagem(FILIPE, ENTREGA, coletiva=True)
    assert "endereçada ao seu apartamento" in msg.get_body(("plain",)).get_content()


def test_ut_not_05_html_escapado(notificador):
    malicioso = Morador(9, "<script>x</script> Silva", "B", 204, "A", "x@y.com")
    corpo = notificador.montar_mensagem(malicioso, ENTREGA).get_body(("html",)).get_content()
    assert "<script>" not in corpo and "&lt;script&gt;" in corpo


def test_ut_not_06_enviar_email_ssl_465(notificador, smtp):
    notificador.enviar_email(FILIPE, ENTREGA)
    args, kwargs = smtp.classe.call_args
    assert args[:2] == ("smtp.gmail.com", 465) and kwargs["context"] is not None
    smtp.login.assert_called_once_with("bot.entregash8@gmail.com", "senha-app")
    smtp.send_message.assert_called_once()


def test_ut_not_07_notificar_uma_conexao_para_todos(notificador, smtp):
    falhas = notificador.notificar([FILIPE, JOAO], ENTREGA)
    assert falhas == []
    assert smtp.classe.call_count == 1 and smtp.send_message.call_count == 2


def test_ut_not_08_notificar_email_invalido(notificador, smtp):
    falhas = notificador.notificar([FILIPE, SEM_EMAIL], ENTREGA)
    assert [m.nome for m, _ in falhas] == ["Sem Email"]
    assert smtp.send_message.call_count == 1


def test_ut_not_09_notificar_falha_de_login(notificador, smtp):
    smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Bad credentials")
    falhas = notificador.notificar([FILIPE, JOAO], ENTREGA)
    assert [m.nome for m, _ in falhas] == ["Filipe Oliveira", "João Pedro Lima"]
    smtp.close.assert_called_once()


def test_ut_not_10_notificar_falha_parcial(notificador, smtp):
    smtp.send_message.side_effect = [None, smtplib.SMTPRecipientsRefused({"joao@gmail.com": (550, b"no")})]
    falhas = notificador.notificar([FILIPE, JOAO], ENTREGA)
    assert [m.nome for m, _ in falhas] == ["João Pedro Lima"]


def test_ut_not_11_email_valido():
    assert email_valido("a@b.com")
    assert not email_valido("") and not email_valido("a@b") and not email_valido("@b.com")


def test_ut_not_12_credenciais_obrigatorias():
    with pytest.raises(ValueError):
        Notificador(remetente="", senha="x")
