"""IT-ERR-* — Integração do monitoramento de erros [RF006] com os serviços."""

from unittest.mock import patch

import pytest

from src.utils import erros


def test_it_erros_01_monitorar_em_registrar_entrega(gerenciador, monkeypatch):
    """Exceção em registrar_entrega aciona _enviar_alerta e é re-levantada."""
    monkeypatch.setattr(
        gerenciador, "registrar_entrega", lambda e: (_ for _ in ()).throw(ConnectionError("sem rede"))
    )
    with patch.object(erros, "_enviar_alerta") as mock_alerta:
        with pytest.raises(ConnectionError):
            with erros.monitorar("registrar_entrega"):
                from src.models import Entrega
                gerenciador.registrar_entrega(Entrega("X", "Y", "Z"))
    mock_alerta.assert_called_once()
    assert "registrar_entrega" in mock_alerta.call_args[0][0]


def test_it_erros_02_monitorar_em_registrar_retirada(gerenciador, monkeypatch):
    """Exceção em registrar_retirada aciona _enviar_alerta e é re-levantada."""
    monkeypatch.setattr(
        gerenciador, "registrar_retirada", lambda ids, ret: (_ for _ in ()).throw(ConnectionError("timeout"))
    )
    with patch.object(erros, "_enviar_alerta") as mock_alerta:
        with pytest.raises(ConnectionError):
            with erros.monitorar("registrar_retirada"):
                gerenciador.registrar_retirada(["X"], "Alguem")
    mock_alerta.assert_called_once()
