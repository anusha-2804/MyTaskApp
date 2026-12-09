from datetime import date, timedelta

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.widget import Widget

from progress_screen import (
    HorizontalProgress, chip_row, chip_spinner, label, make_card
)
from task_analytics import (
    PRIORITIES, completion_date, in_range_tasks, is_on_time, planning_periods,
    planning_summary, postponed_days, task_date, task_priority,
    trend_periods
)
from task_data import PRIORITY_COLORS, TASKS, display_category_name
import theme as T
from theme import apply_card, apply_solid_bg, with_alpha
from time_off import count_non_day_off_days, is_day_off
from ui_components import (
    CloseablePopup as Popup,
    ResponsiveScrollView,
    StyledSpinner,
    headline_label,
    mono_label,
)

ALL_CATEGORY = "All categories"
ALL_PRIORITY = "All priorities"
PLANNING_FILTERS = (ALL_CATEGORY,) + tuple(
    display_category_name(category) for category in TASKS
)
PRIORITY_FILTERS = (ALL_PRIORITY,) + PRIORITIES


def filter_row(filters, text):
    row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
    cap = label(
        text=text,
        color=T.TEXT_MUTED,
        font_size=dp(12.5),
        bold=True,
        size_hint_x=None,
        width=dp(66),
        halign="left",
        valign="middle",
    )
    cap.bind(size=cap.setter("text_size"))
    row.add_widget(cap)
    filters.size_hint_x = 1
    row.add_widget(filters)
    return row


def wrapping_label(**kwargs):
    """A label that wraps to its width and grows to fit its text."""
    min_height = kwargs.pop("height", 0)
    kwargs["size_hint_y"] = None
    widget = label(height=min_height, **kwargs)
    widget.bind(
        width=lambda w, value: setattr(w, "text_size", (value, None)),
        texture_size=lambda w, value: setattr(
            w, "height", max(min_height, value[1])
        ),
    )
    return widget


def legend_item(text, color):
    """A rounded dot swatch and readable caption."""
    item = BoxLayout(spacing=dp(6))
    dot = Widget(
        size_hint=(None, None),
        size=(dp(9), dp(9)),
        pos_hint={"center_y": 0.5},
    )
    with dot.canvas:
        Color(*color)
        dot._c = Ellipse(pos=dot.pos, size=dot.size)
    dot.bind(pos=lambda w, value: setattr(w._c, "pos", value))
    caption = label(
        text=text,
        color=T.TEXT_SECONDARY,
        font_size=dp(11.5),
        halign="left",
        valign="middle",
    )
    caption.bind(size=caption.setter("text_size"))
    item.add_widget(dot)
    item.add_widget(caption)
    return item


def filtered_period_tasks(start, end, category, priority):
    if category != ALL_CATEGORY:
        category = next(
            (
                name for name in TASKS
                if display_category_name(name) == category
            ),
            category,
        )
    return in_range_tasks(
        start, end,
        category=None if category == ALL_CATEGORY else category,
        priority=None if priority == ALL_PRIORITY else priority,
    )


class GroupedBars(Widget):
    """Paired rounded bars: Iris Violet for Planned, Mint Teal for On Time."""

    def __init__(self, planned, on_time, maximum, **kwargs):
        super().__init__(**kwargs)
        self.planned = planned
        self.on_time = on_time
        self.maximum = max(1, maximum)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        bar_w = max(dp(6), min(dp(12), self.width * 0.28))
        gap = max(dp(3), self.width * 0.10)
        left = self.x + (self.width - bar_w * 2 - gap) / 2
        base = self.y
        scale = max(dp(2), self.height)
        r = min(dp(4), bar_w / 2)
        if T.IS_CADENCE:
            self._redraw_cadence()
            return
        with self.canvas:
            # Subtle background rails for both bars
            Color(*with_alpha(T.SURFACE_RAISED, 0.55))
            RoundedRectangle(pos=(left, base), size=(bar_w, scale), radius=[r])
            RoundedRectangle(pos=(left + bar_w + gap, base), size=(bar_w, scale), radius=[r])
            if self.planned > 0:
                h = max(bar_w, scale * min(self.planned, self.maximum) / self.maximum)
                Color(*T.ACCENT)
                RoundedRectangle(pos=(left, base), size=(bar_w, min(scale, h)), radius=[r])
            if self.on_time > 0:
                h = max(bar_w, scale * min(self.on_time, self.maximum) / self.maximum)
                Color(*T.TEAL)
                RoundedRectangle(
                    pos=(left + bar_w + gap, base),
                    size=(bar_w, min(scale, h)),
                    radius=[r],
                )


    def _redraw_cadence(self):
        """Stitch: one rounded rail per day, mint for planned, lavender on time."""
        bar_w = max(dp(10), min(dp(14), self.width * 0.42))
        x = self.center_x - bar_w / 2
        r = bar_w / 2
        scale = max(dp(2), self.height)
        with self.canvas:
            Color(*T.SURFACE_RAISED)
            RoundedRectangle(pos=(x, self.y), size=(bar_w, scale), radius=[r])
            if self.planned > 0:
                h = max(bar_w, scale * min(self.planned, self.maximum) / self.maximum)
                Color(*T.TEAL)
                RoundedRectangle(pos=(x, self.y), size=(bar_w, min(scale, h)), radius=[r])
            if self.on_time > 0:
                h = max(bar_w, scale * min(self.on_time, self.maximum) / self.maximum)
                Color(*T.SECONDARY)
                RoundedRectangle(pos=(x, self.y), size=(bar_w, min(scale, h)), radius=[r])


class PostponedStackBar(ButtonBehavior, Widget):
    """Rounded stacked bar for postponement duration buckets."""

    def __init__(self, count_map, maximum, **kwargs):
        super().__init__(**kwargs)
        self.count_map = count_map
        self.maximum = max(1, maximum)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return
        bar_w = max(dp(12), min(dp(28), self.width * 0.56))
        bar_x = self.center_x - bar_w / 2
        r = min(dp(5), bar_w / 2)
        with self.canvas:
            Color(*with_alpha(T.SURFACE_RAISED, 0.55))
            RoundedRectangle(pos=(bar_x, self.y), size=(bar_w, self.height), radius=[r])
            bottom = self.y
            for priority in PRIORITIES:
                count = len(self.count_map[priority])
                if count:
                    segment = self.height * count / self.maximum
                    Color(*PRIORITY_COLORS[priority])
                    RoundedRectangle(
                        pos=(bar_x, bottom),
                        size=(bar_w, segment),
                        radius=[min(dp(3), segment / 2)],
                    )
                    bottom += segment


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
        left = self.x + dp(10)
        bottom = self.y + dp(14)
        width = max(1, self.width - dp(20))
        height = max(1, self.height - dp(28))
        with self.canvas:
            Color(*T.DIVIDER)
            for percent in (0, 25, 50, 75, 100):
                y = bottom + height * percent / 100
                Line(points=(left, y, left + width, y), width=dp(0.8))
            points = []
            dots = []
            count = len(self.rates)
            for index, rate in enumerate(self.rates):
                if rate is None:
                    if len(points) > 2:
                        Color(*T.TEAL)
                        Line(points=points, width=dp(2.2), cap="round", joint="round")
                    points = []
                    continue
                x = left + width * (index / max(1, count - 1))
                y = bottom + height * rate / 100
                points.extend((x, y))
                dots.append((x, y))
            if len(points) > 2:
                Color(*T.TEAL)
                Line(points=points, width=dp(2.2), cap="round", joint="round")
            for x, y in dots:
                Color(*with_alpha(T.TEAL, 0.28))
                Ellipse(pos=(x - dp(6), y - dp(6)), size=(dp(12), dp(12)))
                Color(*T.TEAL)
                Ellipse(pos=(x - dp(3.5), y - dp(3.5)), size=(dp(7), dp(7)))


class PlanningScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=(dp(16), dp(14), dp(16), dp(10)),
            spacing=dp(12),
            **kwargs,
        )
        apply_solid_bg(self, T.BG)
        if T.IS_CADENCE:
            self.padding = (dp(20), dp(20), dp(20), dp(10))
            header = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            header.add_widget(headline_label("Realistic planning", dp(26)))
            self.summary_period_filter = chip_spinner(
                getattr(self, "summary_period", "This month"), ("This week", "This month")
            )
            self.summary_period_filter.pos_hint = {"center_y": 0.5}
            self.summary_period_filter.bind(text=self._change_summary_period)
            header.add_widget(self.summary_period_filter)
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
            text="Realistic Planning",
            font_size=dp(26),
            bold=True,
            size_hint_y=None,
            height=dp(34),
            halign="left",
            valign="middle",
        )
        title.bind(size=title.setter("text_size"))
        sub = label(
            text="Understand your workload and pacing over time",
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
        self._build_summary()
        self._build_planned_vs_done()
        self._build_postponement_duration()
        self._build_postponement_rate()
        self._build_accuracy()

    def _spinner(self, key, choices, default):
        if T.IS_CADENCE:
            return chip_spinner(
                getattr(self, f"{key}_value", default), choices,
                active=key.endswith("_period"),
            )
        return StyledSpinner(
            text=getattr(self, f"{key}_value", default),
            values=choices,
            font_size=dp(13),
        )

    def _add_filters(self, card, filters):
        """Iris: labelled rows. Cadence: a wrapping row of chips."""
        if T.IS_CADENCE:
            card.add_widget(chip_row(*(spinner for spinner, _ in filters)))
            return
        for spinner, caption in filters:
            card.add_widget(filter_row(spinner, caption))

    def _build_summary(self):
        card = make_card("Your planning patterns")
        self.summary_text = wrapping_label(
            text="",
            color=T.TEXT_SECONDARY,
            font_size=dp(13.5),
            halign="left",
            valign="middle",
            height=dp(44),
        )
        card.add_widget(self.summary_text)
        if not T.IS_CADENCE:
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
            "This week",
        )
        for spinner, key in (
            (self.plot1_category, "plot1_category"),
            (self.plot1_priority, "plot1_priority"),
            (self.plot1_period, "plot1_period"),
        ):
            spinner.bind(
                text=lambda _obj, value, attr=key:
                self._filter_changed(attr, value, self._update_plot1)
            )
        self._add_filters(card, (
            (self.plot1_category, "Category"),
            (self.plot1_priority, "Priority"),
            (self.plot1_period, "Period"),
        ))

        self.plot1_chart = GridLayout(
            rows=1, spacing=dp(4), size_hint_y=None, height=dp(158)
        )
        card.add_widget(self.plot1_chart)

        legend = BoxLayout(size_hint_y=None, height=dp(22), spacing=dp(14))
        if T.IS_CADENCE:
            planned = legend_item("Planned", T.TEAL)
            planned.size_hint_x = None
            planned.width = dp(84)
            on_time = legend_item("Completed on time", T.SECONDARY)
            legend.add_widget(planned)
            legend.add_widget(on_time)
        else:
            legend.add_widget(legend_item("Planned", T.ACCENT))
            legend.add_widget(legend_item("Completed on time", T.TEAL))
        card.add_widget(legend)

        if T.IS_CADENCE:
            self._build_plot1_stats_cadence(card)
            self.content.add_widget(card)
            self._update_plot1()
            return

        insight_box = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=(dp(12), dp(10)),
            size_hint_y=None,
        )
        insight_box.bind(minimum_height=insight_box.setter("height"))
        apply_card(insight_box, bg=T.SURFACE_ELEVATED, border=T.BORDER, radius=dp(12))

        self.plot1_stats = wrapping_label(
            text="", font_size=dp(12), color=T.TEXT, halign="left", height=dp(32)
        )
        self.plot1_insight = wrapping_label(
            text="", font_size=dp(12), color=T.TEXT_SECONDARY, halign="left", height=dp(26)
        )
        insight_box.add_widget(self.plot1_stats)
        insight_box.add_widget(self.plot1_insight)
        card.add_widget(insight_box)

        self.content.add_widget(card)
        self._update_plot1()

    def _build_plot1_stats_cadence(self, card):
        stats = GridLayout(cols=3, size_hint_y=None, height=dp(64), padding=(dp(8), dp(10)))
        apply_card(stats, bg=T.SURFACE_LOW, no_border=True, radius=dp(16))
        self.plot1_stat_values = []
        for caption in ("Planned", "Average", "On-time"):
            column = BoxLayout(orientation="vertical", spacing=dp(2))
            value = mono_label("—", dp(13), color=T.TEXT, halign="center")
            column.add_widget(value)
            column.add_widget(label(text=caption, font_size=dp(11), color=T.TEXT_SECONDARY))
            stats.add_widget(column)
            self.plot1_stat_values.append(value)
        card.add_widget(stats)
        self.plot1_insight = wrapping_label(
            text="", font_size=dp(12), color=T.TEXT_SECONDARY, halign="left", height=dp(26)
        )
        card.add_widget(self.plot1_insight)
        self.plot1_stats = None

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
            column = BoxLayout(orientation="vertical", spacing=dp(3))
            if start == end and is_day_off(start):
                column.add_widget(
                    label(text="Day\noff", font_size=dp(9.5), color=T.TEXT_MUTED)
                )
            else:
                column.add_widget(GroupedBars(len(tasks), len(on_time), max_count))
            is_current = start <= date.today() <= end
            column.add_widget(
                label(
                    text=(
                        "Off" if start == end and is_day_off(start)
                        else f"{len(tasks)}/{len(on_time)}" if tasks else "—"
                    ),
                    font_size=dp(11) if T.IS_CADENCE else dp(10),
                    color=T.TEXT_SECONDARY if tasks else T.TEXT_MUTED,
                    size_hint_y=None,
                    height=dp(15),
                    **({"font_name": T.FONT_MONO} if T.IS_CADENCE else {}),
                )
            )
            column.add_widget(
                label(
                    text=self._planning_label(start, end),
                    font_size=dp(11) if T.IS_CADENCE else dp(10),
                    color=(T.TEXT if is_current else T.TEXT_SECONDARY)
                    if T.IS_CADENCE else T.TEXT_MUTED,
                    bold=T.IS_CADENCE and is_current,
                    size_hint_y=None,
                    height=dp(16),
                )
            )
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
        if T.IS_CADENCE:
            planned_value, average_value, rate_value = self.plot1_stat_values
            planned_value.text = str(len(all_tasks))
            average_value.text = f"{len(all_tasks) / days:.1f}/day"
            rate_value.text = f"{percent:.0f}%" if percent is not None else "—"
        else:
            self.plot1_stats.text = (
                f"Planned: {len(all_tasks)}  ·  On time: {len(all_on_time)}  ·  "
                f"On-time rate: {percent:.0f}%"
                if percent is not None else "No tasks planned in this period."
            )
        if len(all_tasks) >= 5:
            self.plot1_insight.text = (
                f"Average {len(all_tasks) / days:.1f} planned/day and "
                f"{len(all_on_time) / days:.1f} completed on time."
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
            "This month",
        )
        for spinner, key in (
            (self.plot2_category, "plot2_category"),
            (self.plot2_priority, "plot2_priority"),
            (self.plot2_period, "plot2_period"),
        ):
            spinner.bind(
                text=lambda _obj, value, attr=key:
                self._filter_changed(attr, value, self._update_plot2)
            )
        self._add_filters(card, (
            (self.plot2_category, "Category"),
            (self.plot2_priority, "Priority"),
            (self.plot2_period, "Period"),
        ))
        self.plot2_chart = GridLayout(
            rows=1, spacing=dp(6), size_hint_y=None, height=dp(166)
        )
        card.add_widget(self.plot2_chart)
        self.plot2_legend = GridLayout(
            cols=2, spacing=(dp(8), dp(4)), size_hint_y=None, height=dp(44)
        )
        card.add_widget(self.plot2_legend)
        self.plot2_stats = wrapping_label(
            text="", height=dp(36), font_size=dp(12), color=T.TEXT_SECONDARY, halign="left"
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
            ("1d", 1, 1),
            ("2–3d", 2, 3),
            ("4–7d", 4, 7),
            ("8–14d", 8, 14),
            ("15+d", 15, None),
        )
        postponed = [
            (cat, task, postponed_days(task))
            for cat, task in tasks if postponed_days(task) > 0
        ]
        self.plot2_chart.clear_widgets()
        self.plot2_legend.clear_widgets()
        for priority in PRIORITIES:
            self.plot2_legend.add_widget(
                legend_item(priority, PRIORITY_COLORS[priority])
            )
        maximum = max(
            (
                sum(
                    1 for _, task, duration in postponed
                    if (duration >= low and (high is None or duration <= high))
                )
                for _, low, high in bins
            ),
            default=1,
        )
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
            column = BoxLayout(orientation="vertical", spacing=dp(3))
            bar = PostponedStackBar(counts, maximum)
            bar.bind(
                on_release=lambda _button, selected=counts, label_text=name:
                self._show_postponed_tasks(label_text, selected)
            )
            column.add_widget(bar)
            column.add_widget(
                label(
                    text=str(total),
                    font_size=dp(10.5),
                    color=T.TEXT if total else T.TEXT_MUTED,
                    bold=bool(total),
                    size_hint_y=None,
                    height=dp(15),
                )
            )
            column.add_widget(
                label(
                    text=name,
                    font_size=dp(10),
                    color=T.TEXT_MUTED,
                    size_hint_y=None,
                    height=dp(16),
                )
            )
            self.plot2_chart.add_widget(column)
        important = sum(
            int(task.get("original_stars", task.get("stars", 0)) or 0) >= 4
            for _, task, _ in postponed
        )
        long_postponed = sum(duration > 7 for _, _, duration in postponed)
        events = sum(
            len(task.get("postponement_history", []))
            for _, task, _ in postponed
        )
        self.plot2_stats.text = (
            f"Postponed: {len(postponed)}  ·  Important: {important}  ·  "
            f"Over 7d: {long_postponed}  ·  Net days: "
            f"{sum(duration for _, _, duration in postponed)}  ·  Events: {events}"
        )

    def _show_postponed_tasks(self, bucket_name, tasks_by_priority):
        lines = [bucket_name]
        for priority, items in tasks_by_priority.items():
            for _category, task, duration in items:
                lines.append(
                    f"{task.get('name', 'Task')} ({priority})\n"
                    f"{task_date(task)} -> {task_date(task, 'due_date')} "
                    f"({duration} days)"
                )
        content = BoxLayout(padding=(dp(16), dp(8), dp(16), dp(14)))
        body = label(
            text="\n\n".join(lines) if len(lines) > 1 else "No tasks in this bucket.",
            color=T.TEXT_SECONDARY,
            font_size=dp(14),
            halign="left",
            valign="top",
        )
        body.bind(size=body.setter("text_size"))
        content.add_widget(body)
        popup = Popup(title="Postponed tasks", content=content, size_hint=(0.9, 0.62))
        popup.open()

    def _build_postponement_rate(self):
        card = make_card("Postponement rate by priority")
        self.plot3_category = self._spinner(
            "plot3_category", PLANNING_FILTERS, ALL_CATEGORY
        )
        self.plot3_period = self._spinner(
            "plot3_period",
            ("This week", "This month", "Last 6 months"),
            "This month",
        )
        self.plot3_category.bind(
            text=lambda _obj, value:
            self._filter_changed("plot3_category", value, self._update_plot3)
        )
        self.plot3_period.bind(
            text=lambda _obj, value:
            self._filter_changed("plot3_period", value, self._update_plot3)
        )
        self._add_filters(card, (
            (self.plot3_category, "Category"),
            (self.plot3_period, "Period"),
        ))
        self.plot3_rows = BoxLayout(
            orientation="vertical", spacing=dp(10), size_hint_y=None
        )
        self.plot3_rows.bind(minimum_height=self.plot3_rows.setter("height"))
        card.add_widget(self.plot3_rows)
        self.plot3_insight = wrapping_label(
            text="", color=T.TEXT_SECONDARY, font_size=dp(12), height=dp(30), halign="left"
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
                orientation="vertical", spacing=dp(5), size_hint_y=None, height=dp(34)
            )
            top = BoxLayout(size_hint_y=None, height=dp(18), spacing=dp(6))
            p_lbl = label(
                text=priority,
                font_size=dp(12),
                color=T.TEXT,
                halign="left",
                valign="middle",
                shorten=True,
                shorten_from="right",
            )
            p_lbl.bind(size=p_lbl.setter("text_size"))
            val_text = (
                "No tasks"
                if percent is None
                else f"{len(postponed)}/{len(tasks)} · {percent:.0f}%"
            )
            v_lbl = label(
                text=val_text,
                font_size=dp(11.5),
                color=T.TEXT_SECONDARY,
                size_hint_x=None,
                width=dp(82),
                halign="right",
                valign="middle",
            )
            v_lbl.bind(size=v_lbl.setter("text_size"))
            top.add_widget(p_lbl)
            top.add_widget(v_lbl)
            row.add_widget(top)
            row.add_widget(HorizontalProgress(percent, PRIORITY_COLORS[priority]))
            self.plot3_rows.add_widget(row)
        important = [item for item in rates if "Important" in item[0]]
        if any(item[2] for item in important):
            important_postponed = sum(item[1] for item in important)
            important_total = sum(item[2] for item in important)
            rate = 100 * important_postponed / important_total
            long_term = next(
                (item for item in rates if item[0] == "Not Urgent + Important"),
                None,
            )
            urgent = next(
                (item for item in rates if item[0] == "Urgent + Important"),
                None,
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
            (self.plot4_priority, "plot4_priority"),
        ):
            spinner.bind(
                text=lambda _obj, value, attr=key:
                self._filter_changed(attr, value, self._update_plot4)
            )
        self._add_filters(card, (
            (self.plot4_period, "Period"),
            (self.plot4_category, "Category"),
            (self.plot4_priority, "Priority"),
        ))
        chart_row = BoxLayout(size_hint_y=None, height=dp(172), spacing=dp(4))
        self.plot4_axis = BoxLayout(
            orientation="vertical", size_hint_x=None, width=dp(32)
        )
        for value in ("100%", "50%", "0%"):
            self.plot4_axis.add_widget(
                label(text=value, color=T.TEXT_MUTED, font_size=dp(10))
            )
        chart_row.add_widget(self.plot4_axis)
        self.plot4_chart = BoxLayout()
        chart_row.add_widget(self.plot4_chart)
        card.add_widget(chart_row)
        self.plot4_stats = wrapping_label(
            text="", font_size=dp(12), color=T.TEXT, height=dp(26), halign="left"
        )
        card.add_widget(self.plot4_stats)
        self.plot4_insight = wrapping_label(
            text="", font_size=dp(12), color=T.TEXT_SECONDARY, height=dp(26), halign="left"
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
        for start, end in periods:
            tasks = filtered_period_tasks(start, end, category, priority)
            eligible = [
                task for _, task in tasks
                if task_date(task) and (
                    task_date(task) < date.today()
                    or (completion_date(task) == date.today())
                )
            ]
            successes = sum(is_on_time(task) for task in eligible)
            rate = 100 * successes / len(eligible) if eligible else None
            rates.append(rate)
        self.plot4_chart.clear_widgets()
        self.plot4_chart.add_widget(PlanningLineChart(rates))
        latest = next((rate for rate in reversed(rates) if rate is not None), None)
        previous = next(
            (rate for rate in reversed(rates[:-1]) if rate is not None), None
        )
        change = latest - previous if latest is not None and previous is not None else None
        self.plot4_stats.text = (
            f"Current: {latest:.0f}%  ·  Previous: {previous:.0f}%  ·  "
            f"Change: {change:+.0f} pp"
            if change is not None
            else "Not enough completed periods to compare planning accuracy."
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
