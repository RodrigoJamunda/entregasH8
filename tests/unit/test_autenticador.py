"""UT-AUT-* — src/services/autenticador.py — [RF009] / [NF007]."""

import hashlib

import pytest

from src.services.autenticador import ITERACOES_MINIMAS, Autenticador
from conftest import SALT_ADMIN, SENHA_ADMIN


@pytest.fixture(scope="module")
def autenticador():
    hash_senha = hashlib.pbkdf2_hmac("sha256", SENHA_ADMIN.encode(), bytes.fromhex(SALT_ADMIN), 600_000).hex()
    return Autenticador(SALT_ADMIN, hash_senha)


def test_ut_aut_01_hash_e_pbkdf2_sha256_600k(autenticador):
    """O hash bate com uma derivação independente via hashlib (vetor conhecido)."""
    esperado = hashlib.pbkdf2_hmac("sha256", b"abc", bytes.fromhex(SALT_ADMIN), 600_000).hex()
    assert autenticador.hash_senha("abc") == esperado


def test_ut_aut_02_senha_correta(autenticador):
    assert autenticador.verificar_senha(SENHA_ADMIN) is True


def test_ut_aut_03_senha_incorreta(autenticador):
    assert autenticador.verificar_senha("senha-errada") is False


def test_ut_aut_04_senha_vazia(autenticador):
    assert autenticador.verificar_senha("") is False


def test_ut_aut_05_minimo_de_iteracoes():
    assert ITERACOES_MINIMAS >= 600_000
    with pytest.raises(ValueError):
        Autenticador(SALT_ADMIN, "00", iteracoes=1_000)


def test_ut_aut_06_salt_aleatorio():
    a, b = Autenticador.gerar_salt(), Autenticador.gerar_salt()
    assert a != b and len(bytes.fromhex(a)) == 16


def test_ut_aut_07_salt_muda_o_hash(autenticador):
    outro = Autenticador(Autenticador.gerar_salt(), "")
    assert outro.hash_senha(SENHA_ADMIN) != autenticador.hash_senha(SENHA_ADMIN)
