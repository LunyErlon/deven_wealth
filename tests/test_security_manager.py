import pytest

from gerenciador.security_manager import SecurityManager


def test_validar_senha_rejeita_senha_curta():
    valida, mensagem = SecurityManager.validar_senha("Ab1!")

    assert valida is False
    assert "8 caracteres" in mensagem


def test_validar_senha_exige_caractere_especial():
    valida, mensagem = SecurityManager.validar_senha("Senha123")

    assert valida is False
    assert "caractere especial" in mensagem



def test_validar_senha_exige_letra_maiuscula():
    valida, mensagem = SecurityManager.validar_senha("senha123!")

    assert valida is False
    assert "maiúscula" in mensagem


def test_validar_senha_exige_numero():
    valida, mensagem = SecurityManager.validar_senha("SenhaForte!")

    assert valida is False
    assert "número" in mensagem


def test_validar_senha_aceita_caractere_especial_exibido_na_interface():
    assert SecurityManager.validar_senha("Senha123?") == (True, "Senha válida")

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

def test_alterar_senha_recriptografa_cofre(tmp_path):
    arquivo_cofre = tmp_path / "cofre.enc"
    dados = b"snapshot sqlite para teste de troca de senha"
    senha_antiga = "SenhaAntiga123!"
    senha_nova = "SenhaNova456!"

    SecurityManager.criptografar_bytes(
        dados,
        senha_antiga,
        str(arquivo_cofre),
    )

    assert SecurityManager.descriptografar_em_memoria(
        senha_antiga,
        str(arquivo_cofre),
    ) == dados

    assert SecurityManager.alterar_senha_cofre(
        dados,
        senha_nova,
        str(arquivo_cofre),
    ) is True

    assert SecurityManager.descriptografar_em_memoria(
        senha_nova,
        str(arquivo_cofre),
    ) == dados
    assert SecurityManager.descriptografar_em_memoria(
        senha_antiga,
        str(arquivo_cofre),
    ) is None


def test_alterar_senha_rejeita_dados_ou_senha_vazios(tmp_path):
    arquivo_cofre = tmp_path / "cofre.enc"

    with pytest.raises(ValueError):
        SecurityManager.alterar_senha_cofre(b"", "SenhaNova456!", str(arquivo_cofre))

    with pytest.raises(ValueError):
        SecurityManager.alterar_senha_cofre(b"dados", "", str(arquivo_cofre))

    assert not arquivo_cofre.exists()



def test_falha_na_substituicao_preserva_cofre_anterior(tmp_path, monkeypatch):
    arquivo_cofre = tmp_path / "cofre.enc"
    senha = "SenhaAntiga123!"
    conteudo_original = b"snapshot original"
    SecurityManager.criptografar_bytes(
        conteudo_original,
        senha,
        str(arquivo_cofre),
    )
    cofre_antes = arquivo_cofre.read_bytes()

    def falhar_replace(_origem, _destino):
        raise OSError("falha simulada durante substituição")

    monkeypatch.setattr("gerenciador.security_manager.os.replace", falhar_replace)

    with pytest.raises(OSError, match="falha simulada"):
        SecurityManager.criptografar_bytes(
            b"novo snapshot",
            "SenhaNova456!",
            str(arquivo_cofre),
        )

    assert arquivo_cofre.read_bytes() == cofre_antes
    assert not (tmp_path / "cofre.enc.tmp").exists()
    assert SecurityManager.descriptografar_em_memoria(
        senha,
        str(arquivo_cofre),
    ) == conteudo_original
