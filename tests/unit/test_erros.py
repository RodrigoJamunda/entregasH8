"""UT-ERR-* — src/utils/erros.py — Monitoramento de erros [RF006]."""

from unittest.mock import MagicMock, patch

import pytest

from src.utils import erros


def test_ut_erros_01_monitorar_sem_erro():
    with patch.object(erros, "_enviar_alerta") as mock_alerta:
        with erros.monitorar("operacao_teste"):
            pass
    mock_alerta.assert_not_called()


def test_ut_erros_02_monitorar_com_erro_envia_alerta():
    with patch.object(erros, "_enviar_alerta") as mock_alerta:
        with pytest.raises(RuntimeError):
            with erros.monitorar("registrar_entrega"):
                raise RuntimeError("falha de conexão")
    mock_alerta.assert_called_once()
    args = mock_alerta.call_args[0]
    assert args[0] == "registrar_entrega"
    assert "falha de conexão" in args[1]


def test_ut_erros_03_monitorar_preserva_tipo_excecao():
    with patch.object(erros, "_enviar_alerta"):
        with pytest.raises(ValueError):
            with erros.monitorar("op"):
                raise ValueError("campo inválido")

    with patch.object(erros, "_enviar_alerta"):
        with pytest.raises(ConnectionError):
            with erros.monitorar("op"):
                raise ConnectionError("sem rede")


def test_ut_erros_04_enviar_alerta_falha_silenciosa(monkeypatch):
    monkeypatch.setattr(erros.demo, "ativo", lambda: False)
    segredos = {
        "suporte": {"destinatarios": ["suporte@test.com"]},
        "email": {"remetente": "bot@test.com", "senha_app": "x"},
    }
    monkeypatch.setattr(erros, "st", MagicMock(secrets=segredos))
    with patch.object(erros.smtplib, "SMTP_SSL", side_effect=OSError("fail")):
        erros._enviar_alerta("op", "traceback")


def test_ut_erros_05_enviar_alerta_sem_config_suporte(monkeypatch):
    monkeypatch.setattr(erros.demo, "ativo", lambda: False)
    monkeypatch.setattr(erros, "st", MagicMock(secrets={}))
    with patch.object(erros.smtplib, "SMTP_SSL") as mock_smtp:
        erros._enviar_alerta("op", "traceback")
    mock_smtp.assert_not_called()
