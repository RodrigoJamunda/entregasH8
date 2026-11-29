"""UT-FUNC-* — src/models/funcionario.py — Serialização de Funcionário [RF010]."""

from src.models.funcionario import COLUNAS, Funcionario


def test_ut_func_01_para_linha_round_trip():
    original = Funcionario(id=5, nome="Maria")
    linha = original.para_linha()
    reconstruido = Funcionario.de_linha(linha)
    assert reconstruido == original


def test_ut_func_02_para_linha_colunas():
    linha = Funcionario(id=1, nome="Admin").para_linha()
    assert tuple(linha.keys()) == COLUNAS
