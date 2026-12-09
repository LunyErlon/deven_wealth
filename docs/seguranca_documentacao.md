# Segurança e Proteção de Dados — Deven Wealth

Este documento descreve os mecanismos de proteção observados na implementação do Deven Wealth e seus limites conhecidos. O projeto adota uma abordagem **offline-first**: os dados financeiros locais são armazenados no dispositivo do usuário, enquanto recursos de cotação, rendimentos e verificação de atualizações utilizam serviços externos.

> **Importante:** esta documentação não representa uma auditoria independente, certificação de segurança ou garantia de proteção contra todos os tipos de ataque. O usuário continua responsável por proteger o dispositivo, a senha-mestra e os arquivos de backup.

---

## 1. Derivação da chave e cifra do cofre

O arquivo principal de persistência cifrada utiliza o nome `deven_wealth.db.enc`.

O fluxo implementado em `security_manager.py`:

1. Gera um salt aleatório de 16 bytes com `os.urandom(16)`.
2. Deriva uma chave a partir da senha-mestra usando **PBKDF2-HMAC-SHA256**, com 480.000 iterações e saída de 32 bytes.
3. Codifica a chave no formato esperado pelo **Fernet**.
4. Cifra os bytes serializados do banco SQLite e persiste o resultado junto ao salt.

### Algoritmo Fernet

A implementação Fernet da biblioteca `cryptography` utiliza **AES-128-CBC** para cifragem e **HMAC-SHA256** para autenticação e integridade. Portanto, a implementação atual deve ser descrita como Fernet (AES-128-CBC + HMAC-SHA256), e não como AES-256.

Referência: [Documentação oficial de Fernet](https://cryptography.io/en/stable/fernet/).

---

## 2. SQLite em memória e persistência cifrada

No fluxo normal de login, `SecurityManager.descriptografar_em_memoria()` lê o cofre cifrado, valida e descriptografa seu conteúdo em bytes. O `DBManager` carrega esses bytes em uma conexão SQLite criada com `:memory:`, utilizando `deserialize()`.

Durante a execução normal:

- As consultas são realizadas na conexão SQLite em memória.
- O `DBManager` coordena o acesso com `threading.RLock`.
- Escritas são confirmadas no SQLite e acionam a serialização do banco.
- Os bytes serializados são cifrados e gravados no arquivo do cofre.
- O fluxo de persistência usa um arquivo temporário, `fsync` e `os.replace` para substituir o arquivo cifrado.

A substituição de arquivo reduz o risco de deixar o cofre parcialmente gravado, mas não elimina todos os cenários de falha de hardware, sistema de arquivos ou encerramento inesperado.

### Limites do modelo em memória

O armazenamento em memória reduz a exposição de um banco SQLite descriptografado como arquivo permanente no fluxo normal. Entretanto, não significa ausência absoluta de dados em disco ou memória:

- O sistema operacional pode utilizar paginação/swap, hibernação ou dumps de memória.
- Ferramentas de diagnóstico, depuração ou malware com acesso ao processo podem observar dados durante a execução.
- O projeto mantém métodos legados de compatibilidade (`descriptografar_banco()` e `criptografar_banco()`) que podem escrever uma cópia SQLite descriptografada em disco. Esses métodos não fazem parte do fluxo normal de login observado e devem ser evitados em novos fluxos.
- Arquivos temporários, backups do sistema e snapshots podem ter regras próprias de retenção.

---

## 3. Sanitização de arquivos residuais

O código possui uma rotina para localizar arquivos SQLite residuais em caminhos conhecidos e tentar sobrescrevê-los antes de removê-los.

Essa rotina é uma medida de melhor esforço. **Não deve ser apresentada como apagamento forense garantido.** Em SSDs com wear leveling, sistemas de arquivos com copy-on-write, snapshots, backups, volumes sincronizados ou dispositivos virtuais, uma sobrescrita por aplicação não garante que todas as cópias físicas anteriores tenham sido eliminadas.

O objetivo principal continua sendo evitar que o fluxo normal dependa de um banco descriptografado persistente em disco. Para cenários de maior criticidade, devem ser avaliados controles do sistema operacional e do dispositivo, criptografia integral de disco e política de backups.

---

## 4. Senha-mestra, token de mercado e integração externa

No primeiro uso, a tela solicita nome, senha-mestra e token da Brapi. O token é validado por uma requisição de rede e depois armazenado nas configurações locais do banco, que é persistido no cofre cifrado.

### Observação sobre o token

A implementação atual inclui o token da Brapi como parâmetro de URL em chamadas HTTP. URLs podem ser armazenadas em logs de servidores, proxies ou ferramentas de diagnóstico. Evite compartilhar logs ou capturas que contenham URLs completas. Uma melhoria recomendada é utilizar um cabeçalho de autenticação, caso suportado pelo provedor.

As consultas de mercado enviam identificadores de ativos aos provedores externos. O verificador de atualizações consulta o GitHub. Assim, o projeto é **offline-first, não totalmente offline**: os dados financeiros locais permanecem no armazenamento local do aplicativo, mas recursos externos transmitem as informações estritamente necessárias às consultas.

---

## 5. Recomendações para uso

- Utilize uma senha-mestra forte e exclusiva.
- Mantenha backups cifrados em local protegido e teste regularmente a restauração.
- Não compartilhe o arquivo do cofre, o token da Brapi ou a senha-mestra.
- Proteja o dispositivo com atualizações, criptografia integral de disco, bloqueio de tela e controles de acesso.
- Evite executar o aplicativo em computadores compartilhados ou comprometidos.
- Não considere os dados de cotação ou relatórios fiscais do aplicativo como aconselhamento financeiro ou tributário; confira as informações com fontes oficiais e profissionais habilitados quando necessário.

---

## 6. Melhorias técnicas recomendadas

- Adicionar testes automatizados de derivação de chave, cifra/decifra, recuperação de cofre e persistência após interrupções.
- Descontinuar os métodos legados que materializam o banco descriptografado em disco.
- Revisar a passagem do token da Brapi para evitar seu uso em query strings, se o provedor permitir autenticação por cabeçalho.
- Definir política documentada de backup, recuperação e rotação de senha.
- Revisar logs e mensagens de erro para impedir exposição de dados ou tokens.
- Avaliar mecanismos de proteção de memória e do processo compatíveis com os sistemas suportados.

**Escopo:** descrição da implementação observada no repositório público do Deven Wealth; não substitui uma auditoria de segurança.
