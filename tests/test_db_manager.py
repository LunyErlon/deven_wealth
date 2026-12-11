import sqlite3

import pytest

from gerenciador.db_manager import DBManager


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
