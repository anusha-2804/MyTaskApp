"""Shared styled UI controls for SelfOrgApp."""

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from theme import (
    ACCENT,
    ACCENT_LIGHT,
    BORDER,
    BORDER_STRONG,
    INPUT_BG,
    SURFACE_ELEVATED,
    SURFACE_RAISED,
    TEXT,
    TEXT_MUTED,
    TEXT_ON_ACCENT,
    TEXT_SECONDARY,
    apply_card,
    mix,
    with_alpha,
)


class ResponsiveScrollView(ScrollView):
    def __init__(self, **kwargs):
        kwargs.setdefault("scroll_distance", dp(8))
        kwargs.setdefault("scroll_timeout", 150)
        kwargs.setdefault("bar_width", dp(3))
        kwargs.setdefault("bar_margin", dp(2))
        kwargs.setdefault("bar_color", with_alpha(ACCENT_LIGHT, 0.55))
        kwargs.setdefault("bar_inactive_color", with_alpha(TEXT_MUTED, 0.20))
        super().__init__(**kwargs)


class VectorIconButton(ButtonBehavior, Widget):
    """Circular or rounded-square button with a crisp drawn vector glyph."""

    def __init__(
        self,
        icon="close",
        bg_color=SURFACE_RAISED,
        icon_color=TEXT,
        border_color=BORDER,
        radius=None,
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(36), dp(36)))
        super().__init__(**kwargs)
        self.icon = icon
        self.bg_color = bg_color
        self.icon_color = icon_color
        self.border_color = border_color
        self.radius = radius
        self.bind(pos=self.redraw, size=self.redraw, state=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        r = (
            min(self.width, self.height) / 2
            if self.radius is None
            else self.radius
        )
        fill = (
            mix(self.bg_color, (0, 0, 0, 1), 0.18)
            if self.state == "down"
            else self.bg_color
        )
        if self.disabled:
            fill = with_alpha(fill, 0.35)
        cx, cy = self.center_x, self.center_y
        s = min(self.width, self.height) * 0.22
        bw = dp(1)
        with self.canvas:
            if self.border_color is not None:
                Color(*self.border_color)
                RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
                Color(*fill)
                RoundedRectangle(
                    pos=(self.x + bw, self.y + bw),
                    size=(max(0, self.width - bw * 2), max(0, self.height - bw * 2)),
                    radius=[max(0, r - bw)],
                )
            else:
                Color(*fill)
                RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(*(with_alpha(self.icon_color, 0.4) if self.disabled else self.icon_color))
            if self.icon == "close":
                Line(points=(cx - s, cy - s, cx + s, cy + s), width=dp(1.8), cap="round")
                Line(points=(cx - s, cy + s, cx + s, cy - s), width=dp(1.8), cap="round")
            elif self.icon == "left":
                Line(
                    points=(cx + s * 0.45, cy + s * 1.15, cx - s * 0.65, cy, cx + s * 0.45, cy - s * 1.15),
                    width=dp(2.0),
                    cap="round",
                    joint="round",
                )
            elif self.icon == "right":
                Line(
                    points=(cx - s * 0.45, cy + s * 1.15, cx + s * 0.65, cy, cx - s * 0.45, cy - s * 1.15),
                    width=dp(2.0),
                    cap="round",
                    joint="round",
                )
            elif self.icon == "plus":
                Line(points=(cx - s * 1.15, cy, cx + s * 1.15, cy), width=dp(2.1), cap="round")
                Line(points=(cx, cy - s * 1.15, cx, cy + s * 1.15), width=dp(2.1), cap="round")


class CloseablePopup(Popup):
    """Elevated rounded dark-mode modal dialog with an integrated header bar."""

    def __init__(self, **kwargs):
        title_text = kwargs.pop("title", "")
        title_color = kwargs.pop("title_color", TEXT)
        kwargs.pop("background_color", None)
        kwargs.pop("background", None)
        kwargs.pop("separator_color", None)
        kwargs.pop("separator_height", None)

        content = kwargs.get("content")
        if content is not None:
            card = BoxLayout(
                orientation="vertical",
                padding=(dp(6), dp(8), dp(6), dp(8)),
                spacing=dp(2),
            )
            apply_card(
                card,
                bg=SURFACE_ELEVATED,
                border=BORDER_STRONG,
                radius=dp(22),
                border_width=dp(1.1),
            )
            header = BoxLayout(
                size_hint_y=None,
                height=dp(44) if title_text else dp(38),
                padding=(dp(14), dp(4), dp(10), dp(0)),
                spacing=dp(8),
            )
            if title_text:
                title_lbl = Label(
                    text=title_text,
                    color=title_color,
                    font_size=dp(18),
                    bold=True,
                    halign="left",
                    valign="middle",
                )
                title_lbl.bind(size=title_lbl.setter("text_size"))
                header.add_widget(title_lbl)
            else:
                header.add_widget(Widget())

            close_button = VectorIconButton(
                icon="close",
                size=(dp(32), dp(32)),
                bg_color=SURFACE_RAISED,
                icon_color=TEXT_SECONDARY,
                border_color=BORDER,
                pos_hint={"center_y": 0.5},
            )
            close_button.bind(on_release=lambda *_: self.dismiss())
            header.add_widget(close_button)
            card.add_widget(header)
            card.add_widget(content)
            kwargs["content"] = card

        kwargs["title"] = ""
        kwargs["title_size"] = 0
        kwargs["separator_height"] = 0
        kwargs["background"] = ""
        kwargs["background_color"] = (0, 0, 0, 0)
        kwargs.setdefault("overlay_color", (0.02, 0.015, 0.05, 0.78))
        super().__init__(**kwargs)


class RoundedButton(Button):
    """Pill/rounded button with optional hairline border and press feedback."""

    def __init__(
        self,
        bg_color=ACCENT,
        text_color=TEXT_ON_ACCENT,
        radius=None,
        border_color=None,
        border_width=None,
        **kwargs,
    ):
        kwargs.setdefault("font_size", dp(15))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)

        self.bg_color = bg_color
        self.border_color = border_color
        self.radius = dp(14) if radius is None else radius
        self.border_width = dp(1) if border_width is None else border_width
        self.background_normal = ""
        self.background_down = ""
        self.background_disabled_normal = ""
        self.background_color = (0, 0, 0, 0)
        self.color = text_color

        with self.canvas.before:
            self._border_color_instr = Color(
                *(self.border_color if self.border_color else (0, 0, 0, 0))
            )
            self._border_rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[self.radius],
            )
            self.bg = Color(*self.bg_color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[self.radius],
            )

        self.bind(
            pos=self.update_rect,
            size=self.update_rect,
            state=self._update_press_color,
            disabled=self._update_press_color,
        )
        self.bind(size=self._update_text_size)
        self._update_text_size()

    def _update_text_size(self, *_):
        self.text_size = (max(0, self.width - dp(16)), None)

    def _update_press_color(self, *_):
        if self.disabled:
            self.bg.rgba = with_alpha(self.bg_color, 0.4)
        elif self.state == "down":
            self.bg.rgba = mix(self.bg_color, (0, 0, 0, 1), 0.18)
        else:
            self.bg.rgba = self.bg_color

    def set_bg_color(self, color):
        self.bg_color = color
        self._update_press_color()

    def update_rect(self, *_):
        bw = self.border_width
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        if self.border_color and self.width > bw * 2 and self.height > bw * 2:
            self.rect.pos = (self.x + bw, self.y + bw)
            self.rect.size = (self.width - bw * 2, self.height - bw * 2)
            self.rect.radius = [max(0, self.radius - bw)]
        else:
            self.rect.pos = self.pos
            self.rect.size = self.size
            self.rect.radius = [self.radius]


class StyledSpinnerOption(SpinnerOption):
    """Clean dark dropdown item for StyledSpinner."""

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", SURFACE_ELEVATED)
        kwargs.setdefault("color", TEXT)
        kwargs.setdefault("font_size", dp(14))
        kwargs.setdefault("height", dp(44))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        with self.canvas.after:
            Color(*BORDER)
            self._div = Line(points=(self.x, self.y, self.right, self.y), width=dp(0.75))
        self.bind(pos=self._sync_div, size=self._sync_div)

    def _sync_div(self, *_):
        self._div.points = (self.x + dp(10), self.y, self.right - dp(10), self.y)
        self.text_size = (max(0, self.width - dp(16)), max(0, self.height - dp(6)))


class StyledSpinner(Spinner):
    """Rounded dropdown selector with hairline border and drawn chevron."""

    def __init__(
        self,
        bg_color=SURFACE_RAISED,
        border_color=BORDER,
        radius=None,
        **kwargs,
    ):
        kwargs.setdefault("option_cls", StyledSpinnerOption)
        kwargs.setdefault("color", TEXT)
        kwargs.setdefault("font_size", dp(14))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.bg_rgba = bg_color
        self.border_rgba = border_color
        self.radius = dp(12) if radius is None else radius
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.padding = (dp(14), 0, dp(30), 0)

        with self.canvas.before:
            self._border_color = Color(*self.border_rgba)
            self._border_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[self.radius]
            )
            self.bg_color = Color(*self.bg_rgba)
            self.bg_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[max(0, self.radius - dp(1))]
            )
        with self.canvas.after:
            self._chev_color = Color(*TEXT_SECONDARY)
            self._chev = Line(points=(), width=dp(1.6), cap="round", joint="round")

        self.bind(pos=self._sync, size=self._sync, state=self._sync_state)
        self._sync()

    def _sync_state(self, *_):
        if self.state == "down":
            self.bg_color.rgba = mix(self.bg_rgba, (0, 0, 0, 1), 0.16)
        else:
            self.bg_color.rgba = self.bg_rgba

    def _sync(self, *_):
        bw = dp(1)
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        if self.width > bw * 2 and self.height > bw * 2:
            self.bg_rect.pos = (self.x + bw, self.y + bw)
            self.bg_rect.size = (self.width - bw * 2, self.height - bw * 2)
            cx = self.right - dp(15)
            cy = self.center_y
            self._chev.points = (
                cx - dp(4.5), cy + dp(2),
                cx, cy - dp(2.5),
                cx + dp(4.5), cy + dp(2),
            )
        else:
            self.bg_rect.pos = self.pos
            self.bg_rect.size = self.size
        self.text_size = (max(0, self.width), max(0, self.height))


class StyledTextInput(BoxLayout):
    """Rounded dark input wrapper with focus-ring border, delegating TextInput API."""

    def __init__(self, radius=None, bg_color=INPUT_BG, **kwargs):
        size_hint = kwargs.pop("size_hint", (1, 1))
        size_hint_x = kwargs.pop("size_hint_x", size_hint[0])
        size_hint_y = kwargs.pop("size_hint_y", size_hint[1])
        height = kwargs.pop("height", dp(48))
        width = kwargs.pop("width", dp(100))
        opacity = kwargs.pop("opacity", 1)
        disabled = kwargs.pop("disabled", False)
        super().__init__(
            size_hint_x=size_hint_x,
            size_hint_y=size_hint_y,
            height=height,
            width=width,
            opacity=opacity,
            disabled=disabled,
            padding=(dp(12), dp(2)),
        )
        self._radius = dp(12) if radius is None else radius
        _, _, self._border_instr, self._border_line = apply_card(
            self,
            bg=bg_color,
            border=BORDER,
            radius=self._radius,
            border_width=dp(1.1),
        )
        kwargs.setdefault("font_size", dp(16))
        kwargs.setdefault("foreground_color", TEXT)
        kwargs.setdefault("hint_text_color", TEXT_MUTED)
        kwargs.setdefault("cursor_color", ACCENT_LIGHT)
        kwargs.setdefault("selection_color", with_alpha(ACCENT, 0.35))
        kwargs.setdefault("padding", (dp(2), dp(12)))
        kwargs["background_normal"] = ""
        kwargs["background_active"] = ""
        kwargs["background_disabled_normal"] = ""
        kwargs["background_color"] = (0, 0, 0, 0)
        kwargs.setdefault("width", dp(320))
        self.input = TextInput(**kwargs)
        self.input.bind(focus=self._on_focus)
        self.input.bind(
            size=lambda inst, *_: Clock.schedule_once(
                lambda _dt: inst._refresh_text(inst.text), 0
            )
        )
        self.add_widget(self.input)

    def _on_focus(self, _instance, focused):
        self._border_instr.rgba = ACCENT if focused else BORDER

    @property
    def text(self):
        return self.input.text

    @text.setter
    def text(self, value):
        self.input.text = value

    @property
    def focus(self):
        return self.input.focus

    @focus.setter
    def focus(self, value):
        self.input.focus = value

    def insert_text(self, substring, from_undo=False):
        return self.input.insert_text(substring, from_undo=from_undo)


class ToggleSwitch(ButtonBehavior, Widget):
    """Crisp modern pill toggle switch with clear on/off contrast."""

    active = BooleanProperty(False)

    def __init__(self, active=False, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(48), dp(28)))
        super().__init__(**kwargs)
        self.active = bool(active)
        self.bind(pos=self.redraw, size=self.redraw, active=self.redraw)
        self.bind(on_release=self.toggle)
        self.redraw()

    def toggle(self, *_):
        self.active = not self.active

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        r = self.height / 2
        pad = dp(3)
        thumb_d = self.height - pad * 2
        thumb_x = (self.right - pad - thumb_d) if self.active else (self.x + pad)
        bw = dp(1)
        with self.canvas:
            Color(*(ACCENT_LIGHT if self.active else BORDER_STRONG))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(*(ACCENT if self.active else SURFACE_RAISED))
            RoundedRectangle(
                pos=(self.x + bw, self.y + bw),
                size=(max(0, self.width - bw * 2), max(0, self.height - bw * 2)),
                radius=[max(0, r - bw)],
            )
            Color(*(TEXT_ON_ACCENT if self.active else TEXT_SECONDARY))
            Ellipse(pos=(thumb_x, self.y + pad), size=(thumb_d, thumb_d))
