"""Histórico de textos reconhecidos (~/.local/share/ubuntuocr/history.json) e sua janela."""

import json
import os
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "ubuntuocr"
HISTORY_FILE = DATA_DIR / "history.json"


class History:
    def __init__(self, limit=50):
        self.limit = limit
        self.items = []  # mais recente primeiro: {"text", "time", "source"}
        self.listeners = []
        self.load()

    def load(self):
        try:
            with open(HISTORY_FILE, encoding="utf-8") as f:
                data = json.load(f)
            self.items = [i for i in data if isinstance(i, dict) and i.get("text")]
        except (OSError, ValueError):
            self.items = []

    def save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = HISTORY_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.items[: self.limit], f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)  # pode conter dados sensíveis
        os.replace(tmp, HISTORY_FILE)

    def add(self, text, source="tela"):
        self.items = [i for i in self.items if i["text"] != text]
        self.items.insert(0, {"text": text, "time": time.time(), "source": source})
        del self.items[self.limit:]
        self.save()
        self._changed()

    def remove(self, item):
        if item in self.items:
            self.items.remove(item)
            self.save()
            self._changed()

    def clear(self):
        self.items = []
        self.save()
        self._changed()

    def last(self):
        return self.items[0]["text"] if self.items else None

    def _changed(self):
        for cb in list(self.listeners):
            cb()


def _when(ts):
    t = time.localtime(ts)
    if time.strftime("%Y%m%d", t) == time.strftime("%Y%m%d"):
        return time.strftime("hoje, %H:%M", t)
    return time.strftime("%d/%m/%Y %H:%M", t)


class HistoryWindow(Gtk.Window):
    def __init__(self, app, history, on_copy):
        super().__init__(application=app, title="Histórico do UbuntuOCR")
        self.history = history
        self.on_copy = on_copy
        self.set_default_size(560, 520)
        self.set_icon_name("ubuntuocr")
        self.set_keep_above(True)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.header = Gtk.HeaderBar(title="Histórico", show_close_button=True)
        header = self.header
        header.set_subtitle("Clique em um item para copiar de novo")
        clear = Gtk.Button.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
        clear.set_tooltip_text("Limpar histórico")
        clear.connect("clicked", self.on_clear)
        header.pack_end(clear)
        self.set_titlebar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        self.search = Gtk.SearchEntry(placeholder_text="Buscar no histórico…")
        self.search.connect("search-changed", lambda *_: self.listbox.invalidate_filter())
        box.pack_start(self.search, False, False, 0)

        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.listbox.set_filter_func(self.filter_row)
        self.listbox.set_placeholder(self._placeholder())
        self.listbox.connect("row-activated", lambda _l, row: self.copy(row.item))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.listbox)
        frame = Gtk.Frame()
        frame.add(scroll)
        box.pack_start(frame, True, True, 0)
        self.add(box)

        self.history.listeners.append(self.refresh)
        self.connect("destroy", lambda *_: self.history.listeners.remove(self.refresh))
        self.connect("key-press-event", self.on_key)
        self.refresh()
        self.show_all()

    def _placeholder(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=32)
        icon = Gtk.Image.new_from_icon_name("text-x-generic-symbolic", Gtk.IconSize.DIALOG)
        icon.set_opacity(0.45)
        box.pack_start(icon, False, False, 0)
        l = Gtk.Label(label="Nenhum texto no histórico ainda.")
        l.get_style_context().add_class("dim-label")
        box.pack_start(l, False, False, 0)
        box.show_all()
        return box

    def on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return self.search.handle_event(event)

    def filter_row(self, row):
        q = self.search.get_text().strip().lower()
        return not q or q in row.item["text"].lower()

    def refresh(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        for item in self.history.items:
            self.listbox.add(self._row(item))
        self.listbox.show_all()
        n = len(self.history.items)
        self.header.set_subtitle(
            f"{n} texto{'s' if n != 1 else ''} • clique em um item para copiar de novo")

    _SOURCE_ICONS = {
        "tela": "display-symbolic",
        "arquivo": "document-open-symbolic",
        "área de transferência": "edit-paste-symbolic",
        "arrastar e soltar": "folder-drag-into-symbolic",
    }

    def _row(self, item):
        row = Gtk.ListBoxRow()
        row.item = item
        row.get_style_context().add_class("history-row")
        hbox = Gtk.Box(spacing=10, margin=10)
        icon = Gtk.Image.new_from_icon_name(
            self._SOURCE_ICONS.get(item.get("source", "tela"), "text-x-generic-symbolic"),
            Gtk.IconSize.BUTTON)
        icon.set_tooltip_text(item.get("source", "tela"))
        icon.set_valign(Gtk.Align.START)
        hbox.pack_start(icon, False, False, 0)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text = item["text"]
        preview = text if len(text) < 400 else text[:400] + "…"
        lbl = Gtk.Label(label=preview, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR,
                        lines=4, ellipsize=Pango.EllipsizeMode.END, selectable=False)
        meta = Gtk.Label(xalign=0)
        n = len(text.split())
        meta.set_markup(f"<small>{GLib.markup_escape_text(_when(item.get('time', 0)))} · "
                        f"{n} palavra{'s' if n != 1 else ''} · {item.get('source', 'tela')}</small>")
        meta.get_style_context().add_class("dim-label")
        vbox.pack_start(lbl, False, False, 0)
        vbox.pack_start(meta, False, False, 0)
        hbox.pack_start(vbox, True, True, 0)

        copy = Gtk.Button.new_from_icon_name("edit-copy-symbolic", Gtk.IconSize.BUTTON)
        copy.set_tooltip_text("Copiar")
        copy.set_valign(Gtk.Align.CENTER)
        copy.get_style_context().add_class("flat")
        copy.connect("clicked", lambda *_: self.copy(item))
        delete = Gtk.Button.new_from_icon_name("edit-delete-symbolic", Gtk.IconSize.BUTTON)
        delete.set_tooltip_text("Remover")
        delete.set_valign(Gtk.Align.CENTER)
        delete.get_style_context().add_class("flat")
        delete.connect("clicked", lambda *_: self.history.remove(item))
        hbox.pack_end(delete, False, False, 0)
        hbox.pack_end(copy, False, False, 0)
        row.add(hbox)
        return row

    def copy(self, item):
        self.on_copy(item["text"])

    def on_clear(self, *_):
        if not self.history.items:
            return
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.YES_NO, text="Limpar todo o histórico?")
        dlg.format_secondary_text("Essa ação não pode ser desfeita.")
        if dlg.run() == Gtk.ResponseType.YES:
            self.history.clear()
        dlg.destroy()
