"""ST-* automatizados — fluxos completos de tela com streamlit.testing.AppTest.

Complementam os cenários manuais do Plano de Testes (Seção 2.3): cada teste
percorre as telas como o operador faria, com o Google Sheets e o servidor
SMTP substituídos por dublês. O envio real de e-mail é verificado à parte
(tests/sistema/test_smtp_real.py).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from streamlit.testing.v1 import AppTest, element_tree

from src.services import gerenciador_dados as gd
from src.services import notificador as notificador_mod
from conftest import SENHA_ADMIN

MAIN = str(Path(__file__).resolve().parents[2] / "streamlit_adm" / "main_page.py")
SEGREDO_EMAIL = {"remetente": "bot.entregash8@gmail.com", "senha_app": "senha-app"}


class SmtpFalso:
    """Servidor SMTP em memória: guarda as mensagens enviadas."""

    def __init__(self):
        self.enviadas = []
        self.falhar_login = False

    def __call__(self, *args, **kwargs):
        conexao = MagicMock(name="SMTP_SSL()")
        conexao.__enter__.return_value = conexao
        if self.falhar_login:
            import smtplib

            conexao.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Bad credentials")
        conexao.send_message.side_effect = self.enviadas.append
        return conexao


@pytest.fixture
def smtp():
    falso = SmtpFalso()
    with patch.object(notificador_mod.smtplib, "SMTP_SSL", side_effect=falso):
        yield falso


def _indices_corrigido(self):
    """Contornos de defeitos do AppTest 1.43 com st.pills (não afetam o app):
    em seleção única o valor chega como str ("Entrega") e é percorrido letra a
    letra."""
    valor = self.value
    if valor is None:
        valor = []
    elif isinstance(valor, str) or not isinstance(valor, (list, tuple)):
        valor = [valor]
    return [self.options.index(self.format_func(v)) for v in valor]


_get_widget_state_original = element_tree.get_widget_state


def _get_widget_state_tolerante(node):
    """Contorno do AppTest 1.43: depois de st.switch_page, widgets da página
    anterior continuam na árvore sem estado; o navegador os descartaria."""
    try:
        return _get_widget_state_original(node)
    except KeyError:
        return None


@pytest.fixture
def app(conexao_mock, monkeypatch, smtp, segredo_admin):
    monkeypatch.setattr(element_tree.ButtonGroup, "indices", property(_indices_corrigido))
    monkeypatch.setattr(element_tree, "get_widget_state", _get_widget_state_tolerante)
    monkeypatch.setattr(gd, "_conectar", lambda: conexao_mock)
    gd._ler_planilha.clear()
    at = AppTest.from_file(MAIN, default_timeout=30)
    at.secrets["email"] = dict(SEGREDO_EMAIL)
    at.secrets["admin"] = dict(segredo_admin)
    at.run()
    yield at
    gd._ler_planilha.clear()


# ----------------------------------------------------------------- helpers
def botao(at, rotulo):
    return next(b for b in at.button if b.label == rotulo)


def entregas(conexao_mock):
    return conexao_mock.abas[gd.PLANILHA_ENTREGAS].set_index("ID")


def sem_erros(at):
    assert not at.exception, [e.value for e in at.exception]


PAGINAS = {
    "Buscar por apartamento": "pages/search_by_apt.py",
    "Buscar por nome": "pages/search_by_name.py",
}


def seguir(at, pagina):
    """Mantém o AppTest na página para onde o app navegou com st.switch_page.

    O AppTest renderiza a nova página na mesma execução, mas a execução
    seguinte voltaria ao script principal; no navegador, o usuário continua
    na nova página. Não reexecuta nada.
    """
    at.switch_page(pagina)
    return at


def escolher(grupo, valor):
    """st.pills de seleção única (o select() do AppTest 1.43 falha nesse modo)."""
    return grupo.set_value([valor])


def iniciar(at, aba, modalidade, retirante=None):
    at.selectbox[0].select("Admin").run()
    escolher(at.get("button_group")[0], aba).run()
    if retirante:
        at.text_input(key="campo_retirante_texto").input(retirante).run()
    escolher(at.get("button_group")[1], modalidade).run()
    botao(at, "Avançar").click().run()
    sem_erros(at)
    seguir(at, PAGINAS[modalidade])


def clicar_buscar(at):
    botao(at, "Buscar").click().run()
    sem_erros(at)
    if at.title and at.title[0].value == "Confirmar entrega":
        seguir(at, "pages/confirm_page.py")
    elif at.title and at.title[0].value.startswith("Retirada por"):
        seguir(at, "pages/ret_selection_page.py")


def concluir(at, rotulo):
    """Botão final do fluxo (Enviar notificação / Cadastrar): volta à tela inicial."""
    botao(at, rotulo).click().run()
    sem_erros(at)
    seguir(at, "main_page.py")


# ----------------------------------------------------------------- RF001 + RF005
def test_st_rf005_01_cadastro_por_apartamento_envia_email(app, conexao_mock, smtp):
    iniciar(app, "Entrega", "Buscar por apartamento")
    assert app.title[0].value == "Buscar por apartamento"
    app.selectbox[0].select("B-204").run()
    app.selectbox[1].select("A").run()
    clicar_buscar(app)

    assert app.title[0].value == "Confirmar entrega"
    textos = " ".join(m.value for m in app.markdown)
    assert "f****@gmail.com" in textos  # [NF002]
    id_gerado = app.subheader[0].value.split("`")[1]

    concluir(app, "Enviar notificação")

    assert "Entregas H8" in app.title[0].value  # voltou à tela inicial
    assert "E-mail enviado a 1 de 1" in app.success[0].value
    linha = entregas(conexao_mock).loc[id_gerado]
    assert linha["Destinatario"] == "Filipe Oliveira" and linha["Recebido por"] == "Admin"
    assert [m["To"] for m in smtp.enviadas] == ["filipe@gmail.com"]
    assert id_gerado in smtp.enviadas[0]["Subject"]


def test_st_rf005_02_todas_as_vagas_aviso_coletivo(app, conexao_mock, smtp):
    iniciar(app, "Entrega", "Buscar por apartamento")
    app.selectbox[0].select("B-204").run()
    app.checkbox[0].check().run()
    clicar_buscar(app)
    concluir(app, "Enviar notificação")

    assert sorted(m["To"] for m in smtp.enviadas) == ["filipe@gmail.com", "joao@gmail.com"]
    assert all("endereçada ao seu apartamento" in m.get_body(("plain",)).get_content() for m in smtp.enviadas)
    assert "Filipe Oliveira, João Pedro Lima" in set(entregas(conexao_mock)["Destinatario"])


# ----------------------------------------------------------------- RF002 + NF010
def test_st_rf002_03_busca_sem_acento_encontra_morador(app, conexao_mock, smtp):
    iniciar(app, "Entrega", "Buscar por nome")
    app.text_input(key="campo_destinatario_texto").input("Abilio").run()
    assert app.radio[0].value.nome == "Abílio Souza"
    clicar_buscar(app)
    concluir(app, "Enviar notificação")
    assert [m["To"] for m in smtp.enviadas] == ["abilio@gmail.com"]


def test_st_rf002_04_nome_inexistente_mostra_aviso(app):
    iniciar(app, "Entrega", "Buscar por nome")
    app.text_input(key="campo_destinatario_texto").input("Fulano de Tal").run()
    assert "Nome não localizado" in app.warning[0].value
    assert botao(app, "Buscar").disabled


# ----------------------------------------------------------------- RF005 exceções
def test_st_rf005_03_falha_de_email_mantem_entrega_e_avisa(app, conexao_mock, smtp):
    smtp.falhar_login = True
    iniciar(app, "Entrega", "Buscar por nome")
    app.text_input(key="campo_destinatario_texto").input("Maria").run()
    clicar_buscar(app)
    concluir(app, "Enviar notificação")
    assert "E-mail enviado a 0 de 1" in app.success[0].value
    assert "não chegou a: Maria Conceição" in app.warning[0].value
    assert "Maria Conceição" in set(entregas(conexao_mock)["Destinatario"])


def test_st_rf005_04_sem_configuracao_de_email(app, conexao_mock, smtp):
    del app.secrets["email"]
    iniciar(app, "Entrega", "Buscar por nome")
    app.text_input(key="campo_destinatario_texto").input("Maria").run()
    clicar_buscar(app)
    concluir(app, "Enviar notificação")
    assert "configuração de e-mail ausente" in app.warning[0].value
    assert "Maria Conceição" in set(entregas(conexao_mock)["Destinatario"])
    assert smtp.enviadas == []


# ----------------------------------------------------------------- RF007 + RF008
def test_st_rf007_01_lista_pendentes_e_rf008_baixa(app, conexao_mock):
    iniciar(app, "Retirada", "Buscar por nome", retirante="joao")
    assert app.title[0].value == "Retirada — buscar por nome"
    app.text_input(key="campo_destinatario_texto").input("filipe oliveira").run()
    clicar_buscar(app)

    assert app.title[0].value == "Retirada por João Pedro Lima"
    rotulos = [c.label for c in app.checkbox]
    assert len(rotulos) == 2 and "FIO28100001" in rotulos[0] and "FIO30100003" in rotulos[1]
    assert botao(app, "Cadastrar").disabled  # [RF008] passo 2

    app.checkbox[0].check().run()
    assert not botao(app, "Cadastrar").disabled
    concluir(app, "Cadastrar")

    assert "1 encomenda(s) entregue(s) a João Pedro Lima" in app.success[0].value
    planilha = entregas(conexao_mock)
    assert planilha.loc["FIO28100001", "Retirado por"] == "João Pedro Lima"
    assert planilha.loc["FIO30100003", "Retirado por"] == ""


def test_st_rf007_02_por_apartamento_todas_as_vagas(app, conexao_mock):
    iniciar(app, "Retirada", "Buscar por apartamento", retirante="Filipe Oliveira")
    app.selectbox[0].select("B-204").run()
    app.checkbox[0].check().run()  # Buscar todas as vagas
    clicar_buscar(app)
    ids = [c.label for c in app.checkbox]
    assert len(ids) == 2  # FIO28100001 e a coletiva FIO30100003 (sem duplicar)
    for caixa in app.checkbox:
        caixa.check()
    app.run()
    concluir(app, "Cadastrar")
    planilha = entregas(conexao_mock)
    assert set(planilha.loc[["FIO28100001", "FIO30100003"], "Retirado por"]) == {"Filipe Oliveira"}


def test_st_rf007_03_sem_pendencias_botao_desabilitado(app):
    iniciar(app, "Retirada", "Buscar por nome", retirante="Abilio")
    app.text_input(key="campo_destinatario_texto").input("Abilio").run()
    clicar_buscar(app)
    assert "Nenhuma encomenda pendente" in app.info[0].value
    assert botao(app, "Cadastrar").disabled


def test_st_rf007_04_avancar_exige_retirante(app):
    app.selectbox[0].select("Admin").run()
    escolher(app.get("button_group")[0], "Retirada").run()
    escolher(app.get("button_group")[1], "Buscar por nome").run()
    assert botao(app, "Avançar").disabled


# ----------------------------------------------------------------- RF009
def test_st_rf009_01_senha_incorreta(app):
    botao(app, "LOGIN").click().run()
    sem_erros(app)
    assert app.title[0].value == "Acesso administrativo"
    seguir(app, "pages/login_page.py")
    app.text_input[0].input("errada")
    app.button(key="FormSubmitter:login-Avançar").click().run()
    assert app.error[0].value == "Senha incorreta!"
    assert "is_logged_in" not in app.session_state or app.session_state["is_logged_in"] is False


def test_st_rf009_02_senha_correta_abre_painel_e_sair(app):
    botao(app, "LOGIN").click().run()
    seguir(app, "pages/login_page.py")
    app.text_input[0].input(SENHA_ADMIN)
    app.button(key="FormSubmitter:login-Avançar").click().run()
    sem_erros(app)
    assert app.title[0].value == "Painel de Administração"
    seguir(app, "pages/admin_page.py")
    assert app.session_state["is_logged_in"] is True
    metricas = {m.label: m.value for m in app.metric}
    assert metricas == {"Entregas registradas": "3", "Aguardando retirada": "2", "Retiradas": "1"}

    botao(app, "Sair").click().run()
    sem_erros(app)
    seguir(app, "main_page.py")
    assert "Entregas H8" in app.title[0].value
    assert app.session_state["is_logged_in"] is False
    assert [b.label for b in app.button][0] == "LOGIN"


def test_st_rf009_03_painel_sem_login_redireciona(app):
    app.switch_page("pages/admin_page.py").run()
    sem_erros(app)
    assert app.title[0].value == "Acesso administrativo"


def test_st_rf009_04_sem_configuracao(app):
    del app.secrets["admin"]
    botao(app, "LOGIN").click().run()
    assert "Autenticação não configurada" in app.error[0].value
