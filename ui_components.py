"""Shared styled UI controls for SelfOrgApp.

Every control reads the active design from ``theme`` when it is built, so
the same code draws Midnight Iris or Cadence.
"""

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

import theme as T
from theme import apply_card, mix, with_alpha

_UNSET = object()


def _pick(value, default):
    return default if value is _UNSET else value


class ResponsiveScrollView(ScrollView):
    def __init__(self, **kwargs):
        kwargs.setdefault("scroll_distance", dp(8))
        kwargs.setdefault("scroll_timeout", 150)
        kwargs.setdefault("bar_width", dp(3))
        kwargs.setdefault("bar_margin", dp(2))
        kwargs.setdefault("bar_color", with_alpha(T.ACCENT_LIGHT, 0.55))
        kwargs.setdefault("bar_inactive_color", with_alpha(T.TEXT_MUTED, 0.20))
        super().__init__(**kwargs)


def draw_icon(icon, cx, cy, s, width_scale=1.0):
    """Draw a simple line glyph centred on (cx, cy); ``s`` is half its size."""
    w = width_scale
    if icon == "close":
        Line(points=(cx - s, cy - s, cx + s, cy + s), width=dp(1.8) * w, cap="round")
        Line(points=(cx - s, cy + s, cx + s, cy - s), width=dp(1.8) * w, cap="round")
    elif icon == "left":
        Line(
            points=(cx + s * 0.45, cy + s * 1.15, cx - s * 0.65, cy, cx + s * 0.45, cy - s * 1.15),
            width=dp(2.0) * w, cap="round", joint="round",
        )
    elif icon == "right":
        Line(
            points=(cx - s * 0.45, cy + s * 1.15, cx + s * 0.65, cy, cx - s * 0.45, cy - s * 1.15),
            width=dp(2.0) * w, cap="round", joint="round",
        )
    elif icon == "back":
        # Arrow pointing left (Cadence back button)
        Line(points=(cx - s * 1.1, cy, cx + s * 1.1, cy), width=dp(1.8) * w, cap="round")
        Line(
            points=(cx - s * 0.2, cy + s * 0.9, cx - s * 1.1, cy, cx - s * 0.2, cy - s * 0.9),
            width=dp(1.8) * w, cap="round", joint="round",
        )
    elif icon == "plus":
        Line(points=(cx - s * 1.15, cy, cx + s * 1.15, cy), width=dp(2.1) * w, cap="round")
        Line(points=(cx, cy - s * 1.15, cx, cy + s * 1.15), width=dp(2.1) * w, cap="round")
    elif icon == "check":
        Line(
            points=(cx - s * 0.95, cy + s * 0.02, cx - s * 0.30, cy - s * 0.62, cx + s * 1.0, cy + s * 0.70),
            width=dp(2.0) * w, cap="round", joint="round",
        )
    elif icon == "chevron_down":
        Line(
            points=(cx - s, cy + s * 0.45, cx, cy - s * 0.55, cx + s, cy + s * 0.45),
            width=dp(1.6) * w, cap="round", joint="round",
        )
    elif icon == "drag":
        d = dp(3)
        for row in (-1, 0, 1):
            for col in (-1, 1):
                Ellipse(
                    pos=(cx + col * s * 0.42 - d / 2, cy + row * s * 0.75 - d / 2),
                    size=(d, d),
                )
    elif icon == "trash":
        Line(points=(cx - s * 1.05, cy + s * 0.7, cx + s * 1.05, cy + s * 0.7),
             width=dp(1.5) * w, cap="round")
        Line(points=(cx - s * 0.35, cy + s * 1.0, cx + s * 0.35, cy + s * 1.0),
             width=dp(1.5) * w, cap="round")
        Line(
            points=(cx - s * 0.75, cy + s * 0.7, cx - s * 0.62, cy - s * 1.0,
                    cx + s * 0.62, cy - s * 1.0, cx + s * 0.75, cy + s * 0.7),
            width=dp(1.5) * w, joint="round",
        )


class IconGlyph(Widget):
    """A standalone drawn icon (no background)."""

    def __init__(self, icon, color=None, glyph_size=None, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(20), dp(20)))
        super().__init__(**kwargs)
        self.icon = icon
        self.color = T.OUTLINE if color is None and T.IS_CADENCE else (color or T.TEXT_MUTED)
        self.glyph_size = glyph_size
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        s = self.glyph_size or min(self.width, self.height) * 0.32
        with self.canvas:
            Color(*self.color)
            draw_icon(self.icon, self.x + self.width / 2, self.y + self.height / 2, s)


class VectorIconButton(ButtonBehavior, Widget):
    """Circular or rounded-square button with a crisp drawn vector glyph."""

    def __init__(
        self,
        icon="close",
        bg_color=_UNSET,
        icon_color=_UNSET,
        border_color=_UNSET,
        radius=None,
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(36), dp(36)))
        super().__init__(**kwargs)
        if T.IS_CADENCE and icon == "left" and self.width >= dp(40):
            icon = "back"  # Cadence back buttons use an arrow, not a chevron
        self.icon = icon
        self.bg_color = _pick(bg_color, T.SURFACE_RAISED)
        self.icon_color = _pick(icon_color, T.TEXT)
        self.border_color = _pick(border_color, T.BORDER)
        if self.border_color is not None and self.border_color[3] <= 0.001:
            self.border_color = None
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
            draw_icon(self.icon, cx, cy, s * (0.9 if T.IS_CADENCE else 1.0))


def headline_label(text, font_size=None, **kwargs):
    """A design-aware heading label (Manrope in Cadence when available)."""
    kwargs.setdefault("color", T.TEXT)
    kwargs.setdefault("bold", True)
    kwargs.setdefault("halign", "left")
    kwargs.setdefault("valign", "middle")
    kwargs.setdefault("shorten", True)
    kwargs.setdefault("shorten_from", "right")
    if T.IS_CADENCE:
        kwargs.setdefault("font_name", T.FONT_DISPLAY)
    lbl = Label(text=text, font_size=font_size or dp(28), **kwargs)
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


def mono_label(text, font_size=None, **kwargs):
    """Tabular label for dates and counts (Red Hat Mono / Roboto Mono)."""
    kwargs.setdefault("color", T.TEXT_SECONDARY)
    kwargs.setdefault("halign", "left")
    kwargs.setdefault("valign", "middle")
    lbl = Label(text=text, font_name=T.FONT_MONO, font_size=font_size or dp(12), **kwargs)
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


class CloseablePopup(Popup):
    """Elevated rounded modal dialog with an integrated header bar.

    In Cadence the title is a left-aligned headline with an optional mono
    ``subtitle`` below it; ``full_screen=True`` makes a full-page sheet.
    """

    def __init__(self, **kwargs):
        title_text = kwargs.pop("title", "")
        title_color = kwargs.pop("title_color", T.TEXT)
        subtitle = kwargs.pop("subtitle", "")
        header_extra = kwargs.pop("header_extra", None)
        full_screen = kwargs.pop("full_screen", False)
        kwargs.pop("background_color", None)
        kwargs.pop("background", None)
        kwargs.pop("separator_color", None)
        kwargs.pop("separator_height", None)

        content = kwargs.get("content")
        if content is not None:
            if T.IS_CADENCE:
                card = self._cadence_card(
                    content, title_text, title_color, subtitle, header_extra, full_screen
                )
            else:
                card = self._iris_card(content, title_text, title_color)
            kwargs["content"] = card

        if full_screen:
            kwargs["size_hint"] = (1, 1)
        kwargs["title"] = ""
        kwargs["title_size"] = 0
        kwargs["separator_height"] = 0
        kwargs["background"] = ""
        kwargs["background_color"] = (0, 0, 0, 0)
        kwargs.setdefault("overlay_color", T.OVERLAY)
        super().__init__(**kwargs)
        if T.IS_CADENCE:
            # Popup's template keeps a title row and inner padding even with
            # an empty title; Cadence draws its own header, so drop them.
            frame = self.children[0]
            for child in frame.children:
                if isinstance(child, Label):
                    child.size_hint_y = None
                    child.height = 0
                    child.opacity = 0
            if full_screen:
                frame.padding = 0

    def _close_button(self, size):
        button = VectorIconButton(
            icon="close",
            size=(size, size),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT if T.IS_CADENCE else T.TEXT_SECONDARY,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        button.bind(on_release=lambda *_: self.dismiss())
        return button

    def _iris_card(self, content, title_text, title_color):
        card = BoxLayout(
            orientation="vertical",
            padding=(dp(6), dp(8), dp(6), dp(8)),
            spacing=dp(2),
        )
        apply_card(
            card,
            bg=T.SURFACE_ELEVATED,
            border=T.BORDER_STRONG,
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
        header.add_widget(self._close_button(dp(32)))
        card.add_widget(header)
        card.add_widget(content)
        return card

    def _cadence_card(self, content, title_text, title_color, subtitle, header_extra, full_screen):
        card = BoxLayout(
            orientation="vertical",
            padding=(dp(14), dp(18), dp(14), dp(10))
            if not full_screen else (dp(10), dp(18), dp(10), dp(10)),
            spacing=dp(6),
        )
        apply_card(
            card,
            bg=T.BG if full_screen else T.SURFACE,
            no_border=True,
            radius=0 if full_screen else dp(24),
        )
        header_h = dp(40)
        if subtitle:
            header_h += dp(20)
        if header_extra is not None:
            header_h += header_extra.height + dp(4)
        header = BoxLayout(
            size_hint_y=None,
            height=header_h,
            padding=(dp(8), 0, dp(4), 0),
            spacing=dp(10),
        )
        titles = BoxLayout(orientation="vertical", spacing=dp(2))
        if title_text:
            title_lbl = headline_label(
                title_text,
                font_size=dp(26) if full_screen else dp(20),
                color=title_color,
                size_hint_y=None,
                height=dp(40),
                shorten=True,
                shorten_from="right",
            )
            titles.add_widget(title_lbl)
        else:
            titles.add_widget(Widget(size_hint_y=None, height=dp(40)))
        if subtitle:
            titles.add_widget(
                mono_label(subtitle, size_hint_y=None, height=dp(18))
            )
        if header_extra is not None:
            titles.add_widget(header_extra)
        header.add_widget(titles)
        close_col = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(40))
        close_holder = BoxLayout(size_hint_y=None, height=dp(40))
        close_holder.add_widget(self._close_button(dp(40) if full_screen else dp(36)))
        close_col.add_widget(close_holder)
        close_col.add_widget(Widget())
        header.add_widget(close_col)
        card.add_widget(header)
        card.add_widget(content)
        return card


class RoundedButton(Button):
    """Pill/rounded button with optional hairline border and press feedback.

    ``radius="pill"`` gives fully rounded ends (the Cadence default);
    ``auto_width=True`` sizes the button to its text plus ``h_padding``.
    """

    def __init__(
        self,
        bg_color=_UNSET,
        text_color=_UNSET,
        radius=None,
        border_color=None,
        border_width=None,
        auto_width=False,
        h_padding=None,
        **kwargs,
    ):
        kwargs.setdefault("font_size", dp(15))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)

        self.bg_color = _pick(bg_color, T.ACCENT)
        if border_color is not None and border_color[3] <= 0.001:
            border_color = None
        self.border_color = border_color
        if radius is None:
            radius = "pill" if T.IS_CADENCE else dp(14)
        self.radius = radius
        self.border_width = dp(1) if border_width is None else border_width
        self.background_normal = ""
        self.background_down = ""
        self.background_disabled_normal = ""
        self.background_color = (0, 0, 0, 0)
        self.color = _pick(text_color, T.TEXT_ON_ACCENT)
        self.disabled_color = with_alpha(self.color, 0.45)
        self.h_padding = dp(16) if h_padding is None else h_padding

        r = self._radius()
        with self.canvas.before:
            self._border_color_instr = Color(
                *(self.border_color if self.border_color else (0, 0, 0, 0))
            )
            self._border_rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[r],
            )
            self.bg = Color(*self.bg_color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[r],
            )

        self.bind(
            pos=self.update_rect,
            size=self.update_rect,
            state=self._update_press_color,
            disabled=self._update_press_color,
        )
        if auto_width:
            self.size_hint_x = None
            self.bind(texture_size=self._fit_width)
            self.texture_update()
            self._fit_width()
        else:
            self.bind(size=self._update_text_size)
            self._update_text_size()

    def _radius(self):
        if self.radius == "pill":
            return max(0, min(self.width, self.height) / 2)
        return self.radius

    def _fit_width(self, *_):
        self.width = self.texture_size[0] + self.h_padding * 2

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
        r = self._radius()
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        self._border_rect.radius = [r]
        if self.border_color and self.width > bw * 2 and self.height > bw * 2:
            self.rect.pos = (self.x + bw, self.y + bw)
            self.rect.size = (self.width - bw * 2, self.height - bw * 2)
            self.rect.radius = [max(0, r - bw)]
        else:
            self.rect.pos = self.pos
            self.rect.size = self.size
            self.rect.radius = [r]


class IconTextButton(ButtonBehavior, BoxLayout):
    """Pill button with a drawn icon before its label (e.g. "Delete note")."""

    def __init__(self, text, icon, bg_color, text_color, font_size=None, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("height", dp(40))
        super().__init__(
            orientation="horizontal",
            padding=(dp(14), 0, dp(16), 0),
            spacing=dp(6),
            **kwargs,
        )
        self.bg_color = bg_color
        with self.canvas.before:
            self._bg = Color(*bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self.height / 2])
        self.bind(pos=self._sync, size=self._sync)
        self.add_widget(IconGlyph(
            icon, color=text_color, size=(dp(18), dp(18)), glyph_size=dp(6.5),
            pos_hint={"center_y": 0.5},
        ))
        self.label = Label(
            text=text, color=text_color, bold=True, font_size=font_size or dp(14),
            size_hint_x=None,
        )
        self.label.texture_update()
        self.label.width = self.label.texture_size[0]
        self.add_widget(self.label)
        self.width = dp(14 + 18 + 6 + 16) + self.label.width

    def _sync(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [self.height / 2]

    def on_state(self, _instance, value):
        self._bg.rgba = mix(self.bg_color, (0, 0, 0, 1), 0.18) if value == "down" else self.bg_color


def primary_pill(text, height=None, **kwargs):
    """Cadence coral action pill ("+ Add task") sized to its text."""
    kwargs.setdefault("font_size", dp(14))
    return RoundedButton(
        text=text,
        bg_color=T.ACCENT,
        text_color=T.TEXT_ON_ACCENT,
        radius="pill",
        auto_width=True,
        h_padding=kwargs.pop("h_padding", dp(16)),
        size_hint_y=None,
        height=height or dp(40),
        **kwargs,
    )


def popup_input_bg():
    """Text-input fill inside dialogs (dialogs are SURFACE in Cadence)."""
    return T.SURFACE_RAISED if T.IS_CADENCE else T.INPUT_BG


def chip_button(text, active=False, height=None, bg_color=None, **kwargs):
    """Small Cadence chip (Backup, Restore, Sick / Vacation, filters)."""
    kwargs.setdefault("font_size", dp(12))
    kwargs.setdefault("bold", False)
    return RoundedButton(
        text=text,
        bg_color=bg_color or T.SURFACE_RAISED,
        text_color=T.ACCENT_LIGHT if active else T.TEXT_SECONDARY,
        radius="pill",
        auto_width=True,
        h_padding=kwargs.pop("h_padding", dp(12)),
        size_hint_y=None,
        height=height or dp(30),
        **kwargs,
    )


class StyledSpinnerOption(SpinnerOption):
    """Clean dark dropdown item for StyledSpinner."""

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault(
            "background_color", T.SURFACE_RAISED if T.IS_CADENCE else T.SURFACE_ELEVATED
        )
        kwargs.setdefault("color", T.TEXT)
        kwargs.setdefault("font_size", dp(14))
        kwargs.setdefault("height", dp(44))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        with self.canvas.after:
            Color(*(T.DIVIDER if T.IS_CADENCE else T.BORDER))
            self._div = Line(points=(self.x, self.y, self.right, self.y), width=dp(0.75))
        self.bind(pos=self._sync_div, size=self._sync_div)

    def _sync_div(self, *_):
        self._div.points = (self.x + dp(10), self.y, self.right - dp(10), self.y)
        self.text_size = (max(0, self.width - dp(16)), max(0, self.height - dp(6)))


class StyledSpinner(Spinner):
    """Rounded dropdown selector with hairline border and drawn chevron.

    ``chip=True`` (Cadence) draws a compact pill sized to its text, as used
    for filters and form values.
    """

    def __init__(
        self,
        bg_color=_UNSET,
        border_color=_UNSET,
        radius=None,
        chip=False,
        chip_active=False,
        **kwargs,
    ):
        self.chip = chip
        kwargs.setdefault("option_cls", StyledSpinnerOption)
        kwargs.setdefault(
            "color",
            (T.ACCENT_LIGHT if chip_active else T.TEXT_SECONDARY) if chip else T.TEXT,
        )
        kwargs.setdefault("font_size", dp(12) if chip else dp(14))
        kwargs.setdefault("bold", not chip)
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "middle")
        if chip:
            kwargs.setdefault("size_hint", (None, None))
            kwargs.setdefault("height", dp(30))
        super().__init__(**kwargs)
        self.bg_rgba = _pick(bg_color, T.SURFACE_RAISED)
        border = _pick(border_color, T.BORDER)
        self.border_rgba = border if border is not None else (0, 0, 0, 0)
        if radius is None:
            radius = "pill" if chip or T.IS_CADENCE else dp(12)
        self.radius = radius
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.padding = (dp(12), 0, dp(26), 0) if chip else (dp(14), 0, dp(30), 0)

        r = self._radius()
        with self.canvas.before:
            self._border_color = Color(*self.border_rgba)
            self._border_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[r]
            )
            self.bg_color = Color(*self.bg_rgba)
            self.bg_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[max(0, r - dp(1))]
            )
        with self.canvas.after:
            self._chev_color = Color(*(T.TEXT_SECONDARY))
            self._chev = Line(points=(), width=dp(1.6), cap="round", joint="round")

        self.bind(pos=self._sync, size=self._sync, state=self._sync_state)
        if chip:
            self.bind(texture_size=self._fit_chip, text=lambda *_: self.texture_update())
            self.texture_update()
            self._fit_chip()
        self._sync()

    def _radius(self):
        if self.radius == "pill":
            return max(0, min(self.width, self.height) / 2)
        return self.radius

    def _fit_chip(self, *_):
        # Kivy includes the label padding in texture_size.
        self.width = self.texture_size[0]

    def _sync_state(self, *_):
        if self.state == "down":
            self.bg_color.rgba = mix(self.bg_rgba, (0, 0, 0, 1), 0.16)
        else:
            self.bg_color.rgba = self.bg_rgba

    def _sync(self, *_):
        bw = dp(1)
        r = self._radius()
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        self._border_rect.radius = [r]
        if self.width > bw * 2 and self.height > bw * 2:
            self.bg_rect.pos = (self.x + bw, self.y + bw)
            self.bg_rect.size = (self.width - bw * 2, self.height - bw * 2)
            self.bg_rect.radius = [max(0, r - bw)]
            # x + width, not self.right: that alias can lag inside size events
            cx = self.x + self.width - (dp(13) if self.chip else dp(15))
            cy = self.y + self.height / 2
            k = 0.8 if self.chip else 1.0
            self._chev.points = (
                cx - dp(4.5) * k, cy + dp(2) * k,
                cx, cy - dp(2.5) * k,
                cx + dp(4.5) * k, cy + dp(2) * k,
            )
        else:
            self.bg_rect.pos = self.pos
            self.bg_rect.size = self.size
        if self.chip:
            self.text_size = (None, None)
        else:
            self.text_size = (max(0, self.width), max(0, self.height))


class StyledTextInput(BoxLayout):
    """Rounded dark input wrapper with focus-ring border, delegating TextInput API."""

    def __init__(self, radius=None, bg_color=None, **kwargs):
        size_hint = kwargs.pop("size_hint", (1, 1))
        size_hint_x = kwargs.pop("size_hint_x", size_hint[0])
        size_hint_y = kwargs.pop("size_hint_y", size_hint[1])
        height = kwargs.pop("height", dp(48))
        width = kwargs.pop("width", dp(100))
        opacity = kwargs.pop("opacity", 1)
        disabled = kwargs.pop("disabled", False)
        multiline = kwargs.get("multiline", True)
        super().__init__(
            size_hint_x=size_hint_x,
            size_hint_y=size_hint_y,
            height=height,
            width=width,
            opacity=opacity,
            disabled=disabled,
            padding=(dp(16), dp(2)) if T.IS_CADENCE else (dp(12), dp(2)),
        )
        if radius is None:
            radius = (dp(24) if multiline else min(dp(24), height / 2)) if T.IS_CADENCE else dp(12)
        self._radius = radius
        if T.IS_CADENCE:
            # Borderless at rest; a soft coral ring while focused.
            self._idle_border = with_alpha(T.ACCENT_LIGHT, 0.0)
            self._focus_border = with_alpha(T.ACCENT_LIGHT, 0.55)
            initial_border = with_alpha(T.ACCENT_LIGHT, 0.01)  # kept by apply_card
        else:
            self._idle_border = T.BORDER
            self._focus_border = T.ACCENT
            initial_border = T.BORDER
        _, _, self._border_instr, self._border_line = apply_card(
            self,
            bg=T.INPUT_BG if bg_color is None else bg_color,
            border=initial_border,
            radius=self._radius,
            border_width=dp(1.1),
        )
        self._border_instr.rgba = self._idle_border
        kwargs.setdefault("font_size", dp(16))
        kwargs.setdefault("foreground_color", T.TEXT)
        kwargs.setdefault("hint_text_color", T.TEXT_SECONDARY if T.IS_CADENCE else T.TEXT_MUTED)
        kwargs.setdefault("cursor_color", T.ACCENT_LIGHT)
        kwargs.setdefault("selection_color", with_alpha(T.ACCENT, 0.35))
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
        self._border_instr.rgba = self._focus_border if focused else self._idle_border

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
    """On/off control: a pill switch in Iris, a rounded checkbox in Cadence."""

    active = BooleanProperty(False)

    def __init__(self, active=False, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(22), dp(22)) if T.IS_CADENCE else (dp(48), dp(28)))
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
        if T.IS_CADENCE:
            self._redraw_checkbox()
            return
        r = self.height / 2
        pad = dp(3)
        thumb_d = self.height - pad * 2
        thumb_x = (self.right - pad - thumb_d) if self.active else (self.x + pad)
        bw = dp(1)
        with self.canvas:
            Color(*(T.ACCENT_LIGHT if self.active else T.BORDER_STRONG))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(*(T.ACCENT if self.active else T.SURFACE_RAISED))
            RoundedRectangle(
                pos=(self.x + bw, self.y + bw),
                size=(max(0, self.width - bw * 2), max(0, self.height - bw * 2)),
                radius=[max(0, r - bw)],
            )
            Color(*(T.TEXT_ON_ACCENT if self.active else T.TEXT_SECONDARY))
            Ellipse(pos=(thumb_x, self.y + pad), size=(thumb_d, thumb_d))

    def _redraw_checkbox(self):
        side = min(self.width, self.height)
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        x = cx - side / 2
        y = cy - side / 2
        bw = dp(2)
        r = dp(6)
        with self.canvas:
            if self.active:
                Color(*T.ACCENT)
                RoundedRectangle(pos=(x, y), size=(side, side), radius=[r])
                Color(*T.TEXT_ON_ACCENT)
                draw_icon("check", cx, cy, side * 0.26)
            else:
                Color(*T.OUTLINE)
                RoundedRectangle(pos=(x, y), size=(side, side), radius=[r])
                Color(*T.SURFACE)
                RoundedRectangle(
                    pos=(x + bw, y + bw), size=(side - bw * 2, side - bw * 2),
                    radius=[max(0, r - bw)],
                )


class CheckCircle(ButtonBehavior, Widget):
    """Cadence round completion toggle (empty ring, mint fill with a tick)."""

    def __init__(self, checked=False, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(40), dp(40)))
        super().__init__(**kwargs)
        self.checked = checked
        self.bind(pos=self.redraw, size=self.redraw, state=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        d = dp(24)
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        x, y = cx - d / 2, cy - d / 2
        bw = dp(2)
        with self.canvas:
            if self.checked or self.state == "down":
                Color(*T.TEAL)
                Ellipse(pos=(x, y), size=(d, d))
                Color(*T.TEXT_ON_SUCCESS)
                draw_icon("check", cx, cy, d * 0.24)
            else:
                Color(*T.OUTLINE)
                Ellipse(pos=(x, y), size=(d, d))
                Color(*T.SURFACE)
                Ellipse(pos=(x + bw, y + bw), size=(d - bw * 2, d - bw * 2))
