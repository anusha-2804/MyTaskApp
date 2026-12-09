
from kivy.uix.button import Button
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp


class RoundedButton(Button):

    def __init__(
        self,
        bg_color=(0.10, 0.57, 0.59, 1),
        text_color=(1, 1, 1, 1),
        **kwargs
    ):
        super().__init__(**kwargs)

        self.bg_color = bg_color
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)

        self.color = text_color
        self.bold = True
        self.font_size = dp(17)

        with self.canvas.before:
            self.bg = Color(*self.bg_color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(16)]
            )

        self.bind(
            pos=self.update_rect,
            size=self.update_rect
        )

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
