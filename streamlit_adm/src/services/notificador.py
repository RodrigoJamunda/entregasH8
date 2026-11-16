"""Serviço `Notificador` (Figura 2 — Diagrama de classes).

Componente "Notificação por E-mail" (Tabela I).

[RF005] Envio de notificação automática por e-mail: monta uma mensagem MIME
multipart/alternative (texto + HTML estilizado) a partir de um template com as
tags {primeiro_nome}, {tipo} e {dados}, e a transmite por SMTP sobre SSL
(porta 465) com as credenciais da conta do robô.

[NF008] Remetente e senha de aplicativo residem em `.streamlit/secrets.toml`,
na seção [email].
"""

from __future__ import annotations

import html
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Iterable

from ..models.entrega import Entrega
from ..models.morador import Morador

SERVIDOR_PADRAO = "smtp.gmail.com"
PORTA_SSL = 465
NOME_REMETENTE = "Entregas H8"

TIPO_INDIVIDUAL = "Chegou uma encomenda em seu nome na Administração do H8."
TIPO_COLETIVA = (
    "Chegou uma encomenda endereçada ao seu apartamento. Como a etiqueta não "
    "identifica a vaga, todos os moradores do apartamento receberam este aviso."
)

TEMPLATE_TEXTO = """Olá, {primeiro_nome}!

{tipo}

{dados}

Para retirar, procure a Administração do H8 e informe o ID da encomenda.
{horario}
Mensagem automática do sistema Entregas H8. Não é preciso responder.
"""

TEMPLATE_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<body style="margin:0;padding:24px;background:#f3f5f7;font-family:'Roboto',Arial,sans-serif;color:#1b2a41;">
  <div style="max-width:520px;margin:0 auto;background:#ffffff;border-radius:8px;padding:28px;">
    <p style="font-size:13px;letter-spacing:1px;color:#1f6f8b;margin:0 0 8px;">ENTREGAS H8</p>
    <h1 style="font-size:22px;margin:0 0 16px;">Olá, {primeiro_nome}!</h1>
    <p style="font-size:15px;line-height:1.5;margin:0 0 20px;">{tipo}</p>
    <table role="presentation" style="width:100%;border-collapse:collapse;background:#eaf2f6;border-left:4px solid #1f6f8b;border-radius:4px;">
      {dados}
    </table>
    <p style="font-size:15px;line-height:1.5;margin:20px 0 0;">
      Para retirar, procure a Administração do H8 e informe o <b>ID da encomenda</b>.
    </p>
    {horario}
    <p style="font-size:12px;color:#5b6675;margin:28px 0 0;">
      Mensagem automática do sistema Entregas H8. Não é preciso responder.
    </p>
  </div>
</body>
</html>
"""


def email_valido(email: str) -> bool:
    """Validação mínima: usuário, '@' e domínio com ponto."""
    usuario, arroba, dominio = (email or "").strip().partition("@")
    return bool(usuario and arroba and "." in dominio)


class Notificador:
    """Disparador de e-mails transacionais aos moradores."""

    def __init__(
        self,
        remetente: str,
        senha: str,
        servidor_smtp: str = SERVIDOR_PADRAO,
        porta: int = PORTA_SSL,
        horario_retirada: str = "",
        contexto_ssl: ssl.SSLContext | None = None,
        timeout: float = 20.0,
    ) -> None:
        if not remetente or not senha:
            raise ValueError("Remetente e senha do e-mail de disparo são obrigatórios.")
        self.servidor_smtp = servidor_smtp
        self.remetente = remetente
        self._senha = senha
        self.porta = int(porta)
        self.horario_retirada = horario_retirada.strip()
        self._contexto_ssl = contexto_ssl
        self._timeout = timeout

    @classmethod
    def de_segredos(cls) -> "Notificador":
        """Constrói o notificador a partir da seção [email] do secrets.toml."""
        import streamlit as st

        from .. import demo

        if demo.ativo():
            return demo.notificador()

        cfg = st.secrets["email"]
        return cls(
            remetente=cfg["remetente"],
            senha=cfg["senha_app"],
            servidor_smtp=cfg.get("servidor_smtp", SERVIDOR_PADRAO),
            porta=int(cfg.get("porta", PORTA_SSL)),
            horario_retirada=cfg.get("horario_retirada", ""),
        )

    # ------------------------------------------------------------------
    # Montagem da mensagem
    # ------------------------------------------------------------------
    def montar_mensagem(self, morador: Morador, entrega: Entrega, coletiva: bool = False) -> EmailMessage:
        """Preenche o template e devolve a mensagem MIME multipart/alternative."""
        primeiro_nome = (morador.nome.split() or ["morador(a)"])[0]
        tipo = TIPO_COLETIVA if coletiva else TIPO_INDIVIDUAL
        campos = [
            ("ID da encomenda", entrega.id),
            ("Destinatário" if len(entrega.destinatarios) <= 1 else "Destinatários", entrega.destinatario),
            ("Bloco / Apto / Vaga", f"{morador.bloco} / {morador.apartamento} / {morador.vaga}"),
            ("Recebida em", entrega.data.strftime("%d/%m/%Y às %H:%M")),
            ("Recebida por", entrega.recebido_por),
        ]

        texto = (
            TEMPLATE_TEXTO.replace("{primeiro_nome}", primeiro_nome)
            .replace("{tipo}", tipo)
            .replace("{dados}", "\n".join(f"{rotulo}: {valor}" for rotulo, valor in campos))
            .replace("{horario}", f"Horário de retirada: {self.horario_retirada}\n" if self.horario_retirada else "")
        )

        linhas_html = "".join(
            '<tr><td style="padding:8px 12px;font-size:13px;color:#5b6675;">'
            f"{html.escape(rotulo)}</td>"
            '<td style="padding:8px 12px;font-size:15px;font-weight:bold;">'
            f"{html.escape(str(valor))}</td></tr>"
            for rotulo, valor in campos
        )
        horario_html = (
            '<p style="font-size:15px;line-height:1.5;margin:8px 0 0;">'
            f"Horário de retirada: {html.escape(self.horario_retirada)}</p>"
            if self.horario_retirada
            else ""
        )
        corpo_html = (
            TEMPLATE_HTML.replace("{primeiro_nome}", html.escape(primeiro_nome))
            .replace("{tipo}", html.escape(tipo))
            .replace("{dados}", linhas_html)
            .replace("{horario}", horario_html)
        )

        mensagem = EmailMessage()
        mensagem["Subject"] = f"Encomenda disponível na ADM do H8 — {entrega.id}"
        mensagem["From"] = formataddr((NOME_REMETENTE, self.remetente))
        mensagem["To"] = morador.email.strip()
        mensagem.set_content(texto)
        mensagem.add_alternative(corpo_html, subtype="html")
        return mensagem

    # ------------------------------------------------------------------
    # Envio
    # ------------------------------------------------------------------
    def _conectar(self) -> smtplib.SMTP_SSL:
        contexto = self._contexto_ssl or ssl.create_default_context()
        conexao = smtplib.SMTP_SSL(self.servidor_smtp, self.porta, context=contexto, timeout=self._timeout)
        try:
            conexao.login(self.remetente, self._senha)
        except Exception:
            conexao.close()
            raise
        return conexao

    def enviar_email(
        self,
        morador: Morador,
        entrega: Entrega,
        coletiva: bool = False,
        conexao: smtplib.SMTP_SSL | None = None,
    ) -> None:
        """[RF005] Envia o aviso a um morador. Lança exceção em caso de falha."""
        if not email_valido(morador.email):
            raise ValueError(f"e-mail inválido ou ausente ({morador.email_mascarado})")
        mensagem = self.montar_mensagem(morador, entrega, coletiva)
        if conexao is not None:
            conexao.send_message(mensagem)
            return
        with self._conectar() as nova:
            nova.send_message(mensagem)

    def notificar(self, moradores: Iterable[Morador], entrega: Entrega) -> list[tuple[Morador, Exception]]:
        """Avisa todos os destinatários usando uma única conexão SMTP.

        Devolve a lista de (morador, erro) que não puderam ser avisados; lista
        vazia significa que todos os e-mails foram aceitos pelo servidor.
        """
        moradores = list(moradores)
        coletiva = len(moradores) > 1
        falhas: list[tuple[Morador, Exception]] = []
        validos = []
        for morador in moradores:
            if email_valido(morador.email):
                validos.append(morador)
            else:
                falhas.append((morador, ValueError("e-mail inválido ou ausente")))
        if not validos:
            return falhas

        try:
            with self._conectar() as conexao:
                for morador in validos:
                    try:
                        self.enviar_email(morador, entrega, coletiva, conexao=conexao)
                    except smtplib.SMTPException as erro:
                        falhas.append((morador, erro))
        except (smtplib.SMTPException, OSError) as erro:
            # Falha de conexão ou de login: ninguém que ainda não falhou foi avisado.
            ja_falharam = {id(m) for m, _ in falhas}
            falhas.extend((m, erro) for m in validos if id(m) not in ja_falharam)
        return falhas
