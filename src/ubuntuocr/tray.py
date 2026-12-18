"""Ícone na bandeja do sistema (StatusNotifierItem via Ayatana AppIndicator).

No Ubuntu/GNOME a bandeja é fornecida pela extensão "Ubuntu AppIndicators", que vem ativada por padrão.
"""

import os
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

# a libayatana-appindicator avisa que está "deprecated" a cada uso; é só ruído no terminal
for _domain in ("libayatana-appindicator", "libappindicator"):
    GLib.log_set_handler(_domain, GLib.LogLevelFlags.LEVEL_WARNING, lambda *_a: None, None)

try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator
except (ValueError, ImportError):
    try:
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3 as AppIndicator
    except (ValueError, ImportError):
        AppIndicator = None

SYSTEM_ICON = Path("/usr/share/icons/hicolor/scalable/apps/ubuntuocr-tray.svg")
SOURCE_ICONS = Path(__file__).resolve().parent.parent.parent / "data" / "icons"
STATE_ICONS = {
    "idle": ("ubuntuocr-tray", "UbuntuOCR"),
    "busy": ("ubuntuocr-tray-busy", "Reconhecendo texto…"),
    "ok": ("ubuntuocr-tray-ok", "Texto copiado"),
    "err": ("ubuntuocr-tray-err", "Falha no reconhecimento"),
}
RECENT_COUNT = 5


def available():
    return AppIndicator is not None


class TrayIcon:
    """cb: dict com run, clipboard, open_file, repeat, history, copy_text(text),
    toggle_floating(bool), settings, about, quit."""

    def __init__(self, cb, history, floating_visible):
        self.cb = cb
        self.history = history
        self._flash_timer = 0
        self._updating = False

        self.ind = AppIndicator.Indicator.new(
            "ubuntuocr", STATE_ICONS["idle"][0],
            AppIndicator.IndicatorCategory.APPLICATION_STATUS)
        if not SYSTEM_ICON.exists() and SOURCE_ICONS.is_dir():
            # rodando direto do código-fonte
            self.ind.set_icon_theme_path(str(SOURCE_ICONS))
        self.ind.set_title("UbuntuOCR")
        self.set_state("idle")

        self.menu = Gtk.Menu()
        self.capture_item = self._item("Capturar texto da tela", "run")
        self._item("Ler imagem da área de transferência", "clipboard")
        self._item("Abrir imagem…", "open_file")
        self.menu.append(Gtk.SeparatorMenuItem())
        self.repeat_item = self._item("Copiar último texto de novo", "repeat")
        self.recent_item = Gtk.MenuItem(label="Recentes")
        self.recent_menu = Gtk.Menu()
        self.recent_item.set_submenu(self.recent_menu)
        self.menu.append(self.recent_item)
        self._item("Histórico…", "history")
        self.menu.append(Gtk.SeparatorMenuItem())
        self.floating_item = Gtk.CheckMenuItem(label="Mostrar botão flutuante")
        self.floating_item.set_active(floating_visible)
        self.floating_item.connect("toggled", self._on_floating_toggled)
        self.menu.append(self.floating_item)
        self._item("Ajustes", "settings")
        self._item("Sobre", "about")
        self.menu.append(Gtk.SeparatorMenuItem())
        self._item("Sair", "quit")
        self.menu.show_all()

        self.ind.set_menu(self.menu)
        # clique do meio no ícone da bandeja = capturar
        self.ind.set_secondary_activate_target(self.capture_item)
        self.history.listeners.append(self.refresh_recent)
        self.refresh_recent()
        self.set_visible(True)

    def _item(self, label, key):
        item = Gtk.MenuItem(label=label)
        item.connect("activate", lambda *_: self.cb[key]())
        self.menu.append(item)
        return item

    # ------------------------------------------------------------------ estado
    def set_visible(self, visible):
        self.ind.set_status(AppIndicator.IndicatorStatus.ACTIVE if visible
                            else AppIndicator.IndicatorStatus.PASSIVE)

    def set_floating_visible(self, visible):
        self._updating = True
        self.floating_item.set_active(visible)
        self._updating = False

    def set_state(self, state):
        name, desc = STATE_ICONS[state]
        self.ind.set_icon_full(name, desc)

    def show_result(self, ok):
        self.set_state("ok" if ok else "err")
        if self._flash_timer:
            GLib.source_remove(self._flash_timer)

        def back():
            self._flash_timer = 0
            self.set_state("idle")
            return False
        self._flash_timer = GLib.timeout_add(1500, back)

    def set_busy(self, busy):
        if busy:
            if self._flash_timer:
                GLib.source_remove(self._flash_timer)
                self._flash_timer = 0
            self.set_state("busy")
        elif not self._flash_timer:
            self.set_state("idle")

    # ------------------------------------------------------------------ menu
    def _on_floating_toggled(self, item):
        if not self._updating:
            self.cb["toggle_floating"](item.get_active())

    def refresh_recent(self):
        for child in self.recent_menu.get_children():
            self.recent_menu.remove(child)
        items = self.history.items[:RECENT_COUNT]
        for entry in items:
            text = " ".join(entry["text"].split())
            label = text if len(text) <= 48 else text[:47] + "…"
            mi = Gtk.MenuItem(label=label)
            mi.set_tooltip_text(entry["text"][:500])
            mi.connect("activate", lambda _i, t=entry["text"]: self.cb["copy_text"](t))
            self.recent_menu.append(mi)
        self.recent_item.set_sensitive(bool(items))
        self.repeat_item.set_sensitive(bool(items))
        self.recent_menu.show_all()


def os_has_tray_host():
    """True se há um StatusNotifierWatcher no barramento (bandeja disponível)."""
    try:
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        res = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                            "NameHasOwner", GLib.Variant("(s)", ("org.kde.StatusNotifierWatcher",)),
                            None, Gio.DBusCallFlags.NONE, 2000, None)
        return bool(res.unpack()[0])
    except Exception:  # noqa: BLE001
        return bool(os.environ.get("UBUNTUOCR_ASSUME_TRAY"))
