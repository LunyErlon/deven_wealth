import sqlite3
import threading

class SafeConnection(sqlite3.Connection):
    """
    Subclasse de sqlite3.Connection que protege o banco de dados em memória.
    Impede que chamadas acidentais a `.close()` (como em pandas.read_sql_query
    ou blocos try/finally de consultas legadas) fechem e destruam a base em RAM.
    """
    def close(self):
        # Operação no-op intencional para manter o banco vivo em memória
        pass

    def close_definitivo(self):
        """Fecha fisicamente a conexão com a memória RAM."""
        super().close()

class DBManager:
    """
    Gerenciador de Banco de Dados 100% In-Memory (Zero Disk Footprint).
    Mantém o SQLite exclusivamente na memória RAM e realiza salvamento
    atômico criptografado automático no cofre sempre que ocorrem alterações.
    """
    def __init__(self, db_name=":memory:", fn_persistir=None):
        self.db_name = db_name
        self._lock = threading.RLock()
        self.fn_persistir = fn_persistir
        
        self.conexao_memoria = sqlite3.connect(
            ":memory:",
            check_same_thread=False,
            factory=SafeConnection
        )
        self.conexao_memoria.row_factory = sqlite3.Row
        with self._lock:
            self.conexao_memoria.execute("PRAGMA foreign_keys = ON;")

    def carregar_bytes(self, dados: bytes):
        """Carrega bytes descompactados/descriptografados diretamente para a RAM."""
        if not dados or len(dados) == 0:
            return
        with self._lock:
            self.conexao_memoria.deserialize(dados)

    def exportar_bytes(self) -> bytes:
        """Serializa o estado atual do banco em memória para bytes brutos."""
        with self._lock:
            return self.conexao_memoria.serialize()

    def definir_callback_persistir(self, fn_persistir):
        """Define a função que receberá os bytes serializados para criptografia em disco."""
        self.fn_persistir = fn_persistir

    def persistir(self):
        """Dispara a persistência atômica criptografada dos dados da memória."""
        if not self.fn_persistir:
            return
        with self._lock:
            try:
                dados = self.conexao_memoria.serialize()
                self.fn_persistir(dados)
            except Exception as e:
                print(f"Erro ao persistir cofre criptografado: {e}")

    def conectar(self):
        """
        Retorna a conexão ativa em memória com SafeConnection.
        Qualquer chamada a conexao.close() subsequente será segura e não fechará a RAM.
        """
        return self.conexao_memoria

    def executar_query(self, query, parametros=(), persistir=True):
        """Uso: INSERT, UPDATE, DELETE, DDL. Retorna o ID do último registro inserido."""
        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.execute(query, parametros)
                self.conexao_memoria.commit()
                lastrowid = cursor.lastrowid
                
                # Se for uma operação de modificação estrutural ou de dados, persiste
                cmd = query.strip().split()[0].upper() if query.strip() else ""
                if persistir and cmd in ("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER"):
                    self.persistir()
                    
                return lastrowid
            except sqlite3.Error as e:
                print(f"Erro ao executar query: {e}")
                self.conexao_memoria.rollback()
                raise e

    def executar_query_lote(self, query, lista_parametros, persistir=True):
        """Uso: Inserções ou atualizações em lote (Batch). Usa executemany em uma única transação rápida."""
        if not lista_parametros:
            return 0
        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.executemany(query, lista_parametros)
                self.conexao_memoria.commit()
                rowcount = cursor.rowcount
                if persistir:
                    self.persistir()
                return rowcount
            except sqlite3.Error as e:
                print(f"Erro ao executar query em lote: {e}")
                self.conexao_memoria.rollback()
                raise e

    def buscar_dados(self, query, parametros=()):
        """Uso: SELECT. Retorna uma lista de dicionários com os resultados (opera 100% na RAM)."""
        with self._lock:
            try:
                cursor = self.conexao_memoria.cursor()
                cursor.execute(query, parametros)
                linhas = cursor.fetchall()
                return [dict(linha) for linha in linhas]
            except sqlite3.Error as e:
                print(f"Erro ao buscar dados: {e}")
                return []

    def fechar(self):
        """Persiste os dados pendentes e finaliza a conexão em memória."""
        with self._lock:
            self.persistir()
            self.conexao_memoria.close_definitivo()
