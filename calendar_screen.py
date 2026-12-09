import calendar
from datetime import date

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from category_screen import CategoryScreen
from task_data import TASKS
from task_manager import TaskManager
from task_widgets import TaskRow
import theme as T
from theme import apply_card, apply_solid_bg, mix, with_alpha
from time_off import add_day_off, entries as day_off_entries, is_day_off, remove_day_off
from ui_components import (
    CloseablePopup as Popup,
    ResponsiveScrollView as ScrollView,
    RoundedButton,
    StyledSpinner,
    StyledTextInput,
    VectorIconButton,
    chip_button,
    headline_label,
    popup_input_bg,
)



class CalendarDayCell(ButtonBehavior, BoxLayout):
    """Airy rounded calendar cell with aligned number and vector indicator dot."""

    def __init__(
        self,
        day,
        is_selected=False,
        is_today=False,
        day_off=False,
        has_tasks=False,
        **kwargs,
    ):
        super().__init__(
            orientation="vertical",
            padding=(0, dp(3), 0, dp(4)),
            spacing=dp(1),
            **kwargs,
        )
        self._selected = is_selected
        self._is_today = is_today
        self._day_off = day_off
        self._has_tasks = has_tasks

        if is_selected:
            fill = T.ACCENT
            ring = (0, 0, 0, 0)
            num_color = T.TEXT_ON_ACCENT
        elif day_off:
            fill = mix(T.SURFACE_ELEVATED, T.WARNING, 0.24)
            ring = with_alpha(T.WARNING, 0.45)
            num_color = mix(T.TEXT, T.WARNING, 0.35)
        elif is_today:
            fill = T.ACCENT_SOFT
            ring = with_alpha(T.ACCENT_LIGHT, 0.80)
            num_color = T.ACCENT_LIGHT
        else:
            fill = with_alpha(T.SURFACE_RAISED, 0.28)
            ring = (0, 0, 0, 0)
            num_color = T.TEXT

        self._base_fill = fill
        self._has_ring = ring[3] > 0

        with self.canvas.before:
            self._ring_color = Color(*ring)
            self._ring_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self._bg_color = Color(*fill)
            self._bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        num = Label(
            text=str(day),
            color=num_color,
            font_size=dp(14),
            bold=is_selected or is_today,
            halign="center",
            valign="middle",
        )
        num.bind(size=num.setter("text_size"))
        self.add_widget(num)

        dot_holder = Widget(size_hint_y=None, height=dp(6))
        if has_tasks or day_off:
            dot_color = (
                T.TEXT_ON_ACCENT if is_selected
                else T.WARNING if day_off
                else T.TEAL
            )
            with dot_holder.canvas:
                Color(*dot_color)
                dot_holder._dot = Ellipse(
                    pos=(dot_holder.center_x - dp(2.2), dot_holder.center_y - dp(2.2)),
                    size=(dp(4.4), dp(4.4)),
                )
            dot_holder.bind(
                pos=lambda w, *_: setattr(
                    w._dot, "pos", (w.center_x - dp(2.2), w.center_y - dp(2.2))
                ),
                size=lambda w, *_: setattr(
                    w._dot, "pos", (w.center_x - dp(2.2), w.center_y - dp(2.2))
                ),
            )
        self.add_widget(dot_holder)

    def _sync_bg(self, *_):
        bw = dp(1.2)
        self._ring_rect.pos = self.pos
        self._ring_rect.size = self.size
        if self._has_ring and self.width > bw * 2 and self.height > bw * 2:
            self._bg_rect.pos = (self.x + bw, self.y + bw)
            self._bg_rect.size = (self.width - bw * 2, self.height - bw * 2)
            self._bg_rect.radius = [dp(8.8)]
        else:
            self._bg_rect.pos = self.pos
            self._bg_rect.size = self.size
            self._bg_rect.radius = [dp(10)]

    def on_state(self, _instance, value):
        self._bg_color.rgba = (
            mix(self._base_fill, (1, 1, 1, 1), 0.12)
            if value == "down"
            else self._base_fill
        )


class CadenceDayCell(ButtonBehavior, BoxLayout):
    """Cadence calendar day: mono number in a circle, small dot for tasks."""

    def __init__(self, day, is_selected=False, is_today=False, day_off=False,
                 has_tasks=False, **kwargs):
        super().__init__(orientation="vertical", padding=(0, dp(6), 0, dp(5)), **kwargs)
        self._selected = is_selected
        self._ring = is_today and not is_selected
        with self.canvas.before:
            self._fill = Color(*(T.ACCENT if is_selected else (0, 0, 0, 0)))
            self._circle = Ellipse(pos=self.pos, size=(0, 0))
            self._ring_color = Color(*(T.ACCENT_LIGHT if self._ring else (0, 0, 0, 0)))
            self._ring_line = Line(circle=(0, 0, 1), width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync)
        number_color = (
            T.TEXT_ON_ACCENT if is_selected
            else T.WARNING if day_off
            else T.ACCENT_LIGHT if is_today
            else T.TEXT
        )
        num = Label(
            text=str(day),
            color=number_color,
            font_name=T.FONT_MONO,
            font_size=dp(13),
            halign="center",
            valign="middle",
        )
        num.bind(size=num.setter("text_size"))
        self.add_widget(num)
        dot_holder = Widget(size_hint_y=None, height=dp(5))
        if has_tasks or day_off:
            dot_color = (
                T.TEXT_ON_ACCENT if is_selected
                else T.WARNING if day_off
                else T.SECONDARY
            )
            with dot_holder.canvas:
                Color(*dot_color)
                dot_holder._dot = Ellipse(size=(dp(4), dp(4)))
            def place_dot(w, *_):
                w._dot.pos = (w.x + w.width / 2 - dp(2), w.y + w.height / 2 - dp(2))

            dot_holder.bind(pos=place_dot, size=place_dot)
        self.add_widget(dot_holder)

    def _sync(self, *_):
        d = min(self.width, self.height, dp(38))
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        self._circle.pos = (cx - d / 2, cy - d / 2)
        self._circle.size = (d, d)
        self._ring_line.circle = (cx, cy, d / 2 - dp(1))

    def on_state(self, _instance, value):
        if self._selected:
            return
        self._fill.rgba = T.SURFACE_RAISED if value == "down" else (0, 0, 0, 0)


class CalendarScreen(BoxLayout):
    def __init__(self, on_tasks_changed=None, **kwargs):
        super().__init__(
            orientation="vertical",
            spacing=dp(12),
            padding=(dp(16), dp(14), dp(16), dp(10)),
            **kwargs,
        )
        self.on_tasks_changed = on_tasks_changed
        apply_solid_bg(self, T.BG)
        self.current_date = date.today()
        self.selected_date = date.today()
        self.task_manager = TaskManager()
        self.build_interface()
        self.update_calendar()

    def build_interface(self):
        if T.IS_CADENCE:
            self._build_cadence()
            return
        # Calendar card container
        self.cal_card = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=(dp(12), dp(12), dp(12), dp(12)),
            size_hint_y=None,
            height=dp(286),
        )
        apply_card(self.cal_card, bg=T.SURFACE, border=T.BORDER, radius=dp(20), border_width=dp(1))

        header = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        previous = VectorIconButton(
            icon="left",
            size=(dp(36), dp(36)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        previous.bind(on_release=lambda *_: self.change_month(-1))
        self.month_label = Label(
            color=T.TEXT,
            font_size=dp(19),
            bold=True,
            halign="center",
            valign="middle",
        )
        self.month_label.bind(size=self.month_label.setter("text_size"))
        next_button = VectorIconButton(
            icon="right",
            size=(dp(36), dp(36)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        next_button.bind(on_release=lambda *_: self.change_month(1))
        header.add_widget(previous)
        header.add_widget(self.month_label)
        header.add_widget(next_button)
        self.cal_card.add_widget(header)

        weekdays = GridLayout(cols=7, size_hint_y=None, height=dp(20), spacing=dp(4))
        for day in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            weekdays.add_widget(
                Label(text=day, color=T.TEXT_MUTED, font_size=dp(11.5), bold=True)
            )
        self.cal_card.add_widget(weekdays)

        self.calendar_grid = GridLayout(
            cols=7,
            spacing=dp(4),
            size_hint_y=1,
        )
        self.cal_card.add_widget(self.calendar_grid)
        self.add_widget(self.cal_card)

        # Selected date bar
        sel_row = BoxLayout(size_hint_y=None, height=dp(28), spacing=dp(8))
        self.selected_label = Label(
            color=T.TEXT,
            font_size=dp(18),
            bold=True,
            halign="left",
            valign="middle",
        )
        self.selected_label.bind(size=self.selected_label.setter("text_size"))
        self.day_count_label = Label(
            text="",
            color=T.ACCENT_LIGHT,
            font_size=dp(12),
            bold=True,
            size_hint_x=None,
            width=dp(74),
            halign="right",
            valign="middle",
        )
        self.day_count_label.bind(size=self.day_count_label.setter("text_size"))
        sel_row.add_widget(self.selected_label)
        sel_row.add_widget(self.day_count_label)
        self.add_widget(sel_row)

        action_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        add_button = RoundedButton(
            text="+  Add a Task",
            bg_color=T.ACCENT,
            radius=dp(14),
            font_size=dp(14),
        )
        add_button.bind(on_release=lambda *_: self.show_add_task())
        days_off_button = RoundedButton(
            text="Sick / Vacation",
            bg_color=T.SURFACE_RAISED,
            text_color=T.TEXT_SECONDARY,
            border_color=T.BORDER_STRONG,
            radius=dp(14),
            font_size=dp(14),
        )
        days_off_button.bind(on_release=lambda *_: self.show_days_off())
        action_row.add_widget(add_button)
        action_row.add_widget(days_off_button)
        self.add_widget(action_row)

        self.task_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_type=["bars", "content"],
        )
        self.task_list = GridLayout(cols=1, spacing=dp(10), size_hint_y=None)
        self.task_list.bind(minimum_height=self.task_list.setter("height"))
        self.task_scroll.add_widget(self.task_list)
        self.task_scroll.size_hint_y = 1
        self.add_widget(self.task_scroll)

    def _build_cadence(self):
        from cadence_widgets import GroupedList, title_label

        self.padding = (dp(20), dp(20), dp(20), dp(10))
        self.spacing = dp(14)
        header = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        previous = VectorIconButton(
            icon="left", size=(dp(36), dp(36)), bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT, border_color=None, pos_hint={"center_y": 0.5},
        )
        previous.bind(on_release=lambda *_: self.change_month(-1))
        self.month_label = headline_label("", dp(20), halign="center")
        next_button = VectorIconButton(
            icon="right", size=(dp(36), dp(36)), bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT, border_color=None, pos_hint={"center_y": 0.5},
        )
        next_button.bind(on_release=lambda *_: self.change_month(1))
        header.add_widget(previous)
        header.add_widget(self.month_label)
        header.add_widget(next_button)
        self.add_widget(header)

        self.cal_card = BoxLayout(
            orientation="vertical", spacing=dp(6), padding=dp(12),
            size_hint_y=None, height=dp(286),
        )
        apply_card(self.cal_card, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD)
        weekdays = GridLayout(cols=7, size_hint_y=None, height=dp(18))
        for day in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            weekdays.add_widget(Label(text=day, color=T.TEXT_SECONDARY, font_size=dp(11)))
        self.cal_card.add_widget(weekdays)
        self.calendar_grid = GridLayout(cols=7, spacing=(0, dp(2)))
        self.cal_card.add_widget(self.calendar_grid)
        self.add_widget(self.cal_card)

        sel_row = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        self.selected_label = title_label("", dp(16))
        sel_row.add_widget(self.selected_label)
        days_off_button = chip_button("Sick / Vacation", height=dp(28), pos_hint={"center_y": 0.5})
        days_off_button.color = T.TEXT
        days_off_button.bind(on_release=lambda *_: self.show_days_off())
        add_button = chip_button(
            "+ Add task", height=dp(28), bg_color=T.ACCENT, pos_hint={"center_y": 0.5}
        )
        add_button.color = T.TEXT_ON_ACCENT
        add_button.bind(on_release=lambda *_: self.show_add_task())
        sel_row.add_widget(days_off_button)
        sel_row.add_widget(add_button)
        self.add_widget(sel_row)
        self.day_count_label = Label()  # not shown in Cadence

        self.task_scroll = ScrollView(
            do_scroll_x=False, do_scroll_y=True, scroll_type=["bars", "content"],
        )
        self.task_list = GroupedList()
        self.task_scroll.add_widget(self.task_list)
        self.add_widget(self.task_scroll)

    def change_month(self, amount):
        month = self.current_date.month + amount
        year = self.current_date.year
        if month > 12:
            month, year = 1, year + 1
        elif month < 1:
            month, year = 12, year - 1
        self.current_date = date(year, month, 1)
        day = min(self.selected_date.day, calendar.monthrange(year, month)[1])
        self.selected_date = date(year, month, day)
        self.update_calendar()

    def select_date(self, day):
        self.selected_date = date(self.current_date.year, self.current_date.month, day)
        self.update_calendar()

    def show_add_task(self):
        form_screen = CategoryScreen(
            category=next(iter(TASKS)),
            on_back=lambda: None,
            on_tasks_changed=self.notify_tasks_changed,
        )
        form_screen.show_task_form(
            due_date=self.selected_date,
            select_category=True,
        )

    def show_days_off(self):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            padding=(dp(14), dp(6), dp(14), dp(14)),
        )
        intro = Label(
            text="Exclude sick days or vacation from your planning statistics.",
            color=T.TEXT_SECONDARY,
            font_size=dp(13.5),
            size_hint_y=None,
            height=dp(38),
            halign="left",
            valign="middle",
        )
        intro.bind(size=intro.setter("text_size"))
        content.add_widget(intro)

        kind_input = StyledSpinner(
            text="Vacation",
            values=("Sick day", "Vacation"),
            size_hint_y=None,
            height=dp(44),
        )
        content.add_widget(kind_input)

        date_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        start_input = StyledTextInput(
            bg_color=popup_input_bg(),
            text=self.selected_date.isoformat(),
            hint_text="Start (YYYY-MM-DD)",
            multiline=False,
            font_size=dp(14),
        )
        end_input = StyledTextInput(
            bg_color=popup_input_bg(),
            text=self.selected_date.isoformat(),
            hint_text="End (YYYY-MM-DD)",
            multiline=False,
            font_size=dp(14),
        )
        date_row.add_widget(start_input)
        date_row.add_widget(end_input)
        content.add_widget(date_row)

        error = Label(
            text="",
            color=T.DANGER,
            font_size=dp(12.5),
            size_hint_y=None,
            height=dp(20),
        )
        content.add_widget(error)
        add_button = RoundedButton(
            text="Save Days Off",
            bg_color=T.ACCENT,
            size_hint_y=None,
            height=dp(44),
        )
        content.add_widget(add_button)

        saved = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        saved.bind(minimum_height=saved.setter("height"))
        reg_lbl = Label(
            text="REGISTERED DAYS",
            color=T.TEXT_MUTED,
            bold=True,
            font_size=dp(11),
            size_hint_y=None,
            height=dp(22),
            halign="left",
            valign="middle",
        )
        reg_lbl.bind(size=reg_lbl.setter("text_size"))
        content.add_widget(reg_lbl)

        saved_scroll = ScrollView(do_scroll_x=False, size_hint_y=1)
        saved_scroll.add_widget(saved)
        content.add_widget(saved_scroll)

        popup = Popup(
            title="Sick days & vacation",
            content=content,
            size_hint=(0.92, 0.78),
        )

        def refresh_saved():
            saved.clear_widgets()
            items = day_off_entries()
            if not items:
                saved.add_widget(
                    Label(
                        text="No days off registered yet.",
                        color=T.TEXT_MUTED,
                        font_size=dp(13),
                        size_hint_y=None,
                        height=dp(36),
                    )
                )
                return
            for entry in items:
                row = BoxLayout(
                    size_hint_y=None,
                    height=dp(42),
                    spacing=dp(8),
                    padding=(dp(10), dp(4)),
                )
                apply_card(row, bg=T.SURFACE, border=T.BORDER, radius=dp(10))
                lbl = Label(
                    text=f"{entry['type']}: {entry['start']} – {entry['end']}",
                    color=T.TEXT,
                    font_size=dp(12),
                    halign="left",
                    valign="middle",
                )
                lbl.bind(size=lbl.setter("text_size"))
                row.add_widget(lbl)
                remove_button = RoundedButton(
                    text="Remove",
                    size_hint_x=None,
                    width=dp(74),
                    bg_color=mix(T.SURFACE_RAISED, T.DANGER, 0.25),
                    text_color=mix(T.TEXT, T.DANGER, 0.55),
                    border_color=with_alpha(T.DANGER, 0.50),
                    radius=dp(9),
                    font_size=dp(12),
                )
                remove_button.bind(
                    on_release=lambda _button, selected=entry: (
                        remove_day_off(selected),
                        refresh_saved(),
                        self._refresh_after_days_off(),
                    )
                )
                row.add_widget(remove_button)
                saved.add_widget(row)

        def save_days_off(*_):
            try:
                start = date.fromisoformat(start_input.text.strip())
                end = date.fromisoformat(end_input.text.strip())
                add_day_off(start, end, kind_input.text)
            except ValueError as exc:
                error.text = str(exc)
                return
            error.text = ""
            refresh_saved()
            self._refresh_after_days_off()

        add_button.bind(on_release=save_days_off)
        refresh_saved()
        popup.open()

    def _refresh_after_days_off(self):
        if self.on_tasks_changed:
            self.on_tasks_changed()
        else:
            self.update_calendar()

    def update_calendar(self):
        self.month_label.text = self.current_date.strftime("%B %Y")
        self.calendar_grid.clear_widgets()
        year = self.current_date.year
        month = self.current_date.month
        weeks = calendar.Calendar().monthdayscalendar(year, month)
        if T.IS_CADENCE:
            self.cal_card.height = dp(48) + len(weeks) * dp(42)
        else:
            self.cal_card.height = dp(86) + len(weeks) * dp(40)
        cell_cls = CadenceDayCell if T.IS_CADENCE else CalendarDayCell
        today = date.today()
        for week in weeks:
            for day in week:
                if day == 0:
                    self.calendar_grid.add_widget(Widget())
                    continue
                cell_date = date(year, month, day)
                cell = cell_cls(
                    day=day,
                    is_selected=(cell_date == self.selected_date),
                    is_today=(cell_date == today),
                    day_off=is_day_off(cell_date),
                    has_tasks=bool(self.task_manager.get_tasks_for_date(cell_date)),
                )
                cell.bind(on_release=lambda _instance, d=day: self.select_date(d))
                self.calendar_grid.add_widget(cell)
        self.update_tasks()

    def update_tasks(self):
        if T.IS_CADENCE:
            self._update_tasks_cadence()
            return
        self.selected_label.text = self.selected_date.strftime("%A, %d %B")
        self.task_list.clear_widgets()
        tasks = self.task_manager.get_tasks_for_date(self.selected_date)
        count = len(tasks)
        self.day_count_label.text = f"{count} task{'s' if count != 1 else ''}"
        if not tasks:
            empty = BoxLayout(
                orientation="vertical",
                padding=dp(18),
                size_hint_y=None,
                height=dp(78),
            )
            apply_card(empty, bg=T.SURFACE, border=T.BORDER, radius=dp(16))
            lbl = Label(
                text="No tasks scheduled for this day.",
                color=T.TEXT_MUTED,
                font_size=dp(14),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lbl.setter("text_size"))
            empty.add_widget(lbl)
            self.task_list.add_widget(empty)
            return
        for category, task in tasks:
            self.task_list.add_widget(
                TaskRow(
                    task,
                    lambda c=category, t=task: self.show_task_info(c, t),
                )
            )

    def _update_tasks_cadence(self):
        from cadence_widgets import CompactTaskRow, empty_card

        self.selected_label.text = self.selected_date.strftime("%A, %d %b")
        tasks = self.task_manager.get_tasks_for_date(self.selected_date)
        if not tasks:
            self.task_list.set_rows([])
            self.task_list.add_widget(empty_card(
                "Nothing planned", "No tasks scheduled for this day."
            ))
            return
        self.task_list.set_rows([
            CompactTaskRow(task, lambda c=category, t=task: self.show_task_info(c, t))
            for category, task in tasks
        ])

    def notify_tasks_changed(self):
        if self.on_tasks_changed:
            self.on_tasks_changed()
        else:
            self.update_calendar()

    def show_task_info(self, category, task):
        task_screen = CategoryScreen(
            category=category,
            on_back=lambda: None,
            on_tasks_changed=self.notify_tasks_changed,
        )
        task_screen.show_task_info(task)
