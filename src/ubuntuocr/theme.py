"""Tema visual do UbuntuOCR (CSS do GTK 3).

Mantém o tema do sistema (Yaru/Adwaita) e só sobrepõe o acento da marca
(vermelho da bolinha) e pequenos refinamentos de janelas, botões e listas.
Aplicado uma vez, em ``do_startup``, com prioridade de aplicativo.
"""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

_CSS = """
@define-color accent #e11d2e;
@define-color accent_hover #f43f4e;
@define-color accent_dark #b30f22;

/* Títulos de seção (Ajustes) */
.section-title {
  font-weight: bold;
  font-size: 0.82em;
  letter-spacing: 1px;
  opacity: 0.62;
  padding-bottom: 2px;
}
.section-sep { opacity: 0.5; }

/* Ação principal em vermelho, em vez do azul padrão */
button.suggested-action {
  background: @accent;
  border-color: @accent_dark;
  color: #ffffff;
  font-weight: bold;
  border-radius: 8px;
  padding: 6px 14px;
}
button.suggested-action:hover { background: @accent_hover; }
button.suggested-action:active { background: @accent_dark; }

/* Interruptores e caixas de seleção na cor da marca */
switch:checked {
  background: @accent;
  border-color: @accent_dark;
}

/* Campos e busca: cantos arredondados e foco vermelho */
entry, searchentry {
  border-radius: 8px;
}
entry:focus, searchentry:focus {
  border-color: @accent;
  box-shadow: inset 0 0 0 1px @accent;
}

/* Controles deslizantes: preenchimento na cor da marca */
scale trough {
  border-radius: 4px;
}
scale trough highlight {
  background: @accent;
  border-color: @accent;
  border-radius: 4px;
}

/* Listas (histórico): hover suave e moldura arredondada */
list row:hover {
  background: rgba(225, 29, 46, 0.07);
}
frame {
  border-radius: 10px;
}

/* Rótulo de status da revisão de texto */
.status-pill {
  background: rgba(128, 128, 128, 0.14);
  border: 1px solid rgba(128, 128, 128, 0.25);
  border-radius: 999px;
  padding: 3px 10px;
}
"""

_provider = None


def apply_theme():
    """Instala o CSS do UbuntuOCR (chamar uma vez, antes de abrir janelas)."""
    global _provider
    if _provider is not None:
        return
    _provider = Gtk.CssProvider()
    _provider.load_from_data(_CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Display.get_default().get_default_screen(),
        _provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
