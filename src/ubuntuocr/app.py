"""Aplicativo principal: liga o botão flutuante, a captura, o OCR e a área de transferência."""

import io
import os
import subprocess
import sys
import threading

# No Wayland/GNOME só janelas X11 (via XWayland) podem ficar "sempre no topo".
# Precisa ser definido antes de o GTK ser importado.
os.environ.setdefault("GDK_BACKEND", "x11")

import gi  # noqa: E402

from gi.repository import GLib as _GLib  # noqa: E402

# WM_CLASS = ubuntuocr / Ubuntuocr (casa com o .desktop); precisa vir antes do GTK iniciar.
_GLib.set_prgname("ubuntuocr")
_GLib.set_application_name("UbuntuOCR")

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

from PIL import Image  # noqa: E402

from . import APP_ID, APP_NAME, BUILD, __version__, config, ocr  # noqa: E402
from . import capture  # noqa: E402
from .capture import take_screenshot  # noqa: E402
from .floating import FloatingButton  # noqa: E402
from .history import History, HistoryWindow  # noqa: E402
from .overlay import SelectionOverlay  # noqa: E402
from .result import ResultWindow  # noqa: E402
from .settings import SettingsDialog  # noqa: E402
from . import tray as traymod  # noqa: E402
from . import theme  # noqa: E402
from . import update  # noqa: E402

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".pnm", ".ppm")

try:
    gi.require_version("Notify", "0.7")
    from gi.repository import Notify
    Notify.init(APP_NAME)
except (ValueError, ImportError):
    Notify = None


class UbuntuOCRApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.cfg = config.load()
        self.window = None
        self.tray = None
        self._held = False
        self.settings_dialog = None
        self.history_window = None
        self.capturing = False
        self._interactive_now = False
        self.permission_dialog = None
        self.history = History(self.cfg["history_limit"])
        self.add_main_option("capture", ord("c"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Inicia uma captura de texto imediatamente", None)
        self.add_main_option("settings", ord("s"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Abre os ajustes", None)
        self.add_main_option("clipboard", ord("b"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Lê o texto da imagem que está na área de transferência", None)
        self.add_main_option("history", ord("H"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Abre o histórico", None)
        self.add_main_option("quit", ord("q"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Encerra a instância em execução", None)
        self.add_main_option("version", ord("v"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Mostra a versão", None)

    # ------------------------------------------------------------------ lifecycle
    def do_startup(self):
        Gtk.Application.do_startup(self)
        theme.apply_theme()
        for sig in (2, 15):  # SIGINT, SIGTERM: encerra de forma limpa
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda *_: self.quit() or False)
        Gtk.Window.set_default_icon_name("ubuntuocr")
        for name, cb in (("capture", lambda *_: self.start_capture()),
                         ("clipboard", lambda *_: self.ocr_clipboard()),
                         ("open-file", lambda *_: self.open_file()),
                         ("history", lambda *_: self.open_history()),
                         ("repeat", lambda *_: self.copy_last()),
                         ("settings", lambda *_: self.open_settings()),
                         ("about", lambda *_: self.show_about()),
                         ("quit", lambda *_: self.quit())):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)

    def do_handle_local_options(self, options):
        if options.contains("version"):
            print(f"{APP_NAME} {__version__} ({BUILD})")
            return 0
        return -1

    def do_command_line(self, command_line):
        opts = command_line.get_options_dict().end().unpack()
        if opts.get("quit"):
            self.quit()
            return 0
        files = [command_line.create_file_for_arg(a).get_path() for a in command_line.get_arguments()[1:]]
        files = [f for f in files if f]
        has_action = bool(files) or any(opts.get(k) for k in ("capture", "clipboard", "history", "settings"))
        if has_action:
            self.ensure_ui()
        else:
            self.activate()
        if files:
            self.ocr_files(files)
        elif opts.get("capture"):
            GLib.timeout_add(150, lambda: self.start_capture() and False)
        elif opts.get("clipboard"):
            self.ocr_clipboard()
        elif opts.get("history"):
            self.open_history()
        elif opts.get("settings"):
            self.open_settings()
        return 0

    def ensure_ui(self):
        """Cria o botão flutuante e o ícone da bandeja (uma vez só)."""
        if self.window is not None:
            return
        self.window = FloatingButton(self, {
            "run": self.start_capture,
            "settings": self.open_settings,
            "moved": self.on_moved,
            "repeat": self.copy_last,
            "history": self.open_history,
            "clipboard": self.ocr_clipboard,
            "open_file": self.open_file,
            "drop_files": self.ocr_files,
            "drop_pixbuf": lambda pb: self.ocr_pixbuf(pb, "arrastar e soltar"),
            "hide": lambda: self.set_floating_visible(False),
            "about": self.show_about,
            "quit": self.quit,
        })
        self.window.apply_size(self.cfg["button_size"])
        self.window.set_bg_opacity(self.cfg["opacity"])
        # configs antigas tinham "dot_scale": mesmo valor, nova semântica (cantos)
        self.window.set_corner_scale(self.cfg.get("corner_scale", self.cfg.get("dot_scale", 0.68)))
        pos = self.cfg.get("position")
        if pos and len(pos) == 2:
            self.window.move(int(pos[0]), int(pos[1]))
        else:
            self.place_default()
        if self.cfg.get("tray", True):
            self.enable_tray(True)
        if not self._held:
            self.hold()  # continua rodando mesmo só com o ícone na bandeja
            self._held = True
            threading.Thread(target=self._startup_update_check, daemon=True).start()
        if self.floating_visible():
            self.window.show_all()

    def do_activate(self):
        first = self.window is None
        self.ensure_ui()
        if not first and not self.floating_visible():
            # abrir o app de novo pelo menu traz o botão flutuante de volta
            self.set_floating_visible(True)
        elif self.floating_visible():
            self.window.present()

    # ------------------------------------------------------------------ bandeja
    def tray_active(self):
        return self.tray is not None

    def floating_visible(self):
        # sem bandeja, o botão flutuante é a única forma de usar o app: sempre visível
        return bool(self.cfg.get("show_floating", True)) or not self.tray_active()

    def enable_tray(self, enabled):
        if enabled and self.tray is None:
            if not traymod.available():
                print("[UbuntuOCR] AppIndicator indisponível; ícone da bandeja desativado.", file=sys.stderr)
                return
            if not traymod.os_has_tray_host():
                print("[UbuntuOCR] Nenhuma bandeja do sistema encontrada (extensão AppIndicator "
                      "desativada?).", file=sys.stderr)
            self.tray = traymod.TrayIcon({
                "run": self.start_capture,
                "clipboard": self.ocr_clipboard,
                "open_file": self.open_file,
                "repeat": self.copy_last,
                "history": self.open_history,
                "copy_text": self.copy_from_history,
                "toggle_floating": self.set_floating_visible,
                "settings": self.open_settings,
                "about": self.show_about,
                "quit": self.quit,
            }, self.history, self.floating_visible())
        elif not enabled and self.tray is not None:
            self.tray.set_visible(False)
            self.history.listeners.remove(self.tray.refresh_recent)
            self.tray = None
            if self.window and not self.window.get_visible() and not self.capturing:
                self.window.show_all()

    def set_floating_visible(self, visible):
        if not visible and not self.tray_active():
            self.notify("Ative o ícone da bandeja primeiro",
                        "Sem a bandeja, o botão flutuante é a única forma de acessar o UbuntuOCR.", error=True)
            visible = True
        self.cfg["show_floating"] = bool(visible)
        config.save(self.cfg)
        if self.tray:
            self.tray.set_floating_visible(visible)
        if self.window and not self.capturing:
            if visible:
                self.window.show_all()
                self.window.present()
            else:
                self.window.hide()
        if self.settings_dialog:
            self.settings_dialog.sync_switch("show_floating", visible)

    def set_busy(self, busy):
        if self.window:
            self.window.set_busy(busy)
        if self.tray:
            self.tray.set_busy(busy)

    def show_result(self, ok):
        if self.window:
            self.window.show_result(ok)
        if self.tray:
            self.tray.show_result(ok)

    def place_default(self):
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        g = mon.get_workarea()
        w, h = self.window.get_size()
        self.window.move(g.x + g.width - w - 32, g.y + g.height - h - 32)

    def on_moved(self, x, y):
        if self.window and self.window.get_visible() and not self.capturing:
            if self.cfg.get("position") != [x, y]:
                self.cfg["position"] = [x, y]
                config.save(self.cfg)

    # ------------------------------------------------------------------ settings
    def open_settings(self):
        if self.settings_dialog:
            self.settings_dialog.present()
            return
        self.settings_dialog = SettingsDialog(self, self.cfg, self.on_setting_changed)
        self.settings_dialog.connect("destroy", self._settings_closed)
        self.settings_dialog.present()

    def _settings_closed(self, *_):
        self.settings_dialog = None

    def on_setting_changed(self, key):
        if key == "history_limit":
            self.history.limit = self.cfg["history_limit"]
        if key == "opacity" and self.window:
            self.window.set_bg_opacity(self.cfg["opacity"])
        elif key == "button_size" and self.window:
            self.window.apply_size(self.cfg["button_size"])
        elif key == "corner_scale" and self.window:
            self.window.set_corner_scale(self.cfg["corner_scale"])
        elif key == "autostart":
            config.set_autostart(self.cfg["autostart"])
        elif key == "tray":
            if not self.cfg["tray"]:
                self.cfg["show_floating"] = True  # sem bandeja o botão precisa aparecer
            self.enable_tray(self.cfg["tray"])
            if self.settings_dialog:
                self.settings_dialog.sync_switch("show_floating", self.floating_visible())
        elif key == "show_floating":
            self.set_floating_visible(self.cfg["show_floating"])
            return
        config.save(self.cfg)

    # ------------------------------------------------------------------ history
    def open_history(self):
        if self.history_window:
            self.history_window.present()
            return
        self.history_window = HistoryWindow(self, self.history, self.copy_from_history)
        self.history_window.connect("destroy", lambda *_: setattr(self, "history_window", None))
        self.history_window.present()

    def copy_from_history(self, text):
        self.set_clipboard(text)
        self.notify("Copiado do histórico", self.preview(text))
        self.show_result(True)

    def copy_last(self):
        text = self.history.last()
        if not text:
            self.notify("Histórico vazio", "Ainda não há texto reconhecido para copiar.", error=True)
            self.show_result(False)
            return
        self.copy_from_history(text)

    def show_about(self):
        about = Gtk.AboutDialog(
            program_name=APP_NAME,
            version=f"{__version__} ({BUILD})",
            logo_icon_name="ubuntuocr",
            comments="Selecione qualquer área da tela e copie o texto para a área de transferência.",
            license_type=Gtk.License.MIT_X11,
            website="https://github.com/tesseract-ocr/tesseract",
            website_label="Motor OCR: Tesseract",
        )
        about.set_keep_above(True)
        about.connect("response", lambda d, *_: d.destroy())
        about.present()

    # ------------------------------------------------------------------ capture flow
    def start_capture(self):
        if self.capturing:
            return
        self.capturing = True
        interactive = self.cfg["selection_mode"] == "gnome"
        if not interactive:
            app_id = capture.portal_app_id()
            # Aberto pelo menu de aplicativos, o portal identifica o app (ex.: "ubuntuocr") e exige
            # permissão de captura. O diálogo do próprio GNOME só aparece para o app em foco, e a
            # pílula nunca recebe foco; por isso o UbuntuOCR pede a permissão ele mesmo, uma única vez.
            if app_id and capture.screenshot_allowed(app_id) is not True:
                self._ask_screenshot_permission(app_id)
                return
        self._begin_screenshot(interactive)

    def _begin_screenshot(self, interactive):
        self._interactive_now = interactive
        if self.window:
            self.window.hide()
        if self.settings_dialog:
            self.settings_dialog.hide()
        # espera o compositor remover a janela flutuante da tela antes de capturar
        GLib.timeout_add(280, self._do_screenshot)

    def _ask_screenshot_permission(self, app_id):
        dlg = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                text="Permitir que o UbuntuOCR capture a tela?")
        dlg.format_secondary_markup(
            "Para você selecionar o texto, o UbuntuOCR precisa tirar uma captura da tela. "
            "O GNOME pede essa permissão <b>uma única vez</b>.\n\n"
            "A captura fica só na memória e é apagada logo após a leitura; nada é enviado para fora "
            "do computador.\n\n"
            "<small>Se preferir não permitir, use o seletor de captura do próprio GNOME, que pede a "
            "área a cada vez.</small>")
        dlg.set_title("UbuntuOCR")
        dlg.set_icon_name("ubuntuocr")
        dlg.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dlg.add_button("Usar seletor do GNOME", Gtk.ResponseType.REJECT)
        allow = dlg.add_button("Permitir", Gtk.ResponseType.ACCEPT)
        allow.get_style_context().add_class("suggested-action")
        dlg.set_default_response(Gtk.ResponseType.ACCEPT)
        dlg.set_keep_above(True)
        dlg.set_position(Gtk.WindowPosition.CENTER)
        self.add_window(dlg)
        self.permission_dialog = dlg

        def on_response(d, response):
            self.permission_dialog = None
            d.destroy()
            if response == Gtk.ResponseType.ACCEPT:
                try:
                    capture.allow_screenshot(app_id)
                except GLib.Error as e:
                    self.notify("Não foi possível salvar a permissão", e.message, error=True)
                    self._begin_screenshot(True)
                    return
                self._begin_screenshot(False)
            elif response == Gtk.ResponseType.REJECT:
                self._begin_screenshot(True)
            else:
                self._end_capture()

        dlg.connect("response", on_response)
        dlg.present()

    def _do_screenshot(self):
        take_screenshot(self._interactive_now, self._on_screenshot)
        return False

    def _on_screenshot(self, path, error, code=capture.OK):
        if code == capture.FAILED and not self._interactive_now:
            # plano B: o seletor nativo do GNOME não depende de permissão prévia
            print(f"[UbuntuOCR] Captura direta recusada ({error}); usando o seletor do GNOME.",
                  file=sys.stderr)
            self._interactive_now = True
            take_screenshot(True, self._on_screenshot)
            return
        if error or not path:
            self._end_capture()
            if error:
                self.notify("Falha na captura", error, error=True)
            return
        # carrega na memória e apaga o arquivo que o portal salvou em ~/Imagens
        try:
            with Image.open(path) as im:
                img = im.convert("RGB")
            pixbuf = None
            if not self._interactive_now:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
        except (OSError, GLib.Error) as e:
            self._end_capture()
            self.notify("Falha na captura", str(getattr(e, "message", e)), error=True)
            return
        finally:
            self._remove(path)

        if pixbuf is None:  # seletor nativo do GNOME: a imagem já vem recortada
            self._run_ocr([img])
            return
        overlay = SelectionOverlay(pixbuf, lambda rect: self._on_selected(img, rect))
        self.add_window(overlay)
        overlay.present_and_grab()

    def _on_selected(self, img, rect):
        if rect is None:
            self._end_capture()
            return
        x, y, w, h = rect
        self._run_ocr([img.crop((x, y, x + w, y + h))])

    @staticmethod
    def _remove(path):
        # o portal salva a captura em ~/Imagens; não deixamos lixo para trás
        try:
            os.remove(path)
        except OSError:
            pass

    # ------------------------------------------------------------------ outras fontes
    def ocr_clipboard(self):
        if self.capturing:
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

        def got_uris(_c, uris):
            paths = []
            for uri in uris or []:
                try:
                    paths.append(GLib.filename_from_uri(uri)[0])
                except GLib.Error:
                    pass
            if paths:
                self.ocr_files(paths, "área de transferência")
            else:
                self.notify("Nenhuma imagem na área de transferência",
                            "Copie uma imagem (ou um arquivo de imagem) e tente de novo.", error=True)
                self.show_result(False)

        def got_image(_c, pixbuf):
            if pixbuf is not None:
                self.ocr_pixbuf(pixbuf, "área de transferência")
            else:
                clipboard.request_uris(got_uris)

        clipboard.request_image(got_image)

    def open_file(self):
        dialog = Gtk.FileChooserNative(title="Abrir imagem para reconhecer texto",
                                       action=Gtk.FileChooserAction.OPEN,
                                       accept_label="Reconhecer", cancel_label="Cancelar")
        dialog.set_select_multiple(True)
        flt = Gtk.FileFilter()
        flt.set_name("Imagens")
        flt.add_pixbuf_formats()
        dialog.add_filter(flt)
        pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if pictures:
            dialog.set_current_folder(pictures)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            paths = [f.get_path() for f in dialog.get_files() if f.get_path()]
            if paths:
                self.ocr_files(paths, "arquivo")
        dialog.destroy()

    def ocr_files(self, paths, source="arquivo"):
        if self.capturing:
            return
        images = []
        for path in paths:
            if not path.lower().endswith(IMAGE_EXTS) and not os.path.isfile(path):
                continue
            try:
                with Image.open(path) as im:
                    images.append(im.convert("RGB"))
            except OSError:
                continue
        if not images:
            self.notify("Arquivo não suportado", "Solte ou escolha arquivos de imagem (PNG, JPG, WebP…).",
                        error=True)
            self.show_result(False)
            return
        self.capturing = True
        self._run_ocr(images, source)

    def ocr_pixbuf(self, pixbuf, source):
        if self.capturing:
            return
        try:
            ok, data = pixbuf.save_to_bufferv("png", [], [])
            img = Image.open(io.BytesIO(data)).convert("RGB")
        except (GLib.Error, OSError) as e:
            self.notify("Imagem inválida", str(getattr(e, "message", e)), error=True)
            return
        self.capturing = True
        self._run_ocr([img], source)

    # ------------------------------------------------------------------ OCR
    def _run_ocr(self, images, source="tela"):
        if self.window and self.floating_visible():
            self.window.show_all()
        self.set_busy(True)
        cfg = dict(self.cfg)

        def work():
            try:
                texts = [ocr.recognize(img, cfg["languages"], cfg["psm"], cfg["upscale"],
                                       cfg["keep_line_breaks"]) for img in images]
                text = "\n\n".join(t for t in texts if t)
                GLib.idle_add(self._ocr_done, text, None, source)
            except Exception as e:  # noqa: BLE001
                GLib.idle_add(self._ocr_done, None, str(e), source)

        threading.Thread(target=work, daemon=True).start()

    def _ocr_done(self, text, error, source="tela"):
        self._end_capture()
        ok = bool(text) and not error
        self.show_result(ok)
        if error:
            self.notify("Erro no OCR", error, error=True)
        elif not text:
            self.notify("Nenhum texto encontrado", "Tente selecionar uma área maior ou mais nítida.",
                        error=True)
        else:
            self.set_clipboard(text)
            if self.cfg.get("history", True):
                self.history.add(text, source)
            n = len(text.split())
            self.notify(f"Texto copiado ({n} palavra{'s' if n != 1 else ''})", self.preview(text))
            if self.cfg.get("show_result"):
                win = ResultWindow(self, text, self.set_clipboard)
                win.present()
        return False

    @staticmethod
    def set_clipboard(text):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()

    @staticmethod
    def preview(text):
        return text if len(text) <= 160 else text[:157] + "…"

    def _end_capture(self):
        self.capturing = False
        self.set_busy(False)
        if self.settings_dialog and not self.settings_dialog.get_visible():
            self.settings_dialog.show()
        if self.window and self.floating_visible():
            self.window.show_all()
            self.window.set_keep_above(True)

    # ------------------------------------------------------------------ atualização
    def _startup_update_check(self):
        try:
            info = update.published_version()
        except Exception as e:  # noqa: BLE001  (sem rede: só registra)
            print(f"[UbuntuOCR] Verificação de atualização falhou: {e}", file=sys.stderr)
            return
        if update.is_newer(info["tag"]) and info["tag"] != self.cfg.get("update_notified"):
            GLib.idle_add(self._announce_update, info)

    def _announce_update(self, info):
        self.cfg["update_notified"] = info["tag"]  # avisa uma vez por versão
        config.save(self.cfg)
        title = f"Nova versão do UbuntuOCR: {update.label(info['tag'])}"
        body = update.message(info["tag"]) + " Abra Ajustes › Atualização para atualizar."
        print(f"[UbuntuOCR] {title}. {body}", file=sys.stderr)
        if Notify is None:
            return False
        try:
            self._update_note = Notify.Notification.new(title, body, "ubuntuocr")
            self._update_note.set_hint("desktop-entry", GLib.Variant("s", "ubuntuocr"))
            self._update_note.add_action("open", "Abrir Ajustes", lambda *_: self.open_settings())
            self._update_note.set_timeout(Notify.EXPIRES_NEVER)
            self._update_note.show()
        except GLib.Error:
            pass
        return False

    def restart(self):
        """Reabre o UbuntuOCR (depois de atualizar): nova instância após esta encerrar."""
        subprocess.Popen(["sh", "-c", "sleep 1; exec ubuntuocr"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.quit()

    # ------------------------------------------------------------------ feedback
    def notify(self, title, body, error=False):
        if error:
            print(f"[UbuntuOCR] {title}: {body}", file=sys.stderr)
        if not self.cfg.get("notify", True) and not error:
            return
        if Notify is None:
            return
        try:
            n = Notify.Notification.new(title, body, "ubuntuocr")
            n.set_hint("desktop-entry", GLib.Variant("s", "ubuntuocr"))
            n.set_urgency(Notify.Urgency.NORMAL)
            n.set_timeout(3500)
            n.show()
        except GLib.Error:
            pass


def main():
    app = UbuntuOCRApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
