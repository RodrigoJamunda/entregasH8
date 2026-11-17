"""Liga o Entregas H8 à planilha do Google Sheets (faça uma vez só).

Uso, de dentro de streamlit_adm/:

    python configurar_planilha.py CAMINHO_DA_CHAVE.json "URL_DA_PLANILHA"

O que este script faz:
1. Lê a chave JSON da conta de serviço do Google e monta o
   .streamlit/secrets.toml (seções [connections.gsheets] e [admin]).
   Se já existir uma seção [email] ou [admin], ela é mantida.
2. Garante que o secrets.toml não vá para o GitLab (.gitignore) [NF008].
3. Testa a conexão: abre a planilha, confere as três abas e os cabeçalhos
   e explica em português o que fazer se algo falhar.
"""

from __future__ import annotations

import argparse
import getpass
import json
import re
import subprocess
import sys
from pathlib import Path

import toml

from src.models import entrega as entrega_mod
from src.models import funcionario as funcionario_mod
from src.models import morador as morador_mod
from src.services.autenticador import ITERACOES_MINIMAS, Autenticador

ARQUIVO_SECRETS = Path(".streamlit") / "secrets.toml"
ABAS = {
    "moradores": morador_mod.COLUNAS,
    "entregas": entrega_mod.COLUNAS,
    "funcionarios": funcionario_mod.COLUNAS,
}
CAMPOS_CHAVE = ("type", "project_id", "private_key", "client_email", "token_uri")

OK, ERRO, AVISO = "✅", "❌", "⚠️ "


class ConfiguracaoInvalida(Exception):
    """Erro de entrada do usuário, com mensagem pronta para exibir."""


# ----------------------------------------------------------------------
# Entradas
# ----------------------------------------------------------------------
def carregar_chave(caminho: Path) -> dict:
    if not caminho.is_file():
        raise ConfiguracaoInvalida(f"Arquivo da chave não encontrado: {caminho}")
    try:
        chave = json.loads(caminho.read_text(encoding="utf-8"))
    except ValueError as erro:
        raise ConfiguracaoInvalida(f"O arquivo {caminho.name} não é um JSON válido ({erro}).") from erro
    faltando = [campo for campo in CAMPOS_CHAVE if not chave.get(campo)]
    if faltando or chave.get("type") != "service_account":
        raise ConfiguracaoInvalida(
            "Este JSON não parece ser a chave de uma conta de serviço do Google "
            f"(campos ausentes: {', '.join(faltando) or 'type != service_account'}). "
            "Baixe a chave em: Conta de serviço → Chaves → Adicionar chave → JSON."
        )
    return chave


def validar_url(url: str) -> str:
    """Devolve a URL na forma canônica https://docs.google.com/spreadsheets/d/<ID>/edit.

    Alguns terminais (zsh) inserem barras invertidas ao colar URLs com ?, = e #;
    o conector do Streamlit recusa essas URLs, então guardamos só o essencial.
    """
    limpa = url.strip().strip("'\"").replace("\\", "")
    encontrado = re.search(r"docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)", limpa)
    if not encontrado:
        raise ConfiguracaoInvalida(
            "A URL não é de uma Planilha Google. Ela deve ser parecida com "
            "https://docs.google.com/spreadsheets/d/.../edit"
        )
    return f"https://docs.google.com/spreadsheets/d/{encontrado.group(1)}/edit"


def ler_secrets_existente(caminho: Path = ARQUIVO_SECRETS) -> dict:
    if not caminho.is_file():
        return {}
    try:
        return toml.load(caminho)
    except toml.TomlDecodeError:
        return {}


def pedir_senha_admin() -> dict:
    print("\nEscolha a senha do botão LOGIN (painel de administração).")
    while True:
        senha = getpass.getpass("  Senha (mínimo 8 caracteres, não aparece ao digitar): ")
        if len(senha) < 8:
            print("  Use ao menos 8 caracteres.")
            continue
        if getpass.getpass("  Repita a senha: ") != senha:
            print("  As senhas não conferem. Tente de novo.")
            continue
        salt = Autenticador.gerar_salt()
        return {
            "salt": salt,
            "hash_senha": Autenticador(salt, "").hash_senha(senha),
            "iteracoes": ITERACOES_MINIMAS,
        }


# ----------------------------------------------------------------------
# secrets.toml
# ----------------------------------------------------------------------
def montar_secrets(chave: dict, url: str, existente: dict, admin: dict | None) -> dict:
    """Combina a chave e a URL com as seções já existentes ([email], [admin])."""
    novo = {k: v for k, v in existente.items() if k != "connections"}
    conexoes = dict(existente.get("connections", {}))
    conexoes["gsheets"] = {"spreadsheet": url, **chave}
    novo["connections"] = conexoes
    if admin is not None:
        novo["admin"] = admin
    return novo


def gravar_secrets(conteudo: dict, caminho: Path = ARQUIVO_SECRETS) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = "# Gerado por configurar_planilha.py. NÃO envie este arquivo ao GitLab.\n\n"
    caminho.write_text(cabecalho + toml.dumps(conteudo), encoding="utf-8")


def proteger_no_git(caminho: Path = ARQUIVO_SECRETS) -> str:
    """Garante que o secrets.toml esteja no .gitignore. Devolve uma mensagem."""
    try:
        raiz = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    except FileNotFoundError:
        return f"{AVISO}git não encontrado; confira manualmente que o secrets.toml não vai para o GitLab."
    if raiz.returncode != 0:
        return f"{OK} Pasta fora de um repositório git: nada a proteger."
    ignorado = subprocess.run(["git", "check-ignore", "-q", str(caminho)])
    if ignorado.returncode == 0:
        return f"{OK} O secrets.toml já está no .gitignore (não vai para o GitLab)."
    raiz_repo = Path(raiz.stdout.strip())
    relativo = caminho.resolve().relative_to(raiz_repo).as_posix()
    gitignore = raiz_repo / ".gitignore"
    atual = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    separador = "" if not atual or atual.endswith("\n") else "\n"
    gitignore.write_text(f"{atual}{separador}# [NF008] credenciais locais\n{relativo}\n", encoding="utf-8")
    return f"{OK} Adicionei {relativo} ao .gitignore para ele não ir ao GitLab."


def aviso_chave_no_repositorio(caminho_chave: Path) -> str | None:
    raiz = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if raiz.returncode != 0:
        return None
    try:
        caminho_chave.resolve().relative_to(Path(raiz.stdout.strip()))
    except ValueError:
        return None
    return (f"{AVISO}A chave JSON está dentro do repositório. Mova para fora (ex.: ~/chaves/) "
            "para não enviá-la ao GitLab por engano.")


# ----------------------------------------------------------------------
# Teste de conexão
# ----------------------------------------------------------------------
def explicar_erro(erro: Exception, chave: dict) -> str:
    """Traduz os erros mais comuns do Google em instruções."""
    texto = f"{type(erro).__name__}: {erro}"
    email = chave.get("client_email", "(e-mail da conta de serviço)")
    projeto = chave.get("project_id", "")
    if "has not been used in project" in texto or "SERVICE_DISABLED" in texto or "it is disabled" in texto:
        return (f"As APIs do Google não estão ativadas no projeto '{projeto}'. No Google Cloud, vá em "
                "APIs e serviços → Biblioteca e ative 'Google Sheets API' e 'Google Drive API'. "
                "Espere 2 minutos e rode este script de novo.")
    if "not supported for this document" in texto:
        return ("O arquivo é um .xlsx guardado no Drive, não uma Planilha Google. Crie uma planilha "
                "em sheets.new e use Arquivo → Importar para trazer o conteúdo.")
    if type(erro).__name__ == "SpreadsheetNotFound" or "NOT_FOUND" in texto or "'code': 404" in texto:
        return (f"Planilha não encontrada. Confira a URL e compartilhe a planilha com {email} "
                "como Editor (botão Compartilhar da planilha).")
    if "PERMISSION_DENIED" in texto or "does not have permission" in texto or "'code': 403" in texto:
        return f"Sem permissão. Compartilhe a planilha com {email} como Editor (botão Compartilhar)."
    if "invalid_grant" in texto or type(erro).__name__ == "RefreshError":
        return ("O Google recusou a chave. Se a chave é nova, o relógio do WSL pode estar atrasado: "
                "rode 'sudo hwclock -s' e tente de novo. Se continuar, gere outra chave JSON.")
    if "ConnectionError" in texto or "NameResolution" in texto or "Max retries" in texto:
        return "Sem conexão com a internet (ou o Google está inacessível daqui)."
    return f"Erro inesperado: {texto}"


def verificar_planilha(chave: dict, url: str) -> tuple[bool, list[str]]:
    """Abre a planilha e confere abas e cabeçalhos. Devolve (tudo_ok, linhas)."""
    import gspread

    linhas: list[str] = []
    try:
        cliente = gspread.service_account_from_dict(chave)
        planilha = cliente.open_by_url(url)
        linhas.append(f"{OK} Conectado à planilha '{planilha.title}'.")
        localidade = getattr(planilha, "locale", "") or ""
        if localidade and localidade != "pt_BR":
            linhas.append(f"{AVISO}Localidade da planilha é '{localidade}'. Mude para Brasil em "
                          "Arquivo → Configurações, para as datas ficarem em dd/mm/aaaa.")
        tudo_ok = True
        contagem: dict[str, int] = {}
        for nome, colunas in ABAS.items():
            try:
                aba = planilha.worksheet(nome)
            except gspread.exceptions.WorksheetNotFound:
                tudo_ok = False
                linhas.append(f"{ERRO} Falta a aba '{nome}' (o nome precisa ser exatamente esse, em minúsculas).")
                continue
            valores = aba.get_all_values()
            cabecalho = [c.strip() for c in (valores[0] if valores else [])]
            faltando = [c for c in colunas if c not in cabecalho]
            registros = sum(1 for linha in valores[1:] if any(c.strip() for c in linha))
            contagem[nome] = registros
            if faltando:
                tudo_ok = False
                linhas.append(f"{ERRO} Aba '{nome}': faltam as colunas {', '.join(faltando)} na linha 1.")
            else:
                linhas.append(f"{OK} Aba '{nome}': cabeçalhos certos, {registros} registro(s).")
        for nome in ("funcionarios", "moradores"):
            if tudo_ok and contagem.get(nome, 0) == 0:
                linhas.append(f"{AVISO}A aba '{nome}' está vazia: o app precisa de ao menos um registro nela.")
        return tudo_ok, linhas
    except Exception as erro:  # noqa: BLE001 - qualquer falha vira instrução
        linhas.append(f"{ERRO} {explicar_erro(erro, chave)}")
        return False, linhas


# ----------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Liga o Entregas H8 à planilha do Google Sheets.")
    parser.add_argument("chave", type=Path, help="arquivo .json da conta de serviço")
    parser.add_argument("url", help="endereço da planilha (https://docs.google.com/spreadsheets/d/...)")
    args = parser.parse_args(argv)

    if not Path("main_page.py").is_file():
        print(f"{ERRO} Rode este script de dentro da pasta streamlit_adm.")
        return 1
    try:
        chave = carregar_chave(args.chave.expanduser())
        url = validar_url(args.url)
    except ConfiguracaoInvalida as erro:
        print(f"{ERRO} {erro}")
        return 1

    aviso = aviso_chave_no_repositorio(args.chave.expanduser())
    if aviso:
        print(aviso)

    existente = ler_secrets_existente()
    admin = None if existente.get("admin", {}).get("hash_senha") else pedir_senha_admin()
    gravar_secrets(montar_secrets(chave, url, existente, admin))
    print(f"\n{OK} secrets.toml gravado em streamlit_adm/{ARQUIVO_SECRETS.as_posix()}.")
    if admin is None:
        print(f"{OK} Senha do LOGIN mantida (já estava configurada).")
    print(proteger_no_git())

    print("\nTestando a conexão com o Google Sheets...")
    tudo_ok, linhas = verificar_planilha(chave, url)
    for linha in linhas:
        print(linha)
    if tudo_ok:
        print("\nPronto! Rode o app com:  streamlit run main_page.py")
        return 0
    print("\nCorrija o item marcado com ❌ e rode este script de novo.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
