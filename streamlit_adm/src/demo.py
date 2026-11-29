"""Modo demonstração: roda o app sem Google Sheets, sem Gmail e sem secrets.toml.

Ative com a variável de ambiente ENTREGAS_DEMO=1:

    ENTREGAS_DEMO=1 streamlit run main_page.py

- A planilha é substituída por tabelas de exemplo em memória (moradores
  fictícios). Tudo volta ao estado inicial quando o servidor é reiniciado.
- Os e-mails não são enviados: ficam guardados e aparecem na tela inicial.
- A senha mestra do login é SENHA_ADMIN.

Fora do modo demonstração nada aqui é usado.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

_FUSO_BRASILIA = timezone(timedelta(hours=-3))

import pandas as pd

SENHA_ADMIN = "admin123"
_SALT_ADMIN = "de30de30de30de30de30de30de30de30"

_ABAS = {
    "moradores": pd.DataFrame(
        [
            {"ID": 1, "Nome": "Abílio Souza", "Bloco": "A", "Apartamento": 101, "Vaga": "A", "Email": "abilio@exemplo.com"},
            {"ID": 2, "Nome": "Beatriz Gonçalves", "Bloco": "A", "Apartamento": 101, "Vaga": "B", "Email": "beatriz@exemplo.com"},
            {"ID": 3, "Nome": "Filipe Oliveira", "Bloco": "B", "Apartamento": 204, "Vaga": "A", "Email": "filipe@exemplo.com"},
            {"ID": 4, "Nome": "João Pedro Lima", "Bloco": "B", "Apartamento": 204, "Vaga": "B", "Email": "joao@exemplo.com"},
            {"ID": 5, "Nome": "Lúcia Araújo", "Bloco": "B", "Apartamento": 204, "Vaga": "C", "Email": "lucia@exemplo.com"},
            {"ID": 6, "Nome": "Maria Conceição", "Bloco": "C", "Apartamento": 302, "Vaga": "A", "Email": "maria@exemplo.com"},
            {"ID": 7, "Nome": "Rafael Antônio Martins", "Bloco": "C", "Apartamento": 302, "Vaga": "B", "Email": "rafael@exemplo.com"},
        ]
    ),
    "funcionarios": pd.DataFrame([{"ID": 1, "Nome": "Admin"}, {"ID": 2, "Nome": "Carlos"}]),
    "entregas": pd.DataFrame(
        [
            {"ID": "FIO10110001", "Destinatario": "Filipe Oliveira", "Recebido por": "Admin",
             "Retirado por": "", "Data": "10/11/2026 14:30:00"},
            {"ID": "JPL11110002", "Destinatario": "João Pedro Lima", "Recebido por": "Carlos",
             "Retirado por": "João Pedro Lima", "Data": "11/11/2026 09:15:00"},
            {"ID": "MAC12110003", "Destinatario": "Maria Conceição", "Recebido por": "Admin",
             "Retirado por": "", "Data": "12/11/2026 16:40:00"},
        ]
    ),
}

_INICIAL = {nome: tabela.copy() for nome, tabela in _ABAS.items()}

# E-mails "enviados" no modo demonstração (mais recente primeiro).
EMAILS: list[dict] = []

_hash_admin: str | None = None


def reiniciar() -> None:
    """Volta os dados de exemplo ao estado inicial e esvazia a caixa de saída."""
    for nome, tabela in _INICIAL.items():
        _ABAS[nome] = tabela.copy()
    EMAILS.clear()


def ativo() -> bool:
    return os.environ.get("ENTREGAS_DEMO", "").strip() not in ("", "0")


class PlanilhaDemo:
    """Imita a conexão do Google Sheets (métodos read e update)."""

    def read(self, worksheet: str, ttl: int = 0, **_):
        return _ABAS[worksheet].copy()

    def update(self, worksheet: str, data: pd.DataFrame, **_):
        _ABAS[worksheet] = data.copy()


PLANILHA = PlanilhaDemo()


class _CaixaDeSaida:
    """Imita a conexão SMTP: em vez de enviar, guarda a mensagem."""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def close(self):
        pass

    def send_message(self, mensagem):
        EMAILS.insert(0, {
            "para": mensagem["To"],
            "assunto": mensagem["Subject"],
            "html": mensagem.get_body(("html",)).get_content(),
            "quando": datetime.now(tz=_FUSO_BRASILIA).strftime("%H:%M:%S"),
        })


def notificador():
    from .services.notificador import Notificador

    class NotificadorDemo(Notificador):
        def _conectar(self):
            return _CaixaDeSaida()

    return NotificadorDemo("bot.entregash8@gmail.com", "demo",
                           horario_retirada="segunda a sexta, das 8h às 17h")


def autenticador():
    global _hash_admin
    from .services.autenticador import Autenticador

    if _hash_admin is None:
        _hash_admin = Autenticador(_SALT_ADMIN, "").hash_senha(SENHA_ADMIN)
    return Autenticador(_SALT_ADMIN, _hash_admin)
