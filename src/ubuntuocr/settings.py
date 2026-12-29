"""Janela de Ajustes."""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
import threading

from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import ocr, shortcut, update

LANG_NAMES = {
    "por": "Português", "eng": "Inglês", "spa": "Espanhol", "fra": "Francês",
    "deu": "Alemão", "ita": "Italiano", "jpn": "Japonês", "chi_sim": "Chinês (simpl.)",
    "rus": "Russo", "ara": "Árabe", "kor": "Coreano", "nld": "Holandês",
}

PSM_OPTIONS = [
    (3, "Automático (padrão)"),
    (6, "Bloco único de texto"),
    (4, "Uma coluna de texto"),
    (7, "Uma única linha"),
    (11, "Texto esparso"),
]


class SettingsDialog(Gtk.Dialog):
    def __init__(self, parent_app, cfg, on_apply):
        super().__init__(title="Ajustes do UbuntuOCR", application=parent_app)
        self.cfg = cfg
        self.on_apply = on_apply
        self.app = parent_app
        self.update_info = None
        self.set_default_size(440, -1)
        self.set_keep_above(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("ubuntuocr")
        self.add_button("Fechar", Gtk.ResponseType.CLOSE)
        self.connect("response", lambda *_: self.destroy())

        box = self.get_content_area()
        box.set_spacing(6)
        box.set_border_width(16)

        # cabeçalho: ícone + título + subtítulo
        head = Gtk.Box(spacing=12, margin_bottom=4)
        head.pack_start(Gtk.Image.new_from_icon_name("ubuntuocr", Gtk.IconSize.DIALOG),
                        False, False, 0)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        name = Gtk.Label(xalign=0)
        name.set_markup("<b>UbuntuOCR</b>")
        sub = Gtk.Label(label="Personalize captura, OCR e aparência", xalign=0)
        sub.get_style_context().add_class("dim-label")
        titles.pack_start(name, False, False, 0)
        titles.pack_start(sub, False, False, 0)
        head.pack_start(titles, False, False, 0)
        box.add(head)

        grid = Gtk.Grid(column_spacing=16, row_spacing=12)
        box.add(grid)
        row = 0

        def label(text):
            l = Gtk.Label(label=text, xalign=0)
            l.get_style_context().add_class("dim-label")
            return l

        def section(text):
            nonlocal row
            if row:
                sep = Gtk.Separator(margin_top=6)
                sep.get_style_context().add_class("section-sep")
                grid.attach(sep, 0, row, 2, 1)
                row += 1
            l = Gtk.Label(label=text.upper(), xalign=0)
            l.get_style_context().add_class("section-title")
            grid.attach(l, 0, row, 2, 1)
            row += 1

        # --- Reconhecimento
        section("Reconhecimento")
        grid.attach(label("Idiomas"), 0, row, 1, 1)
        langs_box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                                column_spacing=8, row_spacing=4, hexpand=True)
        self.lang_checks = {}
        installed = ocr.available_languages()
        for code in installed:
            cb = Gtk.CheckButton(label=LANG_NAMES.get(code, code))
            cb.set_tooltip_text(code)
            cb.set_active(code in cfg["languages"])
            cb.connect("toggled", self.on_lang_toggled)
            self.lang_checks[code] = cb
            langs_box.add(cb)
        if not installed:
            langs_box.add(Gtk.Label(label="Tesseract não encontrado"))
        grid.attach(langs_box, 1, row, 1, 1)
        row += 1

        grid.attach(label("Layout do texto"), 0, row, 1, 1)
        self.psm = Gtk.ComboBoxText()
        for value, text in PSM_OPTIONS:
            self.psm.append(str(value), text)
        self.psm.set_active_id(str(cfg["psm"]))
        if self.psm.get_active_id() is None:
            self.psm.set_active(0)
        self.psm.connect("changed", lambda c: self.update("psm", int(c.get_active_id())))
        grid.attach(self.psm, 1, row, 1, 1)
        row += 1

        row = self.switch_row(grid, row, label, "Manter quebras de linha", "keep_line_breaks")
        row = self.switch_row(grid, row, label, "Ampliar seleções pequenas", "upscale")

        # --- Captura
        section("Captura")
        grid.attach(label("Modo de seleção"), 0, row, 1, 1)
        self.mode = Gtk.ComboBoxText()
        self.mode.append("overlay", "Seleção do UbuntuOCR")
        self.mode.append("gnome", "Seletor nativo do GNOME")
        self.mode.set_active_id(cfg["selection_mode"])
        self.mode.connect("changed", lambda c: self.update("selection_mode", c.get_active_id()))
        grid.attach(self.mode, 1, row, 1, 1)
        row += 1
        row = self.switch_row(grid, row, label, "Notificar ao copiar", "notify")
        row = self.switch_row(grid, row, label, "Revisar texto antes de copiar", "show_result",
                              "Abre uma janela para editar o texto reconhecido")
        row = self.switch_row(grid, row, label, "Guardar histórico", "history",
                              "Mantém os últimos textos reconhecidos (menu › Histórico)")

        # --- Aparência
        section("Aparência")
        row = self.switch_row(grid, row, label, "Ícone na bandeja do sistema", "tray",
                              "Mostra o UbuntuOCR na barra superior, com menu de acesso rápido")
        row = self.switch_row(grid, row, label, "Mostrar botão flutuante", "show_floating",
                              "Desligue para usar só o ícone da bandeja (exige a bandeja ligada)")
        grid.attach(label("Opacidade do fundo"), 0, row, 1, 1)
        op = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.3, 1.0, 0.05)
        op.add_mark(0.85, Gtk.PositionType.BOTTOM, None)
        op.set_value(cfg["opacity"])
        op.set_hexpand(True)
        op.set_value_pos(Gtk.PositionType.RIGHT)
        op.connect("format-value", lambda _s, v: f"{int(round(v * 100))}%")
        op.connect("value-changed", lambda s: self.update("opacity", round(s.get_value(), 2)))
        grid.attach(op, 1, row, 1, 1)
        row += 1

        grid.attach(label("Tamanho do botão"), 0, row, 1, 1)
        sz = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 28, 80, 2)
        sz.add_mark(46, Gtk.PositionType.BOTTOM, None)
        sz.set_value(cfg["button_size"])
        sz.set_value_pos(Gtk.PositionType.RIGHT)
        sz.connect("format-value", lambda _s, v: f"{int(v)} px")
        sz.connect("value-changed", lambda s: self.update("button_size", int(s.get_value())))
        sz.set_tooltip_text("Muda o tamanho do botão inteiro (botão de captura e engrenagem)")
        grid.attach(sz, 1, row, 1, 1)
        row += 1

        dot_label = label("Arredondamento do botão")
        dot_label.set_tooltip_text("40% = botão mais quadrado; 92% = quase redondo. O tamanho não muda")
        grid.attach(dot_label, 0, row, 1, 1)
        dot_box = Gtk.Box(spacing=6)
        dot = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 40, 92, 1)
        dot.set_value(round(cfg.get("corner_scale", cfg.get("dot_scale", 0.68)) * 100))
        dot.set_hexpand(True)
        dot.set_value_pos(Gtk.PositionType.RIGHT)
        dot.add_mark(68, Gtk.PositionType.BOTTOM, None)
        dot.set_tooltip_text("40% = botão mais quadrado; 92% = quase redondo. O tamanho não muda")
        dot.connect("format-value", lambda _s, v: f"{int(v)}%")
        dot.connect("value-changed", lambda s: self.update("corner_scale", round(s.get_value() / 100, 2)))
        reset = Gtk.Button.new_from_icon_name("edit-undo-symbolic", Gtk.IconSize.BUTTON)
        reset.set_tooltip_text("Voltar ao arredondamento padrão (68%)")
        reset.set_valign(Gtk.Align.CENTER)
        reset.get_style_context().add_class("flat")
        reset.connect("clicked", lambda *_: dot.set_value(68))
        dot_box.pack_start(dot, True, True, 0)
        dot_box.pack_start(reset, False, False, 0)
        grid.attach(dot_box, 1, row, 1, 1)
        row += 1

        # --- Sistema
        section("Sistema")
        row = self.switch_row(grid, row, label, "Iniciar com o sistema", "autostart")

        grid.attach(label("Atalho global"), 0, row, 1, 1)
        sc_box = Gtk.Box(spacing=6)
        self.sc_button = Gtk.Button()
        self.sc_button.set_tooltip_text("Clique e pressione a combinação de teclas desejada")
        self.sc_button.connect("clicked", self.on_record_shortcut)
        self.sc_clear = Gtk.Button.new_from_icon_name("edit-clear-symbolic", Gtk.IconSize.BUTTON)
        self.sc_clear.set_tooltip_text("Remover atalho")
        self.sc_clear.connect("clicked", self.on_clear_shortcut)
        sc_box.pack_start(self.sc_button, False, False, 0)
        sc_box.pack_start(self.sc_clear, False, False, 0)
        grid.attach(sc_box, 1, row, 1, 1)
        row += 1
        self.recording = False
        self.refresh_shortcut()
        if not shortcut.supported():
            self.sc_button.set_sensitive(False)
            self.sc_button.set_label("Indisponível fora do GNOME")
            self.sc_clear.set_sensitive(False)

        # --- Atualização
        section("Atualização")
        grid.attach(label("Versão instalada"), 0, row, 1, 1)
        grid.attach(Gtk.Label(label=update.label(update.INSTALLED_TAG), xalign=0), 1, row, 1, 1)
        row += 1
        upd_box = Gtk.Box(spacing=6)
        self.check_btn = Gtk.Button(label="Verificar atualizações")
        self.check_btn.connect("clicked", lambda *_: self.check_updates())
        self.update_btn = Gtk.Button(label="Atualizar")
        self.update_btn.get_style_context().add_class("suggested-action")
        self.update_btn.set_no_show_all(True)
        self.update_btn.connect("clicked", lambda *_: self.install_update())
        upd_box.pack_start(self.check_btn, False, False, 0)
        upd_box.pack_start(self.update_btn, False, False, 0)
        grid.attach(upd_box, 1, row, 1, 1)
        row += 1
        self.update_status = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        self.update_status.get_style_context().add_class("dim-label")
        grid.attach(self.update_status, 1, row, 1, 1)
        row += 1

        tip = Gtk.Label(xalign=0, wrap=True, max_width_chars=52)
        tip.set_markup("<small>Dicas: arraste o botão para movê-lo • clique direito abre o menu • "
                       "clique do meio no botão de captura copia o último texto • solte uma imagem "
                       "no botão para ler o texto dela.</small>")
        tip.get_style_context().add_class("dim-label")
        tip.set_margin_top(10)
        box.add(tip)
        self.show_all()

    # ------------------------------------------------------------------ atualização
    def _bg(self, work, done):
        def run():
            try:
                result, error = work(), None
            except Exception as e:  # noqa: BLE001
                result, error = None, str(e) or e.__class__.__name__
            GLib.idle_add(done, result, error)
        threading.Thread(target=run, daemon=True).start()

    def check_updates(self):
        self.check_btn.set_sensitive(False)
        self.update_btn.hide()
        self.update_status.set_text("Consultando o GitHub…")
        self._bg(update.published_version, self._checked)

    def _checked(self, info, error):
        self.check_btn.set_sensitive(True)
        if error:
            self.update_status.set_text(f"Não foi possível consultar o GitHub: {error}")
            return False
        self.update_info = info
        self.update_status.set_text(update.message(info["tag"]))
        # o botão só aparece com versão mais nova E instalador .deb com SHA-256
        if update.is_newer(info["tag"]) and info["url"]:
            self.update_btn.show()
        return False

    def install_update(self):
        self.update_btn.set_sensitive(False)
        self.check_btn.set_sensitive(False)
        self.update_status.set_text(f"Baixando {update.label(self.update_info['tag'])} e conferindo…")
        self._bg(lambda: update.download_and_install(self.update_info), self._installed)

    def _installed(self, _result, error):
        if error:
            self.update_status.set_text(error)
            self.update_btn.set_sensitive(True)
            self.check_btn.set_sensitive(True)
            return False
        self.update_status.set_text("Atualizado. Reabrindo o UbuntuOCR…")
        GLib.timeout_add(800, lambda: self.app.restart() and False)
        return False

    def switch_row(self, grid, row, label, text, key, tooltip=None):
        lbl = label(text)
        if tooltip:
            lbl.set_tooltip_text(tooltip)
        grid.attach(lbl, 0, row, 1, 1)
        sw = Gtk.Switch(halign=Gtk.Align.START, active=bool(self.cfg[key]))
        self.switches = getattr(self, "switches", {})
        self.switches[key] = sw
        if tooltip:
            sw.set_tooltip_text(tooltip)
        sw.connect("notify::active", lambda s, _p: self.update(key, s.get_active()))
        grid.attach(sw, 1, row, 1, 1)
        return row + 1

    def sync_switch(self, key, value):
        """Atualiza um interruptor quando a opção muda por fora (ex.: menu da bandeja)."""
        sw = getattr(self, "switches", {}).get(key)
        if sw is not None and sw.get_active() != bool(value):
            self._syncing = True
            sw.set_active(bool(value))
            self._syncing = False

    # ------------------------------------------------------------------ atalho global
    def refresh_shortcut(self):
        accel = shortcut.current()
        if accel:
            key, mods = Gtk.accelerator_parse(accel)
            self.sc_button.set_label(Gtk.accelerator_get_label(key, mods) or accel)
        else:
            self.sc_button.set_label("Definir atalho…")
        self.sc_clear.set_sensitive(bool(accel))

    def on_record_shortcut(self, _btn):
        if self.recording:
            return
        self.recording = True
        self.sc_button.set_label("Pressione as teclas… (Esc cancela)")
        seat = Gdk.Display.get_default().get_default_seat()
        seat.grab(self.get_window(), Gdk.SeatCapabilities.KEYBOARD, False, None, None, None)
        self._key_handler = self.connect("key-press-event", self.on_shortcut_key)

    def _stop_recording(self):
        self.recording = False
        self.disconnect(self._key_handler)
        Gdk.Display.get_default().get_default_seat().ungrab()
        self.refresh_shortcut()

    def on_shortcut_key(self, _w, event):
        mods = event.state & Gtk.accelerator_get_default_mod_mask()
        keyval = Gdk.keyval_to_lower(event.keyval)
        if keyval in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Control_L, Gdk.KEY_Control_R,
                      Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R,
                      Gdk.KEY_Meta_L, Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift):
            return True  # aguarda a tecla principal
        if keyval == Gdk.KEY_Escape and not mods:
            self._stop_recording()
            return True
        if keyval == Gdk.KEY_BackSpace and not mods:
            self._stop_recording()
            self.on_clear_shortcut()
            return True
        if not mods and not (Gdk.KEY_F1 <= keyval <= Gdk.KEY_F35 or keyval == Gdk.KEY_Print):
            self.sc_button.set_label("Use Ctrl, Alt, Shift ou Super + tecla")
            return True
        accel = Gtk.accelerator_name(keyval, mods)
        self._stop_recording()
        used = shortcut.conflicts(accel)
        if used and not self.confirm(f"Esse atalho já é usado pelo GNOME ({', '.join(used[:3])}). "
                                     "Usar mesmo assim?"):
            return True
        try:
            shortcut.register(accel)
        except Exception as e:  # noqa: BLE001
            self.sc_button.set_label(str(e))
            return True
        self.refresh_shortcut()
        return True

    def on_clear_shortcut(self, *_):
        shortcut.unregister()
        self.refresh_shortcut()

    def confirm(self, text):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                                buttons=Gtk.ButtonsType.YES_NO, text=text)
        ok = dlg.run() == Gtk.ResponseType.YES
        dlg.destroy()
        return ok

    def on_lang_toggled(self, _cb):
        langs = [c for c, cb in self.lang_checks.items() if cb.get_active()]
        if not langs:
            # pelo menos um idioma precisa ficar marcado
            _cb.set_active(True)
            return
        # mantém a ordem: português primeiro se houver
        langs.sort(key=lambda c: (c != "por", c != "eng", c))
        self.update("languages", langs)

    def update(self, key, value):
        if getattr(self, "_syncing", False):
            return
        self.cfg[key] = value
        self.on_apply(key)
