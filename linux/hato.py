#!/usr/bin/python3
"""Hato for Linux. Runs hato_core.py, passes news and commands between it and the window, and looks after what concerns the desktop itself."""
import json
import os
import queue
import signal
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]         # installed, it's all in one folder

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gio, GLib, Gtk
    if (Adw.get_major_version(), Adw.get_minor_version()) < (1, 5):
        raise ValueError("libadwaita is too old")
except (ImportError, ValueError) as e:
    sys.exit("Hato needs Python's GObject library, GTK 4 and libadwaita 1.5 or later (%s).\nSee https://github.com/w8w888/hato#install" % e)

import hato_core
import hato_receiver
from manual import Manual
from window import Window

ID = "io.github.w8w888.hato"        # also the name of the icon and the .desktop file
SITE = "http://bottle.mikage.to/"


def beside(name):
    return next((p for p in (HERE / name, HERE.parent / name) if p.exists()), HERE / name)


class News:
    """What the core writes to. Its news arrives on other threads, and the window may only be touched on this one."""

    def __init__(self, tell):
        self.tell = tell

    def write(self, line):
        GLib.idle_add(self.tell, json.loads(line))

    def flush(self):
        pass


class Hato(Adw.Application):
    def __init__(self, start=None, **props):
        super().__init__(application_id=ID, **props)
        self.start = start or (lambda news: hato_core.App(hato_receiver.data_folder(), news))
        self.window = self.manual = self.core = None
        self.orders, self.awake, self.unseen, self.told = queue.Queue(), 0, 0, False
        self.status, self.options = "off", {}

    # ---- starting and stopping

    def do_startup(self):
        Adw.Application.do_startup(self)
        GLib.set_application_name("Hato")
        Gtk.Window.set_default_icon_name(ID)
        for name, act, *keys in (("export", self.export, "<Ctrl>e"), ("export-id", lambda: self.window.export_id()), ("import-id", lambda: self.window.import_id()),
                                 ("settings", self.settings, "<Ctrl>comma"), ("manual", self.help, "F1"), ("site", lambda: self.window.browse(SITE)), ("about", self.about),
                                 ("find", self.find, "<Ctrl>f"), ("sidebar", self.sidebar, "F9", "<Ctrl>b"), ("full", self.full, "F11"),
                                 ("close", lambda: self.get_active_window().close(), "<Ctrl>w"), ("quit", self.leave, "<Ctrl>q")):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _, __, act=act: act())
            self.add_action(a)
            if keys:
                self.set_accels_for_action("app." + name, keys)
        a = Gio.SimpleAction.new("open", GLib.VariantType("s"))         # for a clicked notification
        a.connect("activate", lambda _, view: self.window and self.window.open(view.get_string()))
        self.add_action(a)
        for s in (signal.SIGINT, signal.SIGTERM):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, s, self.leave)

    def do_activate(self):
        if not self.window:
            self.window = Window(self.tell, application=self, icon_name=ID)
            self.window.connect("close-request", self.closing)
            self.window.connect("notify::is-active", self.looked)
            try:
                self.core = self.start(News(self.received))
            except OSError as e:
                self.window.fail("Hato couldn't open its folder or log: %s" % e)
            else:
                self.thread = threading.Thread(target=self.core.run, args=(iter(self.orders.get, None),), daemon=True)
                self.thread.start()
                self.tell("hello")
                self.watch_sleep()
        self.window.present()

    def closing(self, _):
        """Closing the window keeps receiving. Opening Hato again brings it back."""
        self.window.flush()
        self.window.set_visible(False)
        if not self.told and self.status in ("on", "connecting", "waiting"):
            self.told = True
            self.alert("running", "Hato is still running", "Open Hato again to bring it back. To quit, choose Quit and Disconnect in its menu.", "all")
        return True

    def leave(self):
        if self.window:
            self.window.flush()
            self.window.set_visible(False)
        self.quit()

    def finish(self):
        """After the window has gone, lets a message being sent finish."""
        if self.core:
            self.orders.put(None)
            self.thread.join(40)

    # ---- the core

    def tell(self, what, **v):
        self.orders.put(json.dumps(dict(v, do=what)))

    def received(self, e):
        self.notice(e)
        self.window.receive(e)

    def notice(self, e):
        """The parts of the news that concern the desktop."""
        if e["event"] == "state":
            self.status = e["status"]
            self.stay_awake()
        elif e["event"] == "settings":
            self.options = e["data"]
            self.stay_awake()
        elif e["event"] == "entry" and e.get("new") and (e["item"]["watch"] or e["item"]["kind"] == "notice"):
            m = e["item"]
            if self.options.get("sound") is not False:
                self.sound()
            if not self.window.is_active():
                self.unseen += 1
                self.badge()
                if self.options.get("notify") is not False:
                    official = m["kind"] == "notice"
                    self.alert("message", "Notice from Bottle's admins" if official else "Flagged message" + (" in " + m["channel"] if m["channel"] else ""),
                               m["text"][:300], "all" if official else "watch")

    # ---- the desktop

    def alert(self, name, title, text, view):               # the window check replaces this
        n = Gio.Notification.new(title)
        n.set_body(text.replace("<", "‹"))         # some desktops read this as markup, and strangers wrote it
        n.set_default_action_and_target("app.open", GLib.Variant("s", view))
        self.send_notification(name, n)

    def looked(self, *_):
        if self.window.is_active() and self.unseen:
            self.unseen = 0
            self.badge()
            self.withdraw_notification("message")

    def badge(self):
        """The count on the dock or taskbar icon, on desktops that show one."""
        bus = self.get_dbus_connection()
        if bus:
            bus.emit_signal(None, "/io/github/w8w888/hato", "com.canonical.Unity.LauncherEntry", "Update", GLib.Variant("(sa{sv})", (
                "application://%s.desktop" % ID, {"count": GLib.Variant("x", self.unseen), "count-visible": GLib.Variant("b", self.unseen > 0)})))

    def sound(self):
        try:
            gi.require_version("GSound", "1.0")
            from gi.repository import GSound
            if not hasattr(self, "sounds"):
                self.sounds = GSound.Context()
                self.sounds.init()
            self.sounds.play_simple({"event.id": "message-new-instant"})
        except (ImportError, ValueError, GLib.Error):
            Gdk.Display.get_default().beep()

    def stay_awake(self):
        want = self.status in ("on", "connecting", "waiting") and self.options.get("awake") is not False
        if want and not self.awake:
            self.awake = self.inhibit(self.window, Gtk.ApplicationInhibitFlags.SUSPEND, "Receiving messages")
        elif not want and self.awake:
            self.uninhibit(self.awake)
            self.awake = 0

    def watch_sleep(self):
        """After sleeping the connection is probably dead, so this checks it right away."""
        def got(_, result):
            try:
                self.system = Gio.bus_get_finish(result)
            except GLib.Error:
                return
            self.system.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep", "/org/freedesktop/login1", None, 0,
                                         lambda *a: a[-1].unpack()[0] or self.tell("woke"))
        Gio.bus_get(Gio.BusType.SYSTEM, None, got)

    # ---- the menu

    def export(self):
        self.window.choose_file("export", "Hato log.tsv")

    def settings(self):
        self.window.present()
        self.window.settings.present(self.window)

    def find(self):
        w = self.get_active_window()
        (w if w == self.manual else self.window).search.grab_focus()

    def sidebar(self):
        self.window.split.set_show_sidebar(not self.window.split.get_show_sidebar())

    def full(self):
        w = self.get_active_window()
        w.unfullscreen() if w.is_fullscreen() else w.fullscreen()

    def help(self):
        if not self.manual:
            file = beside("MANUAL.md")
            text = file.read_text("utf-8") if file.exists() else "# Hato Manual\n\nThe manual is missing from this copy of Hato. Read it at [GitHub](https://github.com/w8w888/hato/blob/main/MANUAL.md)."
            self.manual = Manual(text, lambda address: self.window.browse(address), application=self)
        self.manual.present()

    def about(self):
        self.window.ask("Hato " + hato_core.VERSION, "An unofficial Linux app for SSTP Bottle. It isn't connected with or endorsed by Bottle's administrators.\n\n"
                        "MIT license. Messages belong to the people who wrote them.\n\nThe pigeon is from a 1906 book of pigeon breeds, credited to Anton Schöner.", None, "OK", lambda _: None)


def main():
    os.umask(0o077)
    app = Hato()
    code = app.run(sys.argv)
    app.finish()
    return code


if __name__ == "__main__":
    sys.exit(main())
