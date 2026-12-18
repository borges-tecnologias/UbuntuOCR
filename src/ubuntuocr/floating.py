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

# Bolinha estilo "botão de gravar": anel fino + núcleo com degradê vertical.
# cada estado: (cor do topo do núcleo, cor da base do núcleo)
COLORS = {
    "idle":  ((1.00, 0.353, 0.392), (0.882, 0.114, 0.180)),   # #ff5a64 -> #e11d2e
    "hover": ((1.00, 0.420, 0.455), (0.937, 0.165, 0.227)),   # #ff6b74 -> #ef2a3a
    "ok":    ((0.290, 0.871, 0.502), (0.086, 0.639, 0.290)),  # #4ade80 -> #16a34a
    "err":   ((0.984, 0.749, 0.141), (0.918, 0.345, 0.047)),  # #fbbf24 -> #ea580c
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
        self.opacity = 0.85
        self.dot_scale = 0.68
        self._gear_cache = {}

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

    def set_bg_opacity(self, opacity):
        """Opacidade do fundo da pílula; a bolinha e a engrenagem ficam sempre nítidas."""
        self.opacity = max(0.3, min(1.0, float(opacity)))
        self.area.queue_draw()

    def set_dot_scale(self, scale):
        """Tamanho da bolinha vermelha em relação ao anel (não muda o tamanho da pílula)."""
        self.dot_scale = max(0.40, min(0.92, float(scale)))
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
        cr.set_source_rgba(0.075, 0.082, 0.11, 0.90 * self.opacity)
        cr.fill_preserve()
        if self.drop_hover:
            cr.set_source_rgba(0.35, 0.65, 1.0, 0.9)
            cr.set_line_width(2)
        else:
            cr.set_source_rgba(1, 1, 1, 0.14)
            cr.set_line_width(1)
        cr.stroke()

        # botões: só ficam translúcidos com opacidade bem baixa
        cr.push_group()
        self.draw_run(cr)
        self.draw_gear(cr)
        cr.pop_group_to_source()
        cr.paint_with_alpha(min(1.0, self.opacity + 0.3))

    def draw_run(self, cr):
        cx, cy = self.run_center()
        R = self.size / 2
        if self.flash:
            state = self.flash
        elif self.hover == "run" and not self.pressed:
            state = "hover"
        else:
            state = "idle"
        top, bot = COLORS[state]
        hovering = self.hover == "run" and not self.pressed and not self.busy

        # halo suave ao passar o mouse (ou ao mostrar o resultado)
        if hovering or self.flash:
            for i in range(9, 0, -1):
                cr.arc(cx, cy, R * (self.dot_scale + 0.04) + i * 0.9, 0, 2 * math.pi)
                cr.set_source_rgba(*bot, 0.20 * (1 - i / 10) ** 2)
                cr.fill()

        # anel externo fino
        cr.arc(cx, cy, R - 1.2, 0, 2 * math.pi)
        cr.set_source_rgba(*top, 0.92 if (hovering or self.flash) else 0.58)
        cr.set_line_width(1.6)
        cr.stroke()

        # núcleo: cresce no hover, encolhe ao pressionar
        r = R * self.dot_scale
        if self.pressed == "run":
            r = R * (self.dot_scale - 0.08)
        elif hovering:
            r = R * min(0.94, self.dot_scale + 0.04)
        grad = cairo.LinearGradient(0, cy - r, 0, cy + r)
        grad.add_color_stop_rgb(0, *top)
        grad.add_color_stop_rgb(1, *bot)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.set_source(grad)
        cr.fill()
        # filete de luz no topo do núcleo
        cr.arc(cx, cy, r - 0.5, math.pi * 1.12, math.pi * 1.88)
        cr.set_source_rgba(1, 1, 1, 0.30)
        cr.set_line_width(1)
        cr.stroke()

        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        if self.busy:
            # o anel externo vira um indicador girando
            cr.set_line_width(2.2)
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.arc(cx, cy, r * 0.52, self.phase, self.phase + math.pi * 1.25)
            cr.stroke()
            cr.set_source_rgba(*top, 1)
            cr.set_line_width(1.8)
            cr.arc(cx, cy, R - 1.2, -self.phase * 0.7, -self.phase * 0.7 + math.pi * 0.6)
            cr.stroke()
        elif self.flash == "ok":
            sz = r * 0.46
            cr.set_line_width(max(2.2, r * 0.15))
            cr.set_source_rgba(1, 1, 1, 1)
            cr.move_to(cx - sz, cy + sz * 0.05)
            cr.line_to(cx - sz * 0.25, cy + sz * 0.72)
            cr.line_to(cx + sz, cy - sz * 0.62)
            cr.stroke()
        elif self.flash == "err":
            cr.set_line_width(max(2.2, r * 0.16))
            cr.set_source_rgba(1, 1, 1, 1)
            cr.move_to(cx, cy - r * 0.48)
            cr.line_to(cx, cy + r * 0.10)
            cr.stroke()
            cr.arc(cx, cy + r * 0.42, max(1.5, r * 0.10), 0, 2 * math.pi)
            cr.fill()

    def _gear_pixbuf(self, px, alpha):
        """Engrenagem do tema de ícones do sistema (Yaru: engrenagem vazada), na cor da pílula."""
        key = (px, alpha, self.get_scale_factor())
        if key not in self._gear_cache:
            pb = None
            theme = Gtk.IconTheme.get_default()
            for name in ("emblem-system-symbolic", "preferences-system-symbolic"):
                info = theme.lookup_icon_for_scale(name, px, self.get_scale_factor(),
                                                   Gtk.IconLookupFlags.FORCE_SIZE)
                if info is None:
                    continue
                color = Gdk.RGBA(0.91, 0.92, 0.96, alpha)
                try:
                    pb, _ = info.load_symbolic(color, None, None, None)
                except GLib.Error:
                    pb = None
                if pb is not None:
                    break
            self._gear_cache[key] = pb
        return self._gear_cache[key]

    def draw_gear(self, cr):
        gx, gy = self.gear_center()
        size = self.gear_size()
        hovering = self.hover == "gear"
        if hovering:
            cr.arc(gx, gy, size / 2 + 1, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.10)
            cr.fill()

        px = max(14, int(round(size * 0.72)))
        pb = self._gear_pixbuf(px, 1.0 if hovering else 0.72)
        if pb is not None:
            scale = self.get_scale_factor()
            cr.save()
            cr.translate(gx - px / 2, gy - px / 2)
            cr.scale(1 / scale, 1 / scale)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
            cr.restore()
            return

        # reserva: engrenagem desenhada (tema sem o ícone)
        outer, inner, hole = size * 0.38, size * 0.29, size * 0.13
        cr.new_path()
        for i in range(16):
            a0 = i * math.pi / 8
            a1 = (i + 1) * math.pi / 8
            rad = outer if i % 2 == 0 else inner
            trim = 0.08 if i % 2 == 0 else 0
            cr.arc(gx, gy, rad, a0 + trim, a1 - trim)
        cr.close_path()
        cr.new_sub_path()
        cr.arc_negative(gx, gy, hole, 2 * math.pi, 0)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.set_source_rgba(0.91, 0.92, 0.96, 1.0 if hovering else 0.72)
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
