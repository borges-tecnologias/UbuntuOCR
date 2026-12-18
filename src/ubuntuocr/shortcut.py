"""Registro do atalho global como "atalho personalizado" do GNOME (gsettings).

O GNOME no Wayland não permite que apps capturem teclas globalmente; por isso o atalho
é cadastrado nas configurações do próprio GNOME e executa `ubuntuocr --capture`.
"""

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio  # noqa: E402

BASE_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
ITEM_SCHEMA = BASE_SCHEMA + ".custom-keybinding"
ITEM_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ubuntuocr/"
COMMAND = "ubuntuocr --capture"
DEFAULT = "<Shift><Super>t"


def supported():
    src = Gio.SettingsSchemaSource.get_default()
    return bool(src and src.lookup(BASE_SCHEMA, True) and src.lookup(ITEM_SCHEMA, True))


def current():
    """Retorna o atalho registrado (ex.: '<Shift><Super>t') ou None."""
    if not supported():
        return None
    base = Gio.Settings.new(BASE_SCHEMA)
    if ITEM_PATH not in base.get_strv("custom-keybindings"):
        return None
    item = Gio.Settings.new_with_path(ITEM_SCHEMA, ITEM_PATH)
    return item.get_string("binding") or None


def register(accel):
    if not supported():
        raise RuntimeError("Este ambiente não é o GNOME; configure o atalho manualmente.")
    item = Gio.Settings.new_with_path(ITEM_SCHEMA, ITEM_PATH)
    item.set_string("name", "UbuntuOCR - Capturar texto")
    item.set_string("command", COMMAND)
    item.set_string("binding", accel)
    base = Gio.Settings.new(BASE_SCHEMA)
    paths = base.get_strv("custom-keybindings")
    if ITEM_PATH not in paths:
        base.set_strv("custom-keybindings", paths + [ITEM_PATH])
    Gio.Settings.sync()


def unregister():
    if not supported():
        return
    base = Gio.Settings.new(BASE_SCHEMA)
    paths = base.get_strv("custom-keybindings")
    if ITEM_PATH in paths:
        base.set_strv("custom-keybindings", [p for p in paths if p != ITEM_PATH])
    item = Gio.Settings.new_with_path(ITEM_SCHEMA, ITEM_PATH)
    for key in ("name", "command", "binding"):
        item.reset(key)
    Gio.Settings.sync()


def conflicts(accel):
    """Lista ações do GNOME que já usam esse atalho (verificação simples)."""
    found = []
    src = Gio.SettingsSchemaSource.get_default()
    for schema_id in ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings",
                      "org.gnome.mutter.keybindings", "org.gnome.settings-daemon.plugins.media-keys"):
        schema = src.lookup(schema_id, True) if src else None
        if not schema:
            continue
        s = Gio.Settings.new(schema_id)
        for key in schema.list_keys():
            try:
                v = s.get_value(key).unpack()
            except Exception:  # noqa: BLE001
                continue
            vals = v if isinstance(v, list) else [v]
            if any(isinstance(x, str) and x.lower() == accel.lower() for x in vals):
                found.append(f"{schema_id.rsplit('.', 1)[-1]}: {key}")
    return found
