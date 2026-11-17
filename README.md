# Entregas H8

Sistema de Gestão e Notificação de Encomendas do H8 — ITA / CSI-28.

Este repositório contém o protótipo descrito no *Relatório Descritivo do Projeto*
e no *Documento de Requisitos* (`docs/`).

## Estado atual — todos os requisitos funcionais essenciais

| Item | Requisito | Situação |
| --- | --- | --- |
| Cadastro de entrega por apartamento | `RF001` | implementado |
| Cadastro de entrega por nome (busca ignora acentos) | `RF002`, `NF010` | implementado |
| Geração de ID único de encomenda | `RF004`, `NF004` | implementado |
| Notificação automática por e-mail (SMTP SSL 465, HTML) | `RF005` | implementado |
| Consulta de encomendas pendentes para retirada | `RF007` | implementado |
| Confirmação e baixa de retirada | `RF008` | implementado |
| Autenticação administrativa (PBKDF2-HMAC-SHA256, 600.000 iterações) | `RF009`, `NF007` | implementado |
| Persistência no Google Sheets e segredos isolados | `NF006`, `NF008` | implementado |
| Exceções com e-mail à equipe técnica | `RF006`, `NF003` | próximo incremento |
| Gestão de funcionários, exportação, limpeza de histórico | `RF010`–`RF012` | próximo incremento |
| OCR por câmera e portal do morador | `RF003`, `RF013` | próximo incremento |

O painel administrativo [INT05] já mostra a visão geral das entregas; as
funções de gestão (RF010–RF012) entram nos próximos incrementos.

## Estrutura

```
streamlit_adm/                   # [NF009] módulo da administração (portaria)
├── main_page.py                 # [INT01] operador, abas Entrega/Retirada, LOGIN
├── gerar_hash_senha.py          # gera a seção [admin] do secrets.toml
├── pages/
│   ├── search_by_apt.py         # [RF001]/[RF007] busca por apartamento e vaga
│   ├── search_by_name.py        # [RF002]/[RF007] busca por nome
│   ├── confirm_page.py          # [INT03] confirmação, gravação e e-mail
│   ├── ret_selection_page.py    # [INT04] seleção e baixa de retiradas
│   ├── login_page.py            # [RF009] senha mestra
│   └── admin_page.py            # [INT05] painel de administração
├── src/
│   ├── estado.py                # componente "Gerenciamento de Estado"
│   ├── componentes.py           # campo de busca de morador sem acentos
│   ├── models/                  # Morador, Entrega, Funcionario (Figura 2)
│   ├── services/                # GerenciadorDados, Notificador, Autenticador (Figura 2)
│   └── utils/texto.py           # [NF010] normalização canônica NFD
└── .streamlit/
    ├── config.toml              # [NF001] sem navegação lateral
    └── secrets.toml.example     # [NF008] modelo de credenciais
tests/
├── unit/                        # UT-*  (caixa branca)
├── integration/                 # IT-*  (caixa cinza, Sheets mockado)
└── sistema/                     # ST-*  (fluxos de tela com AppTest e SMTP real local)
```

O módulo `streamlit_user` (portal do morador) será criado no Incremento 3.

## Banco de dados (Google Sheets)

A planilha deve conter três abas, com os cabeçalhos exatos abaixo (Tabelas II a IV):

- **moradores**: `ID`, `Nome`, `Bloco`, `Apartamento`, `Vaga`, `Email`
- **entregas**: `ID`, `Destinatario`, `Recebido por`, `Retirado por`, `Data`
- **funcionarios**: `ID`, `Nome`

A conta de serviço do Google Cloud usada nas credenciais precisa ter permissão
de **editor** sobre a planilha.

## Configuração (planilha real)

1. **Planilha:** em sheets.new, use Arquivo → Importar → Upload com o arquivo
   `EntregasH8_Planilha.xlsx` (opção "Substituir planilha"). Ajuste a localidade
   para Brasil em Arquivo → Configurações.
2. **Conta de serviço:** no Google Cloud, crie um projeto, ative a *Google
   Sheets API* e a *Google Drive API*, crie uma conta de serviço e baixe uma
   chave JSON. Compartilhe a planilha com o e-mail da conta de serviço como
   **Editor**. Guarde a chave fora do repositório (ex.: `~/chaves/`).
3. **Ligar o app:**

   ```bash
   pip install -r requirements.txt
   cd streamlit_adm
   python configurar_planilha.py ~/chaves/SUA_CHAVE.json "URL_DA_PLANILHA"
   ```

   O script monta o `.streamlit/secrets.toml`, pede a senha do LOGIN, garante
   que o arquivo esteja no `.gitignore` e testa a conexão, explicando o que
   fazer se algo falhar.

**E-mail (opcional):** para enviar e-mails de verdade, acrescente ao
`secrets.toml` a seção `[email]` (ver `secrets.toml.example`) com uma *senha de
app* do Gmail. Sem ela, as entregas são gravadas normalmente e a tela inicial
avisa que o e-mail não foi enviado.

## Modo demonstração (sem planilha, sem Gmail, sem secrets.toml)

Para explorar o app ou apresentá-lo sem depender da internet:

```bash
cd streamlit_adm
ENTREGAS_DEMO=1 streamlit run main_page.py
```

Usa moradores fictícios em memória (os dados voltam ao início quando o app é
reiniciado), mostra os e-mails "enviados" no fim da tela inicial e aceita a
senha `admin123` no LOGIN.

## Execução

```bash
cd streamlit_adm
streamlit run main_page.py
```

> **O `cd` é obrigatório.** O Streamlit procura `.streamlit/secrets.toml` e
> `.streamlit/config.toml` no diretório de onde o comando é executado, não ao
> lado do script. Rodar `streamlit run streamlit_adm/main_page.py` a partir da
> raiz faz o app subir sem credenciais e falhar com
> `ValueError: Spreadsheet must be specified`. Rodar de dentro de cada módulo
> também é o que dá a cada um deles os próprios segredos, como pede o [NF009].

## Testes

```bash
pip install -r requirements-dev.txt
pytest tests/ -v --cov=streamlit_adm/src --cov-report=term-missing
```

Os testes não usam a planilha real nem enviam e-mails de verdade: o Google
Sheets é simulado e o envio SMTP é testado contra um servidor local com SSL.

## Fluxos implementados

**Entrega** (aba *Entrega*)

1. O funcionário seleciona seu nome no seletor de operador.
2. Escolhe **Buscar por apartamento** (apartamento e vaga, ou *Buscar todas as
   vagas*) ou **Buscar por nome** (acentos e pontuação são ignorados).
3. A tela de confirmação exibe os dados com o e-mail mascarado [NF002] e o ID [RF004].
4. **Enviar notificação** grava a linha na aba `entregas` e envia o e-mail a
   cada destinatário. Se o e-mail falhar, a entrega continua gravada e a tela
   inicial mostra um aviso. A gravação é idempotente: um segundo clique não
   duplica a linha.

**Retirada** (aba *Retirada*)

1. O funcionário informa quem está no balcão (o morador ou um colega).
2. Busca o destinatário por nome ou apartamento.
3. A tela de retirada lista as encomendas pendentes (ID e data de recebimento);
   o botão **Cadastrar** só habilita com ao menos uma marcada.
4. O nome do retirante é gravado na coluna `Retirado por`.

**Administração**

1. **LOGIN** no canto superior direito → senha mestra.
2. Senha correta abre o painel com o resumo e a tabela de entregas; senha
   incorreta mostra "Senha incorreta!". O painel não abre sem login, nem pela URL.
