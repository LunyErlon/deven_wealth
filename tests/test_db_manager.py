import sqlite3

import pytest

from gerenciador.db_manager import DBManager, ErroPersistencia, ErroConsulta
from gerenciador.security_manager import SecurityManager


@pytest.fixture
def db():
    manager = DBManager()
    yield manager
    manager.fechar()


def test_executar_query_e_buscar_dados(db):
    db.executar_query(
        "CREATE TABLE pessoas (id INTEGER PRIMARY KEY, nome TEXT NOT NULL)",
        persistir=False,
    )

    novo_id = db.executar_query(
        "INSERT INTO pessoas (nome) VALUES (?)",
        ("Erlon",),
        persistir=False,
    )

    assert novo_id == 1
    assert db.buscar_dados("SELECT id, nome FROM pessoas") == [
        {"id": 1, "nome": "Erlon"}
    ]


def test_executar_query_lote_retorna_quantidade_de_linhas(db):
    db.executar_query(
        "CREATE TABLE lancamentos (descricao TEXT NOT NULL)",
        persistir=False,
    )

    inseridos = db.executar_query_lote(
        "INSERT INTO lancamentos (descricao) VALUES (?)",
        [("Salário",), ("Aluguel",)],
        persistir=False,
    )

    assert inseridos == 2
    assert db.buscar_dados(
        "SELECT descricao FROM lancamentos ORDER BY rowid"
    ) == [{"descricao": "Salário"}, {"descricao": "Aluguel"}]


def test_lote_vazio_nao_executa_consulta(db):
    assert db.executar_query_lote(
        "INSERT INTO tabela_inexistente (valor) VALUES (?)",
        [],
    ) == 0


def test_callback_recebe_snapshot_apos_alteracoes(db=None):
    snapshots = []
    manager = DBManager(fn_persistir=snapshots.append)
    try:
        manager.executar_query(
            "CREATE TABLE itens (nome TEXT NOT NULL)"
        )
        manager.executar_query(
            "INSERT INTO itens (nome) VALUES (?)",
            ("Reserva",),
        )

        assert len(snapshots) == 2
        assert all(isinstance(snapshot, bytes) and snapshot for snapshot in snapshots)
    finally:
        manager.fechar()


def test_snapshot_pode_ser_carregado_em_outra_instancia(db):
    db.executar_query(
        "CREATE TABLE contas (nome TEXT NOT NULL)",
        persistir=False,
    )
    db.executar_query(
        "INSERT INTO contas (nome) VALUES (?)",
        ("Conta principal",),
        persistir=False,
    )
    snapshot = db.exportar_bytes()

    outra_instancia = DBManager()
    try:
        outra_instancia.carregar_bytes(snapshot)
        assert outra_instancia.buscar_dados(
            "SELECT nome FROM contas"
        ) == [{"nome": "Conta principal"}]
    finally:
        outra_instancia.fechar()


def test_foreign_keys_sao_habilitadas(db):
    db.executar_query(
        "CREATE TABLE pais (id INTEGER PRIMARY KEY)",
        persistir=False,
    )
    db.executar_query(
        "CREATE TABLE filhos (pais_id INTEGER REFERENCES pais(id))",
        persistir=False,
    )

    with pytest.raises(sqlite3.IntegrityError):
        db.executar_query(
            "INSERT INTO filhos (pais_id) VALUES (?)",
            (999,),
            persistir=False,
        )


def test_close_da_conexao_nao_fecha_banco_em_memoria(db):
    conexao = db.conectar()
    conexao.close()

    assert db.buscar_dados("SELECT 1 AS ativo") == [{"ativo": 1}]


def test_falha_de_persistencia_e_sinalizada_e_pode_ser_retentada():
    def callback_com_falha(_dados):
        raise OSError("disco indisponível")

    manager = DBManager(fn_persistir=callback_com_falha)
    try:
        manager.executar_query(
            "CREATE TABLE registros (valor TEXT NOT NULL)",
            persistir=False,
        )

        with pytest.raises(ErroPersistencia):
            manager.executar_query(
                "INSERT INTO registros (valor) VALUES (?)",
                ("mantido em RAM",),
            )

        assert manager.persistencia_pendente is True
        assert manager.buscar_dados("SELECT valor FROM registros") == [
            {"valor": "mantido em RAM"}
        ]

        manager.definir_callback_persistir(lambda _dados: True)
        assert manager.persistir() is True
        assert manager.persistencia_pendente is False
        assert manager.ultimo_erro_persistencia is None
    finally:
        manager.fechar()


def test_callback_que_retorna_false_e_tratado_como_falha():
    manager = DBManager(fn_persistir=lambda _dados: False)
    try:
        manager.executar_query(
            "CREATE TABLE registros (valor TEXT NOT NULL)",
            persistir=False,
        )

        with pytest.raises(ErroPersistencia):
            manager.executar_query(
                "INSERT INTO registros (valor) VALUES (?)",
                ("não confirmado",),
            )

        assert manager.persistencia_pendente is True
    finally:
        manager.definir_callback_persistir(lambda _dados: True)
        manager.fechar()


def test_fechar_nao_descarta_conexao_se_a_persistencia_falhar():
    manager = DBManager(
        fn_persistir=lambda _dados: (_ for _ in ()).throw(OSError("falha simulada"))
    )
    manager.executar_query(
        "CREATE TABLE registros (valor TEXT NOT NULL)",
        persistir=False,
    )

    with pytest.raises(ErroPersistencia):
        manager.fechar()

    assert manager.buscar_dados("SELECT 1 AS ativo") == [{"ativo": 1}]
    assert manager.persistencia_pendente is True

    manager.definir_callback_persistir(lambda _dados: True)
    assert manager.fechar() is True
    assert manager.fechar() is True


def test_alteracao_com_persistir_false_fica_pendente_ate_retentativa():
    snapshots = []
    manager = DBManager(fn_persistir=snapshots.append)
    try:
        manager.executar_query(
            "CREATE TABLE registros (valor TEXT NOT NULL)",
            persistir=False,
        )
        manager.executar_query(
            "INSERT INTO registros (valor) VALUES (?)",
            ("pendente",),
            persistir=False,
        )

        assert manager.persistencia_pendente is True
        assert snapshots == []

        manager.persistir()

        assert manager.persistencia_pendente is False
        assert len(snapshots) == 1
    finally:
        manager.fechar()



def test_persistencia_integrada_com_cofre_criptografado(tmp_path):
    caminho_cofre = tmp_path / "deven_wealth.db.enc"
    senha = "SenhaIntegra123!"

    manager = DBManager(
        fn_persistir=lambda dados: SecurityManager.criptografar_bytes(
            dados,
            senha,
            str(caminho_cofre),
        )
    )
    manager.executar_query(
        "CREATE TABLE lancamentos (descricao TEXT NOT NULL)"
    )
    manager.executar_query(
        "INSERT INTO lancamentos (descricao) VALUES (?)",
        ("registro protegido",),
    )
    manager.fechar()

    assert caminho_cofre.exists()
    bytes_restaurados = SecurityManager.descriptografar_em_memoria(
        senha,
        str(caminho_cofre),
    )
    assert bytes_restaurados

    banco_restaurado = DBManager()
    try:
        banco_restaurado.carregar_bytes(bytes_restaurados)
        assert banco_restaurado.buscar_dados(
            "SELECT descricao FROM lancamentos"
        ) == [{"descricao": "registro protegido"}]
    finally:
        banco_restaurado.fechar()



def test_nao_permite_remover_callback_com_alteracoes_pendentes():
    manager = DBManager(fn_persistir=lambda _dados: True)
    try:
        manager.executar_query(
            "CREATE TABLE registros (valor TEXT NOT NULL)",
            persistir=False,
        )
        assert manager.persistencia_pendente is True

        with pytest.raises(ErroPersistencia):
            manager.definir_callback_persistir(None)

        assert manager.persistencia_pendente is True
        assert manager.persistir() is True
        assert manager.persistencia_pendente is False
    finally:
        manager.fechar()



def test_buscar_dados_retorna_lista_vazia_quando_nao_ha_registros(db):
    db.executar_query(
        "CREATE TABLE pessoas (nome TEXT NOT NULL)",
        persistir=False,
    )

    assert db.buscar_dados("SELECT nome FROM pessoas") == []


def test_buscar_dados_propaga_erro_de_tabela_inexistente(db):
    with pytest.raises(ErroConsulta) as exc_info:
        db.buscar_dados("SELECT * FROM tabela_que_nao_existe")

    assert isinstance(exc_info.value.__cause__, sqlite3.OperationalError)
    assert "no such table" in str(exc_info.value).lower()
    assert db.buscar_dados("SELECT 1 AS banco_ativo") == [{"banco_ativo": 1}]


def test_buscar_dados_propaga_erro_de_sintaxe_sql(db):
    with pytest.raises(ErroConsulta) as exc_info:
        db.buscar_dados("SELEC nome FROM pessoas")

    assert isinstance(exc_info.value.__cause__, sqlite3.OperationalError)


def test_carregar_bytes_com_marcar_pendente_false_nao_marca_pendencia():
    origem = DBManager()
    origem.executar_query("CREATE TABLE notas (texto TEXT)", persistir=False)
    origem.executar_query("INSERT INTO notas VALUES (?)", ("inicial",), persistir=False)
    snapshot = origem.exportar_bytes()
    origem.fechar()

    manager = DBManager(fn_persistir=lambda _dados: True)
    try:
        manager.carregar_bytes(snapshot, marcar_pendente=False)
        assert manager.persistencia_pendente is False
        assert manager.buscar_dados("SELECT texto FROM notas") == [{"texto": "inicial"}]
    finally:
        manager.fechar()


def test_restaurar_snapshot_rejeita_bytes_invalidos_e_preserva_estado():
    manager = DBManager(fn_persistir=lambda _dados: True)
    try:
        manager.executar_query("CREATE TABLE notas (texto TEXT)")
        manager.executar_query("INSERT INTO notas VALUES (?)", ("intacto",))

        with pytest.raises(ValueError):
            manager.restaurar_snapshot(b"conteudo nao sqlite")

        assert manager.buscar_dados("SELECT texto FROM notas") == [{"texto": "intacto"}]
    finally:
        manager.fechar()


def test_restaurar_snapshot_faz_rollback_se_persistencia_falhar():
    origem = DBManager()
    origem.executar_query("CREATE TABLE notas (texto TEXT)", persistir=False)
    origem.executar_query("INSERT INTO notas VALUES (?)", ("backup novo",), persistir=False)
    snapshot_novo = origem.exportar_bytes()
    origem.fechar()

    falhar = {"ativo": False}

    def callback(_dados):
        if falhar["ativo"]:
            raise OSError("disco cheio")
        return True

    manager = DBManager(fn_persistir=callback)
    try:
        manager.executar_query("CREATE TABLE notas (texto TEXT)")
        manager.executar_query("INSERT INTO notas VALUES (?)", ("estado atual",))
        assert manager.persistencia_pendente is False

        falhar["ativo"] = True
        with pytest.raises(ErroPersistencia):
            manager.restaurar_snapshot(snapshot_novo, persistir=True)

        assert manager.buscar_dados("SELECT texto FROM notas") == [{"texto": "estado atual"}]
        assert manager.persistencia_pendente is False
    finally:
        falhar["ativo"] = False
        manager.fechar()


def test_confirmar_persistencia_externa_limpa_pendencia_e_ultimo_erro():
    def falhar(_dados):
        raise OSError("falha temporaria")

    manager = DBManager(fn_persistir=falhar)
    try:
        manager.executar_query("CREATE TABLE notas (texto TEXT)", persistir=False)
        with pytest.raises(ErroPersistencia):
            manager.persistir()

        assert manager.persistencia_pendente is True
        assert manager.ultimo_erro_persistencia is not None

        manager.confirmar_persistencia_externa()
        assert manager.persistencia_pendente is False
        assert manager.ultimo_erro_persistencia is None
    finally:
        manager.definir_callback_persistir(lambda _dados: True)
        manager.fechar()


def test_exclusao_em_ordem_correta_respeita_chaves_estrangeiras_de_rendimentos(db):
    db.executar_query(
        "CREATE TABLE ativos_catalogo (ticker TEXT PRIMARY KEY, classe TEXT, setor TEXT)",
        persistir=False,
    )
    db.executar_query(
        "CREATE TABLE carteira_atual (ticker_id TEXT PRIMARY KEY, quantidade_total REAL, preco_medio REAL, "
        "FOREIGN KEY(ticker_id) REFERENCES ativos_catalogo(ticker))",
        persistir=False,
    )
    db.executar_query(
        "CREATE TABLE cache_mercado (ticker_id TEXT PRIMARY KEY, preco_atual REAL, "
        "FOREIGN KEY(ticker_id) REFERENCES ativos_catalogo(ticker))",
        persistir=False,
    )
    db.executar_query(
        "CREATE TABLE rendimentos (id INTEGER PRIMARY KEY AUTOINCREMENT, ticker_id TEXT NOT NULL, "
        "data_pagamento TEXT NOT NULL, tipo_provento TEXT NOT NULL, qtd_cotas_base REAL NOT NULL, "
        "valor_liquido_total REAL NOT NULL, FOREIGN KEY(ticker_id) REFERENCES ativos_catalogo(ticker))",
        persistir=False,
    )

    db.executar_query(
        "INSERT INTO ativos_catalogo VALUES (?, ?, ?)",
        ("MXRF11.SA", "FII", "Papel"),
        persistir=False,
    )
    db.executar_query(
        "INSERT INTO carteira_atual VALUES (?, ?, ?)",
        ("MXRF11.SA", 10.0, 10.0),
        persistir=False,
    )
    db.executar_query(
        "INSERT INTO rendimentos (ticker_id, data_pagamento, tipo_provento, qtd_cotas_base, valor_liquido_total) "
        "VALUES (?, ?, ?, ?, ?)",
        ("MXRF11.SA", "2026-12-01", "Rendimento", 10.0, 1.0),
        persistir=False,
    )

    with pytest.raises(sqlite3.IntegrityError):
        db.executar_query("DELETE FROM ativos_catalogo WHERE ticker = ?", ("MXRF11.SA",), persistir=False)

    db.executar_query("DELETE FROM rendimentos WHERE ticker_id = ?", ("MXRF11.SA",), persistir=False)
    db.executar_query("DELETE FROM carteira_atual WHERE ticker_id = ?", ("MXRF11.SA",), persistir=False)
    db.executar_query("DELETE FROM cache_mercado WHERE ticker_id = ?", ("MXRF11.SA",), persistir=False)
    db.executar_query("DELETE FROM ativos_catalogo WHERE ticker = ?", ("MXRF11.SA",), persistir=False)

    assert db.buscar_dados("SELECT * FROM ativos_catalogo") == []
    assert db.buscar_dados("SELECT * FROM rendimentos") == []
