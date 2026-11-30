# Documentação: db_manager.py

## Propósito
A classe `DBManager` é a camada de persistência e acesso a dados (DAO/Repository) do Deven Wealth. Ela opera em arquitetura **100% In-Memory (Zero Disk Footprint)**, mantendo a base de dados SQLite exclusivamente na memória RAM volátil e disparando a persistência atômica criptografada automática no cofre (`deven_wealth.db.enc`) a cada transação de escrita.

---

## Como Funciona

O `DBManager` encapsula o driver `sqlite3` nativo do Python com recursos avançados de serialização em memória (`serialize`/`deserialize`), padronização no retorno das consultas e tratamento seguro de concorrência com travas (`threading.RLock`).

### Principais Componentes e Métodos

#### 1. `SafeConnection` (Proteção da Memória)
- Subclasse de `sqlite3.Connection` que intercepta o método `close()`.
- Impede que chamadas de leitura de bibliotecas terceiras (como `pandas.read_sql_query`) ou blocos legados `try ... finally: conexao.close()` encerrem acidentalmente o banco ativo na memória RAM.
- O fechamento físico da memória só ocorre explicitamente no término da aplicação via `close_definitivo()`.

#### 2. `carregar_bytes(dados: bytes)` e `exportar_bytes() -> bytes`
- **`carregar_bytes`**: Utiliza `conexao.deserialize(dados)` para reconstruir a estrutura completa do banco de dados na memória RAM a partir dos bytes decifrados pelo `SecurityManager`, sem tocar no disco físico.
- **`exportar_bytes`**: Utiliza `conexao.serialize()` para extrair o binário integral do SQLite diretamente da RAM para criptografia.

#### 3. `definir_callback_persistir(fn_persistir)` e `persistir()`
- Permite registrar a função de salvamento do `SecurityManager`.
- Executa a persistência de forma atômica no arquivo temporário `.enc.tmp` e substituição atômica via `os.replace`.

#### 4. `executar_query(query, parametros=(), persistir=True)`
- Utilizado para operações pontuais (`INSERT`, `UPDATE`, `DELETE`, `REPLACE`, `DDL`).
- Executa a instrução parametrizada protegida contra SQL Injection sob `threading.RLock`.
- Em caso de sucesso, efetua o `conexao.commit()`, dispara automaticamente o salvamento criptografado (`self.persistir()`) e retorna o `cursor.lastrowid`.
- Em caso de erro, executa `conexao.rollback()`.

#### 5. `executar_query_lote(query, lista_parametros, persistir=True)`
- **Operações em Lote de Alta Performance (Batch)**:
  - Projetado para persistir dezenas ou centenas de registros em milissegundos usando `cursor.executemany(query, lista_parametros)`.
  - Executa todas as inserções sob **uma única transação atômica** (`BEGIN TRANSACTION ... COMMIT`).
  - Ao final do lote, dispara uma única persistência criptografada, otimizando o I/O do disco.
  - Utilizado em massa em:
    - **O Purgatório de Transações** (`DialogPurgatorioTransacoes`): faturas bancárias e extratos OFX/CSV.
    - **Assistente de Início** (`DialogBoasVindasRecorrentes`): contas fixas recorrentes.
    - **Radar de Dividendos** (`DialogRadarDividendos`): proventos automáticos detectados.

#### 6. `buscar_dados(query, parametros=())`
- Utilizado para consultas de leitura (`SELECT`).
- Executa com velocidade extrema diretamente na memória RAM, retornando dicionários Python padronizados (`[dict(linha) for linha in linhas]`).
- Consultas de leitura não acionam gravações em disco.

---

## Interligação
- **Instanciado em**: `main.py` com callback atômico do `SecurityManager`.
- **Injetado em**: Todas as páginas da aplicação (`PaginaResumo`, `PaginaCarteira`, `PaginaAnalise`, `PaginaFinancas`, `PaginaRendimentos`, `PaginaConfig`).
- **Segurança Forense**: O banco descriptografado **nunca** é gravado no disco, eliminando qualquer risco de extração em quedas de energia, congelamentos ou recuperação de dados em SSDs.
