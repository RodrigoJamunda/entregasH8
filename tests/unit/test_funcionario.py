"""UT-FUN-* — src/models/funcionario.py — Entidade Funcionário."""

from src.models.funcionario import Funcionario


def test_ut_fun_01_de_linha_valido():
    assert Funcionario.de_linha({"ID": 1, "Nome": "Admin"}) == Funcionario(1, "Admin")


def test_ut_fun_02_id_invalido():
    assert Funcionario.de_linha({"ID": "abc"}).id == 0


def test_ut_fun_03_nome_vazio():
    assert Funcionario.de_linha({"Nome": ""}).nome == ""
