"""Janela em tela cheia que congela a captura e deixa o usuário arrastar um retângulo."""

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

ACCENT = (0.90, 0.16, 0.20)


class SelectionOverlay(Gtk.Window):
    """Mostra a captura escurecida; a área selecionada aparece em brilho normal.

    on_done((x, y, w, h) em pixels da imagem) ou on_done(None) se cancelado.
    """

    def __init__(self, pixbuf, on_done):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_done = on_done
        self.finished = False
        self.pixbuf = pixbuf
        self.start = None
        self.end = None
        self.pointer = None

        self.set_title("UbuntuOCR - seleção")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_app_paintable(True)

        display = Gdk.Display.get_default()
        rect = None
        n = display.get_n_monitors()
        for i in range(n):
            g = display.get_monitor(i).get_geometry()
            rect = g if rect is None else rect.union(g)
        self.screen_rect = rect
        self.move(rect.x, rect.y)
        self.set_default_size(rect.width, rect.height)
        if n == 1:
            self.fullscreen()

        area = Gtk.DrawingArea()
        area.connect("draw", self.on_draw)
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK)
        area.connect("button-press-event", self.on_press)
        area.connect("button-release-event", self.on_release)
        area.connect("motion-notify-event", self.on_motion)
        self.area = area
        self.add(area)
        self.connect("key-press-event", self.on_key)
        self.connect("realize", self.on_realize)
        self.connect("delete-event", lambda *_: self.finish(None) or True)

    # ------------------------------------------------------------------ helpers
    def on_realize(self, *_):
        cursor = Gdk.Cursor.new_from_name(self.get_display(), "crosshair")
        self.get_window().set_cursor(cursor)

    def present_and_grab(self):
        self.show_all()
        self.present()
        seat = Gdk.Display.get_default().get_default_seat()

        def grab():
            if self.get_window() and not self.finished:
                seat.grab(self.get_window(), Gdk.SeatCapabilities.KEYBOARD, False,
                          None, None, None)
            return False
        GLib.timeout_add(120, grab)

    def sel_rect(self):
        if not self.start or not self.end:
            return None
        x0, y0 = self.start
        x1, y1 = self.end
        return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)

    def finish(self, result):
        if self.finished:
            return
        self.finished = True
        try:
            Gdk.Display.get_default().get_default_seat().ungrab()
        except Exception:
            pass
        self.hide()
        self.destroy()
        self.on_done(result)

    # ------------------------------------------------------------------ events
    def on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.finish(None)
            return True
        return False

    def on_press(self, _w, event):
        if event.button == 3:
            self.finish(None)
            return True
        if event.button == 1:
            self.start = self.end = (event.x, event.y)
            self.area.queue_draw()
        return True

    def on_motion(self, _w, event):
        self.pointer = (event.x, event.y)
        if self.start and event.state & Gdk.ModifierType.BUTTON1_MASK:
            self.end = (event.x, event.y)
        self.area.queue_draw()
        return True

    def on_release(self, _w, event):
        if event.button != 1 or not self.start:
            return True
        self.end = (event.x, event.y)
        x, y, w, h = self.sel_rect()
        if w < 4 or h < 4:
            self.start = self.end = None
            self.area.queue_draw()
            return True
        alloc = self.area.get_allocation()
        sx = self.pixbuf.get_width() / max(1, alloc.width)
        sy = self.pixbuf.get_height() / max(1, alloc.height)
        result = (int(round(x * sx)), int(round(y * sy)),
                  max(1, int(round(w * sx))), max(1, int(round(h * sy))))
        self.finish(result)
        return True

    # ------------------------------------------------------------------ drawing
    def on_draw(self, widget, cr):
        alloc = widget.get_allocation()
        sx = alloc.width / self.pixbuf.get_width()
        sy = alloc.height / self.pixbuf.get_height()

        if getattr(self, "_surface", None) is None:
            # converte a captura uma única vez (redesenhos ficam leves ao mover o mouse)
            self._surface = Gdk.cairo_surface_create_from_pixbuf(self.pixbuf, 1, None)
        cr.save()
        cr.scale(sx, sy)
        cr.set_source_surface(self._surface, 0, 0)
        cr.paint()
        cr.restore()

        rect = self.sel_rect()
        # escurece tudo, exceto a seleção
        cr.set_source_rgba(0.02, 0.03, 0.06, 0.60)
        cr.rectangle(0, 0, alloc.width, alloc.height)
        if rect and rect[2] > 0 and rect[3] > 0:
            cr.set_fill_rule(1)  # EVEN_ODD
            cr.rectangle(*rect)
        cr.fill()

        if rect and rect[2] > 0 and rect[3] > 0:
            x, y, w, h = rect
            # brilho suave ao redor da seleção
            cr.set_source_rgba(*ACCENT, 0.25)
            cr.set_line_width(7)
            cr.rectangle(x + 0.5, y + 0.5, w, h)
            cr.stroke()
            cr.set_source_rgba(*ACCENT, 1.0)
            cr.set_line_width(2)
            cr.rectangle(x + 0.5, y + 0.5, w, h)
            cr.stroke()
            # cantos
            cr.set_line_width(4.5)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            L = min(18, w / 3, h / 3)
            for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
                cr.move_to(cx, cy + dy * L)
                cr.line_to(cx, cy)
                cr.line_to(cx + dx * L, cy)
            cr.stroke()
            self.draw_label(cr, f"{int(w * 1 / sx)} × {int(h * 1 / sy)}", x, y + h + 8, alloc)
        else:
            self.draw_hint(cr, alloc)
            self.draw_guides(cr, alloc)

    def draw_guides(self, cr, alloc):
        """Linhas-guia que cruzam a tela na posição do ponteiro, para mirar com precisão."""
        if not self.pointer:
            return
        px, py = self.pointer
        cr.set_source_rgba(1, 1, 1, 0.35)
        cr.set_line_width(1)
        cr.set_dash([4, 4])
        cr.move_to(int(px) + 0.5, 0)
        cr.line_to(int(px) + 0.5, alloc.height)
        cr.move_to(0, int(py) + 0.5)
        cr.line_to(alloc.width, int(py) + 0.5)
        cr.stroke()
        cr.set_dash([])

    def draw_label(self, cr, text, x, y, alloc):
        cr.select_font_face("Sans", 0, 1)
        cr.set_font_size(13)
        ext = cr.text_extents(text)
        w, h = ext.width + 20, 26
        if y + h > alloc.height:
            y = alloc.height - h - 6
        if x + w > alloc.width:
            x = alloc.width - w - 6
        # sombra + pílula com borda
        self.rounded(cr, x, y + 2, w, h, 13)
        cr.set_source_rgba(0, 0, 0, 0.35)
        cr.fill()
        self.rounded(cr, x, y, w, h, 13)
        cr.set_source_rgba(0.08, 0.09, 0.12, 0.92)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.22)
        cr.set_line_width(1)
        cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.98)
        cr.move_to(x + 10, y + 17)
        cr.show_text(text)

    def draw_hint(self, cr, alloc):
        text = "Arraste para selecionar o texto  •  Esc para cancelar"
        cr.select_font_face("Sans", 0, 1)
        cr.set_font_size(15)
        ext = cr.text_extents(text)
        w, h = ext.width + 44, 46
        x = (alloc.width - w) / 2
        y = 48
        self.rounded(cr, x, y + 2, w, h, 23)
        cr.set_source_rgba(0, 0, 0, 0.35)
        cr.fill()
        self.rounded(cr, x, y, w, h, 23)
        cr.set_source_rgba(0.08, 0.09, 0.12, 0.90)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.20)
        cr.set_line_width(1)
        cr.stroke()
        # bolinha da marca com anel
        cr.arc(x + 23, y + h / 2, 7, 0, 2 * math.pi)
        cr.set_source_rgba(*ACCENT, 0.55)
        cr.set_line_width(1.5)
        cr.stroke()
        cr.arc(x + 23, y + h / 2, 4, 0, 2 * math.pi)
        cr.set_source_rgba(*ACCENT, 1)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.98)
        cr.move_to(x + 36, y + 29)
        cr.show_text(text)

    @staticmethod
    def rounded(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
