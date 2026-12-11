from gerenciador.security_manager import SecurityManager


def test_validar_senha_rejeita_senha_curta():
    valida, mensagem = SecurityManager.validar_senha("Ab1!")

    assert valida is False
    assert "8 caracteres" in mensagem


def test_validar_senha_exige_caractere_especial():
    valida, mensagem = SecurityManager.validar_senha("Senha123")

    assert valida is False
    assert "caractere especial" in mensagem


def test_validar_senha_aceita_criterios_atuais():
    assert SecurityManager.validar_senha("Senha123!") == (True, "Senha válida")


def test_criptografia_e_descriptografia_em_memoria(tmp_path):
    arquivo_cofre = tmp_path / "cofre.enc"
    dados = b"conteudo de teste do banco SQLite"
    senha = "SenhaSegura123!"

    assert SecurityManager.criptografar_bytes(
        dados,
        senha,
        str(arquivo_cofre),
    ) is True

    assert arquivo_cofre.exists()
    assert arquivo_cofre.read_bytes() != dados
    assert SecurityManager.descriptografar_em_memoria(
        senha,
        str(arquivo_cofre),
    ) == dados


def test_senha_incorreta_nao_descriptografa(tmp_path):
    arquivo_cofre = tmp_path / "cofre.enc"
    SecurityManager.criptografar_bytes(
        b"dados",
        "SenhaCorreta123!",
        str(arquivo_cofre),
    )

    assert SecurityManager.descriptografar_em_memoria(
        "SenhaErrada123!",
        str(arquivo_cofre),
    ) is None


def test_cofre_ausente_ou_truncado_retorna_none(tmp_path):
    arquivo_ausente = tmp_path / "ausente.enc"
    arquivo_truncado = tmp_path / "truncado.enc"
    arquivo_truncado.write_bytes(b"1234567890abcdef")

    assert SecurityManager.descriptografar_em_memoria(
        "SenhaSegura123!",
        str(arquivo_ausente),
    ) is None
    assert SecurityManager.descriptografar_em_memoria(
        "SenhaSegura123!",
        str(arquivo_truncado),
    ) is None


def test_destruir_arquivo_remove_o_arquivo_de_teste(tmp_path):
    arquivo = tmp_path / "temporario.db"
    arquivo.write_bytes(b"conteudo descartavel")

    SecurityManager.destruir_arquivo_seguro(str(arquivo))

    assert not arquivo.exists()
