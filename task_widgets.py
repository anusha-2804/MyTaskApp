"""Reusable priority-accented task cards and font-independent vector stars."""

from math import cos, pi, sin

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Mesh, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from task_data import PRIORITY_COLORS
import theme as T
from theme import mix, with_alpha


class StarDisplay(Widget):
    """Draw vector 5-point stars cleanly, avoiding missing-glyph boxes."""

    def __init__(self, stars=0, align="center", max_diameter=None, **kwargs):
        super().__init__(**kwargs)
        self.stars = max(0, min(5, int(stars)))
        self.align = align
        self.max_diameter = max_diameter
        # Redraw once layout has settled: nested layouts can move the widget
        # several times in one frame.
        self._redraw_trigger = Clock.create_trigger(self.redraw, -1)
        self.bind(pos=self._redraw_trigger, size=self._redraw_trigger)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        if not self.stars or self.width <= 0 or self.height <= 0:
            return
        gap_ratio = 0.14
        count = max(1, self.stars) if self.max_diameter is not None else 5
        diameter = min(
            self.height * 0.72,
            self.width * 0.94 / (count + max(0, count - 1) * gap_ratio),
        )
        if self.max_diameter is not None:
            diameter = min(diameter, self.max_diameter)
        gap = diameter * gap_ratio
        total = self.stars * diameter + (self.stars - 1) * gap
        if self.align == "right":
            x0 = self.right - total - dp(2)
        elif self.align == "left":
            x0 = self.x + dp(2)
        else:
            x0 = self.x + (self.width - total) / 2
        cy = self.center_y
        with self.canvas:
            Color(*T.GOLD)
            for i in range(self.stars):
                cx = x0 + i * (diameter + gap) + diameter / 2
                outer, inner = diameter / 2, diameter / 4.4
                points = [(cx, cy)]
                for n in range(11):
                    angle = -pi / 2 + n * pi / 5
                    radius = outer if n % 2 == 0 else inner
                    points.append((cx + radius * cos(angle), cy + radius * sin(angle)))
                vertices = [coord for px, py in points for coord in (px, py, 0, 0)]
                Mesh(
                    vertices=vertices,
                    indices=list(range(len(points))),
                    mode="triangle_fan",
                )


class TaskRow(ButtonBehavior, BoxLayout):
    """Elevated rounded task card with priority accent bar, badge, and stars.

    Opens on release so resting a finger on the row before scrolling does
    not accidentally open the task.
    """

    def __init__(self, task, on_open, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(74))
        super().__init__(
            orientation="horizontal",
            spacing=dp(10),
            padding=(dp(12), dp(10), dp(14), dp(10)),
            **kwargs,
        )
        finished = bool(task.get("completed") and not task.get("recurring"))
        priority = task.get("priority", "")
        accent = (
            T.TEXT_MUTED
            if finished
            else PRIORITY_COLORS.get(priority, (0.58, 0.44, 0.96, 1))
        )
        card_bg = (
            mix(T.SURFACE_ELEVATED, T.TEXT_MUTED, 0.05)
            if finished
            else mix(T.SURFACE_ELEVATED, accent, 0.11)
        )
        card_border = (
            with_alpha(T.BORDER, 0.45)
            if finished
            else with_alpha(mix(T.BORDER, accent, 0.38), 0.65)
        )
        self._base_bg = card_bg

        with self.canvas.before:
            self._border_color = Color(*card_border)
            self._border_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(16)]
            )
            self._bg_color = Color(*card_bg)
            self._bg_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(15)]
            )
        self.bind(pos=self._update_bg, size=self._update_bg)

        # Left vertical rounded priority pill
        accent_bar = Widget(size_hint_x=None, width=dp(4.5))
        with accent_bar.canvas:
            Color(*accent)
            accent_bar._rect = RoundedRectangle(
                pos=(accent_bar.x, accent_bar.y + dp(2)),
                size=(dp(4.5), max(0, accent_bar.height - dp(4))),
                radius=[dp(2.25)],
            )
        accent_bar.bind(
            pos=lambda w, *_: setattr(w._rect, "pos", (w.x, w.y + dp(2))),
            size=lambda w, *_: setattr(
                w._rect, "size", (dp(4.5), max(0, w.height - dp(4)))
            ),
        )
        self.add_widget(accent_bar)

        # Middle text block: title + subtle metadata subtitle
        text_col = BoxLayout(orientation="vertical", spacing=dp(3))
        name = Label(
            text=task.get("name", ""),
            color=T.TEXT_SECONDARY if finished else T.TEXT,
            font_size=dp(16),
            bold=True,
            halign="left",
            valign="bottom",
            shorten=True,
            shorten_from="right",
        )
        name.bind(size=lambda inst, _: setattr(inst, "text_size", (inst.width, inst.height)))
        text_col.add_widget(name)

        meta_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(18),
        )
        dot = Widget(size_hint=(None, None), size=(dp(7), dp(7)), pos_hint={"center_y": 0.5})
        with dot.canvas:
            Color(*accent)
            dot._circle = Ellipse(pos=dot.pos, size=dot.size)
        dot.bind(pos=lambda w, v: setattr(w._circle, "pos", v))
        meta_row.add_widget(dot)

        short_priority = T.PRIORITY_SHORT_LABELS.get(priority, priority)
        meta_parts = [short_priority] if short_priority else []
        if task.get("recurring") and task.get("recurrence_days"):
            days = task["recurrence_days"]
            meta_parts.append(f"Every {days}d")
        if finished:
            meta_parts.append("Done")
        meta_label = Label(
            text="  ·  ".join(meta_parts),
            color=T.TEXT_MUTED if finished else with_alpha(mix(T.TEXT_SECONDARY, accent, 0.25), 0.92),
            font_size=dp(12),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        meta_label.bind(
            size=lambda inst, _: setattr(inst, "text_size", (inst.width, inst.height))
        )
        meta_row.add_widget(meta_label)
        text_col.add_widget(meta_row)
        self.add_widget(text_col)

        stars = int(task.get("stars", 0) or 0)
        if stars > 0:
            star_width = dp(16) * stars + dp(3) * max(0, stars - 1) + dp(4)
            star_area = StarDisplay(
                stars=stars,
                align="right",
                max_diameter=dp(15),
                size_hint_x=None,
                width=min(dp(100), max(dp(22), star_width)),
            )
            self.add_widget(star_area)

        self.bind(on_release=lambda *_: on_open())

    def _update_bg(self, *_):
        bw = dp(1)
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        if self.width > bw * 2 and self.height > bw * 2:
            self._bg_rect.pos = (self.x + bw, self.y + bw)
            self._bg_rect.size = (self.width - bw * 2, self.height - bw * 2)
        else:
            self._bg_rect.pos = self.pos
            self._bg_rect.size = self.size

    def on_state(self, _instance, value):
        self._bg_color.rgba = (
            mix(self._base_bg, (1, 1, 1, 1), 0.08)
            if value == "down"
            else self._base_bg
        )
