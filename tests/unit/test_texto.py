"""UT-TXT-* — src/utils/texto.py — Normalização de strings [NF010]."""

from src.utils.texto import contem, normalizar, remover_acentos


def test_ut_txt_01_remover_acentos():
    assert remover_acentos("Abílio") == "Abilio"


def test_ut_txt_02_sem_diacriticos():
    assert remover_acentos("Carlos") == "Carlos"


def test_ut_txt_03_normalizar_completo():
    assert normalizar("  João da Silva!  ") == "JOAO DA SILVA"


def test_ut_txt_04_string_vazia():
    assert normalizar("") == ""


def test_ut_txt_05_none():
    assert normalizar(None) == ""


def test_ut_txt_06_contem_presente():
    assert contem("João Pedro", "pedro") is True


def test_ut_txt_07_contem_ausente():
    assert contem("João Pedro", "maria") is False


def test_ut_txt_08_cedilha():
    assert normalizar("Conceição") == "CONCEICAO"
