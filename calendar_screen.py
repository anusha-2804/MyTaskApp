# calendar_screen.py

import calendar
from datetime import date

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle
from kivy.properties import ListProperty
from kivy.graphics import Color, Rectangle


# Colours
TURQUOISE = (0.10, 0.65, 0.65, 1)
DARK = (0.12, 0.18, 0.22, 1)
GREY = (0.55, 0.60, 0.63, 1)
LIGHT_GREY = (0.94, 0.96, 0.97, 1)
WHITE = (1, 1, 1, 1)
GREEN = (0.25, 0.65, 0.45, 1)


class CalendarScreen(BoxLayout):

    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(16),
            **kwargs
        )
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self.bg_rect = Rectangle(
                pos=self.pos,
                size=self.size
            )

        self.bind(
            pos=self.update_background,
            size=self.update_background
        )

        self.current_date = date.today()
        self.selected_date = date.today()

        # Expected task format:
        # {"title": "Study", "date": "2026-11-05",
        #  "completed": False}
        self.tasks = []

        self.build_interface()
        self.update_calendar()

    def update_background(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size    

    def build_interface(self):

        # Month navigation
        header = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(10)
        )

        previous_button = self.make_button("<")
        previous_button.size_hint_x = 0.2
        previous_button.bind(
            on_release=lambda *_: self.change_month(-1)
        )

        self.month_label = Label(
            text="",
            color=DARK,
            font_size=dp(20),
            bold=True
        )

        next_button = self.make_button(">")
        next_button.size_hint_x = 0.2
        next_button.bind(
            on_release=lambda *_: self.change_month(1)
        )

        header.add_widget(previous_button)
        header.add_widget(self.month_label)
        header.add_widget(next_button)

        self.add_widget(header)

        # Calendar weekdays
        weekdays = GridLayout(
            cols=7,
            size_hint_y=None,
            height=dp(32),
            spacing=dp(4)
        )

        for day in ["Mon", "Tue", "Wed", "Thu",
                    "Fri", "Sat", "Sun"]:
            weekdays.add_widget(
                Label(
                    text=day,
                    color=GREY,
                    font_size=dp(12)
                )
            )

        self.add_widget(weekdays)

        # Calendar dates
        self.calendar_grid = GridLayout(
            cols=7,
            spacing=dp(4),
            size_hint_y=None,
            height=dp(240)
        )

        self.add_widget(self.calendar_grid)

        # Selected date
        self.selected_label = Label(
            text="",
            color=DARK,
            font_size=dp(16),
            bold=True,
            size_hint_y=None,
            height=dp(30),
            halign="left"
        )

        self.add_widget(self.selected_label)

        # Tasks for selected date
        self.task_list = BoxLayout(
            orientation="vertical",
            spacing=dp(8)
        )

        self.add_widget(self.task_list)

    def make_button(self, text):

        button = Button(
            text=text,
            background_normal="",
            background_color=TURQUOISE,
            color=WHITE,
            font_size=dp(16)
        )

        return button

    def change_month(self, amount):

        month = self.current_date.month + amount
        year = self.current_date.year

        if month > 12:
            month = 1
            year += 1

        elif month < 1:
            month = 12
            year -= 1

        self.current_date = date(year, month, 1)

        self.update_calendar()

    def update_calendar(self):

        self.month_label.text = (
            self.current_date.strftime("%B %Y")
        )

        self.calendar_grid.clear_widgets()

        year = self.current_date.year
        month = self.current_date.month

        month_calendar = calendar.Calendar(
            firstweekday=0
        )

        weeks = month_calendar.monthdayscalendar(
            year, month
        )

        # Keep a consistent calendar height
        while len(weeks) < 6:
            weeks.append([0] * 7)

        for week in weeks:

            for day_number in week:

                if day_number == 0:
                    self.calendar_grid.add_widget(
                        Label(text="")
                    )
                    continue

                selected = (
                    self.selected_date.year == year
                    and self.selected_date.month == month
                    and self.selected_date.day == day_number
                )

                today = (
                    date.today().year == year
                    and date.today().month == month
                    and date.today().day == day_number
                )

                button = Button(
                    text=str(day_number),
                    background_normal="",
                    background_color=(
                        TURQUOISE if selected
                        else LIGHT_GREY
                    ),
                    color=WHITE if selected else DARK,
                    font_size=dp(14)
                )

                button.bind(
                    on_release=lambda instance,
                    d=day_number: self.select_date(d)
                )

                # Highlight today's date
                if today and not selected:
                    button.background_color = (
                        0.75, 0.90, 0.90, 1
                    )

                # Mark dates containing tasks
                if self.has_tasks(
                    date(year, month, day_number)
                ):
                    button.text += "\n•"

                self.calendar_grid.add_widget(button)

        self.update_tasks()

    def select_date(self, day_number):

        self.selected_date = date(
            self.current_date.year,
            self.current_date.month,
            day_number
        )

        self.update_calendar()

    def has_tasks(self, selected_date):

        date_string = selected_date.isoformat()

        return any(
            task.get("date") == date_string
            for task in self.tasks
        )

    def update_tasks(self):

        self.selected_label.text = (
            self.selected_date.strftime("%A, %d %B")
        )

        self.task_list.clear_widgets()

        selected_date_string = (
            self.selected_date.isoformat()
        )

        tasks_for_day = [
            task for task in self.tasks
            if task.get("date") == selected_date_string
        ]

        if not tasks_for_day:

            self.task_list.add_widget(
                Label(
                    text="No tasks for this day",
                    color=GREY,
                    font_size=dp(14)
                )
            )

            return

        for task in tasks_for_day:

            completed = task.get("completed", False)

            task_label = Label(
                text=(
                    "✓ " if completed else "○ "
                ) + task.get("title", "Untitled task"),
                color=GREEN if completed else DARK,
                font_size=dp(14),
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(36)
            )

            task_label.bind(
                size=lambda instance, value:
                setattr(instance, "text_size", value)
            )

            self.task_list.add_widget(task_label)

    def set_tasks(self, tasks):

        self.tasks = tasks
        self.update_calendar()