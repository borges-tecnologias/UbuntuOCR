"""Captura de tela via xdg-desktop-portal (funciona em Wayland e X11)."""

import os
import re
import secrets
from urllib.parse import unquote, urlparse

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
STORE_BUS = "org.freedesktop.impl.portal.PermissionStore"
STORE_PATH = "/org/freedesktop/impl/portal/PermissionStore"
STORE_IFACE = "org.freedesktop.impl.portal.PermissionStore"

# Códigos de resposta do portal
OK, CANCELLED, FAILED = 0, 1, 2

# Mesmas regras do xdg-desktop-portal para descobrir o ID de um app não-sandbox
# (https://systemd.io/DESKTOP_ENVIRONMENTS/):
#   app[-<launcher>]-<ApplicationID>-<RANDOM>.scope
#   app[-<launcher>]-<ApplicationID>[@<RANDOM>].service
_UNIT_RE = (re.compile(r"^app-(?:[A-Za-z0-9]+-)?(.+?)(?:-[A-Za-z0-9]*)(?:\.scope|\.service)$"),
            re.compile(r"^app-(?:[A-Za-z0-9]+-)?(.+?)(?:@[A-Za-z0-9]*)?(?:\.scope|\.service)$"))


def portal_app_id():
    """ID com que o portal enxerga este processo ('' quando aberto pelo terminal)."""
    try:
        with open("/proc/self/cgroup", encoding="utf-8") as f:
            line = next((l for l in f if l.startswith("0::")), "")
    except OSError:
        return ""
    unit = line.strip().rsplit("/", 1)[-1]
    for rx in _UNIT_RE:
        m = rx.match(unit)
        if m:
            # o systemd escapa "-" no ID como \x2d
            return re.sub(r"\\x([0-9a-fA-F]{2})", lambda x: chr(int(x.group(1), 16)), m.group(1))
    return ""


def _store_call(method, params, reply_type=None):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return bus.call_sync(STORE_BUS, STORE_PATH, STORE_IFACE, method, params,
                         GLib.VariantType.new(reply_type) if reply_type else None,
                         Gio.DBusCallFlags.NONE, 3000, None)


def screenshot_allowed(app_id):
    """True/False conforme a permissão salva; None se nunca foi decidido."""
    try:
        perms = _store_call("Lookup", GLib.Variant("(ss)", ("screenshot", "screenshot")),
                            "(a{sas}v)").unpack()[0]
    except GLib.Error:
        return None  # tabela ainda não existe
    if app_id not in perms:
        return None
    return "yes" in perms[app_id]


def allow_screenshot(app_id):
    """Grava 'yes' para o app na tabela de permissões de captura do portal."""
    _store_call("SetPermission", GLib.Variant("(sbssas)", ("screenshot", True, "screenshot", app_id, ["yes"])))


class CaptureError(Exception):
    pass


def take_screenshot(interactive, callback):
    """Pede uma captura ao portal. callback(path, error, code) é chamado no loop GTK.

    interactive=False -> tela inteira silenciosa (usada pela seleção própria do app).
    interactive=True  -> abre o seletor nativo do GNOME; o resultado já vem recortado.
    """
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as e:
        callback(None, f"Sem barramento D-Bus de sessão: {e.message}", FAILED)
        return

    token = "ubuntuocr_" + secrets.token_hex(6)
    sender = bus.get_unique_name()[1:].replace(".", "_")
    request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
    state = {"sub": 0}

    def on_response(_conn, _sender, _path, _iface, _signal, params):
        bus.signal_unsubscribe(state["sub"])
        code, results = params.unpack()
        if code != OK:
            callback(None, None if code == CANCELLED else "O portal recusou a captura de tela.", code)
            return
        uri = results.get("uri", "")
        path = unquote(urlparse(uri).path) if uri else ""
        if not path or not os.path.exists(path):
            callback(None, "O portal não retornou a imagem da captura.", FAILED)
            return
        callback(path, None, OK)

    state["sub"] = bus.signal_subscribe(
        PORTAL_BUS, "org.freedesktop.portal.Request", "Response", request_path,
        None, Gio.DBusSignalFlags.NO_MATCH_RULE, on_response)

    options = {
        "handle_token": GLib.Variant("s", token),
        "interactive": GLib.Variant("b", bool(interactive)),
    }

    def on_called(source, res):
        try:
            source.call_finish(res)
        except GLib.Error as e:
            bus.signal_unsubscribe(state["sub"])
            callback(None, f"Falha ao chamar o portal de captura: {e.message}", FAILED)

    bus.call(PORTAL_BUS, PORTAL_PATH, "org.freedesktop.portal.Screenshot", "Screenshot",
             GLib.Variant("(sa{sv})", ("", options)), None, Gio.DBusCallFlags.NONE,
             -1, None, on_called)
