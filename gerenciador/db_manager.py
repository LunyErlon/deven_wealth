import sqlite3
import threading


class ErroPersistencia(RuntimeError):
    """Indica que uma alteração em memória não foi gravada no cofre persistente."""


class ErroConsulta(RuntimeError):
    """Indica que uma consulta SQL falhou, em vez de retornar zero registros."""


class SafeConnection(sqlite3.Connection):
    """
    Subclasse de sqlite3.Connection que protege o banco de dados em memória.
    Impede que chamadas acidentais a .close() fechem e destruam a base em RAM.
    """

    def close(self):
        # Operação no-op intencional para manter o banco vivo em memória.
        pass

    def close_definitivo(self):
        """Fecha fisicamente a conexão com a memória RAM."""
        super().close()


class DBManager:
    """
    Gerenciador SQLite em memória com persistência criptografada por callback.

    Falhas na persistência são propagadas como ErroPersistencia. O banco continua
    aberto e sinaliza que há alterações pendentes, permitindo uma nova tentativa.
    """

    _COMANDOS_QUE_ALTERAM_DADOS = {
        "INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER"
    }

    def __init__(self, db_name=":memory:", fn_persistir=None):
        self.db_name = db_name
        self._lock = threading.RLock()
        self.fn_persistir = fn_persistir
        self.persistencia_pendente = False
        self.ultimo_erro_persistencia = None
        self._fechado = False

        self.conexao_memoria = sqlite3.connect(
            ":memory:",
            check_same_thread=False,
            factory=SafeConnection,
        )
        self.conexao_memoria.row_factory = sqlite3.Row
        with self._lock:
            self.conexao_memoria.execute("PRAGMA foreign_keys = ON;")

    def _marcar_alteracao_pendente(self):
        if self.fn_persistir is not None:
            self.persistencia_pendente = True

    def carregar_bytes(self, dados: bytes, marcar_pendente: bool = True):
        """Carrega bytes descriptografados diretamente para a RAM."""
        if not dados:
            return
        with self._lock:
            self.conexao_memoria.deserialize(dados)
            if marcar_pendente:
                self._marcar_alteracao_pendente()

    @staticmethod
    def validar_snapshot_sqlite(dados: bytes) -> bool:
        """Valida em memória isolada se os bytes representam um banco SQLite íntegro."""
        if not dados or not dados.startswith(b"SQLite format 3\x00"):
            return False
        conexao_teste = sqlite3.connect(":memory:")
        try:
            conexao_teste.deserialize(dados)
            resultado = conexao_teste.execute("PRAGMA quick_check").fetchone()
            return bool(resultado and resultado[0] == "ok")
        except sqlite3.Error:
            return False
        finally:
            conexao_teste.close()

    def restaurar_snapshot(self, dados: bytes, persistir: bool = True):
        """
        Valida e restaura um snapshot SQLite em memória de forma segura.

        Se os bytes forem inválidos ou se a persistência falhar, o banco anterior
        em memória é preservado intacto (rollback automático).
        """
        if not self.validar_snapshot_sqlite(dados):
            raise ValueError("Os dados fornecidos não representam um banco SQLite válido.")

        with self._lock:
            if self._fechado:
                raise RuntimeError("Não é possível restaurar um banco já fechado.")

            snapshot_anterior = self.conexao_memoria.serialize()
            pendencia_anterior = self.persistencia_pendente
            erro_anterior = self.ultimo_erro_persistencia

            try:
                self.conexao_memoria.deserialize(dados)
                self._marcar_alteracao_pendente()
                if persistir:
                    self.persistir()
            except Exception:
                self.conexao_memoria.deserialize(snapshot_anterior)
                self.persistencia_pendente = pendencia_anterior
                self.ultimo_erro_persistencia = erro_anterior
                raise

    def confirmar_persistencia_externa(self):
        """
        Sincroniza o estado após uma gravação externa confirmada do snapshot atual
        (por exemplo, durante a rotação da senha-mestra).
        """
        with self._lock:
            self.persistencia_pendente = False
            self.ultimo_erro_persistencia = None

    def exportar_bytes(self) -> bytes:
        """Serializa o estado atual do banco em memória para bytes brutos."""
        with self._lock:
            return self.conexao_memoria.serialize()

    def definir_callback_persistir(self, fn_persistir):
        """Define a função que recebe os bytes serializados para gravação."""
        with self._lock:
            if fn_persistir is None and self.persistencia_pendente:
                raise ErroPersistencia(
                    "Não é possível remover o callback enquanto há alterações pendentes."
                )
            self.fn_persistir = fn_persistir
            if fn_persistir is not None:
                self._marcar_alteracao_pendente()

    def persistir(self):
        """
        Persiste o snapshot atual.

        Um callback pode retornar None (sem retorno explícito) ou True em caso
        de sucesso. Retorno False e exceções indicam falha e são propagados.
        """
        with self._lock:
            if self._fechado:
                raise RuntimeError("Não é possível persistir um banco já fechado.")
            if self.fn_persistir is None:
                # Instâncias sem callback são válidas quando não há escrita pendente.
                if self.persistencia_pendente:
                    erro = RuntimeError("Callback de persistência não definido.")
                    self.ultimo_erro_persistencia = erro
                    raise ErroPersistencia(
                        "Há alterações pendentes, mas nenhum callback de persistência está definido."
                    ) from erro
                self.ultimo_erro_persistencia = None
                return True

            try:
                dados = self.conexao_memoria.serialize()
                resultado = self.fn_persistir(dados)
                if resultado is False:
                    raise RuntimeError("O callback de persistência retornou False.")
            except Exception as erro:
                self.persistencia_pendente = True
                self.ultimo_erro_persistencia = erro
                raise ErroPersistencia(
                    "Não foi possível gravar o banco de dados criptografado. "
                    "As alterações continuam apenas na memória."
                ) from erro

            self.persistencia_pendente = False
            self.ultimo_erro_persistencia = None
            return True

    def conectar(self):
        """Retorna a conexão ativa em memória."""
        if self._fechado:
            raise RuntimeError("O banco de dados já foi fechado.")
        return self.conexao_memoria

    def executar_query(self, query, parametros=(), persistir=True):
        """Executa uma instrução SQL e retorna o ID do último registro inserido."""
        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.execute(query, parametros)
                self.conexao_memoria.commit()
                lastrowid = cursor.lastrowid

                comando = query.strip().split()[0].upper() if query.strip() else ""
                if comando in self._COMANDOS_QUE_ALTERAM_DADOS:
                    self._marcar_alteracao_pendente()
                    if persistir:
                        self.persistir()

                return lastrowid
            except sqlite3.Error as erro:
                print(f"Erro ao executar query: {erro}")
                self.conexao_memoria.rollback()
                raise

    def executar_query_lote(self, query, lista_parametros, persistir=True):
        """Executa inserções ou atualizações em lote em uma única transação."""
        if not lista_parametros:
            return 0

        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.executemany(query, lista_parametros)
                self.conexao_memoria.commit()
                rowcount = cursor.rowcount

                self._marcar_alteracao_pendente()
                if persistir:
                    self.persistir()

                return rowcount
            except sqlite3.Error as erro:
                print(f"Erro ao executar query em lote: {erro}")
                self.conexao_memoria.rollback()
                raise

    def buscar_dados(self, query, parametros=()):
        """
        Executa uma consulta e retorna os resultados como lista de dicionários.

        Uma consulta válida sem correspondências retorna []. Erros SQL são
        propagados como ErroConsulta para não serem confundidos com ausência
        de registros.
        """
        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.execute(query, parametros)
                linhas = cursor.fetchall()
                return [dict(linha) for linha in linhas]
            except sqlite3.Error as erro:
                raise ErroConsulta(
                    f"Falha ao consultar o banco de dados: {erro}"
                ) from erro

    def fechar(self):
        """
        Tenta persistir antes de fechar.

        Se a gravação falhar, ErroPersistencia é propagado e a conexão permanece
        aberta para que o usuário possa corrigir o problema e tentar novamente.
        """
        with self._lock:
            if self._fechado:
                return True
            self.persistir()
            self.conexao_memoria.close_definitivo()
            self._fechado = True
            return True
