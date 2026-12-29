<p align="center">
  <img src="data/icons/ubuntuocr.svg" width="128" alt="UbuntuOCR">
</p>

<h1 align="center">UbuntuOCR</h1>

<p align="center">
  Um botão flutuante para Ubuntu: clique no <b>botão vermelho</b>, selecione uma área da tela com texto,
  e o texto vai direto para a área de transferência.
</p>

---

## Como funciona

O UbuntuOCR fica na tela como um botão translúcido com cantos arredondados, sempre por cima das outras janelas:

| Elemento | Ação |
|---|---|
| 🔴 **Botão de captura** (tile quadrado com mira) | Executar: congela a tela para você selecionar a área com texto |
| ⚙️ **Engrenagem** | Abre os Ajustes |
| Clique do meio no botão de captura | Copia o último texto de novo |
| Arrastar o botão | Move o botão (a posição fica salva) |
| Soltar uma imagem no botão | Reconhece o texto da imagem |
| Clique direito | Menu: capturar da tela, ler imagem da área de transferência, abrir imagem, histórico, ajustes, sair |

O botão de captura fica **verde com ✓** quando o texto é copiado e **laranja com !** quando algo dá errado.

### Bandeja do sistema

O UbuntuOCR também aparece na **bandeja do sistema** (barra superior, ao lado do som e da rede).
Clique no ícone para abrir o menu:

- Capturar texto da tela · Ler imagem da área de transferência · Abrir imagem…
- Copiar último texto de novo · **Recentes** (os 5 últimos textos, um clique copia) · Histórico…
- Mostrar botão flutuante (liga/desliga o botão) · Ajustes · Sobre · Sair

O **clique do meio** no ícone inicia uma captura. O ícone também mostra o estado: anel enquanto reconhece,
bolinha verde no sucesso e laranja no erro.

Prefere uma tela limpa? Desmarque *Mostrar botão flutuante* e use só a bandeja. Para trazer o botão de volta,
use o menu da bandeja ou abra o UbuntuOCR de novo pelo menu de aplicativos.

> A bandeja usa a extensão **Ubuntu AppIndicators**, que já vem ativa no Ubuntu. Em outras distribuições com GNOME,
> instale `gnome-shell-extension-appindicator`.

Depois de clicar no botão de captura:

1. A tela escurece e aparece uma mira.
2. Arraste um retângulo sobre o texto (imagem, PDF, vídeo, site, qualquer coisa na tela).
3. Solte o mouse. O texto é reconhecido e **copiado para a área de transferência**.
4. Uma notificação mostra a prévia do texto. É só colar com `Ctrl+V`.

`Esc` ou clique direito cancela a seleção.

### Outras formas de ler texto

- **Imagem na área de transferência:** copie uma imagem (um print, uma imagem do navegador ou um arquivo de imagem no
  gerenciador de arquivos) e use menu › *Ler imagem da área de transferência*.
- **Arquivos:** menu › *Abrir imagem…*, arraste o arquivo para o botão, ou clique com o botão direito no arquivo e
  escolha *Abrir com › UbuntuOCR*.
- **Histórico:** menu › *Histórico…* mostra os últimos textos, com busca. Clique em um item para copiá-lo de novo.
- **Revisão:** ligue *Revisar texto antes de copiar* nos Ajustes para editar o texto numa janela.
  O botão *Copiar em linha única* junta as linhas e desfaz hifenizações.

## Instalação

### Pelo pacote .deb

```bash
sudo apt install ./dist/UbuntuOCR-build.08-linux-amd64.deb
```

O `apt` instala as dependências (Tesseract com português e inglês, GTK 3, Pillow) automaticamente.
Depois procure **UbuntuOCR** no menu de aplicativos, ou rode `ubuntuocr` no terminal.

### Rodando direto do código-fonte

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pil \
                 tesseract-ocr tesseract-ocr-por tesseract-ocr-eng gir1.2-notify-0.7 \
                 gir1.2-ayatanaappindicator3-0.1
UBUNTUOCR_HOME="$PWD/src" ./bin/ubuntuocr
```

## Ajustes

| Opção | Descrição |
|---|---|
| Idiomas | Idiomas do Tesseract usados no reconhecimento (padrão: Português + Inglês) |
| Layout do texto | Automático, bloco único, coluna, linha única ou texto esparso |
| Manter quebras de linha | Desligado: junta as linhas em parágrafos (bom para colar em documentos) |
| Ampliar seleções pequenas | Amplia textos pequenos antes do OCR para melhorar a precisão |
| Modo de seleção | Seleção do UbuntuOCR (padrão) ou seletor nativo de captura do GNOME |
| Notificar ao copiar | Mostra uma notificação com a prévia do texto |
| Revisar texto antes de copiar | Abre uma janela para editar o texto reconhecido |
| Guardar histórico | Mantém os últimos 50 textos (`~/.local/share/ubuntuocr/history.json`) |
| Ícone na bandeja do sistema | Mostra o UbuntuOCR na barra superior, com menu e textos recentes |
| Mostrar botão flutuante | Desligue para usar só a bandeja (exige a bandeja ligada) |
| Opacidade do fundo | Transparência do fundo do botão (30% a 100%); o botão de captura e a engrenagem ficam sempre nítidos |
| Tamanho do botão | Tamanho do botão inteiro: botão de captura e engrenagem (28 a 80 px) |
| Arredondamento do botão | Cantos do botão de captura: 40% = mais quadrado, 92% = quase redondo (padrão 68%); o tamanho não muda |
| Iniciar com o sistema | Abre o UbuntuOCR automaticamente ao entrar na sessão |
| Atalho global | Grava uma combinação de teclas que inicia a captura de qualquer lugar |

As preferências ficam em `~/.config/ubuntuocr/config.json`.

### Mais idiomas

```bash
sudo apt install tesseract-ocr-spa tesseract-ocr-fra   # espanhol, francês, ...
```

Os novos idiomas aparecem nos Ajustes automaticamente.

## Atalho de teclado

Em **Ajustes › Atalho global**, clique em *Definir atalho…* e pressione a combinação (sugestão: `Super+Shift+T`).
O UbuntuOCR cadastra o atalho nas configurações de teclado do GNOME e avisa se a combinação já é usada pelo sistema.
O botão ⌫ ao lado remove o atalho.

Linha de comando (só roda uma instância; os comandos vão para a que está aberta):

```bash
ubuntuocr                  # abre o botão flutuante
ubuntuocr --capture        # inicia uma captura da tela
ubuntuocr --clipboard      # lê a imagem da área de transferência
ubuntuocr foto.png ...     # lê o texto de arquivos de imagem
ubuntuocr --history        # abre o histórico
ubuntuocr --settings       # abre os ajustes
ubuntuocr --quit           # encerra
ubuntuocr --version
```

## Detalhes técnicos

- **Interface:** Python 3 + GTK 3. O botão de captura (tile quadrado) é desenhado com Cairo; a engrenagem vem do tema de ícones do sistema.
- **Sempre no topo no Wayland:** o GNOME no Wayland não deixa apps nativos ficarem por cima das outras janelas,
  então o UbuntuOCR roda via XWayland (`GDK_BACKEND=x11`), onde isso é permitido.
- **Captura:** `org.freedesktop.portal.Screenshot` (xdg-desktop-portal), que funciona em Wayland e X11.
  A permissão de captura direta fica na tabela `screenshot` do PermissionStore do portal, com o ID `ubuntuocr`.
  O arquivo que o portal salva em `~/Imagens` é apagado logo depois de ser lido.
- **OCR:** Tesseract 5 pela linha de comando, com pré-processamento em Pillow.
- **Bandeja:** StatusNotifierItem via Ayatana AppIndicator, exibido pela extensão Ubuntu AppIndicators.
- **Área de transferência:** GTK Clipboard (o app continua rodando, então o conteúdo fica disponível).

### Estrutura

```
UbuntuOCR/
├── bin/ubuntuocr              # launcher
├── src/ubuntuocr/
│   ├── app.py                 # aplicativo, fluxo de captura → OCR → clipboard
│   ├── floating.py            # botão flutuante (tile de captura + engrenagem)
│   ├── overlay.py             # seleção de área em tela cheia
│   ├── capture.py             # captura via xdg-desktop-portal
│   ├── ocr.py                 # pré-processamento + Tesseract
│   ├── settings.py            # janela de Ajustes
│   ├── history.py             # histórico e sua janela
│   ├── result.py              # janela de revisão do texto
│   ├── shortcut.py            # atalho global (atalho personalizado do GNOME)
│   ├── tray.py                # ícone e menu na bandeja do sistema
│   └── config.py              # preferências e início automático
├── data/                      # ícone SVG e .desktop
├── packaging/                 # control, postinst, postrm do .deb
├── build-deb.sh               # gera o pacote em dist/
├── backup.sh                  # backup da build atual em ../Backup/
├── CHANGELOG.md
└── README.md
```

### Fluxo de uma nova versão

```bash
./backup.sh       # 1. backup da build atual -> ../Backup/UbuntuOCR-build.NN-linux-amd64.tar.gz
# 2. faça as mudanças, suba BUILD/__version__ em src/ubuntuocr/__init__.py e atualize o CHANGELOG.md
./build-deb.sh    # 3. gera dist/UbuntuOCR-build.NN-linux-amd64.deb
```

## Atualizações

Ao abrir, o UbuntuOCR consulta a última Release do GitHub e avisa por notificação quando há versão nova
(uma vez por versão). Em **Ajustes › Atualização**, *Verificar atualizações* mostra a versão instalada e a do
GitHub, e *Atualizar* baixa o `.deb`, confere o SHA-256 informado pelo GitHub, instala e reabre o app.

Para publicar uma versão: crie uma Release com a tag `vX.Y.Z-build.NN` (ex.: `v1.4.0-build.08`) e anexe o
`UbuntuOCR-build.NN-linux-amd64.deb`. Sem a Release, ninguém é avisado.

## Solução de problemas

**Na primeira captura aparece "Permitir que o UbuntuOCR capture a tela?"**
É normal e aparece uma única vez. O GNOME exige essa permissão para apps que capturam a tela.
Clique em *Permitir*, ou em *Usar seletor do GNOME* para usar a ferramenta de captura do sistema a cada vez.

**"Falha na captura: O portal recusou a captura de tela"**
A permissão foi negada. Para revogar ou conceder manualmente:

```bash
# conceder
gdbus call --session --dest org.freedesktop.impl.portal.PermissionStore \
  --object-path /org/freedesktop/impl/portal/PermissionStore \
  --method org.freedesktop.impl.portal.PermissionStore.SetPermission screenshot true screenshot ubuntuocr "['yes']"
# revogar
gdbus call --session --dest org.freedesktop.impl.portal.PermissionStore \
  --object-path /org/freedesktop/impl/portal/PermissionStore \
  --method org.freedesktop.impl.portal.PermissionStore.DeletePermission screenshot screenshot ubuntuocr
```

Mesmo sem permissão, o UbuntuOCR abre automaticamente o seletor de captura do GNOME como alternativa.

**O ícone não aparece na bandeja**
Confira se a extensão está ativa: `gnome-extensions list --enabled | grep appindicator`.

## Desinstalar

```bash
sudo apt remove ubuntuocr
```

## Licença

MIT. Veja [LICENSE](LICENSE).
# UbuntuOCR
