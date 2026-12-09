from datetime import date, timedelta

from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.spinner import Spinner
from kivy.uix.widget import Widget

from progress_screen import (
    BG, MUTED, PRIORITIES, SURFACE, TEXT, TURQUOISE,
    HorizontalProgress, label, make_card
)
from task_analytics import (
    completion_date, in_range_tasks, is_on_time, planning_periods,
    planning_summary, postponed_days, task_date, task_priority,
    trend_periods
)
from task_data import PRIORITY_COLORS, TASKS, display_category_name
from time_off import count_non_day_off_days, is_day_off
from ui_components import CloseablePopup as Popup, ResponsiveScrollView


ALL_CATEGORY = "All categories"
ALL_PRIORITY = "All priorities"
PLANNING_FILTERS = (ALL_CATEGORY,) + tuple(
    display_category_name(category) for category in TASKS
)
PRIORITY_FILTERS = (ALL_PRIORITY,) + PRIORITIES


def filter_row(filters, text, width=dp(150)):
    row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
    row.add_widget(label(text=text, color=MUTED, size_hint_x=None, width=dp(68)))
    filters.size_hint_x = None
    filters.width = width
    filters.background_normal = ""
    filters.background_down = ""
    filters.background_color = (0.28, 0.20, 0.38, 1)
    filters.color = TEXT
    filters.font_size = dp(12)
    row.add_widget(filters)
    return row


def wrapping_label(**kwargs):
    """A label that wraps to its width and grows to fit its text.

    ``height`` is the minimum height, so short text keeps the layout steady.
    """
    min_height = kwargs.pop("height", 0)
    kwargs["size_hint_y"] = None
    widget = label(height=min_height, **kwargs)
    widget.bind(
        width=lambda w, value: setattr(w, "text_size", (value, None)),
        texture_size=lambda w, value: setattr(
            w, "height", max(min_height, value[1])
        )
    )
    return widget


def legend_item(text, color):
    """A coloured square and its caption, drawn rather than typed.

    The app's font has no square glyph, so "■" showed as an empty box.
    """
    item = BoxLayout(spacing=dp(6))
    swatch = Widget(size_hint=(None, None), size=(dp(10), dp(10)))
    with swatch.canvas:
        Color(*color)
        swatch.rect = Rectangle(pos=swatch.pos, size=swatch.size)
    swatch.bind(pos=lambda w, value: setattr(w.rect, "pos", value))
    holder = BoxLayout(size_hint_x=None, width=dp(10), padding=(0, dp(6)))
    holder.add_widget(swatch)
    caption = label(text=text, color=color, font_size=dp(11), halign="left",
                    valign="middle")
    caption.bind(size=caption.setter("text_size"))
    item.add_widget(holder)
    item.add_widget(caption)
    return item


def filtered_period_tasks(start, end, category, priority):
    if category != ALL_CATEGORY:
        category = next(
            (
                name for name in TASKS
                if display_category_name(name) == category
            ),
            category
        )
    return in_range_tasks(
        start, end,
        category=None if category == ALL_CATEGORY else category,
        priority=None if priority == ALL_PRIORITY else priority
    )


class GroupedBars(BoxLayout):
    def __init__(self, planned, on_time, maximum, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(3), **kwargs)
        self.planned = planned
        self.on_time = on_time
        self.maximum = max(1, maximum)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        width = max(dp(4), self.width * 0.26)
        gap = self.width * 0.09
        left = self.x + (self.width - width * 2 - gap) / 2
        base = self.y
        scale = max(dp(2), self.height)
        with self.canvas:
            Color(0.28, 0.20, 0.38, 1)
            Rectangle(pos=(left, base), size=(width, scale))
            Color(*TURQUOISE)
            Rectangle(
                pos=(left, base),
                size=(width, scale * min(self.planned, self.maximum) / self.maximum)
            )
            Color(0.06, 0.43, 0.45, 1)
            Rectangle(
                pos=(left + width + gap, base),
                size=(width, scale * min(self.on_time, self.maximum) / self.maximum)
            )


class PlanningLineChart(Widget):
    def __init__(self, rates, **kwargs):
        super().__init__(**kwargs)
        self.rates = rates
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        left = self.x + dp(12)
        bottom = self.y + dp(16)
        width = max(1, self.width - dp(24))
        height = max(1, self.height - dp(30))
        with self.canvas:
            Color(0.40, 0.35, 0.48, 1)
            for percent in (0, 25, 50, 75, 100):
                y = bottom + height * percent / 100
                Line(points=(left, y, left + width, y), width=dp(0.6))
            points = []
            count = len(self.rates)
            for index, rate in enumerate(self.rates):
                if rate is None:
                    if len(points) > 1:
                        Color(*TURQUOISE)
                        Line(points=points, width=dp(2))
                    points = []
                    continue
                x = left + width * (index / max(1, count - 1))
                y = bottom + height * rate / 100
                points.extend((x, y))
                Color(*TURQUOISE)
                Ellipse(pos=(x - dp(3), y - dp(3)), size=(dp(6), dp(6)))
            if len(points) > 1:
                Color(*TURQUOISE)
                Line(points=points, width=dp(2))


class PlanningScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical", padding=(dp(14), dp(8)),
            spacing=dp(8), **kwargs
        )
        self.with_canvas_background()
        self.add_widget(label(
            text="Realistic Planning", font_size=dp(25), bold=True,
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

    def with_canvas_background(self):
        with self.canvas.before:
            Color(*BG)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda widget, value: setattr(widget.bg_rect, "pos", value),
            size=lambda widget, value: setattr(widget.bg_rect, "size", value)
        )

    def refresh(self, *_):
        if not hasattr(self, "content"):
            return
        self.content.clear_widgets()
        self._build_summary()
        self._build_planned_vs_done()
        self._build_postponement_duration()
        self._build_postponement_rate()
        self._build_accuracy()

    def _spinner(self, key, choices, default):
        return Spinner(
            text=getattr(self, f"{key}_value", default),
            values=choices
        )

    def _build_summary(self):
        card = make_card("Your planning patterns")
        self.summary_text = wrapping_label(
            text="", font_size=dp(13), halign="left", valign="middle",
            size_hint_y=None, height=dp(60)
        )
        card.add_widget(self.summary_text)
        self.summary_period_filter = self._spinner(
            "summary_period", ("This week", "This month"), "This month"
        )
        self.summary_period_filter.bind(text=self._change_summary_period)
        card.add_widget(filter_row(self.summary_period_filter, "Period"))
        self.content.add_widget(card)
        self._update_summary()

    def _change_summary_period(self, _spinner, value):
        self.summary_period = value
        self._update_summary()

    def _summary_range(self):
        today = date.today()
        if getattr(self, "summary_period", "This month") == "This week":
            start = today - timedelta(days=today.weekday())
            return start, min(today, start + timedelta(days=6))
        return today.replace(day=1), today

    def _update_summary(self):
        if not hasattr(self, "summary_text"):
            return
        start, end = self._summary_range()
        self.summary_text.text = planning_summary(start, end)

    def _build_planned_vs_done(self):
        card = make_card("Planned vs. completed on time")
        self.plot1_category = self._spinner(
            "plot1_category", PLANNING_FILTERS, ALL_CATEGORY
        )
        self.plot1_priority = self._spinner(
            "plot1_priority", PRIORITY_FILTERS, ALL_PRIORITY
        )
        self.plot1_period = self._spinner(
            "plot1_period",
            ("This week", "This month", "Last 6 months"),
            "This week"
        )
        for spinner, key in (
            (self.plot1_category, "plot1_category"),
            (self.plot1_priority, "plot1_priority"),
            (self.plot1_period, "plot1_period")
        ):
            spinner.bind(text=lambda _obj, value, attr=key:
                         self._filter_changed(attr, value, self._update_plot1))
        card.add_widget(filter_row(self.plot1_category, "Category"))
        card.add_widget(filter_row(self.plot1_priority, "Priority"))
        card.add_widget(filter_row(self.plot1_period, "Period"))
        self.plot1_chart = GridLayout(
            rows=1, spacing=dp(3), size_hint_y=None, height=dp(170)
        )
        card.add_widget(self.plot1_chart)
        legend = BoxLayout(size_hint_y=None, height=dp(22), spacing=dp(10))
        legend.add_widget(legend_item("Planned", TURQUOISE))
        legend.add_widget(legend_item(
            "Completed on time", (0.06, 0.43, 0.45, 1)
        ))
        card.add_widget(legend)
        self.plot1_stats = wrapping_label(
            text="", font_size=dp(12), halign="left",
            size_hint_y=None, height=dp(54)
        )
        card.add_widget(self.plot1_stats)
        self.plot1_insight = wrapping_label(
            text="", font_size=dp(12), color=MUTED,
            size_hint_y=None, height=dp(38), halign="left"
        )
        card.add_widget(self.plot1_insight)
        self.content.add_widget(card)
        self._update_plot1()

    def _filter_changed(self, key, value, callback):
        setattr(self, f"{key}_value", value)
        callback()

    def _range_for_plot1(self):
        mode = getattr(self, "plot1_period_value", "This week")
        if mode == "This week":
            return planning_periods("This week")
        if mode == "This month":
            return planning_periods("This month")
        return planning_periods("Last 6 months")

    def _update_plot1(self):
        if not hasattr(self, "plot1_chart"):
            return
        periods = self._range_for_plot1()
        category = getattr(self, "plot1_category_value", ALL_CATEGORY)
        priority = getattr(self, "plot1_priority_value", ALL_PRIORITY)
        rows = []
        for start, end in periods:
            tasks = filtered_period_tasks(start, end, category, priority)
            tasks = [
                (cat, task) for cat, task in tasks
                if task_date(task) <= date.today()
            ]
            on_time = [(cat, task) for cat, task in tasks if is_on_time(task)]
            rows.append((start, end, tasks, on_time))
        max_count = max((len(row[2]) for row in rows), default=1)
        self.plot1_chart.clear_widgets()
        for start, end, tasks, on_time in rows:
            column = BoxLayout(orientation="vertical", spacing=dp(2))
            if start == end and is_day_off(start):
                column.add_widget(label(
                    text="Day\noff", font_size=dp(9), color=MUTED
                ))
            else:
                column.add_widget(GroupedBars(
                    len(tasks), len(on_time), max_count
                ))
            column.add_widget(label(
                text=(
                    "Excluded" if start == end and is_day_off(start) else
                    f"{len(tasks)}/{len(on_time)}" if tasks else "No plan"
                ),
                font_size=dp(9), size_hint_y=None, height=dp(15)
            ))
            column.add_widget(label(
                text=self._planning_label(start, end),
                font_size=dp(9), color=MUTED,
                size_hint_y=None, height=dp(24)
            ))
            self.plot1_chart.add_widget(column)
        all_tasks = [task for _, _, tasks, _ in rows for _, task in tasks]
        all_on_time = [task for _, _, _, done in rows for _, task in done]
        days = sum(
            count_non_day_off_days(start, min(end, date.today()))
            for start, end in periods
            if start <= date.today()
        )
        days = max(1, days)
        percent = 100 * len(all_on_time) / len(all_tasks) if all_tasks else None
        self.plot1_stats.text = (
            f"Planned: {len(all_tasks)} | On time: {len(all_on_time)} | "
            f"Average/day: {len(all_tasks) / days:.1f} planned, "
            f"{len(all_on_time) / days:.1f} on time | "
            f"On-time rate: {percent:.0f}%"
            if percent is not None else "No tasks planned in this period."
        )
        if len(all_tasks) >= 5:
            self.plot1_insight.text = (
                f"On average, {len(all_tasks) / days:.1f} tasks were planned "
                f"per day and {len(all_on_time) / days:.1f} completed on time."
            )
        else:
            self.plot1_insight.text = (
                "More planned tasks will help make this workload insight useful."
            )

    @staticmethod
    def _planning_label(start, end):
        if start == end:
            return start.strftime("%a")
        if (end - start).days <= 6:
            return f"{start.day}-{end.day}"
        return start.strftime("%b")

    def _build_postponement_duration(self):
        card = make_card("Postponement duration by priority")
        self.plot2_category = self._spinner(
            "plot2_category", PLANNING_FILTERS, ALL_CATEGORY
        )
        self.plot2_priority = self._spinner(
            "plot2_priority", PRIORITY_FILTERS, ALL_PRIORITY
        )
        self.plot2_period = self._spinner(
            "plot2_period",
            ("This week", "This month", "Last 6 months"),
            "This month"
        )
        for spinner, key in (
            (self.plot2_category, "plot2_category"),
            (self.plot2_priority, "plot2_priority"),
            (self.plot2_period, "plot2_period")
        ):
            spinner.bind(text=lambda _obj, value, attr=key:
                         self._filter_changed(attr, value, self._update_plot2))
        card.add_widget(filter_row(self.plot2_category, "Category"))
        card.add_widget(filter_row(self.plot2_priority, "Priority"))
        card.add_widget(filter_row(self.plot2_period, "Period"))
        self.plot2_chart = GridLayout(
            rows=1, spacing=dp(4), size_hint_y=None, height=dp(180)
        )
        card.add_widget(self.plot2_chart)
        self.plot2_legend = GridLayout(
            cols=2, spacing=dp(3), size_hint_y=None, height=dp(48)
        )
        card.add_widget(self.plot2_legend)
        self.plot2_stats = wrapping_label(
            text="", size_hint_y=None, height=dp(48), font_size=dp(12),
            halign="left"
        )
        card.add_widget(self.plot2_stats)
        self.content.add_widget(card)
        self._update_plot2()

    def _period_filter_bounds(self, mode):
        today = date.today()
        if mode == "This week":
            start = today - timedelta(days=today.weekday())
            return start, today
        if mode == "Last 6 months":
            start = trend_periods("Monthly")[0][0]
            return start, today
        return today.replace(day=1), today

    def _update_plot2(self):
        if not hasattr(self, "plot2_chart"):
            return
        start, end = self._period_filter_bounds(
            getattr(self, "plot2_period_value", "This month")
        )
        category = getattr(self, "plot2_category_value", ALL_CATEGORY)
        priority_filter = getattr(self, "plot2_priority_value", ALL_PRIORITY)
        tasks = filtered_period_tasks(start, end, category, priority_filter)
        bins = (
            ("1 day", 1, 1),
            ("2–3 days", 2, 3),
            ("4–7 days", 4, 7),
            ("8–14 days", 8, 14),
            ("15+ days", 15, None),
        )
        postponed = [
            (cat, task, postponed_days(task))
            for cat, task in tasks if postponed_days(task) > 0
        ]
        self.plot2_chart.clear_widgets()
        self.plot2_legend.clear_widgets()
        for priority in PRIORITIES:
            legend_item = BoxLayout(spacing=dp(4))
            swatch = Button(
                text="", size_hint_x=None, width=dp(12),
                background_normal="", background_down="",
                background_color=PRIORITY_COLORS[priority]
            )
            legend_item.add_widget(swatch)
            legend_item.add_widget(label(
                text=priority, color=MUTED, font_size=dp(9)
            ))
            self.plot2_legend.add_widget(legend_item)
        maximum = max((
            sum(
                1 for _, task, duration in postponed
                if (duration >= low and (high is None or duration <= high))
                and task_priority(task) == priority
            )
            for _, low, high in bins for priority in PRIORITIES
        ), default=1)
        for name, low, high in bins:
            counts = {
                priority: [
                    (cat, task, duration) for cat, task, duration in postponed
                    if duration >= low
                    and (high is None or duration <= high)
                    and task_priority(task) == priority
                ]
                for priority in PRIORITIES
            }
            total = sum(len(items) for items in counts.values())
            column = BoxLayout(orientation="vertical", spacing=dp(2))
            button = Button(
                text="", background_normal="", background_down="",
                background_color=(0.24, 0.18, 0.33, 1)
            )
            button.bind(
                pos=lambda widget, value, count_map=counts:
                self._draw_stack(widget, count_map, maximum),
                size=lambda widget, value, count_map=counts:
                self._draw_stack(widget, count_map, maximum),
                on_release=lambda _button, selected=counts, label_text=name:
                self._show_postponed_tasks(label_text, selected)
            )
            column.add_widget(button)
            column.add_widget(label(
                text=str(total), font_size=dp(10),
                size_hint_y=None, height=dp(14)
            ))
            column.add_widget(label(
                text=name, font_size=dp(9), color=MUTED,
                size_hint_y=None, height=dp(28)
            ))
            self.plot2_chart.add_widget(column)
        important = sum(
            int(task.get("original_stars", task.get("stars", 0)) or 0) >= 4
            for _, task, _ in postponed
        )
        long_postponed = sum(duration > 7 for _, _, duration in postponed)
        events = sum(len(task.get("postponement_history", []))
                     for _, task, _ in postponed)
        self.plot2_stats.text = (
            f"Unique postponed tasks: {len(postponed)} | "
            f"Important: {important} | Over 7 days: {long_postponed} | "
            f"Net days: {sum(duration for _, _, duration in postponed)} | "
            f"Events: {events}"
        )

    @staticmethod
    def _draw_stack(widget, count_map, maximum):
        widget.canvas.after.clear()
        with widget.canvas.after:
            bottom = widget.y
            for priority in PRIORITIES:
                count = len(count_map[priority])
                if count:
                    segment = widget.height * count / maximum
                    Color(*PRIORITY_COLORS[priority])
                    Rectangle(
                        pos=(widget.x, bottom),
                        size=(widget.width, segment)
                    )
                    bottom += segment

    def _show_postponed_tasks(self, bucket_name, tasks_by_priority):
        lines = [bucket_name]
        for priority, items in tasks_by_priority.items():
            for category, task, duration in items:
                lines.append(
                    f"{task.get('name', 'Task')} ({priority})\n"
                    f"{task_date(task)} → {task_date(task, 'due_date')} "
                    f"({duration} days)"
                )
        popup = Popup(
            title="Postponed tasks",
            content=label(
                text="\n".join(lines) if len(lines) > 1 else "No tasks",
                halign="left", valign="middle"
            ),
            size_hint=(0.9, 0.75),
            background_color=SURFACE
        )
        popup.open()

    def _build_postponement_rate(self):
        card = make_card("Postponement rate by priority")
        self.plot3_category = self._spinner(
            "plot3_category", PLANNING_FILTERS, ALL_CATEGORY
        )
        self.plot3_period = self._spinner(
            "plot3_period",
            ("This week", "This month", "Last 6 months"),
            "This month"
        )
        self.plot3_category.bind(text=lambda _obj, value:
                                 self._filter_changed(
                                     "plot3_category", value,
                                     self._update_plot3
                                 ))
        self.plot3_period.bind(text=lambda _obj, value:
                               self._filter_changed(
                                   "plot3_period", value,
                                   self._update_plot3
                               ))
        card.add_widget(filter_row(self.plot3_category, "Category"))
        card.add_widget(filter_row(self.plot3_period, "Period"))
        self.plot3_rows = BoxLayout(
            orientation="vertical", spacing=dp(8), size_hint_y=None
        )
        self.plot3_rows.bind(minimum_height=self.plot3_rows.setter("height"))
        card.add_widget(self.plot3_rows)
        self.plot3_insight = wrapping_label(
            text="", color=MUTED, font_size=dp(12),
            size_hint_y=None, height=dp(36), halign="left"
        )
        card.add_widget(self.plot3_insight)
        self.content.add_widget(card)
        self._update_plot3()

    def _update_plot3(self):
        if not hasattr(self, "plot3_rows"):
            return
        start, end = self._period_filter_bounds(
            getattr(self, "plot3_period_value", "This month")
        )
        category = getattr(self, "plot3_category_value", ALL_CATEGORY)
        self.plot3_rows.clear_widgets()
        rates = []
        for priority in PRIORITIES:
            tasks = filtered_period_tasks(start, end, category, priority)
            postponed = [task for _, task in tasks if postponed_days(task) > 0]
            percent = 100 * len(postponed) / len(tasks) if tasks else None
            rates.append((priority, len(postponed), len(tasks), percent))
            row = BoxLayout(
                orientation="vertical", spacing=dp(3),
                size_hint_y=None, height=dp(45)
            )
            text = (
                f"{priority}: No tasks planned"
                if percent is None else
                f"{priority}: {len(postponed)}/{len(tasks)} — {percent:.0f}%"
            )
            row.add_widget(label(
                text=text, font_size=dp(11),
                size_hint_y=None, height=dp(19), halign="left"
            ))
            row.add_widget(HorizontalProgress(
                percent, PRIORITY_COLORS[priority]
            ))
            self.plot3_rows.add_widget(row)
        important = [item for item in rates if "Important" in item[0]]
        if any(item[2] for item in important):
            important_postponed = sum(item[1] for item in important)
            important_total = sum(item[2] for item in important)
            rate = 100 * important_postponed / important_total
            long_term = next(
                (item for item in rates
                 if item[0] == "Not Urgent + Important"),
                None
            )
            urgent = next(
                (item for item in rates
                 if item[0] == "Urgent + Important"),
                None
            )
            if long_term and urgent and long_term[2] >= 3 and urgent[2] >= 3:
                long_rate = long_term[3] or 0
                urgent_rate = urgent[3] or 0
                self.plot3_insight.text = (
                    f"Important but non-urgent tasks were postponed at "
                    f"{long_rate:.0f}%, compared with {urgent_rate:.0f}% "
                    "for urgent and important tasks."
                )
            else:
                self.plot3_insight.text = (
                    f"Important tasks were postponed at a rate of {rate:.0f}% "
                    "in this period."
                )
        else:
            self.plot3_insight.text = "More planned tasks are needed for this comparison."

    def _build_accuracy(self):
        card = make_card("Planning accuracy over time")
        self.plot4_period = self._spinner(
            "plot4_period", ("Daily", "Weekly", "Monthly"), "Weekly"
        )
        self.plot4_category = self._spinner(
            "plot4_category", PLANNING_FILTERS, ALL_CATEGORY
        )
        self.plot4_priority = self._spinner(
            "plot4_priority", PRIORITY_FILTERS, ALL_PRIORITY
        )
        for spinner, key in (
            (self.plot4_period, "plot4_period"),
            (self.plot4_category, "plot4_category"),
            (self.plot4_priority, "plot4_priority")
        ):
            spinner.bind(text=lambda _obj, value, attr=key:
                         self._filter_changed(attr, value, self._update_plot4))
        card.add_widget(filter_row(self.plot4_period, "Period"))
        card.add_widget(filter_row(self.plot4_category, "Category"))
        card.add_widget(filter_row(self.plot4_priority, "Priority"))
        chart_row = BoxLayout(
            size_hint_y=None, height=dp(190), spacing=dp(3)
        )
        self.plot4_axis = BoxLayout(
            orientation="vertical", size_hint_x=None, width=dp(28)
        )
        for value in ("100%", "50%", "0%"):
            self.plot4_axis.add_widget(label(
                text=value, color=MUTED, font_size=dp(9)
            ))
        chart_row.add_widget(self.plot4_axis)
        self.plot4_chart = BoxLayout()
        chart_row.add_widget(self.plot4_chart)
        card.add_widget(chart_row)
        self.plot4_stats = wrapping_label(
            text="", font_size=dp(12), size_hint_y=None,
            height=dp(34), halign="left"
        )
        card.add_widget(self.plot4_stats)
        self.plot4_insight = wrapping_label(
            text="", font_size=dp(12), color=MUTED,
            size_hint_y=None, height=dp(34), halign="left"
        )
        card.add_widget(self.plot4_insight)
        self.content.add_widget(card)
        self._update_plot4()

    def _update_plot4(self):
        if not hasattr(self, "plot4_chart"):
            return
        mode = getattr(self, "plot4_period_value", "Weekly")
        periods = trend_periods(mode)
        category = getattr(self, "plot4_category_value", ALL_CATEGORY)
        priority = getattr(self, "plot4_priority_value", ALL_PRIORITY)
        rates = []
        counts = []
        for start, end in periods:
            tasks = filtered_period_tasks(start, end, category, priority)
            eligible = [
                task for _, task in tasks
                if task_date(task) and (
                    task_date(task) < date.today() or
                    (completion_date(task) == date.today())
                )
            ]
            successes = sum(is_on_time(task) for task in eligible)
            rate = 100 * successes / len(eligible) if eligible else None
            rates.append(rate)
            counts.append((successes, len(eligible)))
        self.plot4_chart.clear_widgets()
        self.plot4_chart.add_widget(PlanningLineChart(rates))
        latest = next((rate for rate in reversed(rates) if rate is not None), None)
        previous = next(
            (rate for rate in reversed(rates[:-1]) if rate is not None), None
        )
        change = latest - previous if latest is not None and previous is not None else None
        self.plot4_stats.text = (
            f"Current: {latest:.0f}% | Previous: {previous:.0f}% | "
            f"Change: {change:+.0f} percentage points"
            if change is not None else
            "Not enough completed periods to compare planning accuracy."
        )
        if change is not None and change > 5:
            self.plot4_insight.text = (
                f"Planning accuracy improved by {change:.0f} percentage points."
            )
        elif change is not None and change < -5:
            self.plot4_insight.text = (
                "Your recent workload may be exceeding your available capacity."
            )
        elif change is not None:
            self.plot4_insight.text = "Your planning accuracy has remained consistent."
        else:
            self.plot4_insight.text = "Keep recording task outcomes to see a trend."
