"""Serviço `Autenticador` (Figura 2 — Diagrama de classes).

Componente "Autenticação" (Tabela I).

[RF009] Autenticação administrativa e [NF007] derivação criptográfica de chave:
a senha digitada passa por PBKDF2-HMAC-SHA256 com salt aleatório e no mínimo
600.000 iterações; o resultado é comparado, em tempo constante, com o hash
guardado na seção [admin] do secrets.toml [NF008]. A senha em texto claro
nunca é armazenada.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

ITERACOES_MINIMAS = 600_000
TAMANHO_SALT_BYTES = 16


class Autenticador:
    """Verifica a senha mestra da administração."""

    def __init__(self, salt: str, hash_armazenado: str, iteracoes: int = ITERACOES_MINIMAS) -> None:
        if int(iteracoes) < ITERACOES_MINIMAS:
            raise ValueError(f"[NF007] São exigidas ao menos {ITERACOES_MINIMAS} iterações.")
        self._salt = bytes.fromhex(salt.strip())
        if not self._salt:
            raise ValueError("Salt ausente.")
        self._hash_armazenado = hash_armazenado.strip().lower()
        self.iteracoes = int(iteracoes)

    @classmethod
    def de_segredos(cls) -> "Autenticador":
        """Constrói o autenticador a partir da seção [admin] do secrets.toml."""
        import streamlit as st

        from .. import demo

        if demo.ativo():
            return demo.autenticador()

        cfg = st.secrets["admin"]
        return cls(
            salt=cfg["salt"],
            hash_armazenado=cfg["hash_senha"],
            iteracoes=int(cfg.get("iteracoes", ITERACOES_MINIMAS)),
        )

    @staticmethod
    def gerar_salt() -> str:
        """Salt criptográfico aleatório, em hexadecimal."""
        return secrets.token_hex(TAMANHO_SALT_BYTES)

    def hash_senha(self, senha: str) -> str:
        """Deriva a chave PBKDF2-HMAC-SHA256 da senha (hexadecimal)."""
        chave = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), self._salt, self.iteracoes)
        return chave.hex()

    def verificar_senha(self, senha: str) -> bool:
        """True se a senha corresponde ao hash armazenado (comparação em tempo constante)."""
        if not senha:
            return False
        return hmac.compare_digest(self.hash_senha(senha), self._hash_armazenado)
