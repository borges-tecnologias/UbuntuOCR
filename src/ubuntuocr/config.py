"""Leitura e gravação das preferências do usuário (~/.config/ubuntuocr/config.json)."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ubuntuocr"
CONFIG_FILE = CONFIG_DIR / "config.json"
AUTOSTART_FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / "ubuntuocr.desktop"
SYSTEM_DESKTOP_FILE = Path("/usr/share/applications/ubuntuocr.desktop")

DEFAULTS = {
    "languages": ["por", "eng"],   # idiomas do Tesseract
    "selection_mode": "overlay",   # "overlay" (seleção própria) ou "gnome" (seletor nativo do GNOME)
    "opacity": 0.85,               # opacidade do botão flutuante (0.3 a 1.0)
    "button_size": 46,             # tamanho do botão inteiro (lado do tile de captura) em pixels
    "corner_scale": 0.68,          # arredondamento dos cantos do botão: 0.40 quadrado, 0.92 quase redondo
    "upscale": True,               # amplia seleções pequenas para melhorar o OCR
    "keep_line_breaks": True,      # mantém quebras de linha; se False, junta em um parágrafo
    "psm": 3,                      # modo de segmentação de página do Tesseract
    "notify": True,                # mostra notificação após copiar
    "show_result": False,          # abre janela para revisar/editar o texto após o OCR
    "history": True,               # guarda os textos reconhecidos no histórico
    "history_limit": 50,           # quantidade máxima de itens no histórico
    "update_notified": "",         # última versão nova já avisada ao abrir (uma vez por versão)
    "autostart": False,            # inicia com a sessão
    "tray": True,                  # ícone na bandeja do sistema
    "show_floating": True,         # mostra o botão flutuante (pode ficar só na bandeja)
    "position": None,              # [x, y] da janela flutuante
}


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("corner_scale", data.get("dot_scale", DEFAULTS["corner_scale"]))  # migra build.06
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_FILE)


def set_autostart(enabled):
    if enabled:
        AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
        if SYSTEM_DESKTOP_FILE.exists():
            text = SYSTEM_DESKTOP_FILE.read_text(encoding="utf-8")
        else:
            text = ("[Desktop Entry]\nType=Application\nName=UbuntuOCR\n"
                    "Exec=ubuntuocr\nIcon=ubuntuocr\n")
        if "X-GNOME-Autostart-enabled" not in text:
            text = text.rstrip("\n") + "\nX-GNOME-Autostart-enabled=true\n"
        AUTOSTART_FILE.write_text(text, encoding="utf-8")
    else:
        try:
            AUTOSTART_FILE.unlink()
        except FileNotFoundError:
            pass
