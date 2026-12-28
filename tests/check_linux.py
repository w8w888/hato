"""Drives the real Linux window against pretend_core.py. Needs a screen, such as xvfb-run's. Usage: check_linux.py <folder for pictures>"""
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "linux"))
import hato
from hato import Adw, Gdk, Gio, GLib, Gtk
from views import Card

PICTURES = pathlib.Path(sys.argv[1])
bad = 0


class Core:
    """pretend_core.py in its own process."""
    def __init__(self, news):
        self.news = news
        self.p = subprocess.Popen([sys.executable, str(ROOT / "tests/pretend_core.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        threading.Thread(target=lambda: [news.write(x) for x in self.p.stdout], daemon=True).start()

    def run(self, lines):
        for x in lines:
            self.p.stdin.write(x + "\n")
            self.p.stdin.flush()
        self.p.stdin.close()
        self.p.wait(40)


def spin(seconds=0.0):
    end = time.monotonic() + seconds
    while True:
        while GLib.MainContext.default().iteration(False):
            if time.monotonic() > end + 3:
                break
        if time.monotonic() >= end:
            return
        time.sleep(0.005)


def until(name, test):
    global bad
    for _ in range(120):
        spin(0.05)
        if test():
            return print("ok    " + name, flush=True)
    bad += 1
    print("FAIL  " + name, flush=True)


def inside(w):
    yield w
    c = w.get_first_child()
    while c:
        yield from inside(c)
        c = c.get_next_sibling()


def words(w):
    return "\n".join(x.get_text() for x in inside(w) if isinstance(x, Gtk.Label) and x.get_mapped())


def picture(name, w=None, dark=False):
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT)
    spin(0.5)
    w = w or ui
    s = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(w).snapshot(s, w.get_width(), w.get_height())
    w.get_native().get_renderer().render_texture(s.to_node(), None).save_to_png(str(PICTURES / ("linux-%s.png" % name)))


def press(b):
    if b.get_sensitive():
        b.emit("clicked")
    else:
        print("  can't press “%s”: it's off" % b.get_label())


app = hato.Hato(start=Core, flags=Gio.ApplicationFlags.NON_UNIQUE)
alerts, asked, files, sites = [], [], [], []
app.alert = lambda name, title, text, view: alerts.append((title, text, view))
sounds = []
app.sound = lambda: sounds.append(1)
app.register(None)
app.activate()
ui = app.window
ui.question = asked.append                      # questions wait here instead of appearing
ui.choose_file = lambda what, name=None: files.append(what)
ui.browse = sites.append
ui.is_active = lambda: False
messages, compose, side, own = ui.messages, ui.compose, ui.side, ui.settings


def answer(a): asked[-1].emit("response", a)
def cards(): return messages.cards


def enter(name, picture_name=None):
    """Shows the last question for real and presses Enter: that must never be a yes."""
    d, answers = asked[-1], []
    d.connect("response", lambda _, a: answers.append(a))
    hato.Window.question(ui, d)
    until("%s: open, with a place for the keyboard" % name, lambda: ui.get_visible_dialog() == d and ui.get_focus() and ui.get_focus().is_ancestor(d))
    if picture_name:
        picture(picture_name)
    ui.emit("activate-focus")
    ui.emit("activate-default")
    spin(0.5)
    until("%s: Enter never says yes" % name, lambda: d.get_default_response() is None and "yes" not in answers)
    d.force_close()
    spin(0.3)


def shown(): return "\n".join(words(c) for c in cards())
def sent(): return [c for c in cards() if c.message["kind"] == "sent"]
def places(): return [c["name"] for c in compose.open]
def arrive(i, where): ui.receive({"event": "entry", "new": True, "item": dict(made(i), at=1.9e9, channel=where)})
def fitting(): return cards() and all(b.get_width() >= b.get_layout().get_pixel_size()[0] and b.get_height() >= b.get_layout().get_pixel_size()[1] for c in cards() for b in inside(c) if isinstance(b, Gtk.Label) and b.get_mapped())


def made(i):
    return {"id": i, "at": 1.7e9 + i * 600, "kind": "message", "mid": "x%d" % i, "channel": "学園街", "ghost": "", "script": "\\hx\\e", "text": "長", "note": "", "people": None, "votes": 0,
            "agrees": 0, "voted": 0, "agreed": 0, "watch": 0, "links": [], "rows": [{"who": i % 2, "face": 0, "text": "長い話です。" * (i % 40 + 1)}]}


until("connects by itself", lambda: side.state.get_text() == "Connected")
until("four messages shown", lambda: len(cards()) == 4)
until("people count", lambda: side.why.get_text().startswith("88"))
until("vote count", lambda: "Vote 3" in shown())
until("message text stays plain text", lambda: "<img src=x onerror=alert(1)><b>太字</b>" in shown())
until("mention is flagged", lambda: sum(c.message["watch"] for c in cards()) == 1)
until("one sound and one notification, for the flagged message", lambda: len(sounds) == len(alerts) == 1 and alerts[0][0] == "Flagged message in 駅前繁華街" and "手紙" in alerts[0][1] and alerts[0][2] == "watch")
until("read-only channel isn't offered", lambda: len(places()) == 2 and "更新情報" not in places())
until("Send is off with nothing written", lambda: not compose.send.get_sensitive())
until("every message fits", fitting)
picture("1-start")
compose.rows[0].box.text = "こんばんは。100%元気？"
press(compose.add_line_button)
compose.rows[1].box.text = "おう。"
compose.ghost.set_text("なる")
until("Send turns on", lambda: compose.send.get_sensitive())
until("second line is the partner's", lambda: (compose.rows[1].line["who"], compose.rows[1].line["face"]) == (1, 10))
press(compose.trying)
press(compose.send)
until("asks before sending", lambda: asked and "written for なる" in asked[-1].get_body() and [x.get_text() for x in inside(asked[-1].get_extra_child()) if isinstance(x, Gtk.Label)] == ["こんばんは。100%元気？", "おう。"])
until("Enter doesn't send", lambda: asked[-1].get_default_response() is None and asked[-1].get_response_label("no") == "Keep Editing")
picture("2-writing")
enter("preview", "3-confirm")
answer("no")
until("cancel keeps the draft and sends nothing", lambda: not sent() and not compose.sending and compose.rows[0].line["text"].startswith("こんばんは"))
press(compose.send)
answer("yes")
until("sent, logged, reach shown", lambda: len(sent()) == 1 and "sent to 42" in words(sent()[0]))
until("draft cleared after sending", lambda: len(compose.rows) == 1 and compose.rows[0].box.text == "")
until("own message can be voted on once back", lambda: sent() and "vote" in sent()[0].buttons)
press(cards()[0].buttons["vote"])
until("vote", lambda: "Voted 4" in words(cards()[0]) and not cards()[0].buttons["vote"].get_sensitive())
compose.script_kind.set_active(True)
compose.script.text = "\\h見て\\![open,x]\\e"
until("forbidden tag explained", lambda: "allow this tag" in compose.verdict.get_text() and not compose.send.get_sensitive())
picture("4-script-dark", dark=True)
until("list stays at the newest message", lambda: messages.at_end)
compose.script.text = "\\h見て\\URL[http://a.jp/]\\e"
compose.lines_kind.set_active(True)
until("script with a link stays a script", lambda: compose.script.get_visible() and compose.script_kind.get_active() and "URL" in ui.said)
compose.script.text = "\\hあ\\uい\\e"
compose.lines_kind.set_active(True)
until("plain script becomes dialogue", lambda: len(compose.rows) == 2 and compose.rows[1].box.text == "い" and not compose.script.get_visible())
press(cards()[1].buttons["link"])
until("asks before opening a link", lambda: "link to example.com?" in asked[-1].get_heading() and "http://example.com/" in asked[-1].get_body())
enter("opening a link")
answer("no")
until("and doesn't open it if you say no", lambda: not sites)
answer("yes")
until("opens it if you say yes", lambda: sites == ["http://example.com/"])
ui.search.set_text("こたつ")
until("search", lambda: len(cards()) == 1)
ui.search.set_text("")
side.pick(("watch", ""))
until("flagged view", lambda: len(cards()) == 1 and cards()[0].message["watch"])
side.pick(("all", ""))
until("back to all", lambda: len(cards()) == 5)
side.pick(("all", "学園街"))
until("clicking a channel shows only its messages", lambda: [c.message["channel"] for c in cards()] == ["学園街"])
arrive(9001, "駅前繁華街")
arrive(9002, "学園街")
until("only that channel's new messages are added", lambda: len(cards()) == 2 and cards()[1].message["id"] == 9002)
ui.search.set_text("こたつ")
until("search stays inside the channel", lambda: not cards() and messages.empty.get_visible())
ui.open("watch")
until("a clicked notification opens Flagged", lambda: len(cards()) == 1 and cards()[0].message["watch"] and not ui.search.get_text())
side.pick(("all", ""))
until("all messages again", lambda: len(cards()) == 5)
tick = side.rows[("all", "学園街")].tick
tick.set_active(False)
until("leaving a channel", lambda: places() == ["駅前繁華街"])
until("its box stays unticked, in the same row", lambda: not tick.get_active() and side.rows[("all", "学園街")].tick is tick)
old = [dict(c) for c in ui.channels]
tick.set_active(True)
ui.receive({"event": "channels", "list": old})
until("a late list doesn't undo a click", tick.get_active)
until("joining again", lambda: len(places()) == 2)

own.present(ui)
own.ticks["persist"].set_active(False)
own.play.set_selected(1)
until("settings saved", lambda: ui.options["play"] == "own")
until("Bottle's normal length limit is the start", lambda: own.limit.get_selected() == 0 and ui.options["limit"] == 1900)
own.limit.set_selected(1)
until("a raised length limit is saved", lambda: ui.options["limit"] == 3900)
until("persistent logs off, messages still shown", lambda: ui.options["persist"] is False and len(cards()) == 5)
own.words.text = "手紙\n\n こたつ "
own.save_words()
until("flagged words saved", lambda: ui.options["watch"] == ["手紙", "こたつ"])
picture("5-settings", own)
until("your ID starts hidden", lambda: own.id.get_text().startswith("••") and not own.copy_id.get_sensitive())
press(own.show_id)
until("shows your ID when asked", lambda: own.id.get_text().startswith("abc123") and own.copy_id.get_sensitive() and own.show_id.get_label() == "Hide")
press(own.show_id)
until("hides it again", lambda: own.id.get_text().startswith("••") and not own.copy_id.get_sensitive())
press(own.show_id)
until("shows it twice", lambda: own.id.get_text().startswith("abc123"))
own.force_close()
until("closing Settings hides it", lambda: own.id.get_text().startswith("••"))
ui.receive({"event": "id", "id": "late"})
until("an answer after closing stays hidden", lambda: own.id.get_text().startswith("••"))
press(own.wipe)
until("asks before deleting the log", lambda: "Delete" in asked[-1].get_heading() and asked[-1].get_default_response() is None)
enter("deleting the log")
answer("no")
side.pick(("all", "学園街"))
press(side.connect_button)
until("disconnects", lambda: side.state.get_text() == "Not connected" and not compose.send.get_sensitive())
until("channels stay readable while disconnected", lambda: [c.message["channel"] for c in cards()] == ["学園街"] and "here" not in words(side.list))
side.pick(("all", ""))
press(own.move_out)
until("exporting your ID warns you first", lambda: "Export your ID" in asked[-1].get_heading() and "keep it private" in asked[-1].get_body() and not files)
answer("yes")
until("then asks where to save it", lambda: files == ["export_id"])
press(own.bring_in)
until("importing asks for the file", lambda: files == ["export_id", "import_id"])
file = PICTURES / "My ID.hatoid"
file.unlink(missing_ok=True)
app.tell("export_id", path=str(file))
until("saves the ID in a file only you can read", lambda: "was exported" in ui.said and "ID: abc123" in file.read_text() and file.stat().st_mode & 0o777 == 0o600)
file.write_text("Hato ID, version 1\n\nID: %s\n" % ("zyx987." * 9))
app.tell("import_id", path=str(file))
until("asks before replacing an ID", lambda: "Replace the ID" in asked[-1].get_heading() and asked[-1].get_default_response() is None)
enter("replacing an ID")
answer("yes")
until("replaces it, and stays disconnected", lambda: "was imported" in ui.said and side.state.get_text() == "Not connected")
file.unlink()
ui.receive({"event": "exposed"})
until("warns if other computers can reach the ghost", lambda: "reach your ghost" in asked[-1].get_heading() and "port 9801" in asked[-1].get_body())
hato.Window.question(ui, asked[-1])
picture("5c-port")
asked[-1].force_close()
answer("no")
until("and will again next time, unless told not to", lambda: ui.options["warnport"] is True and not [x for x in sites if "9801" in x])
answer("yes")
until("shows how to block it", lambda: sites[-1].endswith("PROTOCOL.md#keeping-port-9801-private"))
answer("other")
until("the warning can be turned off for good", lambda: ui.options["warnport"] is False)
own.ticks["notify"].set_active(False)
until("notifications can be turned off", lambda: app.options["notify"] is False)


def room(): return all(not w.get_mapped() or w.get_width() >= w.measure(Gtk.Orientation.HORIZONTAL, -1)[0] for w in ui.parts)
def same_view(): return (ui.view, ui.channel, side.picked) == ("all", "", ("all", "")) and side.list.get_selected_row() == side.rows[side.picked]
def tucked(): return ui.split.get_collapsed() and not ui.split.get_show_sidebar()


until("the sidebar shows when there's room", lambda: not ui.split.get_collapsed() and ui.split.get_show_sidebar() and room())
usual = Gtk.Settings.get_default().get_property("gtk-font-name")
for font, size in ((usual, "small"), ("Sans 14", "small with big letters")):
    Gtk.Settings.get_default().set_property("gtk-font-name", font)
    spin(1.2)                                   # it looks at the font once a second
    ui.set_default_size(500, 400)
    until("%s: the sidebar tucks away" % size, lambda: ui.get_width() < ui.sizes[1] - 100 and tucked() and room())
    until("%s: the view stays the same" % size, same_view)
    until("%s: still at the newest message" % size, lambda: messages.at_end)
    until("%s: every message fits" % size, fitting)
    picture("6-" + size.replace(" ", "-"))
    ui.split.set_show_sidebar(True)
    until("%s: the sidebar can be opened" % size, lambda: ui.split.get_show_sidebar() and room() and ui.view == "all")
    side.list.select_row(side.rows[("sent", "")])         # as a click does
    until("%s: choosing something closes it" % size, lambda: ui.view == "sent" and tucked())
    side.pick(("all", ""))
    ui.set_default_size(ui.sizes[1] + 60, 740)
    until("%s: the sidebar comes back with the room" % size, lambda: not ui.split.get_collapsed() and ui.split.get_show_sidebar() and room())
    spin(0.4)
    until("%s: the view is still the same" % size, same_view)
Gtk.Settings.get_default().set_property("gtk-font-name", usual)
spin(1.2)
ui.set_default_size(1020, 740)

app.help()
manual, source = app.manual, (ROOT / "MANUAL.md").read_text("utf-8")
until("the manual shows every section, without Markdown marks", lambda: [s[0] for s in manual.sections] == [x[3:] for x in source.split("\n") if x.startswith("## ")] and not any(x in manual.words for x in ("**", "`", "](", "#")))
until("tags in the manual keep their backslashes", lambda: "\\h and \\u switch" in manual.words and "\\\\ writes a backslash" in manual.words)
picture("8-manual", manual)
manual.jump(5)
until("choosing a section goes to it", lambda: manual.scroll.get_vadjustment().get_value() > 500 and manual.list.get_selected_row().get_index() == 5)
manual.jump(0)
until("scrolling marks the section you're in", lambda: manual.list.get_selected_row().get_index() == 0)
manual.search.set_text("luid-replaced")
until("the manual can be searched", lambda: manual.buffer.get_iter_at_mark(manual.buffer.get_insert()).get_offset() > 1000)
manual.close()

ui.receive({"event": "state", "status": "needs_id", "text": ""})
press(side.connect_button)
until("first time: offers to get an ID, or import one", lambda: side.connect_button.get_label() == "Get Started…" and "Get an anonymous ID" in asked[-1].get_heading()
      and [asked[-1].get_response_label(x) for x in ("yes", "no", "other")] == ["Get My ID", "Not Now", "Import an ID…"])
answer("other")
until("importing one asks for the file", lambda: files == ["export_id", "import_id", "import_id"])

# A long log, made up here
page = {"event": "page", "seq": 0, "before": None, "more": True}
began = time.monotonic()
ui.receive(dict(page, items=[made(i) for i in range(1001, 1101)]))
spin()
took = time.monotonic() - began
until("100 messages open quickly, at the newest (%.1f s)" % took, lambda: took < 2 and messages.at_end and len(cards()) == 100)
ui.set_default_size(1150, 740)
until("long messages fit after resizing", lambda: ui.get_width() > 1100 and fitting() and messages.at_end)
messages.adj.set_value(2000)
spin(0.2)
ui.receive({"event": "entry", "item": made(1101), "new": True})
until("a new message doesn't move you while reading back", lambda: abs(messages.adj.get_value() - 2000) < 1 and len(cards()) == 101)
messages.adj.set_value(0)
spin(0.2)
gap = messages.adj.get_upper()
ui.receive(dict(page, items=[made(i) for i in range(901, 1001)], more=False, before=1001))
until("older messages load without losing your place", lambda: len(cards()) == 201 and abs(messages.adj.get_upper() - messages.adj.get_value() - gap) < 60)
picture("7-long")
messages.show("end")
messages.adj.set_value(messages.adj.get_upper())
for i in range(1102, 1102 + 450):
    messages.put(made(i))
messages.show()
until("a very long list puts the oldest away", lambda: len(cards()) == messages.MOST and messages.more and messages.at_end)

app.status, app.told = "on", False
ui.close()
until("closing the window keeps it running, and says so once", lambda: not ui.get_visible() and alerts[-1][0] == "Hato is still running" and app.get_windows())
app.activate()
until("opening it again brings it back", ui.get_visible)
app.leave()
app.finish()
print("All window checks passed." if not bad else "%d window checks FAILED." % bad)
sys.exit(bool(bad))
