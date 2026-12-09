import calendar
from datetime import date, timedelta

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.stacklayout import StackLayout
from kivy.uix.widget import Widget

from task_analytics import (
    PRIORITIES, category_progress, completion_date,
    date_bounds, in_range_tasks, period_label, period_progress,
    task_priority, trend_periods
)
from task_data import PRIORITY_COLORS, TASKS, display_category_name
import theme as T
from theme import apply_card, apply_solid_bg, category_theme, with_alpha
from time_off import is_day_off
from ui_components import (
    CloseablePopup as Popup,
    ResponsiveScrollView,
    StyledSpinner,
    VectorIconButton,
    headline_label,
    mono_label,
)


def label(text="", **kwargs):
    kwargs.setdefault("color", T.TEXT)
    kwargs.setdefault("font_size", dp(13.5))
    return Label(text=text, **kwargs)


def make_card(title, right=()):
    """A titled card. ``right``: widgets (Cadence chips) shown beside the title."""
    if T.IS_CADENCE:
        return _make_cadence_card(title, right)
    card = BoxLayout(
        orientation="vertical",
        spacing=dp(10),
        padding=(dp(16), dp(14), dp(16), dp(16)),
        size_hint_y=None,
    )
    card.bind(minimum_height=card.setter("height"))
    apply_card(card, bg=T.SURFACE, border=T.BORDER, radius=dp(18), border_width=dp(1))
    heading = label(
        text=title,
        bold=True,
        font_size=dp(16.5),
        size_hint_y=None,
        height=dp(24),
        halign="left",
        valign="middle",
    )
    heading.bind(size=heading.setter("text_size"))
    card.add_widget(heading)
    return card


def _make_cadence_card(title, right=()):
    card = BoxLayout(
        orientation="vertical",
        spacing=dp(12),
        padding=dp(16),
        size_hint_y=None,
    )
    card.bind(minimum_height=card.setter("height"))
    apply_card(card, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)
    if title or right:
        header = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        heading = label(
            text=title,
            font_name=T.FONT_DISPLAY,
            font_size=dp(16),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        heading.bind(size=heading.setter("text_size"))
        header.add_widget(heading)
        for widget in right:
            widget.pos_hint = {"center_y": 0.5}
            header.add_widget(widget)
        card.add_widget(header)
    return card


def chip_spinner(text, values, active=False):
    """Cadence filter chip (a compact dropdown pill)."""
    return StyledSpinner(text=text, values=values, chip=True, chip_active=active)


def chip_row(*chips):
    """Chips that wrap onto more lines when they do not fit."""
    row = StackLayout(
        orientation="lr-tb", spacing=dp(6), size_hint_y=None, height=dp(30)
    )
    row.bind(minimum_height=row.setter("height"))
    for chip in chips:
        chip.size_hint = (None, None)
        row.add_widget(chip)
    return row


def make_filter_row(spinner, caption):
    row = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(38),
        spacing=dp(8),
    )
    row.add_widget(Widget())
    cap = label(
        text=caption,
        color=T.TEXT_MUTED,
        font_size=dp(12.5),
        bold=True,
        size_hint_x=None,
        width=dp(52),
        halign="right",
        valign="middle",
    )
    cap.bind(size=cap.setter("text_size"))
    row.add_widget(cap)
    spinner.size_hint_x = None
    spinner.width = dp(138)
    row.add_widget(spinner)
    return row


class DonutChart(BoxLayout):
    """Sleek dark-track ring gauge with glowing mint progress arc."""

    def __init__(self, **kwargs):
        kwargs.setdefault("padding", dp(10))
        super().__init__(orientation="vertical", **kwargs)
        self.percent = None
        self.center_label = label(
            text="—",
            bold=True,
            halign="center",
            valign="bottom",
            font_size=dp(24),
        )
        self.center_label.bind(size=self.center_label.setter("text_size"))
        self.sub_label = label(
            text="done",
            color=T.TEXT_MUTED,
            halign="center",
            valign="top",
            font_size=dp(11),
            size_hint_y=None,
            height=dp(18),
        )
        self.sub_label.bind(size=self.sub_label.setter("text_size"))
        self.add_widget(Widget(size_hint_y=0.22))
        self.add_widget(self.center_label)
        self.add_widget(self.sub_label)
        self.add_widget(Widget(size_hint_y=0.22))
        self.bind(pos=self.redraw, size=self.redraw)

    def set_percent(self, percent):
        self.percent = percent
        if percent is None:
            self.center_label.text = "—"
            self.center_label.font_size = dp(22)
            self.sub_label.text = "no tasks"
        else:
            self.center_label.text = f"{percent:.0f}%"
            self.center_label.font_size = dp(24)
            self.sub_label.text = "completed"
        if T.IS_CADENCE:
            # Stitch: just the number in the ring
            self.center_label.font_size = dp(20)
            self.center_label.valign = "middle"
            self.center_label.font_name = T.FONT_DISPLAY
            self.sub_label.text = ""
        self.redraw()

    def redraw(self, *_):
        self.canvas.before.clear()
        if self.width <= 0 or self.height <= 0:
            return
        radius = max(dp(20), min(self.width, self.height) * 0.40)
        ring_w = dp(10.5)
        if T.IS_CADENCE:
            ring_w = dp(9)
            radius = max(dp(20), min(self.width, self.height) / 2 - ring_w)
            with self.canvas.before:
                Color(*T.SURFACE_RAISED)
                Line(circle=(self.center_x, self.center_y, radius), width=ring_w)
                if self.percent:
                    Color(*T.TEAL)
                    Line(
                        circle=(self.center_x, self.center_y, radius, 0,
                                min(360, 360 * self.percent / 100)),
                        width=ring_w, cap="round",
                    )
            return
        with self.canvas.before:
            Color(*T.SURFACE_RAISED)
            Line(
                circle=(self.center_x, self.center_y, radius, 0, 360),
                width=ring_w,
                cap="round",
            )
            if self.percent is not None and self.percent > 0:
                Color(*with_alpha(T.TEAL, 0.22))
                Line(
                    circle=(
                        self.center_x,
                        self.center_y,
                        radius,
                        0,
                        min(360, 360 * self.percent / 100),
                    ),
                    width=ring_w + dp(4),
                    cap="round",
                )
                Color(*T.TEAL)
                Line(
                    circle=(
                        self.center_x,
                        self.center_y,
                        radius,
                        0,
                        min(360, 360 * self.percent / 100),
                    ),
                    width=ring_w,
                    cap="round",
                )


class HorizontalProgress(Widget):
    """Sleek rounded pill progress bar on a dark track."""

    def __init__(self, percent, color, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(6) if T.IS_CADENCE else dp(8))
        super().__init__(**kwargs)
        self.percent = percent
        self.fill_color = color
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        r = self.height / 2
        with self.canvas:
            Color(*T.SURFACE_RAISED)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            if self.percent is not None and self.percent > 0:
                fill_w = max(self.height, self.width * min(100, self.percent) / 100)
                Color(*self.fill_color)
                RoundedRectangle(
                    pos=self.pos,
                    size=(min(self.width, fill_w), self.height),
                    radius=[r],
                )


class StackedBar(ButtonBehavior, Widget):
    def __init__(self, data, mode, maximum, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.mode = mode
        self.maximum = max(1, maximum)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        bar_w = max(dp(10), min(dp(24), self.width * 0.62))
        bar_x = self.center_x - bar_w / 2
        r = min(dp(5), bar_w / 2)
        total = len(self.data["planned"])
        with self.canvas:
            Color(*with_alpha(T.SURFACE_RAISED, 0.55))
            RoundedRectangle(pos=(bar_x, self.y), size=(bar_w, self.height), radius=[r])
            if not total:
                return
            scale = 100 if self.mode == "Percentage" else self.maximum
            planned_height = (
                self.height if self.mode == "Percentage"
                else self.height * min(total, scale) / scale
            )
            Color(*T.SURFACE_RAISED)
            RoundedRectangle(
                pos=(bar_x, self.y), size=(bar_w, planned_height), radius=[r]
            )
            done = self.data["completed"]
            bottom = self.y
            for priority in PRIORITIES:
                count = sum(
                    1 for _, task in done if task_priority(task) == priority
                )
                if self.mode == "Percentage":
                    segment_height = self.height * count / total
                else:
                    segment_height = self.height * count / scale
                if segment_height > 0:
                    Color(*PRIORITY_COLORS[priority])
                    RoundedRectangle(
                        pos=(bar_x, bottom),
                        size=(bar_w, segment_height),
                        radius=[min(dp(3), segment_height / 2)],
                    )
                    bottom += segment_height


class HeatDayTile(ButtonBehavior, Label):
    """Rounded heatmap day cell with automatic contrast and selection ring."""

    def __init__(self, text, bg_color, is_selected=False, is_future=False, **kwargs):
        luminance = bg_color[0] * 0.299 + bg_color[1] * 0.587 + bg_color[2] * 0.114
        fg = T.TEXT_MUTED if is_future else (T.TEXT_DARK if luminance > 0.52 else T.TEXT)
        super().__init__(
            text=text,
            font_size=dp(11.5),
            color=fg,
            bold=is_selected,
            halign="center",
            valign="middle",
            disabled=is_future,
            **kwargs,
        )
        self._bg_color = bg_color
        self._is_selected = is_selected
        with self.canvas.before:
            Color(*(T.ACCENT_LIGHT if is_selected else (0, 0, 0, 0)))
            self._ring_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(7)])
            Color(*bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(7)])
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        bw = dp(1.5)
        self._ring_rect.pos = self.pos
        self._ring_rect.size = self.size
        self.text_size = self.size
        if self._is_selected and self.width > bw * 2 and self.height > bw * 2:
            self._rect.pos = (self.x + bw, self.y + bw)
            self._rect.size = (self.width - bw * 2, self.height - bw * 2)
            self._rect.radius = [dp(5.5)]
        else:
            self._rect.pos = self.pos
            self._rect.size = self.size
            self._rect.radius = [dp(7)]


class ProgressTrackerScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=(dp(16), dp(14), dp(16), dp(10)),
            spacing=dp(12),
            **kwargs,
        )
        self.month = date.today().replace(day=1)
        self.selected_heat_date = date.today()
        self.category_filter = None
        self.priority_filter = None
        apply_solid_bg(self, T.BG)
        if T.IS_CADENCE:
            self.padding = (dp(20), dp(20), dp(20), dp(10))
            header = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            header.add_widget(headline_label("Progress tracker", dp(28)))
            self.overview_filter = chip_spinner(
                getattr(self, "overview_period", "Today"),
                ("Today", "This week", "This month"),
            )
            self.overview_filter.pos_hint = {"center_y": 0.5}
            self.overview_filter.bind(text=self._change_overview_period)
            header.add_widget(self.overview_filter)
            self.add_widget(header)
            self._add_scroll()
            return

        header = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(54),
            spacing=dp(2),
        )
        title = label(
            text="Progress Tracker",
            font_size=dp(26),
            bold=True,
            size_hint_y=None,
            height=dp(34),
            halign="left",
            valign="middle",
        )
        title.bind(size=title.setter("text_size"))
        sub = label(
            text="Track completion rate and daily momentum",
            color=T.TEXT_SECONDARY,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(18),
            halign="left",
            valign="middle",
        )
        sub.bind(size=sub.setter("text_size"))
        header.add_widget(title)
        header.add_widget(sub)
        self.add_widget(header)
        self._add_scroll()

    def _add_scroll(self):
        self.scroll = ResponsiveScrollView(do_scroll_x=False)
        self.content = BoxLayout(
            orientation="vertical", spacing=dp(16) if T.IS_CADENCE else dp(12),
            size_hint_y=None, padding=(0, 0, 0, dp(8)),
        )
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        self.add_widget(self.scroll)
        self.refresh()

    def refresh(self, *_):
        if not hasattr(self, "content"):
            return
        self.content.clear_widgets()
        if T.IS_CADENCE:
            self._build_overview_cadence()
        else:
            self._build_overview()
        self._build_categories()
        self._build_trends()
        self._build_heatmap()

    def _build_overview(self):
        card = make_card("Overall progress")
        body = BoxLayout(size_hint_y=None, height=dp(132), spacing=dp(14))
        self.overview_donut = DonutChart(size_hint_x=0.44)
        body.add_widget(self.overview_donut)
        self.overview_stats = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=(0, dp(8), 0, dp(8)),
        )
        body.add_widget(self.overview_stats)
        card.add_widget(body)
        self.overview_filter = StyledSpinner(
            text=getattr(self, "overview_period", "Today"),
            values=("Today", "This week", "This month"),
            font_size=dp(13),
        )
        self.overview_filter.bind(text=self._change_overview_period)
        card.add_widget(make_filter_row(self.overview_filter, "Period"))
        self.content.add_widget(card)
        self._update_overview()

    def _build_overview_cadence(self):
        card = make_card("")
        body = BoxLayout(size_hint_y=None, height=dp(96), spacing=dp(20))
        self.overview_donut = DonutChart(size_hint_x=None, width=dp(96), padding=0)
        body.add_widget(self.overview_donut)
        right = BoxLayout(orientation="vertical", spacing=dp(2))
        right.add_widget(label(
            text="Overall progress", font_name=T.FONT_DISPLAY, font_size=dp(16),
            size_hint_y=None, height=dp(24), halign="left", valign="middle",
            text_size=(dp(200), dp(24)),
        ))
        self.overview_stats = BoxLayout(orientation="vertical", spacing=0)
        right.add_widget(self.overview_stats)
        body.add_widget(right)
        card.add_widget(body)
        self.content.add_widget(card)
        self._update_overview()

    def _change_overview_period(self, _spinner, value):
        self.overview_period = value
        self._update_overview()

    def _update_overview(self):
        if not hasattr(self, "overview_stats"):
            return
        start, end = date_bounds(getattr(self, "overview_period", "Today"))
        end = min(end, date.today())
        stats = period_progress(start, end)
        self.overview_donut.set_percent(stats["percent"])
        self.overview_stats.clear_widgets()
        if stats["percent"] is None:
            empty = label(
                text="No tasks planned for this period.",
                color=T.TEXT_MUTED,
                font_size=dp(13),
                halign="left",
                valign="middle",
            )
            empty.bind(size=empty.setter("text_size"))
            self.overview_stats.add_widget(empty)
            return

        rows = [
            ("Completed", f"{len(stats['completed'])}/{len(stats['planned'])}"),
            (
                "Important done" if T.IS_CADENCE else "Important",
                f"{len(stats['completed_important'])}/{len(stats['important'])}",
            ),
            ("Remaining", str(stats["remaining"])),
        ]
        if stats["additional"]:
            rows.append(("Extra done", str(len(stats["additional"]))))

        if T.IS_CADENCE:
            for key_text, val_text in rows:
                row = BoxLayout(orientation="horizontal", spacing=dp(6))
                k = label(
                    text=key_text, color=T.TEXT_SECONDARY, font_size=dp(14),
                    halign="left", valign="middle",
                )
                k.bind(size=k.setter("text_size"))
                row.add_widget(k)
                row.add_widget(mono_label(
                    val_text, dp(12), color=T.TEXT, halign="right",
                    size_hint_x=None, width=dp(52),
                ))
                self.overview_stats.add_widget(row)
            return
        for key_text, val_text in rows:
            row = BoxLayout(orientation="horizontal", spacing=dp(6))
            k = label(
                text=key_text,
                color=T.TEXT_SECONDARY,
                font_size=dp(13),
                halign="left",
                valign="middle",
            )
            k.bind(size=k.setter("text_size"))
            v = label(
                text=val_text,
                color=T.TEXT,
                bold=True,
                font_size=dp(14),
                size_hint_x=None,
                width=dp(52),
                halign="right",
                valign="middle",
            )
            v.bind(size=v.setter("text_size"))
            row.add_widget(k)
            row.add_widget(v)
            self.overview_stats.add_widget(row)

    def _build_categories(self):
        if T.IS_CADENCE:
            self.category_filter_widget = chip_spinner(
                getattr(self, "category_period", "Today"),
                ("Today", "This week", "This month"),
            )
            self.category_filter_widget.bind(text=self._change_category_period)
            card = make_card("Progress by category", [self.category_filter_widget])
            self.category_rows = BoxLayout(
                orientation="vertical", spacing=dp(14), size_hint_y=None
            )
            self.category_rows.bind(minimum_height=self.category_rows.setter("height"))
            card.add_widget(self.category_rows)
            self.content.add_widget(card)
            self._update_categories()
            return
        card = make_card("Progress by category")
        self.category_rows = BoxLayout(
            orientation="vertical", spacing=dp(12), size_hint_y=None
        )
        self.category_rows.bind(
            minimum_height=self.category_rows.setter("height")
        )
        card.add_widget(self.category_rows)
        self.category_filter_widget = StyledSpinner(
            text=getattr(self, "category_period", "Today"),
            values=("Today", "This week", "This month"),
            font_size=dp(13),
        )
        self.category_filter_widget.bind(text=self._change_category_period)
        card.add_widget(make_filter_row(self.category_filter_widget, "Period"))
        self.content.add_widget(card)
        self._update_categories()

    def _change_category_period(self, _spinner, value):
        self.category_period = value
        self._update_categories()

    def _update_categories(self):
        if not hasattr(self, "category_rows"):
            return
        start, end = date_bounds(getattr(self, "category_period", "Today"))
        end = min(end, date.today())
        self.category_rows.clear_widgets()
        for category in TASKS:
            data = category_progress(start, end, category)
            _, accent = category_theme(category)
            row = BoxLayout(
                orientation="vertical",
                spacing=dp(8) if T.IS_CADENCE else dp(6),
                size_hint_y=None,
                height=dp(32) if T.IS_CADENCE else dp(34),
            )
            top = BoxLayout(size_hint_y=None, height=dp(18), spacing=dp(8))
            name_lbl = label(
                text=display_category_name(category),
                color=T.TEXT,
                font_size=dp(14) if T.IS_CADENCE else dp(13),
                bold=not T.IS_CADENCE,
                halign="left",
                valign="middle",
            )
            name_lbl.bind(size=name_lbl.setter("text_size"))
            status_text = (
                "No tasks"
                if data["percent"] is None
                else (
                    f"{data['completed']}/{data['total']} · {data['percent']:.0f}%"
                    if T.IS_CADENCE
                    else f"{data['completed']}/{data['total']}  ·  {data['percent']:.0f}%"
                )
            )
            val_lbl = label(
                text=status_text,
                color=T.TEXT_SECONDARY,
                font_size=dp(12),
                size_hint_x=None,
                width=dp(90),
                halign="right",
                valign="middle",
                **({"font_name": T.FONT_MONO} if T.IS_CADENCE else {}),
            )
            val_lbl.bind(size=val_lbl.setter("text_size"))
            top.add_widget(name_lbl)
            top.add_widget(val_lbl)
            row.add_widget(top)
            row.add_widget(HorizontalProgress(data["percent"], accent))
            self.category_rows.add_widget(row)

    def _build_trends(self):
        if T.IS_CADENCE:
            self.trend_mode = chip_spinner(
                getattr(self, "trend_display_mode", "Percentage"),
                ("Percentage", "Task count"),
            )
            self.trend_period_filter = chip_spinner(
                getattr(self, "trend_period", "Weekly"), ("Daily", "Weekly", "Monthly")
            )
            self.trend_mode.bind(text=self._change_trend_mode)
            self.trend_period_filter.bind(text=self._change_trend_period)
            card = make_card(
                "Completion trends", [self.trend_mode, self.trend_period_filter]
            )
        else:
            card = make_card("Completion trends by priority")
            mode_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
            self.trend_mode = StyledSpinner(
                text=getattr(self, "trend_display_mode", "Percentage"),
                values=("Percentage", "Task count"),
                font_size=dp(12.5),
            )
            self.trend_mode.bind(text=self._change_trend_mode)
            self.trend_period_filter = StyledSpinner(
                text=getattr(self, "trend_period", "Weekly"),
                values=("Daily", "Weekly", "Monthly"),
                font_size=dp(12.5),
            )
            self.trend_period_filter.bind(text=self._change_trend_period)
            mode_row.add_widget(self.trend_mode)
            mode_row.add_widget(self.trend_period_filter)
            card.add_widget(mode_row)

        chart_row = BoxLayout(size_hint_y=None, height=dp(186), spacing=dp(4))
        self.trend_axis = BoxLayout(
            orientation="vertical",
            size_hint_x=None,
            width=dp(32),
            padding=(0, 0, 0, dp(34)),
        )
        chart_row.add_widget(self.trend_axis)
        self.trend_chart = GridLayout(rows=1, spacing=dp(4))
        chart_row.add_widget(self.trend_chart)
        card.add_widget(chart_row)

        self.trend_legend = GridLayout(
            cols=2, spacing=(dp(8), dp(4)), size_hint_y=None, height=dp(44)
        )
        card.add_widget(self.trend_legend)
        self.content.add_widget(card)
        self._update_trends()

    def _change_trend_mode(self, _spinner, value):
        self.trend_display_mode = value
        self._update_trends()

    def _change_trend_period(self, _spinner, value):
        self.trend_period = value
        self._update_trends()

    def _update_trends(self):
        if not hasattr(self, "trend_chart"):
            return
        mode = getattr(self, "trend_display_mode", "Percentage")
        period_mode = getattr(self, "trend_period", "Weekly")
        today = date.today()
        periods = [
            (start, min(end, today))
            for start, end in trend_periods(period_mode)
            if start <= today
        ]
        rows = [
            {
                "start": start,
                "end": end,
                "planned": in_range_tasks(start, end),
            }
            for start, end in periods
        ]
        for row in rows:
            row["completed"] = [
                item for item in row["planned"] if item[1].get("completed")
            ]
        maximum = max((len(row["planned"]) for row in rows), default=1)
        axis_values = (
            ("100%", "50%", "0%")
            if mode == "Percentage"
            else (str(maximum), str(maximum // 2), "0")
        )
        self.trend_axis.clear_widgets()
        for value in axis_values:
            self.trend_axis.add_widget(
                label(text=value, font_size=dp(10), color=T.TEXT_MUTED)
            )
        self.trend_chart.clear_widgets()
        for row in rows:
            column = BoxLayout(orientation="vertical", spacing=dp(3))
            bar = StackedBar(row, mode, maximum, size_hint_y=1)
            bar.bind(on_release=lambda _button, data=row: self._show_trend_detail(data))
            column.add_widget(bar)
            count_text = (
                f"{len(row['completed'])}/{len(row['planned'])}"
                if row["planned"] else "—"
            )
            column.add_widget(
                label(
                    text=count_text,
                    font_size=dp(9.5),
                    color=T.TEXT_SECONDARY,
                    size_hint_y=None,
                    height=dp(15),
                )
            )
            column.add_widget(
                label(
                    text=period_label(row["start"], row["end"], period_mode),
                    font_size=dp(9.5),
                    color=T.TEXT_MUTED,
                    size_hint_y=None,
                    height=dp(16),
                )
            )
            self.trend_chart.add_widget(column)
        self.trend_legend.clear_widgets()
        for priority in PRIORITIES:
            item = BoxLayout(spacing=dp(6))
            dot = Widget(
                size_hint=(None, None),
                size=(dp(8), dp(8)),
                pos_hint={"center_y": 0.5},
            )
            with dot.canvas:
                Color(*PRIORITY_COLORS[priority])
                dot._c = Ellipse(pos=dot.pos, size=dot.size)
            dot.bind(pos=lambda w, v: setattr(w._c, "pos", v))
            item.add_widget(dot)
            lbl = label(
                text=priority,
                font_size=dp(10),
                color=T.TEXT_SECONDARY,
                halign="left",
                valign="middle",
                shorten=True,
                shorten_from="right",
            )
            lbl.bind(size=lbl.setter("text_size"))
            item.add_widget(lbl)
            self.trend_legend.add_widget(item)

    def _show_trend_detail(self, data):
        planned = data["planned"]
        completed_items = data["completed"]
        counts = {
            priority: sum(
                task_priority(task) == priority for _, task in completed_items
            )
            for priority in PRIORITIES
        }
        additional = sum(
            task.get("completed")
            and not task.get("original_due_date")
            and completion_date(task)
            and data["start"] <= completion_date(task) <= data["end"]
            for _, task in all_task_pairs()
        )
        percent = 100 * len(completed_items) / len(planned) if planned else 0
        details = [
            data["start"].strftime("%d %b %Y")
            if data["start"] == data["end"]
            else f"{data['start']:%d %b} – {data['end']:%d %b %Y}",
            f"Planned: {len(planned)}",
            f"Completed: {len(completed_items)}",
            f"Completion: {percent:.0f}%" if planned else "No data",
        ]
        details.extend(f"{priority}: {counts[priority]}" for priority in PRIORITIES)
        details.append(f"Additional unplanned completed: {additional}")
        self._show_popup("Period details", "\n".join(details))

    def _build_heatmap(self):
        if T.IS_CADENCE:
            self.heat_mode = chip_spinner(
                getattr(self, "heat_display_mode", "Completion rate"),
                ("Completion rate", "Tasks completed"),
            )
            self.heat_mode.bind(text=self._change_heat_mode)
            card = make_card("Activity calendar", [self.heat_mode])
        else:
            card = make_card("Activity calendar")
        month_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        previous = VectorIconButton(
            icon="left",
            size=(dp(36), dp(36)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        self.heat_next_btn = VectorIconButton(
            icon="right",
            size=(dp(36), dp(36)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        self.heat_next_btn.disabled = self.month >= date.today().replace(day=1)
        self.heat_month_label = label(
            text=self.month.strftime("%B %Y"),
            bold=True,
            font_size=dp(15.5),
            halign="center",
            valign="middle",
        )
        self.heat_month_label.bind(size=self.heat_month_label.setter("text_size"))
        previous.bind(on_release=lambda *_: self._change_heat_month(-1))
        self.heat_next_btn.bind(on_release=lambda *_: self._change_heat_month(1))
        month_row.add_widget(previous)
        month_row.add_widget(self.heat_month_label)
        month_row.add_widget(self.heat_next_btn)
        card.add_widget(month_row)

        if not T.IS_CADENCE:
            self._add_heat_mode_row(card)
        self._finish_heatmap(card)

    def _add_heat_mode_row(self, card):
        control_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        disp_lbl = label(
            text="Display",
            color=T.TEXT_MUTED,
            font_size=dp(12.5),
            bold=True,
            size_hint_x=None,
            width=dp(58),
            halign="left",
            valign="middle",
        )
        disp_lbl.bind(size=disp_lbl.setter("text_size"))
        self.heat_mode = StyledSpinner(
            text=getattr(self, "heat_display_mode", "Completion rate"),
            values=("Completion rate", "Tasks completed"),
            font_size=dp(13),
        )
        self.heat_mode.bind(text=self._change_heat_mode)
        control_row.add_widget(disp_lbl)
        control_row.add_widget(self.heat_mode)
        card.add_widget(control_row)

    def _finish_heatmap(self, card):
        self.heat_grid = GridLayout(
            cols=7, spacing=dp(4), size_hint_y=None, height=dp(224)
        )
        card.add_widget(self.heat_grid)

        self.heat_legend = BoxLayout(
            size_hint_y=None, height=dp(24), spacing=dp(4)
        )
        card.add_widget(self.heat_legend)

        self.heat_detail = BoxLayout(
            orientation="vertical",
            spacing=dp(4),
            padding=(dp(12), dp(10)),
            size_hint_y=None,
            height=dp(96),
        )
        apply_card(
            self.heat_detail,
            bg=T.SURFACE_LOW if T.IS_CADENCE else T.SURFACE_ELEVATED,
            border=T.BORDER,
            radius=dp(16) if T.IS_CADENCE else dp(12),
        )
        card.add_widget(self.heat_detail)
        self.content.add_widget(card)
        self._update_heatmap()

    def _change_heat_month(self, amount):
        month_index = self.month.year * 12 + self.month.month - 1 + amount
        year, month = divmod(month_index, 12)
        self.month = date(year, month + 1, 1)
        if self.month > date.today().replace(day=1):
            self.month = date.today().replace(day=1)
        self.heat_next_btn.disabled = self.month >= date.today().replace(day=1)
        last_day = calendar.monthrange(self.month.year, self.month.month)[1]
        self.selected_heat_date = min(
            self.month.replace(day=1) + timedelta(days=last_day - 1),
            date.today(),
        )
        self._update_heatmap()

    def _change_heat_mode(self, _spinner, value):
        self.heat_display_mode = value
        self._update_heatmap()

    def _update_heatmap(self):
        if not hasattr(self, "heat_grid"):
            return
        self.heat_month_label.text = self.month.strftime("%B %Y")
        self.heat_legend.clear_widgets()
        legend_labels = (
            ("0", "1", "2", "3", "4+")
            if getattr(self, "heat_display_mode", "Completion rate")
            == "Tasks completed"
            else ("0%", "1–25%", "26–50%", "51–75%", "76%+")
        )
        for color, legend_text in zip(T.HEAT_COLORS, legend_labels):
            item = BoxLayout(spacing=dp(3))
            dot = Widget(
                size_hint=(None, None),
                size=(dp(9), dp(9)),
                pos_hint={"center_y": 0.5},
            )
            with dot.canvas:
                Color(*color)
                dot._r = RoundedRectangle(pos=dot.pos, size=dot.size, radius=[dp(2.5)])
            dot.bind(pos=lambda w, v: setattr(w._r, "pos", v))
            item.add_widget(dot)
            item.add_widget(label(text=legend_text, font_size=dp(9), color=T.TEXT_MUTED))
            self.heat_legend.add_widget(item)

        self.heat_grid.clear_widgets()
        for day_name in ("M", "T", "W", "T", "F", "S", "S"):
            self.heat_grid.add_widget(
                label(text=day_name, color=T.TEXT_MUTED, font_size=dp(10.5), bold=True)
            )
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            self.month.year, self.month.month
        )
        while len(weeks) < 6:
            weeks.append([0] * 7)
        today = date.today()
        for week in weeks:
            for day_number in week:
                if not day_number:
                    self.heat_grid.add_widget(Widget())
                    continue
                selected = date(self.month.year, self.month.month, day_number)
                is_future = selected > today
                bg_col = (
                    with_alpha(T.SURFACE_RAISED, 0.25)
                    if is_future
                    else self._heat_color(selected)
                )
                tile = HeatDayTile(
                    text=str(day_number),
                    bg_color=bg_col,
                    is_selected=(selected == self.selected_heat_date),
                    is_future=is_future,
                )
                if not is_future:
                    tile.bind(
                        on_release=lambda _button, chosen=selected:
                        self._select_heat_date(chosen)
                    )
                self.heat_grid.add_widget(tile)
        self._show_heat_date(self.selected_heat_date)

    def _heat_color(self, selected):
        start, end = selected, selected
        stats = period_progress(start, end)
        if getattr(self, "heat_display_mode", "Completion rate") == "Tasks completed":
            count = sum(
                1 for _, task in all_task_pairs()
                if (
                    task.get("completed")
                    and completion_date(task) == selected
                    and not is_day_off(selected)
                )
            )
            return T.HEAT_COLORS[min(count, 4)]
        if stats["percent"] is None:
            return with_alpha(T.SURFACE_RAISED, 0.55)
        percent = stats["percent"]
        index = (
            0 if percent == 0 else
            1 if percent <= 25 else
            2 if percent <= 50 else
            3 if percent <= 75 else 4
        )
        return T.HEAT_COLORS[index]

    def _select_heat_date(self, selected):
        self.selected_heat_date = selected
        self._update_heatmap()

    def _show_heat_date(self, selected):
        self.heat_detail.clear_widgets()
        if selected > date.today():
            return
        if is_day_off(selected):
            lbl = label(
                text=f"{selected:%A, %d %B}: Registered day off — excluded from statistics",
                font_size=dp(12),
                color=T.TEXT_SECONDARY,
                halign="left",
                valign="middle",
            )
            lbl.bind(size=lbl.setter("text_size"))
            self.heat_detail.add_widget(lbl)
            return
        tasks = in_range_tasks(selected, selected)
        done = [(category, task) for category, task in tasks if task.get("completed")]
        remaining = [(category, task) for category, task in tasks if not task.get("completed")]
        percent = 100 * len(done) / len(tasks) if tasks else None
        summary = (
            f"{selected:%A, %d %B}  ·  {len(done)}/{len(tasks)} ({percent:.0f}%)"
            if percent is not None
            else f"{selected:%A, %d %B}  ·  No tasks planned"
        )
        sum_lbl = label(
            text=summary,
            bold=True,
            font_size=dp(12.5),
            size_hint_y=None,
            height=dp(20),
            halign="left",
            valign="middle",
        )
        sum_lbl.bind(size=sum_lbl.setter("text_size"))
        self.heat_detail.add_widget(sum_lbl)
        for prefix, items in (("Completed: ", done), ("Remaining: ", remaining)):
            line = label(
                text=prefix + (", ".join(task.get("name", "Task") for _, task in items) or "None"),
                font_size=dp(11.5),
                color=T.TEXT_SECONDARY,
                halign="left",
                valign="middle",
                shorten=True,
                shorten_from="right",
            )
            line.bind(size=line.setter("text_size"))
            self.heat_detail.add_widget(line)

    def _show_popup(self, title, text):
        content = BoxLayout(padding=(dp(16), dp(8), dp(16), dp(14)))
        body = label(text=text, color=T.TEXT_SECONDARY, font_size=dp(14), halign="left", valign="top")
        body.bind(size=body.setter("text_size"))
        content.add_widget(body)
        popup = Popup(title=title, content=content, size_hint=(0.88, 0.56))
        popup.open()


def all_task_pairs():
    return [
        (category, task)
        for category, tasks in TASKS.items()
        for task in tasks
        if not task.get("cancelled")
    ]
