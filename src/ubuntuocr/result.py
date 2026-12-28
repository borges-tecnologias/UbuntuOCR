"""Janela para revisar/editar o texto reconhecido antes de copiar."""

import re

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402


def single_line(text):
    text = re.sub(r"-\n(?=\w)", "", text)
    return re.sub(r"\s+", " ", text).strip()


class ResultWindow(Gtk.Window):
    def __init__(self, app, text, on_copy):
        super().__init__(application=app, title="Texto reconhecido")
        self.on_copy = on_copy
        self.set_default_size(520, 340)
        self.set_icon_name("ubuntuocr")
        self.set_keep_above(True)
        self.set_position(Gtk.WindowPosition.MOUSE)

        header = Gtk.HeaderBar(title="Texto reconhecido", show_close_button=True)
        self.status = Gtk.Label()
        self.status.get_style_context().add_class("status-pill")
        header.pack_start(self.status)
        self.set_titlebar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, border_width=12)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=10, right_margin=10,
                                 top_margin=8, bottom_margin=8)
        self.view.get_buffer().set_text(text)
        self.view.get_buffer().connect("changed", lambda *_: self.update_status())
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.view)
        frame = Gtk.Frame()
        frame.add(scroll)
        box.pack_start(frame, True, True, 0)

        buttons = Gtk.Box(spacing=8)
        one = Gtk.Button(label="Copiar em linha única", image=Gtk.Image.new_from_icon_name(
            "edit-copy-symbolic", Gtk.IconSize.BUTTON))
        one.set_tooltip_text("Remove as quebras de linha e hifenizações")
        one.connect("clicked", lambda *_: self.copy(single_line(self.get_text())))
        close = Gtk.Button(label="Fechar")
        close.connect("clicked", lambda *_: self.destroy())
        copy = Gtk.Button(label="Copiar")
        copy.get_style_context().add_class("suggested-action")
        copy.connect("clicked", lambda *_: self.copy(self.get_text()))
        buttons.pack_start(one, False, False, 0)
        buttons.pack_end(copy, False, False, 0)
        buttons.pack_end(close, False, False, 0)
        box.pack_start(buttons, False, False, 0)
        self.add(box)

        self.connect("key-press-event", self.on_key)
        self.update_status()
        self.show_all()
        copy.grab_focus()

    def get_text(self):
        buf = self.view.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

    def update_status(self, msg=None):
        if msg:
            self.status.set_text(msg)
            return
        t = self.get_text()
        self.status.set_text(f"{len(t.split())} palavras · {len(t)} caracteres")

    def copy(self, text):
        if text.strip():
            self.on_copy(text)
            self.update_status("✓ Copiado")

    def on_key(self, _w, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if ctrl and event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.copy(self.get_text())
            self.destroy()
            return True
        return False
