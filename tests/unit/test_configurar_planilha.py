"""UT-CFG-* — streamlit_adm/configurar_planilha.py (sem acessar o Google)."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import pytest
import toml

import configurar_planilha as cfg

CHAVE = {
    "type": "service_account",
    "project_id": "entregash8-123",
    "private_key_id": "abc",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMIIE\"x\\y\nlinha2\n-----END PRIVATE KEY-----\n",
    "client_email": "entregash8-app@entregash8-123.iam.gserviceaccount.com",
    "client_id": "1",
    "token_uri": "https://oauth2.googleapis.com/token",
}
URL = "https://docs.google.com/spreadsheets/d/1AbC/edit#gid=0"


@pytest.fixture
def arquivo_chave(tmp_path):
    caminho = tmp_path / "chave.json"
    caminho.write_text(json.dumps(CHAVE))
    return caminho


# ------------------------------------------------------------------ entradas
def test_ut_cfg_01_chave_valida(arquivo_chave):
    assert cfg.carregar_chave(arquivo_chave)["client_email"] == CHAVE["client_email"]


def test_ut_cfg_02_chave_de_outro_tipo(tmp_path):
    caminho = tmp_path / "x.json"
    caminho.write_text(json.dumps({"installed": {"client_id": "1"}}))
    with pytest.raises(cfg.ConfiguracaoInvalida):
        cfg.carregar_chave(caminho)


def test_ut_cfg_03_chave_inexistente_ou_corrompida(tmp_path):
    with pytest.raises(cfg.ConfiguracaoInvalida):
        cfg.carregar_chave(tmp_path / "nao_existe.json")
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{nao é json")
    with pytest.raises(cfg.ConfiguracaoInvalida):
        cfg.carregar_chave(ruim)


def test_ut_cfg_04_url():
    assert cfg.validar_url(f"  {URL} ") == "https://docs.google.com/spreadsheets/d/1AbC/edit"
    with pytest.raises(cfg.ConfiguracaoInvalida):
        cfg.validar_url("https://drive.google.com/file/d/1AbC/view")


def test_ut_cfg_04b_url_colada_com_barras_do_zsh():
    """O zsh insere '\\' antes de ?, = e # ao colar; o conector do Streamlit recusa."""
    from validators.url import url as url_valida_para_o_conector

    colada = r"https://docs.google.com/spreadsheets/d/1-caD_x9/edit\?gid\=12\#gid\=12"
    assert not url_valida_para_o_conector(colada)
    limpa = cfg.validar_url(colada)
    assert limpa == "https://docs.google.com/spreadsheets/d/1-caD_x9/edit"
    assert url_valida_para_o_conector(limpa)


# ------------------------------------------------------------------ secrets.toml
def test_ut_cfg_05_secrets_round_trip_com_chave_privada(tmp_path):
    """A chave privada (quebras de linha, aspas, barras) volta idêntica do TOML."""
    destino = tmp_path / ".streamlit" / "secrets.toml"
    admin = {"salt": "00", "hash_senha": "ff", "iteracoes": 600_000}
    cfg.gravar_secrets(cfg.montar_secrets(CHAVE, URL, {}, admin), destino)
    lido = toml.load(destino)
    assert lido["connections"]["gsheets"] == {"spreadsheet": URL, **CHAVE}  # montar_secrets guarda o que recebe
    assert lido["admin"] == admin


def test_ut_cfg_06_mantem_email_e_admin_existentes():
    existente = {"email": {"remetente": "bot@x.com", "senha_app": "y"},
                 "admin": {"salt": "1", "hash_senha": "2", "iteracoes": 600_000},
                 "connections": {"gsheets": {"spreadsheet": "antiga"}}}
    novo = cfg.montar_secrets(CHAVE, URL, existente, admin=None)
    assert novo["email"] == existente["email"] and novo["admin"] == existente["admin"]
    assert novo["connections"]["gsheets"]["spreadsheet"] == URL


def test_ut_cfg_07_streamlit_le_o_arquivo_gerado(tmp_path, monkeypatch):
    """O arquivo gerado é aceito pelo leitor de segredos do próprio Streamlit."""
    from streamlit.runtime.secrets import Secrets

    destino = tmp_path / ".streamlit" / "secrets.toml"
    cfg.gravar_secrets(cfg.montar_secrets(CHAVE, URL, {}, None), destino)
    segredos, encontrado = Secrets()._parse_file_path(str(destino))  # mesmo leitor usado pelo app
    assert encontrado
    assert segredos["connections"]["gsheets"]["private_key"] == CHAVE["private_key"]
    assert segredos["connections"]["gsheets"]["spreadsheet"] == URL


# ------------------------------------------------------------------ .gitignore
def _repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    pasta = tmp_path / "streamlit_adm"
    (pasta / ".streamlit").mkdir(parents=True)
    (pasta / ".streamlit" / "secrets.toml").write_text("x = 1\n")
    return pasta


def test_ut_cfg_08_adiciona_ao_gitignore(tmp_path, monkeypatch):
    pasta = _repo(tmp_path)
    monkeypatch.chdir(pasta)
    mensagem = cfg.proteger_no_git()
    assert "Adicionei streamlit_adm/.streamlit/secrets.toml" in mensagem
    assert "streamlit_adm/.streamlit/secrets.toml" in (tmp_path / ".gitignore").read_text()
    assert "já está no .gitignore" in cfg.proteger_no_git()  # segunda vez: nada a fazer


def test_ut_cfg_09_avisa_chave_dentro_do_repositorio(tmp_path, monkeypatch):
    pasta = _repo(tmp_path)
    monkeypatch.chdir(pasta)
    dentro = pasta / "chave.json"
    dentro.write_text("{}")
    assert cfg.aviso_chave_no_repositorio(dentro)
    assert cfg.aviso_chave_no_repositorio(tmp_path.parent / "fora.json") is None


# ------------------------------------------------------------------ conexão (Google simulado)
class AbaFalsa:
    def __init__(self, valores):
        self.valores = valores

    def get_all_values(self):
        return self.valores


class PlanilhaFalsa:
    def __init__(self, abas, locale="pt_BR"):
        self.abas, self.locale, self.title = abas, locale, "EntregasH8 - Banco de dados"

    def worksheet(self, nome):
        import gspread

        if nome not in self.abas:
            raise gspread.exceptions.WorksheetNotFound(nome)
        return AbaFalsa(self.abas[nome])


def _google(monkeypatch, planilha=None, erro=None):
    import gspread

    def abrir(url):
        if erro:
            raise erro
        return planilha

    monkeypatch.setattr(gspread, "service_account_from_dict", lambda chave: SimpleNamespace(open_by_url=abrir))


ABAS_OK = {
    "moradores": [list(cfg.ABAS["moradores"]), ["1", "Abílio", "A", "101", "A", "a@x.com"]],
    "entregas": [list(cfg.ABAS["entregas"])],
    "funcionarios": [list(cfg.ABAS["funcionarios"]), ["1", "Thiago"]],
}


def test_ut_cfg_10_planilha_correta(monkeypatch):
    _google(monkeypatch, PlanilhaFalsa(ABAS_OK))
    ok, linhas = cfg.verificar_planilha(CHAVE, URL)
    assert ok, linhas
    assert any("'moradores': cabeçalhos certos, 1 registro" in l for l in linhas)
    assert any("'entregas': cabeçalhos certos, 0 registro" in l for l in linhas)


def test_ut_cfg_11_aba_faltando_e_coluna_errada(monkeypatch):
    abas = dict(ABAS_OK)
    del abas["funcionarios"]
    abas["entregas"] = [["ID", "Destinatário", "Recebido por", "Retirado por", "Data"]]  # com acento: errado
    _google(monkeypatch, PlanilhaFalsa(abas, locale="en_US"))
    ok, linhas = cfg.verificar_planilha(CHAVE, URL)
    texto = "\n".join(linhas)
    assert not ok
    assert "Falta a aba 'funcionarios'" in texto
    assert "faltam as colunas Destinatario" in texto
    assert "Localidade da planilha é 'en_US'" in texto


def test_ut_cfg_12_sem_permissao_explica_compartilhamento(monkeypatch):
    erro = Exception("{'code': 403, 'message': 'The caller does not have permission', 'status': 'PERMISSION_DENIED'}")
    _google(monkeypatch, erro=erro)
    ok, linhas = cfg.verificar_planilha(CHAVE, URL)
    assert not ok and CHAVE["client_email"] in linhas[0] and "Editor" in linhas[0]


@pytest.mark.parametrize("mensagem, trecho", [
    ("Google Sheets API has not been used in project 123 before or it is disabled", "Google Sheets API"),
    ("This operation is not supported for this document", "sheets.new"),
    ("invalid_grant: Invalid JWT", "hwclock"),
    ("ConnectionError: Max retries exceeded", "internet"),
])
def test_ut_cfg_13_erros_comuns(mensagem, trecho):
    assert trecho in cfg.explicar_erro(Exception(mensagem), CHAVE)


# ------------------------------------------------------------------ script completo
def test_ut_cfg_14_main_ponta_a_ponta(tmp_path, monkeypatch, arquivo_chave, capsys):
    pasta = tmp_path / "streamlit_adm"
    pasta.mkdir()
    (pasta / "main_page.py").write_text("")
    monkeypatch.chdir(pasta)
    respostas = iter(["curta", "senha-forte-1", "senha-forte-1"])
    monkeypatch.setattr(cfg.getpass, "getpass", lambda prompt="": next(respostas))
    _google(monkeypatch, PlanilhaFalsa(ABAS_OK))

    assert cfg.main([str(arquivo_chave), URL]) == 0

    saida = capsys.readouterr().out
    assert "Use ao menos 8 caracteres" in saida and "Pronto!" in saida
    segredos = toml.load(pasta / ".streamlit" / "secrets.toml")
    from src.services.autenticador import Autenticador

    adm = segredos["admin"]
    assert Autenticador(adm["salt"], adm["hash_senha"]).verificar_senha("senha-forte-1")


def test_ut_cfg_15_main_fora_da_pasta_certa(tmp_path, monkeypatch, arquivo_chave, capsys):
    monkeypatch.chdir(tmp_path)
    assert cfg.main([str(arquivo_chave), URL]) == 1
    assert "de dentro da pasta streamlit_adm" in capsys.readouterr().out
