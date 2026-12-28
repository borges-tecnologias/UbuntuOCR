"""Janela flutuante translúcida com o botão de captura (tile quadrado) e a engrenagem (Ajustes)."""

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

PAD = 8
GAP = 10
FLASH_MS = 1300

# Botão de captura: tile quadrado com cantos arredondados (squircle) e degradê vertical.
# cada estado: (cor do topo, cor da base)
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
        self.corner_scale = 0.68   # 0.40 = mais quadrado, 0.92 = quase redondo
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
        """Opacidade do fundo do contêiner; o botão de captura e a engrenagem ficam sempre nítidos."""
        self.opacity = max(0.3, min(1.0, float(opacity)))
        self.area.queue_draw()

    def set_corner_scale(self, scale):
        """Arredondamento dos cantos do botão de captura (não muda o tamanho da janela)."""
        self.corner_scale = max(0.40, min(0.92, float(scale)))
        self.area.queue_draw()

    # alias do nome antigo (configs/builds anteriores)
    set_dot_scale = set_corner_scale

    def corner_radius(self, side):
        """Raio dos cantos: 12% do lado (quadrado) a 46% (quase círculo)."""
        t = (self.corner_scale - 0.40) / 0.52
        return side * (0.12 + 0.34 * max(0.0, min(1.0, t)))

    def run_rect(self):
        """(x, y, lado) do tile de captura."""
        return PAD, PAD, self.size

    def gear_rect(self):
        """(x, y, lado) do tile da engrenagem."""
        g = self.gear_size()
        return PAD + self.size + GAP, PAD + (self.size - g) / 2, g

    def gear_size(self):
        return max(20, int(self.size * 0.62))

    def run_center(self):
        return PAD + self.size / 2, PAD + self.size / 2

    def gear_center(self):
        x, y, g = self.gear_rect()
        return x + g / 2, y + g / 2

    @staticmethod
    def _in_rect(x, y, rect):
        rx, ry, side = rect
        return rx <= x <= rx + side and ry <= y <= ry + side

    def hit(self, x, y):
        if self._in_rect(x, y, self.run_rect()):
            return "run"
        if self._in_rect(x, y, self.gear_rect()):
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

        # contêiner: retângulo com cantos arredondados (não mais pílula)
        radius = min(16.0, h / 2 - 1)
        # sombra suave sob o contêiner (simulada com a mesma forma deslocada)
        self.rounded(cr, 0.5, 2.5, w - 1, h - 1, radius)
        cr.set_source_rgba(0, 0, 0, 0.28 * self.opacity)
        cr.fill()

        # vidro escuro: degradê vertical + brilho de vidro no topo
        grad = cairo.LinearGradient(0, 0, 0, h)
        grad.add_color_stop_rgba(0, 0.13, 0.14, 0.19, 0.92 * self.opacity)
        grad.add_color_stop_rgba(0.45, 0.075, 0.082, 0.11, 0.90 * self.opacity)
        grad.add_color_stop_rgba(1, 0.04, 0.045, 0.07, 0.90 * self.opacity)
        self.rounded(cr, 0.5, 0.5, w - 1, h - 1, radius)
        cr.set_source(grad)
        cr.fill_preserve()
        if self.drop_hover:
            cr.set_source_rgba(0.35, 0.65, 1.0, 0.9)
            cr.set_line_width(2)
        else:
            cr.set_source_rgba(1, 1, 1, 0.16)
            cr.set_line_width(1)
        cr.stroke()
        # filete claro na borda superior
        cr.set_source_rgba(1, 1, 1, 0.22 * self.opacity)
        cr.set_line_width(1)
        cr.move_to(radius, 1.5)
        cr.line_to(w - radius, 1.5)
        cr.stroke()
        if self.drop_hover:
            self.rounded(cr, 0.5, 0.5, w - 1, h - 1, radius)
            cr.set_source_rgba(0.35, 0.65, 1.0, 0.10)
            cr.fill()

        # botões: só ficam translúcidos com opacidade bem baixa
        cr.push_group()
        self.draw_run(cr)
        self.draw_gear(cr)
        cr.pop_group_to_source()
        cr.paint_with_alpha(min(1.0, self.opacity + 0.3))

    def draw_run(self, cr):
        x0, y0, side = self.run_rect()
        cx, cy = self.run_center()
        if self.flash:
            state = self.flash
        elif self.hover == "run" and not self.pressed:
            state = "hover"
        else:
            state = "idle"
        top, bot = COLORS[state]
        hovering = self.hover == "run" and not self.pressed and not self.busy

        # encolhe ao pressionar / cresce levemente no hover
        shrink = 2.0 if self.pressed == "run" else (-1.5 if hovering else 0.0)
        x, y, s = x0 + shrink, y0 + shrink, side - shrink * 2
        rad = self.corner_radius(s)

        # halo suave ao redor do tile (hover ou resultado)
        if hovering or self.flash:
            for grow, alpha in ((6, 0.07), (4, 0.10), (2, 0.14)):
                self.rounded(cr, x - grow, y - grow, s + grow * 2, s + grow * 2, rad + grow)
                cr.set_source_rgba(*bot, alpha)
                cr.fill()

        # sombra sob o tile
        self.rounded(cr, x, y + 2, s, s, rad)
        cr.set_source_rgba(0, 0, 0, 0.32)
        cr.fill()

        # tile: degradê vertical + borda clara
        grad = cairo.LinearGradient(0, y, 0, y + s)
        grad.add_color_stop_rgb(0, *top)
        grad.add_color_stop_rgb(1, *bot)
        self.rounded(cr, x, y, s, s, rad)
        cr.set_source(grad)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.38 if hovering else 0.20)
        cr.set_line_width(1.2)
        cr.stroke()
        # filete de luz na borda superior
        cr.set_source_rgba(1, 1, 1, 0.35)
        cr.set_line_width(1)
        cr.move_to(x + rad, y + 2)
        cr.line_to(x + s - rad, y + 2)
        cr.stroke()

        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_source_rgba(1, 1, 1, 0.95)
        if self.busy:
            # linha de leitura subindo e descendo dentro do tile
            scan_y = cy + math.sin(self.phase * 2.2) * s * 0.27
            self._draw_scan_line(cr, x, y, s, scan_y, glow=True)
            self._draw_corners(cr, x, y, s, alpha=0.95)
        elif self.flash == "ok":
            sz = s * 0.26
            cr.set_line_width(max(2.4, s * 0.09))
            cr.move_to(cx - sz * 0.8, cy + sz * 0.1)
            cr.line_to(cx - sz * 0.2, cy + sz * 0.75)
            cr.line_to(cx + sz, cy - sz * 0.7)
            cr.stroke()
        elif self.flash == "err":
            cr.set_line_width(max(2.4, s * 0.10))
            cr.move_to(cx, cy - s * 0.26)
            cr.line_to(cx, cy + s * 0.08)
            cr.stroke()
            cr.arc(cx, cy + s * 0.24, max(1.6, s * 0.055), 0, 2 * math.pi)
            cr.fill()
        else:
            # glifo: mira de seleção + linha de leitura central
            self._draw_corners(cr, x, y, s, alpha=0.95)
            self._draw_scan_line(cr, x, y, s, cy)

    def _draw_corners(self, cr, x, y, s, alpha=1.0):
        """Quatro cantos de mira dentro do tile (como na tela de seleção)."""
        inset = s * 0.20
        L = s * 0.17
        cr.set_source_rgba(1, 1, 1, alpha)
        cr.set_line_width(max(2.0, s * 0.055))
        for sx, sy in ((x + inset, y + inset), (x + s - inset, y + inset),
                       (x + inset, y + s - inset), (x + s - inset, y + s - inset)):
            dx = 1 if sx < x + s / 2 else -1
            dy = 1 if sy < y + s / 2 else -1
            cr.move_to(sx + dx * L, sy)
            cr.line_to(sx, sy)
            cr.line_to(sx, sy + dy * L)
        cr.stroke()

    def _draw_scan_line(self, cr, x, y, s, scan_y, glow=False):
        """Linha de leitura horizontal, do canto esquerdo ao direito da mira."""
        x1, x2 = x + s * 0.22, x + s * 0.78
        if glow:
            cr.set_source_rgba(1, 1, 1, 0.30)
            cr.set_line_width(max(4.0, s * 0.12))
            cr.move_to(x1, scan_y)
            cr.line_to(x2, scan_y)
            cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.95)
        cr.set_line_width(max(2.0, s * 0.055))
        cr.move_to(x1, scan_y)
        cr.line_to(x2, scan_y)
        cr.stroke()

    def _gear_pixbuf(self, px, alpha):
        """Engrenagem do tema de ícones do sistema (Yaru: engrenagem vazada), na cor do contêiner."""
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
        # tile quadrado para acompanhar o botão de captura
        tx, ty, ts = self.gear_rect()
        self.rounded(cr, tx, ty, ts, ts, max(8.0, ts * 0.28))
        cr.set_source_rgba(1, 1, 1, 0.13 if hovering else 0.06)
        cr.fill_preserve()
        if hovering:
            cr.set_source_rgba(1, 1, 1, 0.24)
            cr.set_line_width(1)
            cr.stroke()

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
