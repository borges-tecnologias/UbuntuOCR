# Changelog

Todas as mudanças relevantes do UbuntuOCR ficam registradas aqui.
O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [1.4.0] - build.08 - 2026-12-29

### Adicionado
- **Ajustes › Atualização**: mostra a versão instalada e tem o botão **Verificar atualizações**, que consulta a
  última Release de `borges-tecnologias/UbuntuOCR` e responde "Você está na versão X, a mesma versão que está no
  GitHub" ou "Você está na versão X e no GitHub está a versão Y".
- Botão **Atualizar**: aparece só quando há versão mais nova com instalador `.deb` e SHA-256 calculado pelo GitHub.
  Baixa, confere o SHA-256, instala (pede a senha de administrador) e reabre o UbuntuOCR sozinho.
- **Aviso ao abrir**: o app verifica sozinho e mostra uma notificação quando há versão nova, uma vez por versão,
  com o botão "Abrir Ajustes".

### Alterado
- Ajustes mais sóbrios: títulos de seção em cinza, maiúsculas pequenas e separadores, sem textos em vermelho
  (inclusive os idiomas marcados).

## [1.4.0] - build.07 - 2026-12-28

### Botão redesenhado (adeus, bolinha)
- O botão de captura saiu da bolinha redonda com anel e virou um **tile quadrado com cantos
  arredondados (squircle)**: degradê vermelho, borda clara e glifo de mira (quatro cantos de
  seleção + linha de leitura). Ao passar o mouse o tile cresce levemente e ganha halo; ao
  pressionar, encolhe. Durante o OCR a linha de leitura sobe e desce dentro do tile. Sucesso e
  erro continuam com ✓ / !, agora dentro do tile (verde / âmbar).
- O contêiner deixou de ser pílula e virou retângulo com cantos arredondados (16 px), com a
  engrenagem dentro de um tile quadrado para acompanhar o botão.
- Ajustes › Aparência: **"Tamanho da bolinha"** virou **"Arredondamento do botão"** (40% = mais
  quadrado, 92% = quase redondo, padrão 68%). Configs antigas com `dot_scale` são migradas.
- Ícone do aplicativo atualizado para o mesmo tile quadrado com mira. Ícones da bandeja mantidos
  (aí a bolinha é só um indicador de estado, em 24 px).

### Visual renovado (Ubuntu 26.04)
- **Pílula flutuante**: degradê vertical de vidro, filete claro no topo, sombra suave sob a pílula
  e sob a bolinha, brilho pontual no núcleo e anel de foco na engrenagem ao passar o mouse.
- **Seleção de área**: contorno com brilho suave, cantos maiores e arredondados, rótulo de tamanho
  em pílula com borda e sombra, dica inicial com anel ao redor da bolinha da marca.
- **Tema do aplicativo** (`theme.py`): acento vermelho da marca em botões principais, interruptores,
  caixas de seleção, foco de campos, controles deslizantes e hover do histórico, sem trocar o tema
  do sistema. Campos e molduras com cantos arredondados.
- **Ajustes**: cabeçalho com ícone e subtítulo, títulos de seção com marcador vermelho e marcas
  de padrão nos controles de opacidade (85%) e tamanho do botão (46 px).
- **Histórico**: contador de textos no subtítulo da barra, ícone por origem (tela, arquivo,
  área de transferência, arrastar e soltar) e estado vazio com ícone.
- **Revisão de texto**: contagem em pílula na barra de título e ícone no botão "Copiar em linha única".
- Ícones do aplicativo e da bandeja: quarto canto de seleção e brilho de vidro no ícone principal.

### Corrigido
- O ajuste "Tamanho da bolinha" de quem já usava a build.06 agora é aproveitado como "Arredondamento do botão"
  (antes a migração era descartada ao carregar as configurações).

## [1.4.0] - build.06 - 2026-12-18

### Adicionado
- **Ajustes › Aparência › "Tamanho da bolinha"**: muda só a bolinha vermelha dentro do anel, de 40% a 92%
  (padrão 68%), sem alterar o tamanho da pílula. A mudança aparece ao vivo enquanto você arrasta o controle.
  Uma marca no controle indica o padrão, e o botão ↺ volta a ele. A 92% a bolinha cobre o anel e fica cheia.
- Os efeitos de mouse em cima, clique e halo acompanham o tamanho escolhido.

### Alterado
- "Tamanho do botão" ganhou uma dica explicando que muda o botão inteiro (pílula, bolinha e engrenagem).

## [1.3.0] - build.05 - 2026-12-18

### Visual renovado
- **Nova bolinha vermelha**, no estilo "botão de gravar": núcleo com degradê suave dentro de um anel fino. Sai o
  visual brilhante antigo (reflexo em elipse e sombra pesada).
  - Mouse em cima: o núcleo cresce, o anel acende e surge um halo suave.
  - Pressionado: o núcleo encolhe.
  - Processando: um indicador gira no núcleo e um arco percorre o anel.
  - Sucesso: verde com ✓ e halo. Erro: âmbar com !.
- **Engrenagem do tema do sistema** (Yaru, vazada com anel), que combina com o estilo da bolinha. Se o tema não tiver o
  ícone, uma engrenagem desenhada é usada como reserva.
- **A opacidade agora vale só para o fundo da pílula**: a bolinha e a engrenagem ficam sempre nítidas, sem deixar o
  texto das janelas de trás vazar por elas. O fundo da pílula ficou um pouco mais denso.
- Ícone do aplicativo e ícones da bandeja atualizados para o mesmo estilo anel + núcleo.

### Alterado
- Ajustes: "Opacidade" passou a se chamar "Opacidade do fundo".

## [1.2.1] - build.04 - 2026-12-18

### Corrigido
- **"Falha na captura: O portal recusou a captura de tela"** ao clicar na bolinha vermelha com o app aberto pelo
  menu de aplicativos, na inicialização automática ou pelo atalho. Nesses casos o portal identifica o app como
  `ubuntuocr` e exige permissão de captura. Só que o diálogo de permissão do GNOME só pode ser mostrado pelo app em
  foco, e a pílula nunca recebe foco, então o pedido era negado em silêncio. Pelo terminal funcionava, porque o
  terminal já tinha permissão.

### Adicionado
- Na primeira captura, o UbuntuOCR mostra o próprio diálogo **"Permitir que o UbuntuOCR capture a tela?"**, com as
  opções *Permitir*, *Usar seletor do GNOME* e *Cancelar*. A permissão é gravada no armazenamento de permissões do
  portal (o mesmo usado pelo GNOME) e não é pedida de novo.
- **Plano B automático:** se o portal ainda recusar a captura direta, o UbuntuOCR abre o seletor nativo de captura do
  GNOME, que não depende de permissão prévia.
- Detecção do ID do app como o portal o enxerga (pelo escopo do systemd).

### Melhorado
- A janela de Ajustes, se estiver aberta, volta a aparecer depois de uma captura.

## [1.2.0] - build.03 - 2026-12-18

### Adicionado
- **Ícone na bandeja do sistema** (barra superior do Ubuntu), com menu:
  capturar texto da tela, ler imagem da área de transferência, abrir imagem, copiar o último texto de novo,
  submenu **Recentes** (os 5 últimos textos, um clique copia), histórico, mostrar/ocultar o botão flutuante,
  ajustes, sobre e sair.
- **Clique do meio no ícone da bandeja** inicia uma captura.
- O ícone da bandeja mostra o estado: processando (anel), sucesso (bolinha verde) e erro (bolinha laranja).
- Ícones próprios para a bandeja em 4 estados (`ubuntuocr-tray*.svg`).
- Ajustes › Aparência: **"Ícone na bandeja do sistema"** e **"Mostrar botão flutuante"**. Dá para usar o app só pela
  bandeja, sem a pílula na tela.
- Menu da pílula: "Ocultar botão (usar só a bandeja)".

### Segurança de uso
- O botão flutuante não pode ser ocultado com a bandeja desligada (o app ficaria inacessível). Ao desligar a
  bandeja, a pílula volta a aparecer.
- Abrir o UbuntuOCR de novo pelo menu de aplicativos traz de volta a pílula oculta.

### Pacote
- Nova dependência: `gir1.2-ayatanaappindicator3-0.1` (ou `gir1.2-appindicator3-0.1`).
- Recomenda `gnome-shell-extension-appindicator` (já vem ativa no Ubuntu).

## [1.1.0] - build.02 - 2026-12-18

### Adicionado
- **Histórico** dos últimos textos reconhecidos (padrão: 50), com busca, copiar de novo e remover itens.
  Abra pelo menu (clique direito) › Histórico ou com `ubuntuocr --history`. O arquivo fica privado (`chmod 600`).
- **Revisar texto antes de copiar** (opcional): janela para editar o texto, com contagem de palavras e o botão
  "Copiar em linha única", que remove quebras de linha e hifenização. `Ctrl+Enter` copia e fecha.
- **Ler imagem da área de transferência**: reconhece uma imagem copiada (print, navegador, etc.) ou um arquivo de
  imagem copiado no gerenciador de arquivos. Menu ou `ubuntuocr --clipboard`.
- **Abrir imagem…**: escolha um ou mais arquivos de imagem para reconhecer.
- **Arrastar e soltar**: solte arquivos de imagem, ou uma imagem vinda do navegador, sobre a pílula.
- **"Abrir com UbuntuOCR"** no gerenciador de arquivos para PNG, JPG, WebP, BMP, GIF e TIFF (`ubuntuocr foto.png`).
- **Atalho global de teclado** nos Ajustes: clique em "Definir atalho…" e pressione a combinação. Ele é cadastrado
  como atalho personalizado do GNOME, avisa se a combinação já é usada pelo sistema e pode ser removido.
- **Retorno visual** na bolinha: fica verde com ✓ quando o texto é copiado e laranja com ! quando algo falha.
- **Clique do meio** na bolinha copia o último texto de novo; também disponível no menu.
- **Dicas (tooltips)** na bolinha, na engrenagem e na pílula.
- Linhas-guia em cruz na tela de seleção, para mirar com precisão.
- Novas ações rápidas no ícone do menu de aplicativos: "Ler imagem da área de transferência" e "Histórico".
- Script `backup.sh`: gera `Backup/UbuntuOCR-build.NN-linux-amd64.tar.gz` antes de cada modificação.

### Melhorado
- Tela de seleção mais leve: a captura é convertida uma única vez, sem redesenho pesado ao mover o mouse.
- Menu de clique direito reorganizado em grupos.

## [1.0.0] - build.01 - 2026-12-18

### Adicionado
- Botão flutuante em forma de pílula translúcida, sempre no topo e visível em todas as áreas de trabalho.
- Bolinha vermelha (Executar): congela a tela e abre a seleção de área.
- Engrenagem (Ajustes): abre a janela de preferências.
- Seleção própria em tela cheia: arraste para escolher a área; `Esc` ou clique direito cancela; mostra o tamanho da seleção.
- Modo alternativo com o seletor nativo de captura do GNOME.
- OCR com Tesseract (Português + Inglês por padrão, escolha qualquer idioma instalado).
- Pré-processamento da imagem: tons de cinza, ampliação de seleções pequenas, inversão automática para texto claro em fundo escuro, autocontraste.
- Texto reconhecido copiado direto para a área de transferência, com notificação de prévia.
- Opção de manter as quebras de linha ou juntar tudo em parágrafos.
- Ajustes de opacidade, tamanho do botão, layout do texto (PSM), notificações e início automático com a sessão.
- Posição da janela memorizada entre execuções; arraste a pílula para mover.
- Menu de clique direito: Capturar texto, Ajustes, Sobre e Sair.
- Linha de comando: `ubuntuocr --capture`, `--settings`, `--quit`, `--version` (instância única).
- Funciona no GNOME em Wayland (via XWayland + xdg-desktop-portal) e em X11.
- Ícone vetorial próprio e atalho no menu de aplicativos com ações rápidas.
- Pacote `UbuntuOCR-build.01-linux-amd64.deb`.
