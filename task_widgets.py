"""Reusable priority-coloured task rows and font-independent vector stars."""
from math import cos, sin, pi
from kivy.graphics import Color, Mesh, Rectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.behaviors import ButtonBehavior
from task_data import PRIORITY_COLORS

DARK = (0.13, 0.08, 0.19, 1)
GOLD = (1.0, 0.75, 0.08, 1)


class StarDisplay(Widget):
    """Draw stars as shapes, avoiding missing-glyph (.notdef) boxes."""
    def __init__(self, stars=0, **kwargs):
        super().__init__(**kwargs)
        self.stars = max(0, min(5, int(stars)))
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *args):
        self.canvas.clear()
        if not self.stars or self.width <= 0 or self.height <= 0:
            return
        # Size stars so that five always fit the width, with a small margin,
        # and fewer stars keep the same size.
        gap_ratio = 0.08
        diameter = min(self.height * 0.85,
                       self.width * 0.92 / (5 + 4 * gap_ratio))
        gap = diameter * gap_ratio
        total = self.stars * diameter + (self.stars - 1) * gap
        x0 = self.x + (self.width - total) / 2
        cy = self.center_y
        with self.canvas:
            Color(*GOLD)
            for i in range(self.stars):
                cx = x0 + i * (diameter + gap) + diameter / 2
                outer, inner = diameter / 2, diameter / 4.3
                points = [(cx, cy)]
                for n in range(11):
                    angle = -pi / 2 + n * pi / 5
                    radius = outer if n % 2 == 0 else inner
                    points.append((cx + radius * cos(angle), cy + radius * sin(angle)))
                vertices = [coord for px, py in points for coord in (px, py, 0, 0)]
                Mesh(vertices=vertices, indices=list(range(len(points))), mode='triangle_fan')


class TaskRow(ButtonBehavior, BoxLayout):
    """A task's name and stars, tappable as one widget.

    Opens on release, like any button, so resting a finger on the row
    before scrolling does not open the task.
    """

    def __init__(self, task, on_open, **kwargs):
        super().__init__(orientation='horizontal', spacing=dp(2),
                         size_hint_y=None, height=dp(86), **kwargs)
        finished = task.get('completed') and not task.get('recurring')
        color = (0.80, 0.83, 0.83, 1) if finished else PRIORITY_COLORS.get(
            task.get('priority'), (0.87, 0.95, 0.95, 1)
        )
        name = Label(text=task.get('name', ''), color=DARK,
                     font_size=dp(19), bold=True, halign='left',
                     valign='middle', padding=(dp(8), 0))
        name.bind(size=lambda instance, _: setattr(
            instance, 'text_size', (instance.width - dp(16), None)
        ))
        star_area = BoxLayout(size_hint_x=None, width=dp(145))
        star_area.add_widget(StarDisplay(stars=task.get('stars', 0)))
        for part in (name, star_area):
            with part.canvas.before:
                Color(*color)
                part.background_rect = Rectangle(pos=part.pos, size=part.size)
            part.bind(
                pos=lambda w, value: setattr(w.background_rect, 'pos', value),
                size=lambda w, value: setattr(w.background_rect, 'size', value)
            )
            self.add_widget(part)
        self.bind(on_release=lambda *_: on_open())

    def on_state(self, _instance, value):
        self.opacity = 0.7 if value == 'down' else 1
