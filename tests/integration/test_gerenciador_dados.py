"""IT-GD-* — src/services/gerenciador_dados.py (Google Sheets mockado)."""

from datetime import datetime

import numpy as np
import pandas as pd

from src.models import Entrega, Funcionario, Morador
from src.services import gerenciador_dados as gd


def test_it_gd_01_listar_moradores_tipado(gerenciador):
    moradores = gerenciador.listar_moradores()
    assert len(moradores) == 4
    assert all(isinstance(m, Morador) for m in moradores)


def test_it_gd_02_listar_moradores_vazio(gerenciador, conexao_mock):
    conexao_mock.abas[gd.PLANILHA_MORADORES] = pd.DataFrame()
    assert gerenciador.listar_moradores() == []


def test_it_gd_03_listar_apartamentos_ordem(gerenciador):
    # 'A-101' antes de 'A-1001' (ordem numérica, não lexicográfica).
    assert gerenciador.listar_apartamentos() == ["A-101", "A-1001", "B-204"]


def test_it_gd_04_buscar_morador_sem_vaga(gerenciador):
    nomes = [m.nome for m in gerenciador.buscar_morador("B-204")]
    assert nomes == ["Filipe Oliveira", "João Pedro Lima"]


def test_it_gd_05_buscar_morador_com_vaga(gerenciador):
    nomes = [m.nome for m in gerenciador.buscar_morador("B-204", "B")]
    assert nomes == ["João Pedro Lima"]


def test_it_gd_06_buscar_morador_inexistente(gerenciador):
    assert gerenciador.buscar_morador("Z-999") == []


def test_it_gd_07_buscar_por_nome_exato(gerenciador):
    # [NF010] "Abilio" sem acento encontra "Abílio Souza".
    assert [m.nome for m in gerenciador.buscar_por_nome("abilio souza")] == ["Abílio Souza"]


def test_it_gd_08_buscar_por_nome_parcial(gerenciador):
    assert [m.nome for m in gerenciador.buscar_por_nome("conceicao")] == ["Maria Conceição"]


def test_it_gd_09_buscar_por_nome_nao_encontrado(gerenciador):
    assert gerenciador.buscar_por_nome("Inexistente") == []


def test_it_gd_10_buscar_por_nome_vazio(gerenciador):
    assert gerenciador.buscar_por_nome("") == []


def test_it_gd_11_listar_funcionarios_ordem(gerenciador):
    assert gerenciador.listar_funcionarios() == [Funcionario(1, "Admin"), Funcionario(2, "Carlos")]


def test_it_gd_12_listar_entregas_filtra_vazio(gerenciador):
    entregas = gerenciador.listar_entregas()
    assert [e.id for e in entregas] == ["FIO28100001", "JOL29100002", "FIO30100003"]


def test_it_gd_13_registrar_entrega_escrita(gerenciador, conexao_mock):
    gerenciador.listar_moradores()  # popula o cache
    leituras_antes = conexao_mock.read.call_count

    nova = Entrega("JOL28101234", "João Pedro Lima", "Admin", None, datetime(2026, 10, 28, 15, 0))
    gerenciador.registrar_entrega(nova)

    conexao_mock.update.assert_called_once()
    enviado = conexao_mock.update.call_args.kwargs["data"]
    assert enviado.iloc[-1]["ID"] == "JOL28101234"

    # Cache limpo: a próxima listagem volta a consultar a planilha.
    gerenciador.listar_moradores()
    assert conexao_mock.read.call_count > leituras_antes + 1


def test_it_gd_14_sanear_colunas_ausentes():
    saneado = gd._sanear(pd.DataFrame([{"ID": 1}]), ("ID", "Nome"))
    assert list(saneado.columns) == ["ID", "Nome"]


def test_it_gd_15_sanear_linhas_vazias():
    bruto = pd.DataFrame([{"ID": 1, "Nome": "A"}, {"ID": np.nan, "Nome": np.nan}])
    assert len(gd._sanear(bruto, ("ID", "Nome"))) == 1



# ----------------------------------------------------------------------
# Novos casos — RF005/RF007/RF008 e gravação idempotente (Plano v1.1)
# ----------------------------------------------------------------------
def test_it_gd_16_registrar_entrega_idempotente(gerenciador, conexao_mock):
    """ST-VAL-05 em nível de serviço: o mesmo ID gravado duas vezes gera 1 linha."""
    ja_gravada = Entrega("FIO28100001", "Filipe Oliveira", "Admin")
    gerenciador.registrar_entrega(ja_gravada)
    conexao_mock.update.assert_not_called()


def test_it_gd_17_registrar_entrega_colisao_de_id(gerenciador, conexao_mock):
    """[NF004] Mesmo ID com outro destinatário não sobrescreve nem duplica."""
    import pytest

    with pytest.raises(ValueError):
        gerenciador.registrar_entrega(Entrega("FIO28100001", "Maria Conceição", "Admin"))
    conexao_mock.update.assert_not_called()


def test_it_gd_18_buscar_pendentes_por_nome(gerenciador):
    """[RF007] Só pendentes; inclui entrega coletiva; ignora acentos."""
    ids = [e.id for e in gerenciador.buscar_pendentes(["joao pedro lima"])]
    assert ids == ["FIO30100003"]  # JOL29100002 já foi retirada


def test_it_gd_19_buscar_pendentes_ordem_cronologica(gerenciador):
    ids = [e.id for e in gerenciador.buscar_pendentes(["Filipe Oliveira"])]
    assert ids == ["FIO28100001", "FIO30100003"]


def test_it_gd_20_buscar_pendentes_nome_parcial_nao_casa(gerenciador):
    """'Filipe' sozinho não é destinatário de nenhuma entrega (comparação nome a nome)."""
    assert gerenciador.buscar_pendentes(["Filipe"]) == []
    assert gerenciador.buscar_pendentes([]) == []


def test_it_gd_21_registrar_retirada_grava_coluna(gerenciador, conexao_mock):
    """[RF008] Preenche 'Retirado por' só nas linhas escolhidas e limpa o cache."""
    gerenciador.buscar_pendentes(["Filipe Oliveira"])  # popula o cache
    gravadas = gerenciador.registrar_retirada(["FIO28100001"], "João Pedro Lima")
    assert gravadas == 1
    planilha = conexao_mock.abas[gd.PLANILHA_ENTREGAS].set_index("ID")
    assert planilha.loc["FIO28100001", "Retirado por"] == "João Pedro Lima"
    assert planilha.loc["FIO30100003", "Retirado por"] == ""
    # Cache limpo: a encomenda some da lista de pendentes.
    assert [e.id for e in gerenciador.buscar_pendentes(["Filipe Oliveira"])] == ["FIO30100003"]


def test_it_gd_22_registrar_retirada_preserva_ja_retiradas(gerenciador, conexao_mock):
    gravadas = gerenciador.registrar_retirada(["JOL29100002"], "Outra Pessoa")
    assert gravadas == 0
    conexao_mock.update.assert_not_called()
    planilha = conexao_mock.abas[gd.PLANILHA_ENTREGAS].set_index("ID")
    assert planilha.loc["JOL29100002", "Retirado por"] == "João Pedro Lima"


def test_it_gd_23_registrar_retirada_exige_retirante(gerenciador):
    import pytest

    with pytest.raises(ValueError):
        gerenciador.registrar_retirada(["FIO28100001"], "  ")


# ----------------------------------------------------------------------
# RF010 — Gestão de funcionários
# ----------------------------------------------------------------------
def test_it_gd_24_adicionar_funcionario(gerenciador, conexao_mock):
    novo = gerenciador.adicionar_funcionario("Daniela")
    assert novo.nome == "Daniela"
    assert novo.id == 3  # max(1,2) + 1
    nomes = [f.nome for f in gerenciador.listar_funcionarios()]
    assert "Daniela" in nomes
    conexao_mock.update.assert_called_once()


def test_it_gd_25_adicionar_funcionario_nome_vazio(gerenciador):
    import pytest

    with pytest.raises(ValueError):
        gerenciador.adicionar_funcionario("   ")


def test_it_gd_26_adicionar_funcionario_duplicado(gerenciador):
    import pytest

    with pytest.raises(ValueError, match="Já existe"):
        gerenciador.adicionar_funcionario("Admin")


def test_it_gd_27_adicionar_funcionario_id_sequencial(gerenciador):
    f1 = gerenciador.adicionar_funcionario("Novo1")
    f2 = gerenciador.adicionar_funcionario("Novo2")
    assert f2.id == f1.id + 1


def test_it_gd_28_remover_funcionario(gerenciador, conexao_mock):
    assert gerenciador.remover_funcionario(2) is True
    nomes = [f.nome for f in gerenciador.listar_funcionarios()]
    assert "Carlos" not in nomes


def test_it_gd_29_remover_funcionario_inexistente(gerenciador, conexao_mock):
    assert gerenciador.remover_funcionario(999) is False
    conexao_mock.update.assert_not_called()


def test_it_gd_30_cache_limpo_apos_escrita(gerenciador, conexao_mock):
    leituras_antes = conexao_mock.read.call_count
    gerenciador.adicionar_funcionario("Teste Cache")
    gerenciador.listar_funcionarios()
    assert conexao_mock.read.call_count > leituras_antes + 1


# ----------------------------------------------------------------------
# RF011 — Exportação de entregas em Excel
# ----------------------------------------------------------------------
def test_it_gd_31_exportar_entregas_xlsx(gerenciador):
    import openpyxl
    from io import BytesIO

    dados = gerenciador.exportar_entregas_xlsx()
    assert isinstance(dados, bytes) and len(dados) > 0
    wb = openpyxl.load_workbook(BytesIO(dados))
    ws = wb.active
    cabecalhos = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    assert cabecalhos == ["ID", "Destinatario", "Recebido por", "Retirado por", "Data"]
    assert ws.max_row == 4  # header + 3 entregas


def test_it_gd_32_exportar_entregas_conteudo(gerenciador):
    import openpyxl
    from io import BytesIO

    dados = gerenciador.exportar_entregas_xlsx()
    wb = openpyxl.load_workbook(BytesIO(dados))
    ws = wb.active
    ids = [ws.cell(r, 1).value for r in range(2, ws.max_row + 1)]
    assert "FIO28100001" in ids
    assert "JOL29100002" in ids


def test_it_gd_33_exportar_entregas_vazio(gerenciador, conexao_mock):
    import pytest

    conexao_mock.abas[gd.PLANILHA_ENTREGAS] = pd.DataFrame(columns=["ID", "Destinatario", "Recebido por", "Retirado por", "Data"])
    with pytest.raises(ValueError, match="Não há entregas"):
        gerenciador.exportar_entregas_xlsx()


# ----------------------------------------------------------------------
# RF012 — Limpeza periódica de dados
# ----------------------------------------------------------------------
def test_it_gd_34_limpar_entregas_antigas(gerenciador, conexao_mock):
    limite = datetime(2026, 10, 29, 0, 0, 0)
    removidas = gerenciador.limpar_entregas_antigas(limite)
    assert removidas == 1  # FIO28100001 is 28/10
    restantes = gerenciador.listar_entregas()
    ids = [e.id for e in restantes]
    assert "FIO28100001" not in ids
    assert "JOL29100002" in ids


def test_it_gd_35_limpar_entregas_preserva_recentes(gerenciador, conexao_mock):
    limite = datetime(2026, 1, 1, 0, 0, 0)
    removidas = gerenciador.limpar_entregas_antigas(limite)
    assert removidas == 0
    conexao_mock.update.assert_not_called()


def test_it_gd_36_limpar_entregas_vazio(gerenciador, conexao_mock):
    conexao_mock.abas[gd.PLANILHA_ENTREGAS] = pd.DataFrame(columns=["ID", "Destinatario", "Recebido por", "Retirado por", "Data"])
    removidas = gerenciador.limpar_entregas_antigas(datetime(2099, 1, 1))
    assert removidas == 0


def test_it_gd_37_limpar_entregas_todas_antigas(gerenciador, conexao_mock):
    limite = datetime(2099, 1, 1, 0, 0, 0)
    removidas = gerenciador.limpar_entregas_antigas(limite)
    assert removidas == 3  # all 3 entregas
    restantes = gerenciador.listar_entregas()
    assert restantes == []


def test_it_gd_38_cache_limpo_apos_limpeza(gerenciador, conexao_mock):
    leituras_antes = conexao_mock.read.call_count
    gerenciador.limpar_entregas_antigas(datetime(2026, 10, 29, 0, 0, 0))
    gerenciador.listar_entregas()
    assert conexao_mock.read.call_count > leituras_antes + 1
