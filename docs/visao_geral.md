# Visão Geral e Arquitetura — Deven Wealth

O **Deven Wealth** é uma aplicação desktop offline-first para gestão de finanças pessoais e acompanhamento de carteira de investimentos. Foi desenvolvida em Python com **PyQt6**, usando uma interface inspirada na paleta *Catppuccin Mocha*.

A aplicação mantém os dados financeiros locais no dispositivo do usuário e utiliza serviços externos para algumas funcionalidades, como cotações, rendimentos e verificação de novas versões. Portanto, é offline-first, mas não totalmente offline.

---

## Objetivo e filosofia do projeto

O aplicativo procura reunir em um único painel:

1. **Investimentos:** acompanhamento de ações, fundos imobiliários, moedas e criptomoedas, com preço médio, cotações e gráficos de alocação.
2. **Finanças pessoais:** gestão de receitas, despesas e metas orçamentárias (regra 50/30/20 flexível).
3. **Rendimentos:** histórico de proventos recebidos e visualização da evolução acumulada.
4. **Atrito positivo:** etapas de revisão para que o usuário confira transações importadas, contas recorrentes e proventos antes de consolidá-los.

---

## Arquitetura modular

```text
DEVEN_WEALTH/
├── 1. Persistência e segurança
│   ├── db_manager.py          # SQLite em memória, consultas e operações em lote
│   └── security_manager.py    # Derivação de chave e cofre cifrado Fernet
│
├── 2. Integrações externas
│   └── market_api.py          # Brapi e fallback yfinance
│
├── 3. Orquestração
│   └── main.py                # Janela principal, navegação, threads e timers
│
└── 4. Interface
    ├── pagina_login.py
    ├── pagina_resumo.py
    ├── pagina_carteira.py
    ├── pagina_analise.py
    ├── pagina_financas.py
    ├── pagina_rendimentos.py
    └── pagina_config.py
```

---

## Principais módulos funcionais

### 1. Importação e triagem de transações

- Leitura de extratos e faturas CSV com Pandas.
- Leitura de arquivos OFX com OfxParse.
- Detecção de padrões de parcelamento por expressões regulares.
- Etapa de triagem para classificar e revisar lançamentos antes da gravação.
- Persistência em lote com `executemany`.

### 2. Contas recorrentes

- Detecção de despesas recorrentes do mês anterior ainda não lançadas no período atual.
- Assistente para confirmar e ajustar valores variáveis.
- Opções para manter, alterar ou interromper recorrências.

### 3. Radar de rendimentos

- Consulta de proventos através da Brapi.
- Fallback por yfinance em cenários em que a primeira fonte falha ou não fornece dados.
- Processamento auxiliar em segundo plano com QThread.
- Diálogo para revisar os proventos detectados antes de adicioná-los ao histórico.

---

## Fluxo de dados e persistência

O `main.py` instancia o `DBManager` e os serviços compartilhados e injeta essas dependências nos módulos da interface.

O `DBManager` usa uma conexão SQLite criada com `:memory:`. No fluxo normal, os dados cifrados do cofre são carregados em memória após autenticação local. Operações de escrita serializam o SQLite e solicitam ao `SecurityManager` a cifragem e persistência do cofre.

### Proteção criptográfica

O `SecurityManager` deriva uma chave com PBKDF2-HMAC-SHA256, salt aleatório e 480.000 iterações. A cifragem utiliza Fernet, baseado em AES-128-CBC com autenticação HMAC-SHA256. Não se trata de AES-256.

O armazenamento em memória reduz a necessidade de um banco descriptografado persistente em disco no fluxo normal, mas não elimina riscos de paginação, dumps de memória, métodos legados que materializam cópias em disco ou backups/snapshots do sistema. A rotina de sobrescrita de arquivos residuais é uma medida de melhor esforço, não garantia de apagamento forense.

Para detalhes, consulte [Segurança e Proteção de Dados](./seguranca_documentacao.md).
