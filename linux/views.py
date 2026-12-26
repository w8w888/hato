"""The pieces the window is made of: messages, chat bubbles, text boxes and the list.

Messages come from strangers, so their text only ever goes in as plain text, never as markup or live links.
"""
import locale
from urllib.parse import urlsplit

from gi.repository import Adw, GLib, GObject, Gtk, Pango

CSS = """
.bubble { border-radius: 13px; padding: 6px 11px; }
.main { background: alpha(@accent_bg_color, 0.17); }
.partner { background: alpha(@orange_3, 0.22); }
.message { border-radius: 12px; border: 1px solid alpha(currentColor, 0.15); background: @card_bg_color; padding: 9px 12px 6px 12px; margin: 5px 14px; }
.message.flagged { background: mix(@card_bg_color, @yellow_3, 0.3); }
.message.sent { border-color: @accent_bg_color; }
.message.notice { border: 2px solid @orange_3; }
.message button { padding: 2px 7px; min-height: 24px; }
.message button label { font-weight: normal; }
.textbox { border-radius: 7px; border: 1px solid alpha(currentColor, 0.18); background: @view_bg_color; }
.textbox.main { background: mix(@view_bg_color, @accent_bg_color, 0.17); }
.textbox.partner { background: mix(@view_bg_color, @orange_3, 0.22); }
.textbox:focus-within { border-color: @accent_color; box-shadow: inset 0 0 0 1px @accent_color; }
.textbox textview, .textbox textview text { background: none; }
.textbox scrollbar slider { min-height: 14px; }
.dot { font-size: 9px; color: alpha(currentColor, 0.35); }
.dot.on { color: @success_color; } .dot.error { color: @error_color; } .dot.busy { color: @warning_color; }
.compose { padding: 12px 16px 14px 16px; }
"""

ENGLISH = {"更新情報": "Site updates", "駅前繁華街": "Station downtown", "海浜公園街": "Seaside park",
           "学園街": "School town", "山の温泉街": "Mountain hot springs"}


def title(channel):
    en = ENGLISH.get(channel["name"])
    return "%s (%s)" % (channel["name"], en) if en else channel["name"]


def detail(channel, live):
    """The small text under a channel's name. The counts are only current while connected."""
    return ", ".join(filter(None, [ENGLISH.get(channel["name"]), live and "%s here" % channel["users"],
                                   live and channel["wanted"] and not channel["joined"] and "joining…",
                                   channel["nopost"] and "read-only"]))


try:
    _TWELVE = any(x in locale.nl_langinfo(locale.T_FMT) for x in ("%p", "%I", "%r"))
except (AttributeError, ValueError):
    _TWELVE = False


def clock(at):
    return GLib.DateTime.new_from_unix_local(int(at)).format("%-I:%M %p" if _TWELVE else "%H:%M")


def day(at):
    return GLib.DateTime.new_from_unix_local(int(at)).format("%A, %B %-e, %Y")


def label(text="", *css, wrap=False, **props):
    x = Gtk.Label(label=text, xalign=0, **props)
    if wrap:
        x.set_wrap(True)
        x.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    else:
        x.set_ellipsize(Pango.EllipsizeMode.END)
    for name in css:
        x.add_css_class(name)
    return x


def button(text, icon=None, act=None, *css, tip=None, name=None):
    x = Gtk.Button()
    if icon and text:
        x.set_child(Adw.ButtonContent(icon_name=icon, label=text))
    elif icon:
        x.set_icon_name(icon)
    else:
        x.set_label(text)
    if act:
        x.connect("clicked", lambda _: act())
    for c in css:
        x.add_css_class(c)
    if tip:
        x.set_tooltip_text(tip)
    if name or (icon and not text and tip):
        x.update_property([Gtk.AccessibleProperty.LABEL], [name or tip])
    return x


def row(*children, vertical=False, gap=8, **props):
    x = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=gap, **props)
    for c in children:
        x.append(c)
    return x


def children(box):
    c = box.get_first_child()
    while c:
        yield c
        c = c.get_next_sibling()


def bubble(line, selectable=True):
    """One stretch of speech: the main character on the left, the partner on the right."""
    partner = line["who"] == 1
    x = label(line["text"], "bubble", "partner" if partner else "main", wrap=True, selectable=selectable, max_width_chars=58,
              halign=Gtk.Align.END if partner else Gtk.Align.START)
    if partner:
        x.set_margin_start(60)
    else:
        x.set_margin_end(60)
    x.set_tooltip_text("%s, face %s" % ("Partner" if partner else "Main character", line["face"]))
    return x


def bubbles(lines, selectable=True):
    return row(*[bubble(x, selectable) for x in lines], vertical=True, gap=5)


class Card(Gtk.Box):
    """One message, with everything you can do to it."""

    def __init__(self, m, act):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.message, self.buttons = m, {}
        kind = m["kind"]
        self.add_css_class("message")
        for on, name in ((m["watch"], "flagged"), (kind == "sent", "sent"), (kind == "notice", "notice")):
            if on:
                self.add_css_class(name)

        parts, at = [], []          # the text, and which stretches of it are bold

        def add(s, bold=False, gap="   "):
            if parts:
                parts.append(gap)
            start = len("".join(parts).encode())
            parts.append(s)
            if bold:
                at.append((start, start + len(s.encode())))
        add(clock(m["at"]))
        if kind == "notice":
            add("Notice from Bottle's admins", True)
        if kind == "sent":
            add("You", True)
        if m["channel"]:
            add(m["channel"])
        if m["ghost"]:
            add("for")
            add(m["ghost"], True, " ")
        if kind == "sent" and m["people"] is not None:
            add("sent to %d" % m["people"])
        if m["watch"]:
            add("Mentions a flagged word", True)
        head, bold = label("".join(parts), "caption", wrap=True), Pango.AttrList()
        for start, end in at:
            a = Pango.attr_weight_new(Pango.Weight.BOLD)
            a.start_index, a.end_index = start, end
            bold.insert(a)
        head.set_attributes(bold)
        self.append(head)

        lines = m["rows"] or ([{"who": 0, "face": 0, "text": m["text"]}] if m["text"] else [])
        if lines:
            self.append(bubbles(lines))
        if m["note"]:
            self.append(label(m["note"], "caption-heading", wrap=True))
        for u in m["links"]:
            b = Gtk.Button(halign=Gtk.Align.START, child=row(Gtk.Image(icon_name="adw-external-link-symbolic"), label(u), gap=6))
            b.get_child().get_last_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            b.add_css_class("flat")
            b.connect("clicked", lambda _, u=u: act(m, "link", u))
            self.buttons["link"] = b
            self.append(b)

        foot = row(gap=2)

        def do(what, text, icon, tip=None, on=True):
            def go():
                if what in ("vote", "agree"):
                    self.buttons[what].set_sensitive(False)     # until Bottle answers
                act(m, what, None)
            b = self.buttons[what] = button(text, icon, go, "flat", tip=tip)
            b.set_sensitive(on)
            foot.append(b)
        if m["script"]:
            do("play", "Play", "media-playback-start-symbolic")
        if kind == "message":
            do("reply", "Reply", "mail-reply-sender-symbolic")
        if m["script"]:
            do("copy", "Copy Script", "edit-copy-symbolic")
        if kind == "sent":
            do("edit", "Edit Again", "document-edit-symbolic")
        if kind != "notice" and m["mid"]:
            foot.append(Gtk.Box(hexpand=True))

            def count(s, n):
                return "%s %d" % (s, n) if n else s
            do("vote", count("Voted" if m["voted"] else "Vote", m["votes"]), "starred-symbolic" if m["voted"] else "non-starred-symbolic",
               "For a message you enjoyed", not m["voted"])
            do("agree", count("Agreed" if m["agreed"] else "Agree", m["agrees"]), "object-select-symbolic", "A lighter “me too”", not m["agreed"])
        if foot.get_first_child():
            self.append(foot)


class MessageList(Gtk.Overlay):
    """The messages, oldest first, staying at the newest one unless you've scrolled up."""
    MOST = 600          # at the newest end, older messages than this are put away until asked for

    def __init__(self, act, older):
        super().__init__(vexpand=True)
        self.act, self.items, self.shown, self.more = act, {}, {}, False
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.START, margin_top=6, margin_bottom=6)
        self.box.update_property([Gtk.AccessibleProperty.LABEL], ["Messages"])
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.ClampScrollable(maximum_size=1100, child=Gtk.Viewport(child=self.box, scroll_to_focus=False)))
        self.older = button("Show Older Messages", None, older)
        self.older.set_halign(Gtk.Align.CENTER)
        self.older.set_margin_top(8)
        self.older.set_margin_bottom(8)
        self.box.append(self.older)
        self.empty = label("", "dim-label", wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=44, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.empty.set_xalign(0.5)
        self.empty.set_can_target(False)
        self.set_child(self.scroll)
        self.add_overlay(self.empty)
        self.adj = self.scroll.get_vadjustment()
        self.keep, self.moving = "end", False           # "end", a distance from the bottom to stay at once, or None
        self.adj.connect("changed", self._resized)
        self.adj.connect("value-changed", self._scrolled)

    @property
    def at_end(self):
        return self.adj.get_upper() - self.adj.get_page_size() - self.adj.get_value() < 60

    def _go(self, y):
        self.moving = True
        self.adj.set_value(y)
        self.moving = False

    def _resized(self, a):
        if self.keep == "end":
            self._go(a.get_upper() - a.get_page_size())
        elif self.keep is not None:
            self._go(a.get_upper() - self.keep)

    def _scrolled(self, _):
        if not self.moving:
            self.keep = "end" if self.at_end else None

    def replace(self, items):
        self.items = {m["id"]: m for m in items}
        for w in self.shown.values():
            self.box.remove(w)
        self.shown = {}

    def put(self, m):
        self.items[m["id"]] = m
        old = self.shown.pop(m["id"], None)
        if old:
            self.box.remove(old)

    def show(self, to=None):
        """Draws what isn't drawn yet. to: "end", "place" (keep what's being read still), or None."""
        if to == "end":
            self.keep = "end"
        elif to == "place":
            self.keep = self.adj.get_upper() - self.adj.get_value()
        if self.keep == "end" and to != "place" and len(self.items) > self.MOST:
            for i in sorted(self.items)[:-self.MOST]:
                del self.items[i]
                if i in self.shown:
                    self.box.remove(self.shown.pop(i))
            self.more = True
        self.older.set_visible(self.more)
        for key in [k for k in self.shown if isinstance(k, str)]:
            self.box.remove(self.shown.pop(key))
        after, last = self.older, ""
        for i in sorted(self.items):
            m = self.items[i]
            d = day(m["at"])
            if d != last:
                last = d
                h = self.shown[d + str(i)] = label(d, "caption-heading", "dim-label", halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=6)
                self.box.insert_child_after(h, after)
                after = h
            w = self.shown.get(i)
            if not w:
                w = self.shown[i] = (label("%s   %s" % (clock(m["at"]), m["text"]), "caption", "dim-label", halign=Gtk.Align.CENTER, margin_top=4, margin_bottom=4)
                                     if m["kind"] == "event" else Card(m, self.act))
                self.box.insert_child_after(w, after)
            after = w
        self.empty.set_visible(not self.items)

    @property
    def cards(self):
        return [self.shown[i] for i in sorted(self.items) if isinstance(self.shown.get(i), Card)]


class TextBox(Gtk.Overlay):
    """A plain text box that grows with what's typed."""
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ()), "left": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, name, least, most, hint="", code=False):
        super().__init__(hexpand=True)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, monospace=code, top_margin=5, bottom_margin=5, left_margin=8, right_margin=8)
        self.view.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.buffer = self.view.get_buffer()
        self.set_child(Gtk.ScrolledWindow(child=self.view, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, min_content_height=least, max_content_height=most))
        self.hint = label(hint, "dim-label", margin_start=9, margin_top=5, valign=Gtk.Align.START, can_target=False)
        self.add_overlay(self.hint)
        self.add_css_class("textbox")
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.buffer.connect("changed", self._changed)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda _: self.emit("left"))
        self.view.add_controller(focus)

    def _changed(self, _):
        self.hint.set_visible(not self.text)
        self.emit("changed")

    @property
    def text(self):
        return self.buffer.get_text(*self.buffer.get_bounds(), True)

    @text.setter
    def text(self, s):
        self.buffer.begin_irreversible_action()
        self.buffer.set_text(s)
        self.buffer.end_irreversible_action()


def real_site(address):
    """The site a link really goes to, or None. An address can be made to look like another one's."""
    try:
        u = urlsplit(address)
        return u.hostname if u.scheme.lower() in ("http", "https") else None
    except ValueError:
        return None
