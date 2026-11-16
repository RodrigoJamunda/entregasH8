"""UT-MOR-* — src/models/morador.py — Entidade Morador."""

from src.models.morador import Morador, _para_int


def _morador(email="filipe@gmail.com", bloco="B", apartamento=204):
    return Morador(id=1, nome="Filipe", bloco=bloco, apartamento=apartamento, vaga="A", email=email)


def test_ut_mor_01_de_linha_completo():
    linha = {"ID": "7", "Nome": " Filipe ", "Bloco": "b", "Apartamento": "204", "Vaga": "a", "Email": "f@x.com"}
    assert Morador.de_linha(linha) == Morador(7, "Filipe", "B", 204, "A", "f@x.com")


def test_ut_mor_02_de_linha_parcial():
    m = Morador.de_linha({"Nome": "Filipe"})
    assert (m.id, m.apartamento, m.bloco, m.vaga, m.email) == (0, 0, "", "", "")


def test_ut_mor_03_apartamento_completo():
    assert _morador().apartamento_completo == "B-204"


def test_ut_mor_04_email_mascarado_normal():
    assert _morador("filipe@gmail.com").email_mascarado == "f****@gmail.com"


def test_ut_mor_05_email_sem_usuario():
    assert _morador("@gmail.com").email_mascarado == "***@gmail.com"


def test_ut_mor_06_email_vazio():
    assert _morador("").email_mascarado == "***"


def test_ut_mor_07_email_sem_arroba():
    assert _morador("invalido").email_mascarado == "***"


def test_ut_mor_08_para_int_float():
    assert _para_int("3.0") == 3


def test_ut_mor_09_para_int_invalido():
    assert _para_int("abc") == 0


def test_ut_mor_10_para_int_none():
    assert _para_int(None) == 0
