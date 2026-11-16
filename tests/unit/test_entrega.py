"""UT-ENT-* — src/models/entrega.py — Entidade Entrega e geração de ID [RF004]."""

import re
from datetime import datetime
from unittest.mock import patch

import pytest
from freezegun import freeze_time

from src.models import entrega as entrega_mod
from src.models.entrega import Entrega, _para_datetime

MOMENTO = datetime(2026, 10, 28, 14, 30, 0)


def test_ut_ent_01_iniciais_duas_palavras():
    assert Entrega.iniciais("Filipe Oliveira") == "FIO"


def test_ut_ent_02_iniciais_tres_ou_mais_palavras():
    assert Entrega.iniciais("Filipe A. B. N. de Oliveira") == "FAO"


def test_ut_ent_03_iniciais_uma_palavra():
    assert Entrega.iniciais("Filipe") == "FIL"


def test_ut_ent_04_iniciais_vazio():
    assert Entrega.iniciais("") == "XXX"


def test_ut_ent_05_iniciais_multiplos_destinatarios():
    assert Entrega.iniciais("João Silva, Maria Santos") == "JOS"


@freeze_time("2026-10-28 14:30:00")
def test_ut_ent_06_gerar_id_formato():
    # Sem `momento`: gerar_id usa datetime.now(), congelado pelo freezegun.
    identificador = Entrega.gerar_id("Filipe Oliveira")
    assert re.fullmatch(r"FIO2810\d{4}", identificador)


def test_ut_ent_07_gerar_id_sem_colisao():
    # O primeiro sorteio colide com um ID existente; o segundo é livre.
    with patch.object(entrega_mod.random, "randint", side_effect=[1234, 5678]):
        identificador = Entrega.gerar_id("Filipe Oliveira", ["FIO28101234"], momento=MOMENTO)
    assert identificador == "FIO28105678"


def test_ut_ent_08_gerar_id_fallback_varredura():
    # Sorteio "esgotado": sempre devolve um sufixo ocupado -> varredura 0000..9999.
    ocupados = ["FIO28100000", "FIO28100007"]
    with patch.object(entrega_mod.random, "randint", return_value=7):
        identificador = Entrega.gerar_id("Filipe Oliveira", ocupados, momento=MOMENTO)
    assert identificador == "FIO28100001"


def test_ut_ent_09_gerar_id_faixa_cheia():
    ocupados = [f"FIO2810{n:04d}" for n in range(10_000)]
    with pytest.raises(RuntimeError):
        Entrega.gerar_id("Filipe Oliveira", ocupados, momento=MOMENTO)


def test_ut_ent_10_para_linha():
    linha = Entrega("FIO28101234", "Filipe Oliveira", "Admin", None, MOMENTO).para_linha()
    assert linha == {
        "ID": "FIO28101234",
        "Destinatario": "Filipe Oliveira",
        "Recebido por": "Admin",
        "Retirado por": "",
        "Data": "28/10/2026 14:30:00",
    }


def test_ut_ent_11_de_linha_retirado_vazio():
    assert Entrega.de_linha({"ID": "X", "Retirado por": ""}).retirado_por is None


def test_ut_ent_12_de_linha_retirado_preenchido():
    assert Entrega.de_linha({"ID": "X", "Retirado por": "João"}).retirado_por == "João"


def test_ut_ent_13_para_datetime_valido():
    assert _para_datetime("28/10/2026 14:30:00") == MOMENTO


def test_ut_ent_14_para_datetime_vazio():
    assert _para_datetime("") == datetime.min


def test_ut_ent_15_destinatarios_split():
    assert Entrega("X", "João, Maria", "Admin").destinatarios == ["João", "Maria"]


def test_ut_ent_16_round_trip():
    # Data explícita: o default_factory=datetime.now não é congelado pelo
    # freezegun e a planilha guarda a hora só até os segundos (ver Resultados).
    original = Entrega("FIO28101234", "Filipe Oliveira", "Admin", None, MOMENTO)
    assert Entrega.de_linha(original.para_linha()) == original


# ----------------------------------------------------------------------
# [RF008] confirmar_retirada (Plano v1.1)
# ----------------------------------------------------------------------
def test_ut_ent_17_confirmar_retirada():
    entrega = Entrega("X", "Filipe Oliveira", "Admin").confirmar_retirada("  João  ")
    assert entrega.retirado_por == "João"


def test_ut_ent_18_confirmar_retirada_sem_nome():
    with pytest.raises(ValueError):
        Entrega("X", "Filipe Oliveira", "Admin").confirmar_retirada("")


def test_ut_ent_19_confirmar_retirada_ja_retirada():
    with pytest.raises(ValueError):
        Entrega("X", "Filipe Oliveira", "Admin", retirado_por="Maria").confirmar_retirada("João")
