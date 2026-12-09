"""Building blocks for the Cadence design (the Stitch redesign).

Cadence groups rows inside one borderless rounded card separated by
hairlines, uses coral pills for primary actions, small chips for secondary
ones, and mono type for dates and counts. Only build these while Cadence is
the active design.
"""

from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

import theme as T
from icons import draw_category_glyph
from theme import apply_card, with_alpha
from task_widgets import StarDisplay
from ui_components import IconGlyph, headline_label, mono_label

# Priority captions used on Cadence rows
PRIORITY_CAPTIONS = {
    "Urgent + Important": "Urgent & Important",
    "Urgent + Not Important": "Urgent",
    "Not Urgent + Important": "Important",
    "Not Urgent + Not Important": "Low priority",
}
PRIORITY_COMPACT = {
    "Urgent + Important": "Urgent & Imp.",
    "Urgent + Not Important": "Urgent",
    "Not Urgent + Important": "Important",
    "Not Urgent + Not Important": "Low priority",
}
PRIORITY_LEGEND = {
    "Urgent + Important": "Urgent + Important",
    "Urgent + Not Important": "Urgent + Not Imp.",
    "Not Urgent + Important": "Not Urgent + Imp.",
    "Not Urgent + Not Important": "Not Urgent + Not Imp.",
}


def text_label(text="", font_size=None, color=None, font_name=None, **kwargs):
    """Left-aligned label that wraps to its box (body font by default)."""
    kwargs.setdefault("halign", "left")
    kwargs.setdefault("valign", "middle")
    if font_name:
        kwargs["font_name"] = font_name
    lbl = Label(
        text=text,
        font_size=font_size or dp(14),
        color=color or T.TEXT,
        **kwargs,
    )
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


def title_label(text, font_size=None, **kwargs):
    """Cadence title-md: Manrope 600 (falls back to Roboto Regular)."""
    kwargs.setdefault("shorten", True)
    kwargs.setdefault("shorten_from", "right")
    return text_label(text, font_size or dp(16), font_name=T.FONT_DISPLAY, **kwargs)


class Dot(Widget):
    """A filled circle, vertically centred in its row."""

    def __init__(self, color, diameter=None, **kwargs):
        d = diameter or dp(8)
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (d, d))
        kwargs.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kwargs)
        with self.canvas:
            Color(*color)
            self._circle = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        self._circle.pos = self.pos
        self._circle.size = self.size


class GroupedRowLook:
    """Mixin drawing a grouped row: hairline on top and a press highlight.

    Call :meth:`init_row_look` from ``__init__``; the owning list calls
    :meth:`set_position` so the first row has no hairline and the highlight
    follows the card's rounded corners.
    """

    def init_row_look(self):
        self._first = True
        self._last = True
        with self.canvas.before:
            self._hl_color = Color(0, 0, 0, 0)
            self._hl_rect = RoundedRectangle(pos=self.pos, size=self.size)
            self._div_color = Color(*T.DIVIDER)
            self._div = Rectangle(pos=self.pos, size=(0, 0))
        self.bind(pos=self._sync_row_look, size=self._sync_row_look)

    def set_position(self, first, last):
        self._first, self._last = first, last
        self._sync_row_look()

    def _sync_row_look(self, *_):
        if not hasattr(self, "_hl_rect"):
            return
        r = T.RADIUS_CARD
        self._hl_rect.pos = self.pos
        self._hl_rect.size = self.size
        self._hl_rect.radius = [
            r if self._first else 0, r if self._first else 0,
            r if self._last else 0, r if self._last else 0,
        ]
        if self._first:
            self._div.size = (0, 0)
        else:
            self._div.pos = (self.x, self.y + self.height - dp(1))
            self._div.size = (self.width, dp(1))

    def set_highlight(self, on):
        if hasattr(self, "_hl_color"):
            self._hl_color.rgba = T.SURFACE_RAISED if on else (0, 0, 0, 0)


class GroupedRow(GroupedRowLook, BoxLayout):
    """A row inside a :class:`GroupedList`."""

    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(48))
        kwargs.setdefault("padding", (dp(16), 0, dp(16), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)
        self.init_row_look()


class PressableRow(ButtonBehavior, GroupedRow):
    """A grouped row that is pressable as a whole."""

    def on_state(self, _instance, value):
        self.set_highlight(value == "down")


class PressArea(ButtonBehavior, BoxLayout):
    """Pressable part of a row; highlights its owning GroupedRow."""

    def __init__(self, row, **kwargs):
        super().__init__(**kwargs)
        self.row = row

    def on_state(self, _instance, value):
        self.row.set_highlight(value == "down")


class GroupedList(GridLayout):
    """One rounded tonal card holding rows separated by hairlines."""

    def __init__(self, **kwargs):
        kwargs.setdefault("cols", 1)
        kwargs.setdefault("spacing", 0)
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.bind(minimum_height=self.setter("height"))
        apply_card(self, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)

    def set_rows(self, rows):
        self.clear_widgets()
        for row in rows:
            self.add_widget(row)
        self.update_positions(rows)

    @staticmethod
    def update_positions(rows):
        count = len(rows)
        for index, row in enumerate(rows):
            if hasattr(row, "set_position"):
                row.set_position(index == 0, index == count - 1)


def stars_widget(stars, width=None):
    stars = int(stars or 0)
    if stars <= 0:
        return None
    star_w = dp(14) * stars + dp(4) * max(0, stars - 1) + dp(4)
    return StarDisplay(
        stars=stars,
        align="right",
        max_diameter=dp(14),
        size_hint_x=None,
        width=width or star_w,
    )


def task_meta_text(task, category=None):
    priority = task.get("priority", "")
    parts = [PRIORITY_CAPTIONS.get(priority, priority)] if priority else []
    if task.get("recurring") and task.get("recurrence_days"):
        parts.append(f"Every {task['recurrence_days']}d")
    elif category:
        from task_data import display_category_name

        parts.append(display_category_name(category))
    return " · ".join(parts)


class CompactTaskRow(PressableRow):
    """Calendar / category row: priority dot, name and stars or a caption."""

    def __init__(self, task, on_open, trailing="stars", **kwargs):
        kwargs.setdefault("height", dp(48))
        super().__init__(**kwargs)
        priority = task.get("priority", "")
        color = T.priority_color(priority)
        self.add_widget(Dot(color, dp(10)))
        self.add_widget(title_label(task.get("name", ""), dp(16)))
        if trailing == "stars":
            stars = stars_widget(task.get("stars", 0))
            if stars is not None:
                self.add_widget(stars)
        else:
            caption = PRIORITY_COMPACT.get(priority, priority)
            if task.get("recurring") and task.get("recurrence_days"):
                caption = f"Every {task['recurrence_days']}d · " + caption
            cap = text_label(
                caption,
                dp(11),
                T.TEXT_SECONDARY,
                size_hint_x=None,
                halign="right",
            )
            cap.texture_update()
            cap.width = min(dp(150), cap.texture_size[0] + dp(4))
            self.add_widget(cap)
        self.bind(on_release=lambda *_: on_open())


def empty_card(title, body, height=None):
    box = BoxLayout(
        orientation="vertical",
        padding=(dp(20), dp(18)),
        spacing=dp(4),
        size_hint_y=None,
        height=height or dp(96),
    )
    apply_card(box, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)
    box.add_widget(title_label(title, dp(16), halign="center"))
    box.add_widget(text_label(body, dp(13), T.TEXT_SECONDARY, halign="center"))
    return box


def page_header(title, meta_left="", meta_right=None, action=None, title_size=None):
    """Cadence page header: mono meta line, display title, optional action.

    ``meta_right`` and ``action`` may be strings or widgets.
    """
    has_meta = bool(meta_left) or meta_right is not None
    header = BoxLayout(
        orientation="vertical",
        size_hint_y=None,
        height=dp(46) + (dp(24) if has_meta else 0),
        spacing=dp(4),
    )
    if has_meta:
        meta = BoxLayout(size_hint_y=None, height=dp(20), spacing=dp(8))
        header.meta_label = mono_label(meta_left, dp(12))
        meta.add_widget(header.meta_label)
        if isinstance(meta_right, str):
            meta.add_widget(mono_label(meta_right, dp(12), halign="right"))
        elif meta_right is not None:
            meta.add_widget(meta_right)
        header.add_widget(meta)
    row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(12))
    title_lbl = headline_label(title, title_size or dp(28))
    row.add_widget(title_lbl)
    if action is not None:
        holder = BoxLayout(size_hint_x=None, padding=(0, (dp(42) - action.height) / 2))
        holder.width = action.width
        action.bind(width=holder.setter("width"))
        holder.add_widget(action)
        row.add_widget(holder)
    header.add_widget(row)
    header.title_label = title_lbl
    return header


class StatusPill(BoxLayout):
    """Rounded mono status pill, e.g. "● 3/5 done"."""

    def __init__(self, text, dot_color=None, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("height", dp(24))
        super().__init__(
            orientation="horizontal",
            padding=(dp(10), 0, dp(10), 0),
            spacing=dp(6),
            **kwargs,
        )
        apply_card(self, bg=T.SURFACE, no_border=True, radius=dp(12))
        if dot_color is not None:
            self.add_widget(Dot(dot_color, dp(7)))
        self.label = Label(
            text=text,
            font_name=T.FONT_MONO,
            font_size=dp(12),
            color=T.TEXT_SECONDARY,
            size_hint_x=None,
        )
        self.label.bind(texture_size=self._fit)
        self.add_widget(self.label)
        self.label.texture_update()
        self._fit()

    def set_text(self, text):
        self.label.text = text
        self.label.texture_update()
        self._fit()

    def _fit(self, *_):
        self.label.width = self.label.texture_size[0]
        dots = sum(1 for child in self.children if isinstance(child, Dot))
        self.width = self.label.width + dp(20) + dots * dp(13)


class CategoryCard(ButtonBehavior, BoxLayout):
    """Cadence category tile: icon badge, count, title and a status line.

    ``wide=True`` lays it out as a full-width row with a chevron, used when
    the grid has an odd tile left over.
    """

    def __init__(self, category, illustration, count, status, status_alert=False,
                 wide=False, **kwargs):
        super().__init__(
            orientation="horizontal" if wide else "vertical",
            padding=dp(16),
            spacing=dp(12) if wide else dp(14),
            **kwargs,
        )
        from task_data import display_category_name

        _, accent = T.category_theme(category)
        self._bg, *_ = apply_card(self, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)
        badge = CategoryBadge(illustration, accent)
        status_color = T.PRIORITY_COLORS["Urgent + Important"] if status_alert else T.TEXT_SECONDARY
        texts = BoxLayout(orientation="vertical", spacing=dp(2))
        texts.add_widget(title_label(display_category_name(category), dp(16), valign="bottom"))
        texts.add_widget(
            text_label(status, dp(11), status_color, valign="top", size_hint_y=None, height=dp(18))
        )
        if wide:
            self.add_widget(badge)
            self.add_widget(texts)
            self.add_widget(IconGlyph("right", color=T.OUTLINE, size=(dp(20), dp(40)),
                                      glyph_size=dp(4.5), pos_hint={"center_y": 0.5}))
        else:
            top = BoxLayout(size_hint_y=None, height=dp(40))
            top.add_widget(badge)
            top.add_widget(Widget())
            top.add_widget(mono_label(str(count), dp(12), halign="right", size_hint_x=None, width=dp(40)))
            self.add_widget(top)
            self.add_widget(texts)

    def on_state(self, _instance, value):
        self._bg.rgba = T.SURFACE_RAISED if value == "down" else T.SURFACE


class CategoryBadge(Widget):
    """40dp rounded square with the category's line icon in its accent colour."""

    def __init__(self, illustration, accent, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(40), dp(40)))
        kwargs.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kwargs)
        self.illustration = illustration
        self.accent = accent
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*T.SURFACE_RAISED)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            Color(*self.accent)
            draw_category_glyph(
                self.illustration, self.x + self.width / 2, self.y + self.height / 2, dp(11)
            )


def legend_card(title="Priority legend"):
    card = BoxLayout(
        orientation="vertical",
        padding=(dp(16), dp(14), dp(16), dp(14)),
        spacing=dp(8),
        size_hint_y=None,
        height=dp(100),
    )
    apply_card(card, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)
    card.add_widget(title_label(title, dp(15), color=T.TEXT_SECONDARY, size_hint_y=None, height=dp(22)))
    grid = GridLayout(cols=2, spacing=(dp(8), dp(6)))
    for priority, caption in PRIORITY_LEGEND.items():
        entry = BoxLayout(spacing=dp(8))
        entry.add_widget(Dot(T.priority_color(priority), dp(8)))
        entry.add_widget(text_label(caption, dp(11), T.TEXT, shorten=True, shorten_from="right"))
        grid.add_widget(entry)
    card.add_widget(grid)
    return card


def section_row(left, right=""):
    row = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
    row.add_widget(text_label(left, dp(14), T.TEXT_SECONDARY, bold=True))
    row.count_label = mono_label(right, dp(12), halign="right")
    row.add_widget(row.count_label)
    return row


def soft(color, alpha):
    return with_alpha(color, alpha)
