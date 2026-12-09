# Deven Wealth

**Aplicação desktop para gestão de finanças pessoais e carteira de investimentos — Python, PyQt6 e SQLite.**

O Deven Wealth reúne controle de despesas e receitas, acompanhamento de carteira, análise de ativos e histórico de rendimentos em uma aplicação desktop com abordagem **offline-first**. O projeto também explora uma etapa de revisão manual para importações financeiras e armazenamento local protegido por criptografia.

📄 **[Estudo de caso técnico](https://github.com/LunyErlon/LunyErlon/blob/main/case-studies/deven-wealth.md)** · 👨‍💻 **[Perfil do autor](https://github.com/LunyErlon)**

---

## Funcionalidades

### Finanças pessoais
- Dashboard consolidado de patrimônio, receitas, despesas e saldo.
- Importação de extratos e faturas nos formatos CSV e OFX.
- Triagem de transações importadas antes de consolidar os lançamentos.
- Categorização individual ou em lote.
- Orçamento baseado na regra 50/30/20, com metas personalizáveis.
- Gerenciamento de despesas recorrentes.

### Carteira de investimentos
- Organização de ativos por classe, incluindo ações, FIIs, moedas, criptomoedas e renda fixa.
- Registro de operações e acompanhamento de quantidade e preço médio.
- Metas de alocação por classe de ativos.
- Consulta de dados de mercado através de provedores externos.

### Rendimentos e relatórios
- Histórico de dividendos e outros proventos.
- Consulta de rendimentos com Brapi e fallback por yfinance em determinados cenários.
- Atualizações auxiliares em segundo plano utilizando QThread.
- Exportação para Excel.
- Relatório auxiliar para organizar informações relacionadas ao IRPF.

O relatório de IRPF é uma ferramenta de organização de dados e não substitui a conferência das regras, informes e orientações oficiais aplicáveis a cada contribuinte.

---

## Destaques técnicos

### Arquitetura desktop modular
A interface é construída com PyQt6 e organizada em módulos funcionais para resumo, carteira, análise, finanças, rendimentos e configurações.

### Persistência SQLite em memória
O `DBManager` utiliza uma conexão SQLite criada com `:memory:`. No fluxo normal de abertura do cofre, os bytes descriptografados são carregados na memória com a API de serialização do SQLite. Operações de escrita são centralizadas e podem utilizar `executemany` para processamento em lote.

### Cofre local criptografado
O `SecurityManager` deriva uma chave a partir da senha-mestra usando **PBKDF2-HMAC-SHA256**, salt aleatório de 16 bytes e 480.000 iterações. A cifra é aplicada por **Fernet**, que utiliza **AES-128-CBC com autenticação HMAC-SHA256** — não AES-256.

O fluxo normal serializa o banco em memória e grava os bytes cifrados em um arquivo local. A gravação utiliza arquivo temporário, `fsync` e substituição com `os.replace`.

> **Limites de segurança:** o projeto não passou por auditoria independente. Os dados em memória continuam sujeitos aos riscos do sistema operacional e do dispositivo durante a execução. O código mantém métodos legados de compatibilidade que podem gravar uma cópia SQLite descriptografada em disco; esses métodos não fazem parte do fluxo normal de login e devem ser evitados. A rotina de sobrescrita de arquivos residuais é uma medida de melhor esforço e não garante apagamento forense em SSDs, sistemas com snapshots ou dispositivos com wear leveling.

### Integrações externas
O aplicativo pode consultar Brapi e yfinance para obter dados de mercado e verifica releases do GitHub para avisar sobre atualizações. Portanto, a proposta é offline-first para armazenamento e uso diário, mas algumas funcionalidades dependem de conexão com a internet.

**Nota sobre o token da Brapi:** na implementação atual, algumas chamadas enviam o token como parâmetro de URL. URLs podem ser registradas por proxies, ferramentas de diagnóstico ou logs de rede. Evite compartilhar registros contendo URLs completas e considere migrar para um mecanismo de autenticação por cabeçalho se suportado pelo provedor.

---

## Tecnologias

- **Python 3.12+**
- **PyQt6** e QtAwesome — interface desktop
- **SQLite3** — persistência local
- **cryptography** — PBKDF2-HMAC e Fernet
- **Pandas** e **OfxParse** — importação e tratamento de dados
- **OpenPyXL** — exportação de planilhas
- **Matplotlib** — gráficos
- **Requests**, **Brapi** e **yfinance** — integrações de mercado
- **QThread** — tarefas em segundo plano

---

## Como executar a partir do código-fonte

Requisitos: Python 3.12 ou superior e ambiente desktop compatível com PyQt6.

### 1. Clonar o repositório

```bash
git clone https://github.com/LunyErlon/deven_wealth.git
cd deven_wealth
```

### 2. Criar e ativar um ambiente virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependências

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Executar

```bash
python gerenciador/main.py
```

No primeiro uso, a aplicação solicita nome, senha-mestra e token da Brapi para validar o acesso ao serviço de cotações. O token é armazenado nas configurações locais do aplicativo, dentro do banco protegido.

---

## Compilação

O repositório inclui scripts auxiliares de compilação com PyInstaller:

- Windows: `compilar.ps1` ou `compilar.bat`
- Linux: `compilar_linux.sh`
- macOS: `compilar_mac.sh`

Execute o script na plataforma-alvo e valide o artefato gerado nesse sistema. Os scripts são auxiliares de build; não representam certificação, assinatura ou homologação dos binários.

---

## Estrutura do projeto

```text
deven_wealth/
├── docs/                    # Documentação dos módulos e decisões técnicas
├── gerenciador/
│   ├── assets/              # Recursos visuais
│   ├── componentes.py       # Componentes reutilizáveis da interface
│   ├── db_manager.py        # Acesso e persistência SQLite
│   ├── main.py              # Inicialização e orquestração da aplicação
│   ├── market_api.py        # Integrações com provedores de mercado
│   ├── pagina_*.py          # Módulos funcionais da interface
│   ├── security_manager.py  # Cofre criptografado
│   └── update_checker.py    # Verificação de atualizações
├── compilar.ps1
├── compilar_linux.sh
├── compilar_mac.sh
├── requirements.txt
└── README.md
```

## Estado do projeto e validação

O código-fonte e a documentação estão disponíveis publicamente. Este README descreve as funcionalidades identificadas no repositório; não declara que todos os fluxos tenham sido testados em todas as plataformas ou cenários. No momento desta revisão, não identifiquei uma suíte de testes automatizados no repositório.

Contribuições, relatos de bugs e sugestões são bem-vindos por meio das ferramentas do GitHub.

---

**Desenvolvido por Luny Erlon · Ecossistema Deven**

[GitHub](https://github.com/LunyErlon) · [LinkedIn](https://www.linkedin.com/in/lunyerlon-dev/)
