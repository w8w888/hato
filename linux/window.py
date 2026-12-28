"""The window: a sidebar, the messages, and a place to write. It draws what hato_core.py reports and sends it commands."""
import time

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from views import CSS, MessageList, TextBox, bubbles, button, detail, label, real_site, row, title

VIEWS = [("all", "All", "view-list-symbolic"), ("watch", "Flagged", "emblem-important-symbolic"), ("sent", "Sent by You", "mail-send-symbolic")]
LIMITS = [(1900, "1,900 bytes (normal)"), (3900, "3,900 bytes"), (6900, "6,900 bytes")]
PORT_HELP = "https://github.com/w8w888/hato/blob/main/PROTOCOL.md#keeping-port-9801-private"
PLAYS = [("all", "Every message"), ("own", "Only messages written for it"), ("none", "Nothing (just show them here)")]


class Sidebar(Gtk.Box):
    picking = False

    def __init__(self, chosen, ticked, connecting, in_use):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.chosen, self.ticked, self.in_use = chosen, ticked, in_use
        self.picked, self.quiet, self.names, self.rows = ("all", ""), False, None, {}
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.add_css_class("navigation-sidebar")
        self.list.update_property([Gtk.AccessibleProperty.LABEL], ["Messages and channels"])
        self.list.connect("row-selected", self._selected)
        self.append(Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.append(Gtk.Separator())
        self.dot, self.state = label("●", "dot"), label("Starting…", "heading")
        self.why = label("", "caption", wrap=True)
        self.connect_button = button("Connect", None, connecting)
        self.connect_button.set_halign(Gtk.Align.START)
        self.append(row(row(self.dot, self.state, gap=6), self.why, self.connect_button, vertical=True, gap=6,
                        margin_start=18, margin_end=16, margin_top=12, margin_bottom=16))

    def _add(self, child, key=None):
        r = Gtk.ListBoxRow(child=child, selectable=key is not None, activatable=key is not None)
        if key:
            r.key = key
            self.rows[key] = r
        self.list.append(r)
        return r

    def show(self, channels, live, hint):
        names = [c["name"] for c in channels] if not hint else hint
        if names != self.names:                 # otherwise the rows stay, so a click in progress isn't lost
            self.names, self.quiet, self.rows = names, True, {}
            self.list.remove_all()
            self._add(label("Messages", "caption-heading", "dim-label"))
            for key, text, icon in VIEWS:
                self._add(row(Gtk.Image(icon_name=icon), label(text)), (key, ""))
            self._add(label("Channels", "caption-heading", "dim-label", margin_top=8))
            if hint:
                self._add(label(hint, "dim-label"))
            for c in [] if hint else channels:
                tick, small = Gtk.CheckButton(valign=Gtk.Align.START), label("", "caption", "dim-label")
                r = self._add(row(tick, row(label(c["name"]), small, vertical=True, gap=1), gap=6, margin_top=3, margin_bottom=3), ("all", c["name"]))
                r.tick, r.small = tick, small
                tick.connect("toggled", self._toggled, c["name"])
            self.quiet = False
            self.pick(self.picked)
        for c in [] if hint else channels:
            r = self.rows[("all", c["name"])]
            self.quiet = True
            r.tick.set_active(c["wanted"])
            self.quiet = False
            r.small.set_text(detail(c, live))
            r.set_tooltip_text(c["info"] or None)
            r.tick.update_property([Gtk.AccessibleProperty.LABEL], ["%s, %s" % (title(c), detail(c, live))])

    def _toggled(self, tick, name):
        if not self.quiet:
            self.ticked(name, tick.get_active())

    def pick(self, key):
        """Selects a view or channel, or All if it's no longer listed."""
        self.picking = True
        self.list.select_row(self.rows.get(key) or self.rows[("all", "")])
        self.picking = False

    def _selected(self, _, r):
        if r and not self.quiet and r.key != self.picked:
            if not self.picking and not self.in_use():      # GTK moved the focus as the sidebar came or went; nobody chose this
                GLib.idle_add(lambda: self.pick(self.picked))
                return
            self.picked = r.key
            self.chosen(*r.key)


class LineRow(Gtk.Box):
    """One line of dialogue: who says it, with which face, and the words."""

    def __init__(self, line, number, changed, removed):
        super().__init__(spacing=8)
        self.line, self.changed, self.quiet = dict(line), changed, False
        self.who = Gtk.DropDown.new_from_strings(["Main", "Partner"])
        self.who.set_size_request(106, -1)
        self.who.set_selected(line["who"])
        self.face = Gtk.SpinButton.new_with_range(-1, 99999, 1)
        self.face.set_width_chars(3)
        self.face.set_value(line["face"])
        self.face.set_tooltip_text("Face number. Common ones: 0 normal, 2 surprised, 4 troubled, 5 smiling, 7 angry; partner 10")
        self.box = TextBox("Line %d" % number, 32, 110, "What should the ghost say?" if number == 1 else "")
        self.box.text = line["text"]
        for w, name in ((self.who, "Who speaks"), (self.face, "Face number")):
            w.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.remove_button = button("", "list-remove-symbolic", lambda: removed(self), "flat", tip="Remove this line", name="Remove line %d" % number)
        for w in (self.who, self.face, self.box, self.remove_button):
            w.set_valign(Gtk.Align.START)
            self.append(w)
        self.tint()
        self.who.connect("notify::selected", self._who)
        self.face.connect("value-changed", self._face)
        self.box.connect("changed", self._text)

    def tint(self):
        self.box.remove_css_class("main")
        self.box.remove_css_class("partner")
        self.box.add_css_class("partner" if self.line["who"] else "main")

    def _who(self, *_):
        self.line["who"] = self.who.get_selected()
        self.line["face"] = 10 if self.line["who"] else 0
        self.face.set_value(self.line["face"])
        self.tint()
        self.changed()

    def _face(self, _):
        self.line["face"] = self.face.get_value_as_int()
        self.changed()

    def _text(self, _):
        self.line["text"] = self.box.text
        self.changed()


def blank(who=0):
    return {"who": who, "face": 10 if who else 0, "text": ""}


class Compose(Gtk.Box):
    def __init__(self, core, ask, toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("compose")
        self.core, self.ask, self.toast = core, ask, toast
        self.channels, self.open, self.wanted, self.rows = [], [], "", []
        self.checked, self.sending, self.scripting, self.seq, self.quiet = {"problems": ["…"]}, False, False, 0, False
        self.checking = self.saving = 0
        self.to = Gtk.DropDown.new_from_strings([])
        self.ghost = Gtk.Entry(width_chars=12, max_width_chars=18, tooltip_text="The main character this is written for. Leave it empty for the channel's usual ghost.")
        self.names = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.names.connect("row-activated", self._named)
        self.known = []
        pop = Gtk.Popover(child=Gtk.ScrolledWindow(child=self.names, propagate_natural_height=True, propagate_natural_width=True, max_content_height=300, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.recent = Gtk.MenuButton(icon_name="pan-down-symbolic", popover=pop, tooltip_text="Ghosts in your log", sensitive=False)
        ghosts = row(self.ghost, self.recent, gap=0)
        ghosts.add_css_class("linked")
        self.lines_kind, self.script_kind = Gtk.ToggleButton(label="Dialogue", active=True), Gtk.ToggleButton(label="Script")
        self.script_kind.set_group(self.lines_kind)
        kinds = row(self.lines_kind, self.script_kind, gap=0)
        kinds.add_css_class("linked")
        for w, name in ((self.to, "Channel to send to"), (self.ghost, "For ghost"), (kinds, "Write as")):
            w.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.append(row(Gtk.Label(label="To"), self.to, Gtk.Label(label="For ghost", margin_start=8), ghosts, Gtk.Box(hexpand=True), kinds))
        self.lines = row(vertical=True, gap=6)
        self.scroll = Gtk.ScrolledWindow(child=self.lines, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=200)
        self.script = TextBox("Script", 92, 180, code=True)
        self.script.set_visible(False)
        self.verdict = label("", "caption", "dim-label", wrap=True, lines=3, ellipsize=3)
        self.add_line_button, self.clear = button("Add Line", None, self.add_line), button("Clear", None, self.wipe)
        self.trying = button("Try on My Ghost", None, lambda: self.core("try", **self.draft, ghost=self.ghost.get_text()))
        self.send = button("Send…", None, self.review, "suggested-action")
        self.append(self.scroll)
        self.append(self.script)
        self.append(self.verdict)
        self.append(row(self.add_line_button, self.clear, Gtk.Box(hexpand=True), self.trying, self.send))
        self.set_rows([blank()])
        self.show([])
        self.to.connect("notify::selected", self._to)
        self.ghost.connect("changed", lambda _: self.check())
        self.script.connect("changed", lambda _: self.check())
        self.script_kind.connect("toggled", self._kind)

    # The draft
    @property
    def draft(self):
        return {"script": self.script.text} if self.scripting else {"rows": [r.line for r in self.rows]}

    @property
    def channel(self):
        i = self.to.get_selected()
        return self.open[i]["name"] if i < len(self.open) else ""

    def set_rows(self, new, focus=None):
        for r in self.rows:
            self.lines.remove(r)

        def removed(gone):
            self.set_rows([r.line for r in self.rows if r is not gone])
            self.check()
        self.rows = [LineRow(x, i + 1, self.check, removed) for i, x in enumerate(new or [blank()])]
        for r in self.rows:
            self.lines.append(r)
        if focus is not None:
            r = self.rows[focus]

            def go():
                r.box.view.grab_focus()
                a = self.scroll.get_vadjustment()
                a.set_value(a.get_upper())
            GLib.idle_add(go)

    def add_line(self):
        lines = [r.line for r in self.rows]
        self.set_rows(lines + [blank(1 - lines[-1]["who"])], len(lines))
        self.check()

    def wipe(self):
        self.set_rows([blank()])
        self.script.text = ""
        self.check()

    def restore(self, d):
        self.wanted = str(d.get("channel") or "")
        self.ghost.set_text(str(d.get("ghost") or ""))
        rows = [{"who": int(x.get("who") == 1), "face": int(x.get("face") or 0), "text": str(x.get("text") or "")} for x in d.get("rows") or [] if isinstance(x, dict)]
        if rows:
            self.set_rows(rows)
        if d.get("mode") == "script":
            self.use_script(str(d.get("script") or ""))

    def check(self):
        self.checked = {"problems": ["…"]}
        self.ready()
        for t in (self.checking, self.saving):
            if t:
                GLib.source_remove(t)
        self.checking, self.saving = GLib.timeout_add(120, self._check), GLib.timeout_add(800, self._save)

    def _check(self):
        self.checking = 0
        self.seq += 1
        self.core("check", **self.draft, seq=self.seq)

    def _save(self):
        self.saving = 0
        self.core("settings", data={"draft": dict(self.draft, mode="script" if self.scripting else "rows", ghost=self.ghost.get_text(), channel=self.channel)})

    def flush(self):
        if self.saving:
            GLib.source_remove(self.saving)
            self._save()

    def ready(self):
        fine = not self.checked["problems"]
        self.send.set_sensitive(fine and bool(self.channel) and not self.sending)
        self.trying.set_sensitive(fine)
        self.send.set_label("Sending…" if self.sending else "Send…")

    def got(self, e):
        if e["seq"] != self.seq or self.checking:
            return
        self.checked = e
        if not e["script"] and not e["rows"]:
            self.tell("")
        elif e["problems"]:
            self.tell(e["problems"][0], "error")
        elif e["warnings"]:
            self.tell(e["warnings"][0], "warning")
        else:
            self.tell("%d bytes. %s" % (e["bytes"], "Ready." if self.scripting else "Script: " + e["script"]))
        self.ready()

    def tell(self, s, css="dim-label"):
        self.verdict.set_text(s)
        self.verdict.set_css_classes(["caption", css])

    # Dialogue or script
    def _kind(self, _):
        if self.quiet:
            return
        if self.script_kind.get_active():
            self.use_script(self.checked.get("script", ""))
        else:
            GLib.idle_add(self._mark, True)     # the answer to this switches it, unless something would be lost
            self.core("to_rows", script=self.script.text)

    def _mark(self, script):
        self.quiet = True
        (self.script_kind if script else self.lines_kind).set_active(True)
        self.quiet = False

    def use_script(self, s):
        self.script.text = s
        self._swap(True)

    def got_rows(self, e):
        if e["lost"]:
            return self.toast("This stays as a script: dialogue lines can't hold %s." % " ".join(e["lost"]))
        self.set_rows(e["rows"])
        self._swap(False)

    def _swap(self, script):
        self.scripting = script
        self._mark(script)
        self.scroll.set_visible(not script)
        self.add_line_button.set_visible(not script)
        self.script.set_visible(script)
        self.check()

    # Where it goes
    def show(self, channels):
        old, self.channels = self.channel or self.wanted, channels
        new = [c for c in channels if c["open"]]
        self.quiet = True
        if [c["name"] for c in new] != [c["name"] for c in self.open] or not new:
            self.to.set_model(Gtk.StringList.new([title(c) for c in new] or ["Join a channel first"]))
        self.open = new
        self.quiet = False
        self.to.set_sensitive(bool(new))
        self.wanted = old
        self.pick(old)
        self.ready()

    def pick(self, name):
        for i, c in enumerate(self.open):
            if c["name"] == name:
                self.quiet = True
                self.to.set_selected(i)
                self.quiet = False
        self._hint()

    def _hint(self):
        usual = next((c["ghost"] for c in self.open if c["name"] == self.channel), "")
        self.ghost.set_placeholder_text(usual or "the usual one")

    def _to(self, *_):
        if not self.quiet:
            self.wanted = self.channel
            self._hint()
            self.check()

    def ghosts(self, names):
        for n in names:
            if n not in self.known:
                self.known.append(n)
                self.names.append(label(n, margin_start=6, margin_end=6, margin_top=4, margin_bottom=4))
        self.recent.set_sensitive(bool(self.known))

    def _named(self, _, r):
        self.ghost.set_text(self.known[r.get_index()])
        self.recent.popdown()

    def reply(self, m):
        self.pick(m["channel"])
        self.wanted = self.channel
        self.ghost.set_text(m["ghost"])
        (self.script if self.scripting else self.rows[-1].box).view.grab_focus()
        self.check()

    def edit_again(self, m):
        self.ghost.set_text(m["ghost"])
        self.pick(m["channel"])
        self.use_script(m["script"])

    # Sending. What was shown in the question is exactly what goes out.
    def review(self):
        c = next((c for c in self.open if c["name"] == self.channel), None)
        if not c or not self.send.get_sensitive():
            return
        what, name = self.checked, self.ghost.get_text().strip()
        usual = "the channel's usual ghost" + (" (%s)" % c["ghost"] if c["ghost"] else "")
        text = ["To %s (%s here), written for %s." % (c["name"], c["users"], name or usual)]
        if c["warnpost"]:
            text.append(c["info"] or "This channel asks people to check before sending.")
        text += what["warnings"]
        text.append("Bottle is public. This goes to everyone in the channel and into Bottle's public log, and it can't be taken back. Your name isn't shown.")
        preview = Gtk.ScrolledWindow(child=bubbles(what["rows"], False), hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=240)

        def then(answer):
            if answer == "yes" and not self.sending:
                self.sending = True
                self.ready()
                self.core("post", channel=c["name"], script=what["script"], ghost=name)
        self.ask("Send this to everyone?", "\n\n".join(text), "Send", "Keep Editing", then, extra=preview)

    def posted(self, e):
        self.sending = False
        self.toast(e["text"])
        if e["ok"]:
            self.wipe()
        else:
            self.ready()
            self.tell(e["text"], "error")


class Settings(Adw.PreferencesDialog):
    """Changes take effect right away."""

    def __init__(self, ui):
        super().__init__(title="Settings", content_width=600, content_height=680)
        self.ui, self.core, self.now, self.quiet = ui, ui.core, {}, False
        self.shown_id, self.asked = "", False
        page = Adw.PreferencesPage()
        self.add(page)

        def group(name, about="", *rows):
            g = Adw.PreferencesGroup(title=name, description=about)
            for r in rows:
                g.add(r)
            page.add(g)
            return g
        self.ticks = {}

        def tick(key, name, about=""):
            r = self.ticks[key] = Adw.SwitchRow(title=name, subtitle=about)
            r.connect("notify::active", lambda r, _: self.quiet or self.core("settings", data={key: r.get_active()}))
            return r
        self.play = Adw.ComboRow(title="Your ghost performs", use_subtitle=True, model=Gtk.StringList.new([x[1] for x in PLAYS]))
        self.play.connect("notify::selected", lambda r, _: self.quiet or self.core("settings", data={"play": PLAYS[r.get_selected()][0]}))
        self.limit = Adw.ComboRow(title="Longest message", subtitle="Raise this only if Bottle has raised yours.", model=Gtk.StringList.new([x[1] for x in LIMITS]))
        self.limit.connect("notify::selected", lambda r, _: self.quiet or self.core("settings", data={"limit": LIMITS[r.get_selected()][0]}))
        group("", "", self.play, self.limit)
        self.words = TextBox("Flag messages that mention", 92, 92)
        self.words.connect("left", lambda _: self.save_words())
        group("Flag messages that mention", "One word or name per line.", self.words)
        group("", "", tick("sound", "Play a sound when one is flagged"), tick("notify", "Show a notification when one is flagged"))
        group("Connection", "", tick("autoconnect", "Connect when Hato opens"),
              tick("awake", "Keep the computer awake while connected", "Closing a laptop's lid can still put it to sleep."))
        self.wipe = button("Delete the Log…", None, ui.ask_to_wipe, "destructive-action")
        self.wipe.set_halign(Gtk.Align.START)
        self.wipe.set_margin_top(10)
        group("Log", "", tick("persist", "Persistent logs", "Keeps messages on this computer after you quit. When off, new messages are forgotten when you quit; ones already saved stay until you delete the log."), self.wipe)
        self.id = label("", "monospace", wrap=True)
        self.show_id, self.copy_id = button("Show", None, self._toggle), button("Copy", None, self._copy)
        self.move_out, self.bring_in = button("Export ID…", None, ui.export_id), button("Import ID…", None, ui.import_id)
        group("Your ID", "It works like a password: anyone who has it can use Bottle as you.",
              row(self.id, row(self.show_id, self.copy_id), row(self.move_out, self.bring_in, margin_top=6),
                  label("Export saves your ID in a file, as a backup or to use elsewhere. Import uses an ID you already have.", "caption", "dim-label", wrap=True), vertical=True))
        self.connect("closed", lambda _: self.left())
        self.got_id("")

    def got_id(self, new):
        """The ID stays hidden until asked for, and is forgotten again when Settings closes."""
        asked, self.asked = self.asked, False
        if new and not asked:
            return                              # it came after Settings closed
        self.shown_id = new
        self.id.set_text(new or ("You don't have one yet." if asked else "•" * 24))
        self.id.set_selectable(bool(new))
        self.show_id.set_label("Hide" if new else "Show")
        self.copy_id.set_label("Copy")
        self.copy_id.set_sensitive(bool(new))

    def _toggle(self):
        if self.shown_id:
            self.got_id("")
        else:
            self.asked = True
            self.core("show_id")

    def _copy(self):
        secret = Gdk.ContentProvider.new_for_bytes("x-kde-passwordManagerHint", GLib.Bytes.new(b"secret"))     # asks clipboard managers not to keep it
        self.get_clipboard().set_content(Gdk.ContentProvider.new_union([Gdk.ContentProvider.new_for_value(self.shown_id), secret]))
        self.copy_id.set_label("Copied")

    def update(self, s):
        self.now, self.quiet = dict(s), True
        self.play.set_selected(next((i for i, x in enumerate(PLAYS) if x[0] == s.get("play")), 0))
        self.limit.set_selected(next((i for i, x in enumerate(LIMITS) if x[0] == s.get("limit")), 0))
        for key, r in self.ticks.items():
            r.set_active(s.get(key) is not False)
        if not self.words.view.has_focus():
            self.words.text = "\n".join(s.get("watch") or [])
        self.quiet = False

    def save_words(self):
        new = [w.strip() for w in self.words.text.splitlines() if w.strip()]
        if self.now and new != (self.now.get("watch") or []):
            self.now["watch"] = new
            self.core("settings", data={"watch": new})

    def left(self):
        self.save_words()
        self.asked = False
        self.got_id("")


class Window(Adw.ApplicationWindow):
    def __init__(self, core, **props):
        super().__init__(title="Hato", default_width=1020, default_height=740, **props)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(self.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.core = core
        self.state, self.options, self.channels, self.people = {"status": "off", "text": ""}, {}, [], None
        self.ticking, self.view, self.channel, self.text, self.seq = {}, "all", "", "", 0      # ticking: clicks the core hasn't answered yet
        self.side = Sidebar(self._chosen, self._ticked, self._connect, lambda: self.split.get_show_sidebar() and self.split.get_collapsed() == self.tucked)
        self.messages = MessageList(self._did, lambda: self.look(min(self.messages.items)) if self.messages.items else None)
        self.compose = Compose(core, self.ask, self.toast)
        self.settings = Settings(self)

        menu = Gio.Menu()
        for section in ([("Export Log…", "app.export"), ("Export ID…", "app.export-id"), ("Import ID…", "app.import-id")],
                        [("Settings", "app.settings"), ("Hato Manual", "app.manual"), ("Open Bottle's Website", "app.site"), ("About Hato", "app.about")],
                        [("Close Window", "app.close"), ("Quit and Disconnect", "app.quit")]):
            s = Gio.Menu()
            for text, action in section:
                s.append(text, action)
            menu.append_section(None, s)
        left = Adw.ToolbarView(content=self.side)
        left.add_top_bar(Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Hato"), show_title=True))
        bar = Adw.HeaderBar()
        self.about = Adw.WindowTitle(title="All", subtitle="")
        self.search = Gtk.SearchEntry(placeholder_text="Search the log", width_chars=20)
        self.search.connect("search-changed", self._searched)
        self.search.update_property([Gtk.AccessibleProperty.LABEL], ["Search"])
        bar.set_title_widget(self.about)
        self.split = Adw.OverlaySplitView(sidebar=left, min_sidebar_width=236, max_sidebar_width=300, sidebar_width_fraction=0.2)
        toggle = Gtk.ToggleButton(icon_name="sidebar-show-symbolic", tooltip_text="Show or hide the sidebar", active=True)
        toggle.update_property([Gtk.AccessibleProperty.LABEL], ["Sidebar"])
        self.split.bind_property("show-sidebar", toggle, "active", 1 | 2)
        bar.pack_start(toggle)
        bar.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True, tooltip_text="Menu"))
        bar.pack_end(self.search)
        bar.pack_end(button("", "document-save-symbolic", lambda: self.activate_action("app.export"), tip="Export the log"))
        bar.pack_end(button("", "media-skip-forward-symbolic", lambda: core("clear_queue"), tip="Drop messages waiting for the ghost to perform them", name="Skip Queue"))
        self.toasts, self.said, self.last = Adw.ToastOverlay(child=self.messages), "", None
        main = Adw.ToolbarView(content=row(self.toasts, Gtk.Separator(), self.compose, vertical=True, gap=0))
        main.add_top_bar(bar)
        self.split.set_content(main)
        self.set_content(self.split)
        self.parts, self.sizes = (left, main), None
        self.narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 880px"))
        self.narrow.add_setter(self.split, "collapsed", True)
        self.tucked = False                     # follows "collapsed" once the change has settled

        def settled():
            self.tucked = self.split.get_collapsed()
        self.split.connect("notify::collapsed", lambda *_: GLib.timeout_add(200, settled))
        self.add_breakpoint(self.narrow)
        self.fit()
        self.set_default_size(max(1020, self.sizes[1] + 160), 740)      # a joined channel's name needs room too
        for name in ("gtk-font-name", "gtk-xft-dpi"):
            Gtk.Settings.get_default().connect("notify::" + name, lambda *_: GLib.idle_add(lambda: self.fit()))
        GLib.timeout_add_seconds(1, self._tick)
        self.draw_channels()
        self.draw_state()

    def fit(self):
        """Tucks the sidebar away when it and the messages don't both fit, which depends on the font."""
        across, down = Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL
        edge = 16
        side, main = (w.measure(across, -1)[0] for w in self.parts)
        side = max(side, 236)
        both = min(max(main + side, int(main / 0.8) + 1), main + max(side, 300)) + edge         # the sidebar takes a fifth, from 236 to 300
        sizes = (max(main, side) + edge, both, max(560, *(w.measure(down, -1)[0] + edge for w in self.parts)))
        if sizes != self.sizes:
            self.sizes = sizes
            self.set_size_request(sizes[0], sizes[2])
            self.narrow.set_condition(Adw.BreakpointCondition.parse("max-width: %dpx" % both))

    def flush(self):
        self.settings.save_words()
        self.compose.flush()

    def toast(self, text):
        if self.last:
            self.last.dismiss()                 # the newest matters most
        self.said, self.last = text, Adw.Toast(custom_title=label(text, "heading", wrap=True, max_width_chars=60), timeout=min(12, 3 + len(text) // 22))
        self.toasts.add_toast(self.last)

    # Questions
    def ask(self, heading, text, yes, no, then, other=None, risky=False, extra=None):
        """then is given "yes", "no" or "other". Enter never says yes by accident."""
        d = Adw.AlertDialog(heading=heading, body=text, close_response="no", extra_child=extra)
        d.set_heading_use_markup(False)
        d.set_body_use_markup(False)
        d.add_response("no", no)
        if other:
            d.add_response("other", other)
        if yes:
            d.add_response("yes", yes)
            d.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE if risky else Adw.ResponseAppearance.SUGGESTED)
        d.connect("response", lambda _, answer: then(answer))
        self.question(d)

    def question(self, d):                      # the window check replaces this
        self.present()
        d.present(self)

    def ask_for_id(self, problem=""):
        self.ask("Get an anonymous ID", (problem + "\n\n" if problem else "") + "Bottle gives each person one anonymous ID, and asks that you keep using the same one. This gets yours and saves it on this computer, readable only by you.\n\nIf you already have an ID, import it instead.",
                 "Get My ID", "Not Now", lambda a: self.core("get_id") if a == "yes" else self.import_id() if a == "other" else None, other="Import an ID…")

    def export_id(self):
        self.settings.close()
        if self.state["status"] == "needs_id":
            return self.toast("There's no ID on this computer yet.")
        self.ask("Export your ID?", "This saves your ID in a file that Hato can import. Your log and settings aren't included.\n\nAnyone who has the file can use Bottle as you, so keep it private.",
                 "Save…", "Cancel", lambda a: a == "yes" and self.choose_file("export_id", "Hato ID.hatoid"))

    def import_id(self):
        self.settings.close()
        self.choose_file("import_id")

    def ask_to_replace(self, path):
        self.ask("Replace the ID on this computer?", "The file holds a different ID from the one you're using now. Bottle asks each person to keep one ID.\n\nThis disconnects you. Your current ID is kept in Hato's folder, in case you want it back.",
                 "Replace", "Keep Current ID", lambda a: a == "yes" and self.core("import_id", path=path, replace=True), risky=True)

    def warn_about_port(self):
        self.ask("Other computers may be able to reach your ghost", "Your ghost program accepts connections from your whole network, not just this computer. Someone on the same network, such as public Wi-Fi, could make your ghost say things.\n\nTo stop that, block incoming connections to port 9801 in your firewall. Hato can't tell whether you've already done this.",
                 "Show Me How", "OK", lambda a: self.browse(PORT_HELP) if a == "yes" else self.core("settings", data={"warnport": False}) if a == "other" else None, other="Don't Warn Me Again")

    def ask_to_wipe(self):
        self.settings.close()
        self.ask("Delete the whole log?", "Every message saved on this computer will be deleted, including your own. This can't be undone. Export first if you want a copy.",
                 "Delete", "Keep It", lambda a: a == "yes" and self.core("clear_log"), risky=True)

    def choose_file(self, what, name=None):     # the window check replaces this
        """Asks for a file, then has the core save to it or read it."""
        self.present()
        d = Gtk.FileDialog(title="Import ID" if not name else "Save As", initial_name=name)

        def done(d, result):
            try:
                f = d.save_finish(result) if name else d.open_finish(result)
            except GLib.Error:
                return                          # cancelled
            if f.get_path():
                self.core(what, path=f.get_path())
            else:
                self.toast("Please choose a folder on this computer.")
        d.save(self, None, done) if name else d.open(self, None, done)

    # What's clicked
    def _chosen(self, view, channel):
        self.view, self.channel = view, channel
        self.search.set_placeholder_text("Search this channel" if channel else "Search the log")
        self.about.set_title(channel or next(v[1] for v in VIEWS if v[0] == view))
        self.look()
        if self.split.get_collapsed():          # it's covering the messages
            self.split.set_show_sidebar(False)

    def _ticked(self, name, on):
        self.ticking[name] = on
        for c in self.channels:
            if c["name"] == name:
                c["wanted"] = on
        self.core("join", name=name, on=on)

    def _connect(self):
        s = self.state["status"]
        if s == "needs_id":
            self.ask_for_id()
        else:
            self.core("disconnect" if s in ("on", "connecting") else "connect")

    def _searched(self, _):
        t = self.search.get_text().strip()
        if t != self.text:
            self.text = t
            self.look()

    def _did(self, m, what, link):
        if what == "play":
            self.core("play", id=m["id"])
        elif what == "reply":
            self.compose.reply(m)
        elif what == "edit":
            self.compose.edit_again(m)
        elif what in ("vote", "agree"):
            self.core("vote", id=m["id"], kind=what.capitalize())
        elif what == "copy":
            self.get_clipboard().set(m["script"])
            self.toast("Copied.")
        elif what == "link" and real_site(link):
            self.ask("Open a link to %s?" % real_site(link), link[:500] + ("…" if len(link) > 500 else "") + "\n\nSomeone on Bottle sent it. It opens in your browser.",
                     "Open", "Cancel", lambda a: a == "yes" and self.browse(link), risky=True)

    def browse(self, address):                  # the window check replaces this
        Gtk.UriLauncher(uri=address).launch(self, None, None)

    # The log
    def look(self, before=None):
        self.seq += 1
        self.core("search", view=self.view, channel=self.channel, text=self.text, seq=self.seq, before=before)

    def open(self, view):
        """Brings the window forward with this view, ready to read. For a clicked notification."""
        self.present()
        if self.text:
            self.text = ""
            self.search.set_text("")
            self.look()
        self.side.pick((view, ""))

    def fits(self, m):
        if self.text:
            return False
        if self.channel:
            return m["channel"] == self.channel and m["kind"] != "event"
        return self.view == "all" or self.view == "watch" and bool(m["watch"]) or self.view == "sent" and m["kind"] == "sent"

    # Status
    def _tick(self):
        self.fit()
        if self.state["status"] == "waiting":
            self.draw_state()
        return True

    def draw_state(self):
        s, why = self.state["status"], self.state.get("text") or ""
        name = {"off": "Not connected", "connecting": "Connecting…", "on": "Connected", "waiting": "Reconnecting soon", "needs_id": "Not set up", "error": "Stopped"}.get(s, s)
        if s == "on":
            why = "" if self.people is None else "%d %s on Bottle" % (self.people, "person" if self.people == 1 else "people")
        elif s == "waiting":
            t = max(0, round((self.state.get("retry_at") or 0) - time.time()))
            why = "Lost the connection: %s. Trying again in %s." % (why, "%d minutes" % round(t / 60) if t > 90 else "%d seconds" % t)
        elif s == "needs_id":
            why = "You need an anonymous ID first."
        self.side.state.set_text(name)
        self.side.why.set_text(why)
        self.side.why.set_visible(bool(why))
        self.side.why.set_css_classes(["caption", "error" if s == "error" else "dim-label"])
        self.side.dot.set_css_classes(["dot", {"connecting": "busy", "waiting": "busy"}.get(s, s)])
        self.side.connect_button.set_label({"on": "Disconnect", "connecting": "Disconnect", "waiting": "Try Now", "needs_id": "Get Started…"}.get(s, "Connect"))
        self.about.set_subtitle(name)

    def draw_channels(self):
        on = self.state["status"] == "on"
        self.side.show(self.channels, on, None if self.channels else "Bottle didn't list any." if on else "Connect to see them.")
        self.compose.show(self.channels)
        self.fit()

    def fail(self, text):
        self.receive({"event": "state", "status": "error", "text": text})

    def receive(self, e):
        """News from the core."""
        what, m = e["event"], e.get("item")
        if what == "state":
            self.state = e
            if e["status"] != "on":
                for c in self.channels:
                    c["open"] = c["joined"] = False
            self.draw_state()
            self.draw_channels()
            if e["status"] == "needs_id" and e.get("text"):
                self.ask_for_id(e["text"])
        elif what == "people":
            self.people = e["total"]
            self.draw_state()
        elif what == "channels":
            self.channels = e["list"]
            for c in self.channels:
                if c["name"] in self.ticking:
                    if c["wanted"] == self.ticking[c["name"]]:
                        del self.ticking[c["name"]]
                    else:
                        c["wanted"] = self.ticking[c["name"]]       # sent before the click, so the click wins
            self.draw_channels()
        elif what == "settings":
            first, limit = not self.options, self.options.get("limit")
            self.options = e["data"]
            self.settings.update(self.options)
            if first:
                if isinstance(self.options.get("draft"), dict):
                    self.compose.restore(self.options["draft"])
            if first or limit != self.options.get("limit"):
                self.compose.check()
        elif what == "page":
            if e["seq"] and e["seq"] != self.seq:
                return
            older = e["before"] is not None
            self.messages.more = e["more"]
            self.messages.empty.set_text("Nothing in the log matches." if self.text or self.view != "all" else
                                         "No messages from this channel in the log yet." if self.channel else
                                         "Nothing here yet. Join a channel, and messages will appear as people send them. It can be quiet for hours.")
            if older:
                for x in e["items"]:
                    self.messages.put(x)
            else:
                self.messages.replace(e["items"])
            self.messages.show("place" if older else "end")
        elif what == "entry":
            if m["id"] in self.messages.items or self.fits(m):
                self.messages.put(m)
                self.messages.show("end" if m["kind"] == "sent" else None)
            if m["ghost"]:
                self.compose.ghosts([m["ghost"]])
        elif what == "change":
            if m["id"] in self.messages.items:
                self.messages.put(m)
                self.messages.show()
        elif what == "ghosts":
            self.compose.ghosts(e["list"])
        elif what == "checked":
            self.compose.got(e)
        elif what == "rows":
            self.compose.got_rows(e)
        elif what == "posted":
            self.compose.posted(e)
        elif what == "id":
            self.settings.got_id(e["id"])
        elif what == "replace_id":
            self.ask_to_replace(e["path"])
        elif what == "exposed":
            self.warn_about_port()
        elif what == "toast":
            self.toast(e["text"])
            if e["bad"]:                        # a vote that wasn't counted can be tried again
                for c in self.messages.cards:
                    for name, done in (("vote", "voted"), ("agree", "agreed")):
                        if name in c.buttons:
                            c.buttons[name].set_sensitive(not c.message[done])
