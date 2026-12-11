import os
import base64
import re
import sqlite3
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet, InvalidToken

class SecurityManager:
    DB_PATH = "deven_wealth.db"
    ENC_PATH = "deven_wealth.db.enc"

    @staticmethod
    def _derivar_chave(senha: str, salt: bytes) -> bytes:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=480000,
        )
        return base64.urlsafe_b64encode(kdf.derive(senha.encode()))

    @staticmethod
    def validar_senha(senha: str) -> tuple[bool, str]:
        """Valida os mesmos critérios apresentados pelo formulário de senha."""
        if len(senha) < 8:
            return False, "A senha deve ter no mínimo 8 caracteres."

        if not re.search(r"[A-Z]", senha):
            return False, "A senha deve conter pelo menos uma letra maiúscula."

        if not re.search(r"\d", senha):
            return False, "A senha deve conter pelo menos um número."

        caracteres_especiais = """!@#$%^&*()_+=-{}[]:;"'<>,.?/\\|"""
        if not any(char in senha for char in caracteres_especiais):
            return False, "A senha deve conter pelo menos um caractere especial."

        return True, "Senha válida"

    @staticmethod
    def banco_esta_criptografado() -> bool:
        return os.path.exists(SecurityManager.ENC_PATH)

    @staticmethod
    def banco_aberto() -> bool:
        return os.path.exists(SecurityManager.DB_PATH)

    @staticmethod
    def destruir_arquivo_seguro(caminho: str):
        """
        Sobrescreve fisicamente o conteúdo do arquivo com zeros e ruído aleatório
        antes de removê-lo do disco, impedindo que ferramentas forenses
        recuperem fragmentos deixados no SSD/HDD.
        """
        if not os.path.exists(caminho):
            return
        try:
            tamanho = os.path.getsize(caminho)
            if tamanho > 0:
                with open(caminho, 'r+b') as f:
                    # Passo 1: Sobrescreve com zeros (zero-fill)
                    f.write(b'\x00' * tamanho)
                    f.flush()
                    os.fsync(f.fileno())
                    # Passo 2: Sobrescreve com ruído criptográfico aleatório
                    f.seek(0)
                    f.write(os.urandom(tamanho))
                    f.flush()
                    os.fsync(f.fileno())
            os.remove(caminho)
        except Exception:
            try:
                os.remove(caminho)
            except Exception:
                pass

    @staticmethod
    def sanitizar_banco_residual(senha: str | None = None):
        """
        Higieniza o ambiente verificando se restou um banco desprotegido deven_wealth.db
        no disco (por exemplo, após crash do sistema, desligamento forçado ou versão antiga).
        Varre tanto o diretório de execução atual quanto o diretório do módulo.
        Aplica destruição segura (zero-fill + ruído) antes de remover.
        """
        candidatos = [
            SecurityManager.DB_PATH,
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "deven_wealth.db"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "deven_wealth.db")
        ]
        vistos = set()
        for caminho in candidatos:
            caminho_abs = os.path.abspath(caminho)
            if caminho_abs in vistos:
                continue
            vistos.add(caminho_abs)
            if os.path.exists(caminho_abs):
                if not os.path.exists(SecurityManager.ENC_PATH) and senha:
                    try:
                        with open(caminho_abs, 'rb') as f:
                            dados = f.read()
                        SecurityManager.criptografar_bytes(dados, senha)
                    except Exception:
                        pass
                SecurityManager.destruir_arquivo_seguro(caminho_abs)

    @staticmethod
    def criptografar_bytes(dados: bytes, senha: str, caminho_destino: str = ENC_PATH) -> bool:
        """
        Criptografa bytes arbitrários (do SQLite em memória) e grava no disco
        de forma ATÔMICA (escrevendo em arquivo .tmp com fsync e substituindo com os.replace).
        Isso garante que mesmo se houver queda de energia durante o salvamento,
        o cofre anterior não seja corrompido.
        """
        salt = os.urandom(16)
        chave = SecurityManager._derivar_chave(senha, salt)
        f_fernet = Fernet(chave)
        dados_criptografados = f_fernet.encrypt(dados)

        caminho_tmp = f"{caminho_destino}.tmp"
        try:
            with open(caminho_tmp, 'wb') as f_tmp:
                f_tmp.write(salt + dados_criptografados)
                f_tmp.flush()
                os.fsync(f_tmp.fileno())
            os.replace(caminho_tmp, caminho_destino)
            return True
        except Exception as e:
            if os.path.exists(caminho_tmp):
                try:
                    os.remove(caminho_tmp)
                except Exception:
                    pass
            raise e

    @staticmethod
    def descriptografar_em_memoria(senha: str, caminho_enc: str = ENC_PATH) -> bytes | None:
        """
        Descriptografa o cofre .enc diretamente para a memória RAM, sem gerar
        qualquer arquivo temporário em disco. Retorna os bytes do SQLite ou None
        se a senha estiver incorreta ou o arquivo estiver corrompido.
        """
        if not os.path.exists(caminho_enc):
            return None

        with open(caminho_enc, 'rb') as f_enc:
            conteudo = f_enc.read()

        if len(conteudo) <= 16:
            return None

        salt = conteudo[:16]
        dados_criptografados = conteudo[16:]

        chave = SecurityManager._derivar_chave(senha, salt)
        f_fernet = Fernet(chave)

        try:
            return f_fernet.decrypt(dados_criptografados)
        except InvalidToken:
            return None

    @staticmethod
    def criar_banco_seguro(senha: str) -> bytes:
        """
        Cria uma base SQLite inicializada limpa em memória, criptografa e salva
        no cofre .enc, retornando os bytes em memória para inicialização imediata.
        """
        con = sqlite3.connect(":memory:")
        con.execute("PRAGMA user_version = 1;")
        con.commit()
        dados_vazios = con.serialize()
        con.close()

        SecurityManager.criptografar_bytes(dados_vazios, senha)
        SecurityManager.sanitizar_banco_residual()
        return dados_vazios

    @staticmethod
    def descriptografar_banco(senha: str) -> bool:
        """
        Compatibilidade retroativa: descriptografa em memória e grava temporariamente em disco.
        (Desencorajado no novo ciclo In-Memory; mantido apenas para migrações/scripts legados).
        """
        dados = SecurityManager.descriptografar_em_memoria(senha)
        if dados is None:
            return False
        with open(SecurityManager.DB_PATH, 'wb') as f_db:
            f_db.write(dados)
        return True

    @staticmethod
    def criptografar_banco(senha: str):
        """
        Compatibilidade retroativa: lê o arquivo do disco, criptografa e o destrói com segurança.
        """
        if not os.path.exists(SecurityManager.DB_PATH):
            return
        with open(SecurityManager.DB_PATH, 'rb') as f:
            dados = f.read()
        SecurityManager.criptografar_bytes(dados, senha)
        SecurityManager.destruir_arquivo_seguro(SecurityManager.DB_PATH)

    @staticmethod
    def alterar_senha_cofre(
        dados_db: bytes,
        nova_senha: str,
        caminho_destino: str = ENC_PATH,
    ) -> bool:
        """
        Recriptografa o snapshot atual do banco usando uma nova senha.
        O arquivo anterior só é substituído após a gravação criptografada temporária.
        """
        if not dados_db:
            raise ValueError("Não é possível alterar a senha com um snapshot vazio.")
        if not nova_senha:
            raise ValueError("A nova senha não pode ser vazia.")
        return SecurityManager.criptografar_bytes(
            dados_db,
            nova_senha,
            caminho_destino=caminho_destino,
        )

    @staticmethod
    def trancar_cofre(senha: str):
        """
        Garante que qualquer arquivo residual seja sanitizado e destruído.
        """
        SecurityManager.sanitizar_banco_residual(senha)
