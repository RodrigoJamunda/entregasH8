# Entregas H8

Sistema de Gestão e Notificação de Encomendas do H8 — ITA / CSI-28.

Este repositório contém o protótipo descrito no *Relatório Descritivo do Projeto*
e no *Documento de Requisitos* (`docs/`).

## Estado atual — Incremento 1, Semana 1

Conforme o cronograma (Figura 5 do relatório descritivo), a Semana 1 cobre
**Cadastro por apartamento/nome** e **Integração com o Google Sheets**:

| Item | Requisito | Situação |
| --- | --- | --- |
| Cadastro de entrega por apartamento | `RF001` | implementado |
| Cadastro de entrega por nome | `RF002` | implementado |
| Geração de ID único de encomenda | `RF004`, `NF004` | implementado |
| Persistência no Google Sheets | `NF006`, `NF008` | implementado |
| Notificação automática por e-mail | `RF005` | Semana 2 (Incremento 1) |
| Registro de retiradas, autenticação, gestão de funcionários | `RF007`–`RF010` | Incremento 2 |
| OCR por câmera e portal do morador | `RF003`, `RF013` | Incremento 3 |

Por isso a tela de confirmação [INT03] grava a encomenda com o botão
**Cadastrar entrega**; o botão *Enviar notificação* previsto no documento de
requisitos passa a existir quando o `Notificador` for implementado.

## Estrutura

```
streamlit_adm/               # [NF009] módulo da administração (portaria)
├── main_page.py             # [INT01] tela principal: operador + modalidade de busca
├── pages/
│   ├── search_by_apt.py     # [RF001] busca por apartamento e vaga
│   ├── search_by_name.py    # [RF002] busca por nome
│   └── confirm_page.py      # [INT03] confirmação e persistência
├── src/
│   ├── estado.py            # componente "Gerenciamento de Estado"
│   ├── models/              # Morador, Entrega, Funcionario (Figura 2)
│   ├── services/            # GerenciadorDados — componente "Acesso a Dados"
│   └── utils/texto.py       # [NF010] normalização canônica NFD
└── .streamlit/
    ├── config.toml          # [NF001] sem navegação lateral
    └── secrets.toml.example # [NF008] modelo de credenciais
```

O módulo `streamlit_user` (portal do morador) será criado no Incremento 3.

## Banco de dados (Google Sheets)

A planilha deve conter três abas, com os cabeçalhos exatos abaixo (Tabelas II a IV):

- **moradores**: `ID`, `Nome`, `Bloco`, `Apartamento`, `Vaga`, `Email`
- **entregas**: `ID`, `Destinatario`, `Recebido por`, `Retirado por`, `Data`
- **funcionarios**: `ID`, `Nome`

A conta de serviço do Google Cloud usada nas credenciais precisa ter permissão
de **editor** sobre a planilha.

## Execução

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp streamlit_adm/.streamlit/secrets.toml.example streamlit_adm/.streamlit/secrets.toml
# preencha secrets.toml com as credenciais reais da conta de serviço
cd streamlit_adm
streamlit run main_page.py
```

> **O `cd` é obrigatório.** O Streamlit procura `.streamlit/secrets.toml` e
> `.streamlit/config.toml` no diretório de onde o comando é executado, não ao
> lado do script. Rodar `streamlit run streamlit_adm/main_page.py` a partir da
> raiz faz o app subir sem credenciais e falhar com
> `ValueError: Spreadsheet must be specified`. Rodar de dentro de cada módulo
> também é o que dá a cada um deles os próprios segredos, como pede o [NF009].

## Fluxo implementado

1. O funcionário seleciona seu nome no seletor de operador (aba `funcionarios`).
2. Escolhe a modalidade: **Buscar por apartamento** ou **Buscar por nome**.
3. Por apartamento: seleciona o apartamento e a vaga, ou marca *Buscar todas as
   vagas* para endereçar a encomenda a todos os residentes.
4. Por nome: seleciona o morador na lista com busca dinâmica (acentos e
   pontuação são ignorados na comparação).
5. A tela de confirmação exibe os dados do destinatário com o e-mail mascarado
   [NF002] e o ID gerado [RF004].
6. Ao confirmar, a linha é acrescentada à aba `entregas` e o cache de leitura é
   invalidado.
