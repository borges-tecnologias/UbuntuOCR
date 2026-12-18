"""Janela flutuante translúcida com a bolinha vermelha (Executar) e a engrenagem (Ajustes)."""

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

PAD = 7
GAP = 8
FLASH_MS = 1300

# cores da bolinha: (centro, meio, borda)
COLORS = {
    "idle":  ((0.98, 0.36, 0.36), (0.88, 0.10, 0.14), (0.60, 0.03, 0.07)),
    "hover": ((1.00, 0.45, 0.45), (0.96, 0.14, 0.18), (0.70, 0.04, 0.08)),
    "ok":    ((0.45, 0.92, 0.55), (0.13, 0.72, 0.33), (0.04, 0.45, 0.18)),
    "err":   ((1.00, 0.78, 0.40), (0.96, 0.55, 0.10), (0.68, 0.33, 0.02)),
}


class FloatingButton(Gtk.Window):
    """callbacks: dict com run, settings, moved(x, y), repeat, history, clipboard,
    open_file, drop_files(list[path]), drop_pixbuf(pixbuf), about, quit."""

    def __init__(self, app, callbacks):
        super().__init__(application=app, type=Gtk.WindowType.TOPLEVEL)
        self.cb = callbacks
        self.size = 46
        self.hover = None        # "run" | "gear" | None
        self.pressed = None
        self.press_pos = None
        self.busy = False
        self.phase = 0.0
        self.flash = None        # "ok" | "err" | None
        self.drop_hover = False
        self._anim = 0
        self._flash_timer = 0
        self._move_timer = 0

        self.set_title("UbuntuOCR")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_app_paintable(True)
        self.set_accept_focus(False)
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)

        area = Gtk.DrawingArea()
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        area.connect("draw", self.on_draw)
        area.connect("button-press-event", self.on_press)
        area.connect("button-release-event", self.on_release)
        area.connect("motion-notify-event", self.on_motion)
        area.connect("leave-notify-event", self.on_leave)
        area.set_has_tooltip(True)
        area.connect("query-tooltip", self.on_tooltip)
        self.area = area
        self.add(area)
        self.connect("configure-event", self.on_configure)

        # arrastar e soltar: arquivos de imagem ou imagem direto de um navegador
        targets = [Gtk.TargetEntry.new("text/uri-list", 0, 0)]
        area.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.COPY)
        area.drag_dest_add_image_targets()
        area.drag_dest_add_uri_targets()
        area.connect("drag-data-received", self.on_drag_data)
        area.connect("drag-motion", self.on_drag_motion)
        area.connect("drag-leave", self.on_drag_leave)

        self.menu = self._build_menu()

    def _build_menu(self):
        menu = Gtk.Menu()
        entries = (
            ("Capturar texto da tela", "run"),
            ("Ler imagem da área de transferência", "clipboard"),
            ("Abrir imagem…", "open_file"),
            (None, None),
            ("Copiar último texto de novo", "repeat"),
            ("Histórico…", "history"),
            (None, None),
            ("Ocultar botão (usar só a bandeja)", "hide"),
            ("Ajustes", "settings"),
            ("Sobre", "about"),
            ("Sair", "quit"),
        )
        for label, key in entries:
            if label is None:
                menu.append(Gtk.SeparatorMenuItem())
                continue
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _i, k=key: self.cb[k]())
            menu.append(item)
        menu.show_all()
        return menu

    # ------------------------------------------------------------------ geometry
    def apply_size(self, size):
        self.size = int(size)
        gear = self.gear_size()
        w = PAD * 2 + self.size + GAP + gear
        h = PAD * 2 + self.size
        self.area.set_size_request(w, h)
        self.resize(w, h)
        self.area.queue_draw()

    def gear_size(self):
        return max(20, int(self.size * 0.62))

    def run_center(self):
        return PAD + self.size / 2, PAD + self.size / 2

    def gear_center(self):
        g = self.gear_size()
        return PAD + self.size + GAP + g / 2, PAD + self.size / 2

    def hit(self, x, y):
        cx, cy = self.run_center()
        if math.hypot(x - cx, y - cy) <= self.size / 2:
            return "run"
        gx, gy = self.gear_center()
        if math.hypot(x - gx, y - gy) <= self.gear_size() / 2 + 2:
            return "gear"
        return None

    # ------------------------------------------------------------------ states
    def set_busy(self, busy):
        self.busy = busy
        if busy:
            self.flash = None
        if busy and not self._anim:
            self._anim = GLib.timeout_add(30, self._tick)
        elif not busy and self._anim:
            GLib.source_remove(self._anim)
            self._anim = 0
        self.area.queue_draw()

    def show_result(self, ok):
        """Pisca verde (sucesso) ou laranja (falha) por um instante."""
        self.flash = "ok" if ok else "err"
        if self._flash_timer:
            GLib.source_remove(self._flash_timer)

        def clear():
            self._flash_timer = 0
            self.flash = None
            self.area.queue_draw()
            return False
        self._flash_timer = GLib.timeout_add(FLASH_MS, clear)
        self.area.queue_draw()

    def _tick(self):
        self.phase = (self.phase + 0.12) % (2 * math.pi)
        self.area.queue_draw()
        return True

    # ------------------------------------------------------------------ events
    def on_tooltip(self, _w, x, y, _kbd, tooltip):
        target = self.hit(x, y)
        if target == "run":
            tooltip.set_markup("<b>Capturar texto</b>\nClique do meio: copiar o último texto de novo")
        elif target == "gear":
            tooltip.set_text("Ajustes")
        else:
            tooltip.set_text("Arraste para mover • Clique direito: menu\nSolte uma imagem aqui para ler o texto")
        return True

    def on_configure(self, _w, _event):
        if self._move_timer:
            GLib.source_remove(self._move_timer)

        def report():
            self._move_timer = 0
            self.cb["moved"](*self.get_position())
            return False
        self._move_timer = GLib.timeout_add(400, report)
        return False

    def on_press(self, _w, event):
        if event.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if event.button == 3:
            self.menu.popup_at_pointer(event)
            return True
        if event.button == 2:
            if self.hit(event.x, event.y) == "run":
                self.cb["repeat"]()
            return True
        if event.button != 1:
            return True
        target = self.hit(event.x, event.y)
        if target is None:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        self.pressed = target
        self.press_pos = (event.x_root, event.y_root, event.button, event.time)
        self.area.queue_draw()
        return True

    def on_motion(self, _w, event):
        if self.pressed and self.press_pos:
            x0, y0, button, t = self.press_pos
            if math.hypot(event.x_root - x0, event.y_root - y0) > 6:
                # arrastar a partir dos botões também move a janela
                self.pressed = None
                self.press_pos = None
                self.begin_move_drag(button, int(x0), int(y0), t)
                return True
        target = self.hit(event.x, event.y)
        if target != self.hover:
            self.hover = target
            self.area.queue_draw()
        return True

    def on_leave(self, *_):
        self.hover = None
        self.area.queue_draw()

    def on_release(self, _w, event):
        target = self.pressed
        self.pressed = None
        self.press_pos = None
        self.area.queue_draw()
        if event.button == 1 and target and target == self.hit(event.x, event.y):
            if target == "run" and not self.busy:
                self.cb["run"]()
            elif target == "gear":
                self.cb["settings"]()
        return True

    def on_drag_motion(self, *_):
        if not self.drop_hover:
            self.drop_hover = True
            self.area.queue_draw()
        return False

    def on_drag_leave(self, *_):
        self.drop_hover = False
        self.area.queue_draw()

    def on_drag_data(self, _w, _ctx, _x, _y, data, _info, _time):
        self.drop_hover = False
        self.area.queue_draw()
        uris = data.get_uris()
        if uris:
            paths = []
            for uri in uris:
                try:
                    paths.append(GLib.filename_from_uri(uri)[0])
                except GLib.Error:
                    pass
            if paths:
                self.cb["drop_files"](paths)
                return
        pixbuf = data.get_pixbuf()
        if pixbuf is not None:
            self.cb["drop_pixbuf"](pixbuf)

    # ------------------------------------------------------------------ drawing
    def on_draw(self, widget, cr):
        alloc = widget.get_allocation()
        w, h = alloc.width, alloc.height

        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        # "pílula" de vidro escuro
        self.rounded(cr, 0.5, 0.5, w - 1, h - 1, h / 2)
        cr.set_source_rgba(0.09, 0.10, 0.14, 0.62)
        cr.fill_preserve()
        if self.drop_hover:
            cr.set_source_rgba(0.35, 0.65, 1.0, 0.9)
            cr.set_line_width(2)
        else:
            cr.set_source_rgba(1, 1, 1, 0.14)
            cr.set_line_width(1)
        cr.stroke()

        self.draw_run(cr)
        self.draw_gear(cr)

    def draw_run(self, cr):
        cx, cy = self.run_center()
        rad = self.size / 2 - 2
        if self.pressed == "run":
            rad -= 1.5
        elif self.hover == "run":
            rad += 0.5

        cr.arc(cx, cy + 1.5, rad, 0, 2 * math.pi)
        cr.set_source_rgba(0, 0, 0, 0.35)
        cr.fill()

        if self.flash:
            stops = COLORS[self.flash]
        elif self.hover == "run" and not self.pressed:
            stops = COLORS["hover"]
        else:
            stops = COLORS["idle"]
        grad = cairo.RadialGradient(cx - rad * 0.35, cy - rad * 0.4, rad * 0.1, cx, cy, rad)
        for offset, color in zip((0, 0.55, 1), stops):
            grad.add_color_stop_rgb(offset, *color)
        cr.arc(cx, cy, rad, 0, 2 * math.pi)
        cr.set_source(grad)
        cr.fill()

        gloss = cairo.LinearGradient(0, cy - rad, 0, cy)
        gloss.add_color_stop_rgba(0, 1, 1, 1, 0.45)
        gloss.add_color_stop_rgba(1, 1, 1, 1, 0.0)
        cr.save()
        cr.translate(cx, cy - rad * 0.42)
        cr.scale(rad * 0.68, rad * 0.45)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        cr.set_source(gloss)
        cr.fill()

        cr.arc(cx, cy, rad, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.25)
        cr.set_line_width(1)
        cr.stroke()

        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        if self.busy:
            cr.set_line_width(3)
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.arc(cx, cy, rad * 0.55, self.phase, self.phase + math.pi * 1.3)
            cr.stroke()
        elif self.flash == "ok":
            s = rad * 0.42
            cr.set_line_width(max(2.5, rad * 0.14))
            cr.set_source_rgba(1, 1, 1, 0.97)
            cr.move_to(cx - s, cy + s * 0.05)
            cr.line_to(cx - s * 0.25, cy + s * 0.7)
            cr.line_to(cx + s, cy - s * 0.6)
            cr.stroke()
        elif self.flash == "err":
            cr.set_line_width(max(2.5, rad * 0.15))
            cr.set_source_rgba(1, 1, 1, 0.97)
            cr.move_to(cx, cy - rad * 0.45)
            cr.line_to(cx, cy + rad * 0.12)
            cr.stroke()
            cr.arc(cx, cy + rad * 0.42, max(1.6, rad * 0.09), 0, 2 * math.pi)
            cr.fill()

    def draw_gear(self, cr):
        gx, gy = self.gear_center()
        size = self.gear_size()
        alpha = 1.0 if self.hover == "gear" else 0.78
        if self.hover == "gear":
            cr.arc(gx, gy, size / 2 + 1, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.12)
            cr.fill()

        outer = size * 0.40
        inner = size * 0.30
        hole = size * 0.13
        teeth = 8
        cr.new_path()
        for i in range(teeth * 2):
            a0 = i * math.pi / teeth
            a1 = (i + 1) * math.pi / teeth
            rad = outer if i % 2 == 0 else inner
            cr.arc(gx, gy, rad, a0 + (0.08 if i % 2 == 0 else 0), a1 - (0.08 if i % 2 == 0 else 0))
        cr.close_path()
        cr.new_sub_path()
        cr.arc_negative(gx, gy, hole, 2 * math.pi, 0)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.set_source_rgba(0.93, 0.94, 0.97, alpha)
        cr.fill()
        cr.set_fill_rule(cairo.FILL_RULE_WINDING)

    @staticmethod
    def rounded(cr, x, y, w, h, r):
        r = min(r, h / 2, w / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
