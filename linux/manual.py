"""The manual's window. It shows MANUAL.md, the same file people read on GitHub, with its sections down the side."""
import re

from gi.repository import Adw, Gdk, Gtk, Pango

from views import label

_INLINE = re.compile(r"\*\*(.+?)\*\*|`(.+?)`|\[([^\]]+)\]\(([^)]+)\)")


class Manual(Adw.Window):
    def __init__(self, source, browse, **props):
        super().__init__(title="Hato Manual", default_width=880, default_height=680, hide_on_close=True, **props)
        self.browse, self.sections, self.links, self.following = browse, [], {}, False
        self.view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=34, right_margin=34, top_margin=20, bottom_margin=30, pixels_inside_wrap=3)
        self.view.update_property([Gtk.AccessibleProperty.LABEL], ["Manual"])
        self.buffer = b = self.view.get_buffer()
        bold = Pango.Weight.BOLD
        for name, how in {"h1": dict(scale=1.9, weight=bold, pixels_below_lines=10), "h2": dict(scale=1.4, weight=bold, pixels_above_lines=22, pixels_below_lines=8),
                          "p": dict(pixels_below_lines=9), "item": dict(left_margin=58, indent=-20, pixels_below_lines=6), "b": dict(weight=bold),
                          "code": dict(family="monospace"), "link": dict(foreground="#3584e4", underline=Pango.Underline.SINGLE), "found": dict(background="#f9f06b", foreground="black")}.items():
            b.create_tag(name, **how)
        self._draw(source)
        self.list = Gtk.ListBox()
        self.list.add_css_class("navigation-sidebar")
        self.list.update_property([Gtk.AccessibleProperty.LABEL], ["Sections"])
        for name, _ in self.sections:
            self.list.append(label(name))
        self.list.connect("row-activated", lambda _, r: self.jump(r.get_index()))
        self.list.select_row(self.list.get_row_at_index(0))
        self.scroll = Gtk.ScrolledWindow(child=self.view, hexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.scroll.get_vadjustment().connect("value-changed", self._follow)
        self.search = Gtk.SearchEntry(placeholder_text="Search the manual")
        self.search.connect("search-changed", lambda _: self.find(False))
        self.search.connect("activate", lambda _: self.find(True))
        bar = Adw.HeaderBar()
        bar.pack_end(self.search)
        split = Gtk.Paned(start_child=Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER, width_request=220), end_child=self.scroll, shrink_start_child=False, resize_start_child=False)
        frame = Adw.ToolbarView(content=split)
        frame.add_top_bar(bar)
        self.set_content(frame)
        click = Gtk.GestureClick()
        click.connect("released", self._clicked)
        self.view.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _, key, *__: key == Gdk.KEY_Escape and (self.close() or True))
        self.add_controller(keys)

    def _draw(self, source):
        """Just the Markdown the manual uses: headings, paragraphs, two kinds of list, bold, code and links."""
        b = self.buffer

        def put(s, *tags):
            b.insert_with_tags_by_name(b.get_end_iter(), s, *tags)
        for line in filter(None, source.split("\n")):
            m = re.match(r"(# |## |- |\d+\. )?(.*)", line)
            mark, text = m[1] or "", m[2]
            how = {"# ": "h1", "## ": "h2", "": "p"}.get(mark, "item")
            if how == "h2":
                self.sections.append((text, b.create_mark(None, b.get_end_iter(), True)))
            if how == "item":
                put("•  " if mark == "- " else mark + " ", how)
            at = 0
            for i in _INLINE.finditer(text):
                put(text[at:i.start()], how)
                if i[3]:
                    self.links[b.get_char_count()] = (b.get_char_count() + len(i[3]), i[4])
                    put(i[3], how, "link")
                else:
                    put(i[1] or i[2], how, "b" if i[1] else "code")
                at = i.end()
            put(text[at:] + "\n", how)

    @property
    def words(self):
        return self.buffer.get_text(*self.buffer.get_bounds(), True)

    def y(self, i):
        return self.view.get_line_yrange(self.buffer.get_iter_at_mark(self.sections[i][1]))[0]

    def jump(self, i):
        self.view.scroll_to_iter(self.buffer.get_iter_at_mark(self.sections[i][1]), 0, True, 0, 0) if i else self.scroll.get_vadjustment().set_value(0)

    def _follow(self, a):
        """Keeps the section you're reading marked down the side."""
        here = [i for i in range(len(self.sections)) if self.y(i) <= a.get_value() + 60]
        self.list.select_row(self.list.get_row_at_index(here[-1] if here else 0))

    def find(self, after):
        b = self.buffer
        b.remove_tag_by_name("found", *b.get_bounds())
        text = self.search.get_text()
        if not text:
            return
        start = b.get_iter_at_mark(b.get_insert()) if after else b.get_start_iter()
        hit = start.forward_search(text, Gtk.TextSearchFlags.CASE_INSENSITIVE, None) or b.get_start_iter().forward_search(text, Gtk.TextSearchFlags.CASE_INSENSITIVE, None)
        if hit:
            b.apply_tag_by_name("found", *hit)
            b.place_cursor(hit[1])
            self.view.scroll_to_iter(hit[0], 0.1, False, 0, 0)

    def _clicked(self, _, times, x, y):
        ok, i = self.view.get_iter_at_location(*self.view.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, int(x), int(y)))
        if ok and not self.buffer.get_has_selection():
            for start, (end, to) in self.links.items():
                if start <= i.get_offset() < end and to.startswith("http"):
                    self.browse(to)
