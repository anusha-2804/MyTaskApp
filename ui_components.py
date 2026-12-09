
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget


class ResponsiveScrollView(ScrollView):
    def __init__(self, **kwargs):
        kwargs.setdefault("scroll_distance", dp(8))
        kwargs.setdefault("scroll_timeout", 150)
        super().__init__(**kwargs)


class CloseablePopup(Popup):
    def __init__(self, **kwargs):
        content = kwargs.get("content")
        if content is not None:
            wrapper = BoxLayout(orientation="vertical")
            close_row = BoxLayout(
                size_hint_y=None,
                height=dp(56),
                padding=(dp(8), dp(4))
            )
            close_row.add_widget(Widget())
            close_button = Button(
                text="×",
                size_hint_x=None,
                width=dp(48),
                background_normal="",
                background_color=(0.36, 0.25, 0.45, 1),
                color=(0.95, 0.92, 1, 1),
                font_size=dp(34),
                bold=True
            )
            close_button.bind(on_release=self.dismiss)
            close_row.add_widget(close_button)
            wrapper.add_widget(close_row)
            wrapper.add_widget(content)
            kwargs["content"] = wrapper

        super().__init__(**kwargs)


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
