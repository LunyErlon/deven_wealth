# Documentação: db_manager.py

## Propósito

A classe `DBManager` é a camada de acesso a dados do Deven Wealth. No fluxo normal do aplicativo, mantém uma conexão SQLite em memória e solicita a persistência criptografada do banco serializado após operações de escrita.

## Componentes e métodos

### `SafeConnection`

- Subclasse de `sqlite3.Connection` que intercepta chamadas a `.close()`.
- Evita que código legado ou bibliotecas de terceiros encerrem acidentalmente a conexão compartilhada.
- O encerramento definitivo é feito por `close_definitivo()`.

### `carregar_bytes()`, `restaurar_snapshot()` e `exportar_bytes()`

- `carregar_bytes(dados, marcar_pendente=True)`: restaura o conteúdo serializado do SQLite em memória por meio de `deserialize()`. Na abertura inicial do cofre já existente, usa `marcar_pendente=False` para evitar gravações desnecessárias no startup.
- `validar_snapshot_sqlite(dados)` e `restaurar_snapshot(dados, persistir=True)`: validam o binário SQLite em uma conexão isolada (`PRAGMA quick_check`) antes de substituir o banco em RAM; se o arquivo for inválido ou a persistência falhar, executam rollback automático preservando o estado anterior intacto.
- `exportar_bytes()`: serializa o estado atual da conexão em memória para bytes.

### Persistência e falhas

- `definir_callback_persistir()` registra a função responsável por cifrar e gravar os bytes.
- `persistir()` serializa o banco e chama o callback.
- No fluxo principal, o callback utiliza `SecurityManager.criptografar_bytes()`, que grava em arquivo temporário e substitui o cofre com `os.replace()`.

O callback pode retornar `None` (quando não retorna valor explicitamente) ou `True` para indicar sucesso. Retorno `False` ou exceção indicam falha.

Quando ocorre uma falha:

1. `DBManager` mantém `persistencia_pendente = True`.
2. A causa original fica disponível em `ultimo_erro_persistencia`.
3. O método levanta `ErroPersistencia`, sem marcar a alteração como salva.
4. A conexão SQLite permanece aberta.
5. Uma chamada posterior a `persistir()` tenta gravar novamente o snapshot atual.

O callback não pode ser removido enquanto houver alterações pendentes. Isso impede que uma falha seja convertida silenciosamente em um estado aparentemente salvo.

O método `fechar()` tenta persistir antes de fechar a conexão. Se a gravação falhar, propaga `ErroPersistencia` e mantém a conexão aberta para nova tentativa.

Na interface principal, `closeEvent()` exibe um aviso e impede o fechamento da janela quando a gravação final falha. O aplicativo também possui tratamento global para apresentar falhas de persistência que escapem de outras ações.

### Consultas e alterações

- `executar_query(query, parametros=(), persistir=True)`: executa uma instrução e solicita persistência para comandos de alteração reconhecidos.
- `executar_query_lote()`: utiliza `executemany()`, confirma a transação e solicita uma única persistência após o lote.
- `buscar_dados()`: executa consultas e retorna os registros como uma lista de dicionários. Uma consulta válida sem correspondências retorna `[]`; uma consulta rejeitada pelo SQLite levanta `ErroConsulta`, preservando a exceção original como causa.

### Tratamento de erros de consulta

Uma consulta SQL inválida não deve ser interpretada como uma consulta sem resultados. `buscar_dados()` propaga `ErroConsulta` quando o SQLite rejeita a instrução; uma consulta válida que retorna zero linhas continua retornando uma lista vazia. O tratamento global da interface apresenta uma mensagem específica para esse erro. Rotinas em segundo plano devem tratar `ErroConsulta` explicitamente.

## Interligação

- Instanciado em `main.py` com callback de persistência fornecido pelo `SecurityManager`.
- Compartilhado com os módulos de resumo, carteira, análise, finanças, rendimentos e configuração.

## Limites e cuidados

O uso de SQLite em memória no fluxo normal não significa ausência absoluta de dados em disco: o sistema operacional pode utilizar swap, dumps, snapshots e backups. Além disso, o repositório mantém métodos legados no `SecurityManager` que podem materializar o banco descriptografado em disco. Esses métodos devem ser evitados em novos fluxos.

A gravação em arquivo temporário seguida de `os.replace()` reduz o risco de deixar o cofre parcialmente gravado, mas não representa garantia contra todas as falhas de hardware, sistema de arquivos ou energia. A rotina de sobrescrita de arquivos residuais também é best-effort e não garante apagamento físico em SSDs ou sistemas com snapshots.
