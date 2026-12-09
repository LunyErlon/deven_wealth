# Documentação: db_manager.py

## Propósito

A classe `DBManager` é a camada de persistência e acesso a dados do Deven Wealth. No fluxo normal do aplicativo, mantém uma conexão SQLite em memória e solicita a persistência cifrada do banco serializado após operações de escrita.

---

## Como funciona

O `DBManager` encapsula o driver `sqlite3` com serialização e desserialização (`serialize` / `deserialize`), padronização dos resultados de consultas e coordenação de acesso com `threading.RLock`.

### Principais componentes e métodos

#### 1. `SafeConnection`

- Subclasse de `sqlite3.Connection) que intercepta chamadas a `.close()`.
- Evita que chamadas de código legado ou bibliotecas de terceiros encerrem acidentalmente a conexão compartilhada.
- O encerramento definitivo é feito explicitamente por `close_definitivo()`.

#### 2. `carregar_bytes()` e `exportar_bytes()`

- **`carregar_bytes(dados)`:** restaura o conteúdo serializado do SQLite em memória por meio de `deserialize()`.
- **`exportar_bytes()`:** serializa o estado atual da conexão em memória para bytes.

#### 3. Persistência

- `definir_callback_persistir()` registra a função responsável por cifrar e gravar os bytes.
- `persistir()` serializa a base e chama o callback de persistência.
- No fluxo principal, o callback utiliza o `SecurityManager` e grava o cofre cifrado por meio de arquivo temporário e substituição com `os.replace`.

A operação reduz o risco de deixar um cofre parcialmente gravado, mas não equivale a uma garantia contra todas as falhas de hardware, sistema de arquivos ou energia. O método atual também registra exceções de persistência no log/saída padrão, sem propagá-las ao chamador; isso deve ser considerado em melhorias futuras.

#### 4. `executar_query(query, parametros=(), persistir=True)`

- Executa comandos de leitura ou alteração usando parâmetros fornecidos pelo chamador.
- Confirma a transação e, para comandos de alteração reconhecidos, solicita a persistência do banco.
- Em erros SQLite, executa rollback e propaga a exceção.

A parametrização deve ser usada para valores da consulta. Para nomes dinâmicos de tabelas ou colunas, é necessária validação explícita.

#### 5. `executar_query_lote()`

- Utiliza `cursor.executemany()` para executar um conjunto de operações.
- Confirma a transação e solicita uma única persistência após o lote.
- É utilizado por fluxos de importação e registros em lote.

#### 6. `buscar_dados()`

- Executa consultas SELECT.
- Retorna os registros como uma lista de dicionários.
- Consultas de leitura não disparam persistência.

---

## Interligação

- Instanciado em `main.py` com callback de persistência fornecido pelo `SecurityManager`.
- Compartilhado com os módulos de resumo, carteira, análise, finanças, rendimentos e configuração.

## Limites e cuidados

O uso de SQLite em memória no fluxo normal não significa ausência absoluta de dados em disco: o sistema operacional pode utilizar swap, dumps, snapshots e backups. Além disso, o repositório mantém métodos legados no `SecurityManager` que podem materializar o banco descriptografado em disco. Esses métodos devem ser evitados em novos fluxos.

A rotina de sobrescrita de arquivos residuais é best-effort e não garante apagamento físico em SSDs ou sistemas com snapshots.
