"""Reusable priority-coloured task rows and font-independent vector stars."""
from math import cos, sin, pi
from kivy.graphics import Color, Mesh
from kivy.metrics import dp
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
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
        diameter = min(self.height * 0.85, self.width / 5.2)
        gap = diameter * 0.08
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


class TaskRow(BoxLayout):
    def __init__(self, task, on_open, **kwargs):
        super().__init__(orientation='horizontal', spacing=dp(2),
                         size_hint_y=None, height=dp(86), **kwargs)
        color = (0.80, 0.83, 0.83, 1) if task.get('completed') else PRIORITY_COLORS.get(task.get('priority'), (0.87, 0.95, 0.95, 1))
        button = Button(text=task.get('name', ''), background_normal='',
                        background_color=color, color=DARK,
                        font_size=dp(19), bold=True, halign='left')
        button.bind(size=lambda instance, _: setattr(instance, 'text_size', (instance.width - dp(16), None)))
        button.bind(on_release=lambda *_: on_open())
        self.add_widget(button)
        star_area = BoxLayout(size_hint_x=None, width=dp(145))
        with star_area.canvas.before:
            Color(*color)
            from kivy.graphics import Rectangle
            rect = Rectangle(pos=star_area.pos, size=star_area.size)
        star_area.bind(pos=lambda w, _: setattr(rect, 'pos', w.pos),
                       size=lambda w, _: setattr(rect, 'size', w.size))
        stars = StarDisplay(stars=task.get('stars', 0))
        star_area.add_widget(stars)
        star_area.bind(on_touch_down=lambda w, touch: False)
        # Click anywhere in the row, including the star area.
        original_touch = star_area.on_touch_down
        def touch_down(touch):
            if star_area.collide_point(*touch.pos):
                on_open()
                return True
            return original_touch(touch)
        star_area.on_touch_down = touch_down
        self.add_widget(star_area)


def priority_legend():
    outer = BoxLayout(orientation='vertical', size_hint_y=None,
                      height=dp(95), spacing=dp(4))
    outer.add_widget(Label(text='PRIORITY LEGEND', color=DARK,
                           bold=True, font_size=dp(14),
                           size_hint_y=None, height=dp(20)))
    entries = BoxLayout(spacing=dp(4))
    for priority, color in PRIORITY_COLORS.items():
        column = BoxLayout(orientation='vertical')
        swatch = Widget(size_hint_y=None, height=dp(22))
        with swatch.canvas.before:
            Color(*color)
            from kivy.graphics import Rectangle
            rect = Rectangle(pos=swatch.pos, size=swatch.size)
        swatch.bind(pos=lambda w, _, r=rect: setattr(r, 'pos', w.pos),
                    size=lambda w, _, r=rect: setattr(r, 'size', w.size))
        column.add_widget(swatch)
        column.add_widget(Label(text=priority.replace(' + ', '\n+ '),
                                color=DARK, font_size=dp(10), halign='center'))
        entries.add_widget(column)
    outer.add_widget(entries)
    return outer
