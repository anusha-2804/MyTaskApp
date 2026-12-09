import calendar
from datetime import date, timedelta

from kivy.clock import Clock
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner
from kivy.uix.widget import Widget

from task_analytics import (
    CATEGORY_COLORS, PRIORITIES, category_progress, completion_date,
    date_bounds, in_range_tasks, period_label, period_progress,
    task_priority, trend_periods
)
from task_data import PRIORITY_COLORS, TASKS, display_category_name
from time_off import (
    entries as day_off_entries, is_day_off, remove_day_off
)
from ui_components import CloseablePopup as Popup, ResponsiveScrollView


BG = (0.09, 0.05, 0.15, 1)
SURFACE = (0.16, 0.10, 0.24, 1)
TEXT = (0.95, 0.92, 1, 1)
MUTED = (0.72, 0.66, 0.79, 1)
TURQUOISE = (0.26, 0.78, 0.76, 1)
REMAINING = (0.76, 0.77, 0.81, 1)
NEUTRAL = (0.34, 0.29, 0.40, 1)
HEAT_COLORS = (
    (0.86, 0.96, 0.94, 1),
    (0.66, 0.92, 0.87, 1),
    (0.35, 0.79, 0.73, 1),
    (0.16, 0.61, 0.58, 1),
    (0.06, 0.38, 0.40, 1),
)


def label(text="", **kwargs):
    kwargs.setdefault("color", TEXT)
    kwargs.setdefault("font_size", dp(14))
    return Label(text=text, **kwargs)


def make_card(title):
    card = BoxLayout(
        orientation="vertical", spacing=dp(8), padding=dp(12),
        size_hint_y=None
    )
    card.bind(minimum_height=card.setter("height"))
    with card.canvas.before:
        Color(*SURFACE)
        card.rect = Rectangle(pos=card.pos, size=card.size)
    card.bind(
        pos=lambda widget, value: setattr(widget.rect, "pos", value),
        size=lambda widget, value: setattr(widget.rect, "size", value)
    )
    card.add_widget(label(
        text=title, bold=True, font_size=dp(17),
        size_hint_y=None, height=dp(26)
    ))
    return card


def make_filter_row(spinner, caption):
    row = BoxLayout(
        orientation="horizontal", size_hint_y=None,
        height=dp(38), spacing=dp(6)
    )
    row.add_widget(Widget())
    row.add_widget(label(text=caption, color=MUTED, size_hint_x=None, width=dp(48)))
    spinner.size_hint_x = None
    spinner.width = dp(130)
    spinner.background_normal = ""
    spinner.background_down = ""
    spinner.background_color = (0.28, 0.20, 0.38, 1)
    spinner.color = TEXT
    spinner.font_size = dp(13)
    row.add_widget(spinner)
    return row


class DonutChart(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.percent = None
        self.center_label = label(
            text="No tasks planned", bold=True, halign="center",
            valign="middle", font_size=dp(13)
        )
        self.center_label.bind(size=self.center_label.setter("text_size"))
        self.add_widget(self.center_label)
        self.bind(pos=self.redraw, size=self.redraw)

    def set_percent(self, percent):
        self.percent = percent
        self.center_label.text = (
            "No tasks\nplanned" if percent is None else f"{percent:.0f}%"
        )
        self.redraw()

    def redraw(self, *_):
        self.canvas.before.clear()
        if self.width <= 0 or self.height <= 0:
            return
        radius = max(dp(18), min(self.width, self.height) * 0.39)
        with self.canvas.before:
            Color(*REMAINING)
            Line(circle=(self.center_x, self.center_y, radius, 0, 360),
                 width=dp(14), cap="round")
            if self.percent is not None and self.percent > 0:
                Color(*TURQUOISE)
                Line(circle=(
                    self.center_x, self.center_y, radius, 0,
                    min(360, 360 * self.percent / 100)
                ), width=dp(14), cap="round")


class HorizontalProgress(BoxLayout):
    def __init__(self, percent, color, **kwargs):
        super().__init__(size_hint_y=None, height=dp(9), **kwargs)
        self.percent = percent
        self.fill_color = color
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*REMAINING)
            Rectangle(pos=self.pos, size=self.size)
            if self.percent is not None and self.percent > 0:
                Color(*self.fill_color)
                Rectangle(
                    pos=self.pos,
                    size=(self.width * min(100, self.percent) / 100,
                          self.height)
                )


class StackedBar(Button):
    def __init__(self, data, mode, maximum, **kwargs):
        super().__init__(
            text="", background_normal="", background_down="",
            background_color=(0, 0, 0, 0), **kwargs
        )
        self.data = data
        self.mode = mode
        self.maximum = max(1, maximum)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        total = len(self.data["planned"])
        if not total:
            with self.canvas:
                Color(*NEUTRAL)
                Rectangle(pos=self.pos, size=(self.width, dp(2)))
            return
        scale = 100 if self.mode == "Percentage" else self.maximum
        usable_height = self.height
        planned_height = (
            usable_height if self.mode == "Percentage"
            else usable_height * min(total, scale) / scale
        )
        with self.canvas:
            Color(*SURFACE)
            Rectangle(pos=self.pos, size=(self.width, usable_height))
            Color(*NEUTRAL)
            Rectangle(pos=self.pos, size=(self.width, planned_height))
            done = self.data["completed"]
            bottom = self.y
            for priority in PRIORITIES:
                count = sum(
                    1 for _, task in done
                    if task_priority(task) == priority
                )
                if self.mode == "Percentage":
                    segment_height = usable_height * count / total
                else:
                    segment_height = usable_height * count / scale
                if segment_height > 0:
                    Color(*PRIORITY_COLORS[priority])
                    Rectangle(
                        pos=(self.x, bottom),
                        size=(self.width, segment_height)
                    )
                    bottom += segment_height


class ProgressTrackerScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical", padding=(dp(14), dp(8)),
            spacing=dp(8), **kwargs
        )
        self.month = date.today().replace(day=1)
        self.selected_heat_date = date.today()
        self.category_filter = None
        self.priority_filter = None
        with self.canvas.before:
            Color(*BG)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda widget, value: setattr(widget.bg_rect, "pos", value),
            size=lambda widget, value: setattr(widget.bg_rect, "size", value)
        )
        self.add_widget(label(
            text="Progress Tracker", font_size=dp(25), bold=True,
            size_hint_y=None, height=dp(42), halign="center"
        ))
        self.scroll = ResponsiveScrollView(do_scroll_x=False)
        self.content = BoxLayout(
            orientation="vertical", spacing=dp(10), size_hint_y=None
        )
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        self.add_widget(self.scroll)
        self.refresh()

    def refresh(self, *_):
        if not hasattr(self, "content"):
            return
        self.content.clear_widgets()
        self._build_overview()
        self._build_categories()
        self._build_trends()
        self._build_heatmap()

    def _build_overview(self):
        card = make_card("Overall progress")
        body = BoxLayout(
            size_hint_y=None, height=dp(138), spacing=dp(8)
        )
        self.overview_donut = DonutChart(size_hint_x=0.43)
        body.add_widget(self.overview_donut)
        self.overview_stats = BoxLayout(
            orientation="vertical", spacing=dp(3)
        )
        body.add_widget(self.overview_stats)
        card.add_widget(body)
        self.overview_filter = Spinner(
            text=getattr(self, "overview_period", "Today"),
            values=("Today", "This week", "This month")
        )
        self.overview_filter.bind(text=self._change_overview_period)
        card.add_widget(make_filter_row(self.overview_filter, "Period"))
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
            lines = ["No tasks planned"]
        else:
            lines = [
                f"Completed: {len(stats['completed'])}/{len(stats['planned'])}",
                f"Important completed: {len(stats['completed_important'])}/"
                f"{len(stats['important'])}",
                f"Remaining: {stats['remaining']}",
            ]
            if stats["additional"]:
                lines.append(f"Extra completed: {len(stats['additional'])}")
        for line_text in lines:
            self.overview_stats.add_widget(label(
                text=line_text, font_size=dp(13), halign="left"
            ))

    def _build_categories(self):
        card = make_card("Progress by category")
        self.category_rows = BoxLayout(
            orientation="vertical", spacing=dp(8), size_hint_y=None
        )
        self.category_rows.bind(
            minimum_height=self.category_rows.setter("height")
        )
        card.add_widget(self.category_rows)
        self.category_filter_widget = Spinner(
            text=getattr(self, "category_period", "Today"),
            values=("Today", "This week", "This month")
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
            row = BoxLayout(
                orientation="vertical", spacing=dp(4),
                size_hint_y=None, height=dp(49)
            )
            status = (
                "No tasks planned"
                if data["percent"] is None else
                f"{data['completed']}/{data['total']} — "
                f"{data['percent']:.0f}%"
            )
            row.add_widget(label(
                text=f"{display_category_name(category)}: {status}",
                font_size=dp(12),
                size_hint_y=None, height=dp(20), halign="left"
            ))
            row.add_widget(HorizontalProgress(
                data["percent"], CATEGORY_COLORS.get(category, TURQUOISE)
            ))
            self.category_rows.add_widget(row)

    def _build_trends(self):
        card = make_card("Completion trends by priority")
        mode_row = BoxLayout(
            size_hint_y=None, height=dp(38), spacing=dp(8)
        )
        self.trend_mode = Spinner(
            text=getattr(self, "trend_display_mode", "Percentage"),
            values=("Percentage", "Task count")
        )
        self.trend_mode.bind(text=self._change_trend_mode)
        self.trend_period_filter = Spinner(
            text=getattr(self, "trend_period", "Weekly"),
            values=("Daily", "Weekly", "Monthly")
        )
        self.trend_period_filter.bind(text=self._change_trend_period)
        mode_row.add_widget(label(text="Display", color=MUTED))
        mode_row.add_widget(self.trend_mode)
        mode_row.add_widget(label(text="Period", color=MUTED))
        mode_row.add_widget(self.trend_period_filter)
        card.add_widget(mode_row)
        chart_row = BoxLayout(
            size_hint_y=None, height=dp(192), spacing=dp(3)
        )
        self.trend_axis = BoxLayout(
            orientation="vertical", size_hint_x=None, width=dp(28)
        )
        chart_row.add_widget(self.trend_axis)
        self.trend_chart = GridLayout(rows=1, spacing=dp(3))
        chart_row.add_widget(self.trend_chart)
        card.add_widget(chart_row)
        self.trend_legend = GridLayout(
            cols=2, spacing=dp(4), size_hint_y=None, height=dp(54)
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
            if mode == "Percentage" else
            (str(maximum), str(maximum // 2), "0")
        )
        self.trend_axis.clear_widgets()
        for value in axis_values:
            self.trend_axis.add_widget(label(
                text=value, font_size=dp(9), color=MUTED
            ))
        self.trend_chart.clear_widgets()
        for row in rows:
            column = BoxLayout(orientation="vertical", spacing=dp(3))
            bar = StackedBar(
                row, mode, maximum, size_hint_y=1
            )
            bar.bind(on_release=lambda _button, data=row: self._show_trend_detail(data))
            column.add_widget(bar)
            count_text = (
                f"{len(row['completed'])}/{len(row['planned'])}"
                if row["planned"] else "No data"
            )
            column.add_widget(label(
                text=count_text, font_size=dp(9),
                size_hint_y=None, height=dp(16)
            ))
            column.add_widget(label(
                text=period_label(row["start"], row["end"], period_mode),
                font_size=dp(9), color=MUTED,
                size_hint_y=None, height=dp(18)
            ))
            self.trend_chart.add_widget(column)
        self.trend_legend.clear_widgets()
        for priority in PRIORITIES:
            item = BoxLayout(spacing=dp(4))
            swatch = Widget(size_hint_x=None, width=dp(12))
            with swatch.canvas:
                Color(*PRIORITY_COLORS[priority])
                rect = Rectangle(pos=swatch.pos, size=(dp(10), dp(10)))
            swatch.bind(
                pos=lambda widget, value, shape=rect:
                setattr(shape, "pos", value),
                size=lambda widget, value, shape=rect:
                setattr(shape, "size", (dp(10), dp(10)))
            )
            item.add_widget(swatch)
            item.add_widget(label(
                text=priority, font_size=dp(9), color=MUTED
            ))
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
            if data["start"] == data["end"] else
            f"{data['start']:%d %b} – {data['end']:%d %b %Y}",
            f"Planned: {len(planned)}",
            f"Completed: {len(completed_items)}",
            f"Completion: {percent:.0f}%" if planned else "No data",
        ]
        details.extend(f"{priority}: {counts[priority]}" for priority in PRIORITIES)
        details.append(f"Additional unplanned completed: {additional}")
        self._show_popup("Period details", "\n".join(details))

    def _build_heatmap(self):
        card = make_card("Activity calendar")
        month_row = BoxLayout(
            size_hint_y=None, height=dp(36), spacing=dp(8)
        )
        previous = Button(text="<", size_hint_x=None, width=dp(42))
        next_button = Button(text=">", size_hint_x=None, width=dp(42))
        next_button.disabled = self.month >= date.today().replace(day=1)
        self.heat_month_label = label(
            text=self.month.strftime("%B %Y"), bold=True, halign="center"
        )
        previous.bind(on_release=lambda *_: self._change_heat_month(-1))
        next_button.bind(on_release=lambda *_: self._change_heat_month(1))
        month_row.add_widget(previous)
        month_row.add_widget(self.heat_month_label)
        month_row.add_widget(next_button)
        card.add_widget(month_row)
        control_row = BoxLayout(
            size_hint_y=None, height=dp(36), spacing=dp(8)
        )
        self.heat_mode = Spinner(
            text=getattr(self, "heat_display_mode", "Completion rate"),
            values=("Completion rate", "Tasks completed")
        )
        self.heat_mode.bind(text=self._change_heat_mode)
        control_row.add_widget(label(text="Display", color=MUTED))
        control_row.add_widget(self.heat_mode)
        card.add_widget(control_row)
        self.heat_grid = GridLayout(
            cols=7, spacing=dp(3), size_hint_y=None, height=dp(222)
        )
        card.add_widget(self.heat_grid)
        self.heat_legend = BoxLayout(
            size_hint_y=None, height=dp(28), spacing=dp(4)
        )
        card.add_widget(self.heat_legend)
        self.heat_detail = BoxLayout(
            orientation="vertical", spacing=dp(2),
            size_hint_y=None, height=dp(130)
        )
        card.add_widget(self.heat_detail)
        card.add_widget(label(
            text="Days off due to sickness or leisure",
            bold=True,
            font_size=dp(14),
            size_hint_y=None,
            height=dp(24),
            halign="left"
        ))
        self.registered_days = BoxLayout(
            orientation="vertical",
            spacing=dp(5),
            size_hint_y=None
        )
        self.registered_days.bind(
            minimum_height=self.registered_days.setter("height")
        )
        registered_scroll = ResponsiveScrollView(
            do_scroll_x=False,
            size_hint_y=None,
            height=dp(112)
        )
        registered_scroll.add_widget(self.registered_days)
        card.add_widget(registered_scroll)
        self.content.add_widget(card)
        self._update_heatmap()

    def _change_heat_month(self, amount):
        month_index = self.month.year * 12 + self.month.month - 1 + amount
        year, month = divmod(month_index, 12)
        self.month = date(year, month + 1, 1)
        if self.month > date.today().replace(day=1):
            self.month = date.today().replace(day=1)
        last_day = calendar.monthrange(self.month.year, self.month.month)[1]
        self.selected_heat_date = min(
            self.month.replace(day=1) + timedelta(days=last_day - 1),
            date.today()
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
            == "Tasks completed" else
            ("0%", "1–25%", "26–50%", "51–75%", "76–100%")
        )
        for color, legend_text in zip(HEAT_COLORS, legend_labels):
            item = BoxLayout(spacing=dp(2))
            swatch = Widget(size_hint_x=None, width=dp(10))
            with swatch.canvas:
                Color(*color)
                rect = Rectangle(pos=swatch.pos, size=(dp(10), dp(10)))
            swatch.bind(
                pos=lambda widget, value, shape=rect:
                setattr(shape, "pos", value),
                size=lambda widget, value, shape=rect:
                setattr(shape, "size", (dp(10), dp(10)))
            )
            item.add_widget(swatch)
            item.add_widget(label(
                text=legend_text, font_size=dp(8), color=MUTED
            ))
            self.heat_legend.add_widget(item)
        self.heat_grid.clear_widgets()
        for day_name in ("M", "T", "W", "T", "F", "S", "S"):
            self.heat_grid.add_widget(label(
                text=day_name, color=MUTED, font_size=dp(10)
            ))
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
                button = Button(
                    text=str(day_number),
                    font_size=dp(11),
                    color=TEXT,
                    background_normal="",
                    background_down="",
                )
                if selected > today:
                    button.background_color = (0.20, 0.17, 0.25, 1)
                    button.disabled = True
                else:
                    button.background_color = self._heat_color(selected)
                    button.bind(
                        on_release=lambda _button, chosen=selected:
                        self._select_heat_date(chosen)
                    )
                if selected == self.selected_heat_date:
                    button.bold = True
                self.heat_grid.add_widget(button)
        self._show_heat_date(self.selected_heat_date)
        self._update_registered_days()

    def _update_registered_days(self):
        self.registered_days.clear_widgets()
        entries = day_off_entries()
        if not entries:
            self.registered_days.add_widget(label(
                text="No days off registered.",
                color=MUTED,
                font_size=dp(12),
                size_hint_y=None,
                height=dp(30),
                halign="left"
            ))
            return

        for entry in entries:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(36),
                spacing=dp(6)
            )
            row.add_widget(label(
                text=(
                    f"{entry['type']}: {entry['start']} – {entry['end']}"
                ),
                font_size=dp(12),
                halign="left"
            ))
            remove_button = Button(
                text="Remove",
                size_hint_x=None,
                width=dp(76),
                font_size=dp(12),
                background_normal="",
                background_color=(0.60, 0.25, 0.32, 1),
                color=TEXT
            )
            remove_button.bind(
                on_release=lambda _button, selected=entry:
                self._remove_registered_day(selected)
            )
            row.add_widget(remove_button)
            self.registered_days.add_widget(row)

    def _remove_registered_day(self, entry):
        remove_day_off(entry)
        Clock.schedule_once(lambda _dt: self.refresh(), 0)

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
            index = min(count, 4)
            return HEAT_COLORS[index]
        if stats["percent"] is None:
            return NEUTRAL
        percent = stats["percent"]
        index = (
            0 if percent == 0 else
            1 if percent <= 25 else
            2 if percent <= 50 else
            3 if percent <= 75 else 4
        )
        return HEAT_COLORS[index]

    def _select_heat_date(self, selected):
        self.selected_heat_date = selected
        self._update_heatmap()

    def _show_heat_date(self, selected):
        self.heat_detail.clear_widgets()
        if selected > date.today():
            return
        if is_day_off(selected):
            self.heat_detail.add_widget(label(
                text=f"{selected:%A, %d %B}: Registered day off — "
                "excluded from statistics",
                font_size=dp(12), size_hint_y=None, height=dp(28)
            ))
            return
        tasks = in_range_tasks(selected, selected)
        done = [(category, task) for category, task in tasks if task.get("completed")]
        remaining = [(category, task) for category, task in tasks if not task.get("completed")]
        percent = 100 * len(done) / len(tasks) if tasks else None
        summary = (
            f"{selected:%A, %d %B}: {len(done)}/{len(tasks)} completed — "
            f"{percent:.0f}%"
            if percent is not None else
            f"{selected:%A, %d %B}: No tasks planned"
        )
        self.heat_detail.add_widget(label(
            text=summary, bold=True, font_size=dp(12),
            size_hint_y=None, height=dp(22)
        ))
        self.heat_detail.add_widget(label(
            text="Completed: " + (
                ", ".join(task.get("name", "Task") for _, task in done) or "None"
            ),
            font_size=dp(11), color=MUTED, halign="left"
        ))
        self.heat_detail.add_widget(label(
            text="Remaining: " + (
                ", ".join(task.get("name", "Task") for _, task in remaining)
                or "None"
            ),
            font_size=dp(11), color=MUTED, halign="left"
        ))

    def _show_popup(self, title, text):
        popup = Popup(
            title=title,
            content=label(text=text, halign="left", valign="middle"),
            size_hint=(0.88, 0.7),
            background_color=SURFACE,
            separator_height=0
        )
        popup.open()


def all_task_pairs():
    return [
        (category, task)
        for category, tasks in TASKS.items()
        for task in tasks
        if not task.get("cancelled")
    ]
