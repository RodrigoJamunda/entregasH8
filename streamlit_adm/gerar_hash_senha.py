"""Gera a seção [admin] do secrets.toml para a senha mestra [RF009]/[NF007].

Uso (de dentro de streamlit_adm/):

    python gerar_hash_senha.py

A senha é digitada sem eco e nunca é gravada; apenas o salt e o hash
PBKDF2-HMAC-SHA256 são impressos para colar no secrets.toml.
"""

from __future__ import annotations

import getpass
import sys

from src.services.autenticador import ITERACOES_MINIMAS, Autenticador


def main() -> int:
    senha = getpass.getpass("Nova senha mestra: ")
    if len(senha) < 8:
        print("Use ao menos 8 caracteres.", file=sys.stderr)
        return 1
    if getpass.getpass("Repita a senha: ") != senha:
        print("As senhas não conferem.", file=sys.stderr)
        return 1
    salt = Autenticador.gerar_salt()
    provisorio = Autenticador(salt=salt, hash_armazenado="")
    print("\n[admin]")
    print(f'salt = "{salt}"')
    print(f'hash_senha = "{provisorio.hash_senha(senha)}"')
    print(f"iteracoes = {ITERACOES_MINIMAS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
