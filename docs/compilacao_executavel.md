# Guia de Compilação Multiplataforma — Windows, Linux e macOS

Este guia descreve as opções de compilação do **Deven Wealth** com PyInstaller para Windows, Linux e macOS. Os scripts e o workflow devem ser executados e validados no ambiente de destino.

---

## 1. Arquivos locais, credenciais e privacidade

Antes de distribuir uma compilação:

- O usuário final informa sua própria senha-mestra e token da Brapi durante o primeiro uso.
- O token é armazenado nas configurações locais do aplicativo, dentro do banco que é persistido no cofre cifrado.
- Não publique cofre, backups, tokens, logs ou dados financeiros de usuários.
- O `.gitignore` atual exclui padrões específicos, incluindo `*.db`, `*.db-journal`, `*.sqlite3`, `*.dwb`, `deven_wealth.db.enc` e `gerenciador/deven_wealth.db`. Ele não deve ser interpretado como regra geral que exclui qualquer arquivo terminado em `.enc`.
- Antes de publicar uma Release, confira manualmente os arquivos staged, o conteúdo dos artefatos e os logs de build.

**Nota de segurança:** o cofre utiliza PBKDF2-HMAC-SHA256 para derivar uma chave e Fernet para cifragem (AES-128-CBC com HMAC-SHA256). Consulte [docs/seguranca_documentacao.md](./seguranca_documentacao.md) para os detalhes e limites conhecidos. A rotina de sobrescrita de arquivos residuais não garante apagamento forense em SSDs ou sistemas com snapshots.

---

## 2. Como funciona a compilação

O PyInstaller empacota o interpretador e as bibliotecas nativas da plataforma em que é executado. Por isso, os scripts locais devem ser usados no sistema operacional correspondente:

1. **Windows:** `compilar.ps1` ou `compilar.bat`.
2. **Linux:** `compilar_linux.sh`.
3. **macOS:** `compilar_mac.sh`.

O repositório também possui um workflow do GitHub Actions em `.github/workflows/build_releases.yml`. Ele usa uma matriz de runners Windows, Ubuntu e macOS para compilar os pacotes.

### Quando o workflow é executado

O workflow é acionado:
- Quando uma Release do GitHub é publicada.
- Manualmente pela aba **Actions**, usando o evento `workflow_dispatch`.

Em execução manual, os pacotes são publicados como artefatos do workflow. Quando o evento é uma Release, os arquivos também são anexados à Release.

A arquitetura exata do runner macOS é definida por `macos-latest`; não presuma que todo build utiliza Apple Silicon. O workflow não substitui testes de instalação e execução em máquinas reais de cada plataforma.

---

## 3. Compilação no Windows (.exe)

### Método via script

Execute no PowerShell:

```powershell
.\compilar.ps1
```

Ou execute `compilar.bat` pelo Explorer.

### Método manual

```powershell
pip install -r requirements.txt
pip install pyinstaller
python -m PyInstaller --clean --noconsole --name "DevenWealth" `
    --icon "gerenciador\assets\Logo_Principal.png" `
    --add-data "gerenciador\assets;assets" `
    --hidden-import "packaging.version" `
    --hidden-import "openpyxl" `
    --hidden-import "matplotlib.backends.backend_qtagg" `
    --hidden-import "ofxparse" `
    --hidden-import "yfinance" `
    --collect-all "qtawesome" `
    gerenciador\main.py
```

Saída esperada do script: `dist\DevenWealth\DevenWealth.exe`.

---

## 4. Compilação no Linux (binário ELF)

### Método via script

```bash
chmod +x compilar_linux.sh
./compilar_linux.sh
```

### Método manual

```bash
pip install -r requirements.txt
pip install pyinstaller
python3 -m PyInstaller --clean --noconsole --name "DevenWealth" \
    --add-data "gerenciador/assets:assets" \
    --hidden-import "packaging.version" \
    --hidden-import "openpyxl" \
    --hidden-import "matplotlib.backends.backend_qtagg" \
    --hidden-import "ofxparse" \
    --hidden-import "yfinance" \
    --collect-all "qtawesome" \
    gerenciador/main.py
```

Saída esperada do script: `dist/DevenWealth/DevenWealth`. O script empacota a pasta de distribuição; ele não cria um AppImage.

---

## 5. Compilação no macOS (.app / pacote)

### Método via script

```bash
chmod +x compilar_mac.sh
./compilar_mac.sh
```

O script utiliza PyInstaller com modo `--windowed` e reúne os assets do aplicativo.

Saída esperada: pacote `DevenWealth.app` quando gerado pelo ambiente PyInstaller; o workflow verifica a pasta produzida e compacta o resultado disponível. Valide o pacote em uma instalação macOS limpa antes de distribuí-lo.

---

## 6. Workflow de GitHub Actions

Arquivo: [`.github/workflows/build_releases.yml`](../.github/workflows/build_releases.yml).

A matriz inclui:
- Runner Windows, para criar `DevenWealth-Windows.zip`.
- Runner Ubuntu, para criar `DevenWealth-Linux.tar.gz`.
- Runner macOS, para criar `DevenWealth-macOS.zip`.

### Disparo manual

1. Abra o repositório no GitHub.
2. Acesse a aba **Actions**.
3. Selecione **Build Multiplataforma (Windows, Linux, macOS)**.
4. Clique em **Run workflow**.

O workflow faz upload dos artefatos da execução. Em eventos de Release publicada, também tenta anexar os pacotes à Release.

---

## 7. Checklist antes de distribuir

- [ ] Revisar o conteúdo da Release e dos artefatos.
- [ ] Confirmar que nenhum cofre, backup, banco local, token ou dado financeiro foi incluído.
- [ ] Instalar e abrir o pacote em cada plataforma-alvo.
- [ ] Validar criação, desbloqueio, gravação e restauração do cofre.
- [ ] Testar importação CSV/OFX e exportação Excel.
- [ ] Testar recursos que dependem de internet e reportar as limitações dos provedores.
- [ ] Manter cópias de segurança cifradas e testar a restauração.

O sucesso da compilação não equivale à validação funcional, à assinatura/notarização do binário ou a uma auditoria de segurança. Essas verificações precisam ser feitas separadamente.
