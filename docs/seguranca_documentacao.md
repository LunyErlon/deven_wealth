# Manual de Segurança e Criptografia do Deven Wealth

Este documento detalha o protocolo de segurança local implementado no Deven Wealth. O objetivo principal do aplicativo é garantir o máximo de privacidade e proteção dos dados do usuário, operando em um modelo _"Offline-First"_ (onde os dados nunca saem da máquina do usuário).

---

## 1. O Escudo de Dados (Zero-Disk-Footprint Application-Level Encryption)

Como o SQLite tradicional expõe os dados em texto claro e o SQLCipher exige compilação C++ complexa e dependências externas frágeis no Windows/Linux/macOS, o Deven Wealth utiliza um sistema de **Criptografia em Nível de Aplicação com SQLite 100% In-Memory (Zero Disk Footprint)** apoiado pela biblioteca moderna `cryptography`.

### A Lógica do Cofre:
1. **Banco Criptografado no Disco (`deven_wealth.db.enc`):** O seu banco de dados financeiro só existe no seu computador nesse formato `.enc` criptografado. Ele é completamente ilegível para humanos ou para qualquer software sem a chave exata.
2. **Derivação de Chave (PBKDF2HMAC):** Quando você digita sua Senha-Mestra, o aplicativo não a utiliza crua. Ele a passa por um triturador de algoritmos (SHA256) realizando **480.000 iterações** somado a um "Salt" randômico criptográfico de 16 bytes (`os.urandom(16)`). Isso cria a Chave Criptográfica forte e impede ataques de força bruta ou rainbow tables por cibercriminosos.
3. **Cifragem e Integridade (Fernet):** O Fernet é o algoritmo simétrico (AES-128 em modo CBC com assinatura HMAC-SHA256) encarregado de pegar a Chave e embaralhar todos os bytes do banco de dados, garantindo confidencialidade e autenticidade contra corrupção ou adulteração de dados.

---

## 2. A Arquitetura In-Memory: Por que Zero-Disk-Footprint?

Diferente de abordagens tradicionais que descriptografavam o banco em um arquivo temporário no disco rígido, o Deven Wealth adota **Zero Disk Footprint**:

* **Nenhum arquivo descriptografado no disco:** Os bytes do SQLite descriptografados residem **exclusivamente na memória RAM volátil** do processo via `sqlite3.Connection.deserialize()`.
* **Imunidade contra Quedas e Crashes:** Se o computador sofrer uma queda de energia, tela azul (BSOD), ou se o processo for finalizado à força via Gerenciador de Tarefas (`taskkill /F`), **nenhum dado sensível fica exposto no HD/SSD**, pois nunca houve um arquivo plano no disco.
* **Proteção Contra Recuperação Forense (Anti-SSD Remanence):** Em SSDs modernos com nivelamento de desgaste (*Wear Leveling*), arquivos deletados via `os.remove()` podem permanecer legíveis nos setores físicos por semanas. Com o banco em RAM, não existem blocos físicos gravados para serem recuperados por ferramentas forenses (Recuva, PhotoRec, etc.).
* **Persistência Atômica Contínua:** A cada operação de escrita (`INSERT`, `UPDATE`, `DELETE`, `REPLACE`), o `DBManager` serializa os dados da RAM (`serialize()`), cifra com Fernet e grava no disco de forma **atômica** (escrevendo em `.tmp` com `fsync` e substituindo com `os.replace`). Se ocorrer uma queda, os dados já estavam persistidos e protegidos até a última transação realizada.

---

## 3. Ciclo de Vida e Inicialização do Aplicativo

Para evitar vazamentos em memória e proteger os dados contra extração física do disco rígido, o ciclo de vida do software foi blindado:

* **Fase 1 - Sanitização Preventiva de Inicialização (*Orphan Sanitizer*):**
  Ao iniciar, o `Launcher` varre o diretório em busca de eventuais arquivos residuais `deven_wealth.db` deixados por versões antigas ou crashes do SO. Caso encontre, executa uma **destruição segura (*Secure Shred*)**: sobrescreve os blocos com zeros (`0x00`), ruído criptográfico aleatório, `fsync` e remoção definitiva.
* **Fase 2 - Autenticação Local:**
  * **Registro (Primeiro Uso):** Se o cofre `.enc` não existir, a tela exige um nome, a Senha-Mestra forte e o Token da Brapi (validado via API na hora). O banco inicial é criado em memória, serializado, cifrado e salvo no cofre `.enc`.
  * **Login (Acesso Diário):** Se já houver um cofre, a tela de login exige a Senha-Mestra. O `SecurityManager` decifra os bytes diretamente para a memória RAM.
* **Fase 3 - Operação In-Memory:**
  O `DBManager` carrega os bytes na RAM e atende todas as consultas instantaneamente, com `SafeConnection` blindada contra fechamentos acidentais.
* **Fase 4 - Encerramento Seguro (`closeEvent` e `atexit`):**
  Ao fechar a janela normalmente, ou caso o processo do interpretador finalize, o `DBManager` garante o flush final, a conexão é encerrada e a memória volátil é liberada pelo sistema operacional.

---

## 4. Gestão e Validação do Token Brapi

A proteção da comunicação de preços em tempo real com a B3 (via Brapi) também foi aprimorada:

- **Anti-Spam de Token:** O usuário só consegue concluir o registro se inserir um Token ativo. O programa faz um disparo de _mocking_ (`requests.get`) para as cotações da PETR4. Se o servidor HTTP não responder o código 200 (Sucesso), o sistema bloqueia a criação do cofre.
- **Armazenamento Seguro:** Após o registro, o Token fica armazenado internamente na tabela `configuracoes` dentro do SQLite. E como o SQLite é criptografado a cada modificação no cofre `.enc`, o seu token também está blindado contra interceptações físicas no seu PC.

---

## 5. O Paradoxo do E-mail Resolvido
Decidimos remover o e-mail do processo de criação de conta. Como um aplicativo desktop necessitaria ter a _nossa_ credencial de remetente SMTP diretamente no código-fonte para conseguir disparar um e-mail ao usuário (uma falha crítica de segurança caso o app fosse descompilado), a arquitetura adotou um formato de "Cold Wallet" (Carteira Fria). Toda a segurança baseia-se única e exclusivamente na sua **Senha-Mestra Local**. Você é o único detentor do acesso.
