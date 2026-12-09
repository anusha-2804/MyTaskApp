import calendar
from datetime import date

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.metrics import dp
from kivy.graphics import Color, Line, Rectangle

from task_manager import TaskManager
from task_data import TASKS
from task_widgets import TaskRow
from kivy.uix.popup import Popup
from ui_components import RoundedButton
from category_screen import CategoryScreen
from time_off import add_day_off, is_day_off

TURQUOISE = (0.72, 0.56, 0.92, 1)
DARK = (0.95, 0.92, 1, 1)
GREY = (0.72, 0.66, 0.79, 1)
LIGHT_GREY = (0.20, 0.13, 0.29, 1)
WHITE = (0.09, 0.05, 0.15, 1)

class CalendarScreen(BoxLayout):
    def __init__(self, on_tasks_changed=None, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(6),
                         padding=(dp(12), dp(8)), **kwargs)
        self.on_tasks_changed = on_tasks_changed
        with self.canvas.before:
            Color(*WHITE)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self.update_background, size=self.update_background)
        self.current_date = date.today()
        self.selected_date = date.today()
        self.task_manager = TaskManager()
        self.build_interface()
        self.update_calendar()

    def update_background(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def make_button(self, text, color=TURQUOISE):
        return Button(text=text, background_normal="", background_color=color,
                      color=WHITE, font_size=dp(18))

    def build_interface(self):
        header = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        previous = self.make_button("<")
        previous.size_hint_x = 0.2
        previous.bind(on_release=lambda *_: self.change_month(-1))
        self.month_label = Label(color=DARK, font_size=dp(22), bold=True)
        next_button = self.make_button(">")
        next_button.size_hint_x = 0.2
        next_button.bind(on_release=lambda *_: self.change_month(1))
        header.add_widget(previous)
        header.add_widget(self.month_label)
        header.add_widget(next_button)
        self.add_widget(header)
        weekdays = GridLayout(cols=7, size_hint_y=None, height=dp(24), spacing=dp(4))
        for day in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            weekdays.add_widget(Label(text=day, color=GREY, font_size=dp(14)))
        self.add_widget(weekdays)
        self.calendar_grid = GridLayout(
            cols=7, spacing=dp(4), size_hint_y=None, height=dp(350)
        )
        self.add_widget(self.calendar_grid)
        self.bind(size=self.resize_calendar_grid)
        self.selected_label = Label(color=DARK, font_size=dp(18), bold=True,
                                    size_hint_y=None, height=dp(25), halign="left")
        self.add_widget(self.selected_label)
        action_row = BoxLayout(
            size_hint_y=None, height=dp(42), spacing=dp(8)
        )
        add_button = RoundedButton(
            text="+ Add a Task", bg_color=TURQUOISE
        )
        add_button.bind(on_release=lambda *_: self.show_add_task())
        days_off_button = RoundedButton(
            text="Sick / Vacation", bg_color=(0.39, 0.37, 0.52, 1)
        )
        days_off_button.bind(on_release=lambda *_: self.show_days_off())
        action_row.add_widget(add_button)
        action_row.add_widget(days_off_button)
        self.add_widget(action_row)
        self.task_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(6),
            scroll_type=["bars", "content"]
        )
        self.task_list = GridLayout(
            cols=1,
            spacing=dp(8),
            size_hint_y=None
        )
        self.task_list.bind(minimum_height=self.task_list.setter("height"))
        self.task_scroll.add_widget(self.task_list)
        self.task_scroll.size_hint_y = 1
        self.add_widget(self.task_scroll)

    def resize_calendar_grid(self, *_):
        self.calendar_grid.height = min(
            dp(420), max(dp(210), self.height - dp(250))
        )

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
            on_tasks_changed=self.notify_tasks_changed
        )
        form_screen.show_task_form(
            due_date=self.selected_date,
            select_category=True
        )

    def show_days_off(self):
        content = BoxLayout(
            orientation="vertical", spacing=dp(12), padding=dp(18)
        )
        popup_header = BoxLayout(
            size_hint_y=None, height=dp(48), spacing=dp(8)
        )
        popup_header.add_widget(Label(
            text="Sick days & vacation",
            color=DARK,
            font_size=dp(22),
            bold=True,
            halign="left"
        ))
        close_button = Button(
            text="×",
            size_hint_x=None,
            width=dp(48),
            background_normal="",
            background_color=(0.36, 0.25, 0.45, 1),
            color=DARK,
            font_size=dp(32),
            bold=True
        )
        popup_header.add_widget(close_button)
        content.add_widget(popup_header)
        content.add_widget(Label(
            text="Register days to exclude from your statistics",
            color=DARK, font_size=dp(20), bold=True,
            size_hint_y=None, height=dp(54)
        ))
        kind_input = Spinner(
            text="Vacation",
            values=("Sick day", "Vacation"),
            size_hint_y=None,
            height=dp(54),
            font_size=dp(18)
        )
        kind_input.background_normal = ""
        kind_input.background_color = (0.28, 0.20, 0.38, 1)
        kind_input.color = DARK
        content.add_widget(kind_input)

        date_row = BoxLayout(
            size_hint_y=None, height=dp(54), spacing=dp(8)
        )
        start_input = TextInput(
            text=self.selected_date.isoformat(),
            hint_text="Start (YYYY-MM-DD)",
            multiline=False,
            font_size=dp(16)
        )
        end_input = TextInput(
            text=self.selected_date.isoformat(),
            hint_text="End (YYYY-MM-DD)",
            multiline=False,
            font_size=dp(16)
        )
        for field in (start_input, end_input):
            field.background_normal = ""
            field.background_color = (0.28, 0.20, 0.38, 1)
            field.foreground_color = DARK
            field.hint_text_color = GREY
            field.cursor_color = TURQUOISE
            date_row.add_widget(field)
        content.add_widget(date_row)

        error = Label(
            text="", color=(1, 0.55, 0.55, 1), font_size=dp(16),
            size_hint_y=None, height=dp(32)
        )
        content.add_widget(error)
        add_button = RoundedButton(
            text="Save days off", bg_color=TURQUOISE,
            size_hint_y=None, height=dp(52)
        )
        content.add_widget(add_button)

        popup = Popup(
            title="",
            title_color=DARK,
            title_size=dp(1),
            content=content,
            size_hint=(0.94, 0.82),
            background_color=(0.11, 0.06, 0.18, 1),
            separator_height=0
        )
        with popup.canvas.after:
            Color(*TURQUOISE)
            popup.outline = Line(
                rectangle=(popup.x, popup.y, popup.width, popup.height),
                width=dp(1.5)
            )

        def update_outline(*_):
            popup.outline.rectangle = (
                popup.x, popup.y, popup.width, popup.height
            )

        popup.bind(pos=update_outline, size=update_outline)
        close_button.bind(on_release=popup.dismiss)

        def save_days_off(*_):
            try:
                start = date.fromisoformat(start_input.text.strip())
                end = date.fromisoformat(end_input.text.strip())
                add_day_off(start, end, kind_input.text)
            except ValueError as exc:
                error.text = str(exc)
                return
            error.text = ""
            self._refresh_after_days_off()
            popup.dismiss()

        add_button.bind(on_release=save_days_off)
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
        while len(weeks) < 6:
            weeks.append([0] * 7)
        for week in weeks:
            for day in week:
                if day == 0:
                    self.calendar_grid.add_widget(Label())
                    continue
                selected_date = date(year, month, day)
                is_selected = selected_date == self.selected_date
                is_today = selected_date == date.today()
                color = (
                    (0.36, 0.29, 0.43, 1)
                    if is_day_off(selected_date) else
                    TURQUOISE if is_selected else
                    (0.32, 0.22, 0.44, 1) if is_today else LIGHT_GREY
                )
                button = Button(text=str(day), background_normal="", background_color=color,
                                color=DARK, font_size=dp(16))
                has_tasks = bool(
                    self.task_manager.get_tasks_for_date(selected_date)
                )
                if is_day_off(selected_date) or has_tasks:
                    button.text += "\n•"
                button.bind(on_release=lambda instance, d=day: self.select_date(d))
                self.calendar_grid.add_widget(button)
        self.update_tasks()

    def update_tasks(self):
        self.selected_label.text = self.selected_date.strftime("%A, %d %B")
        self.task_list.clear_widgets()
        tasks = self.task_manager.get_tasks_for_date(self.selected_date)
        if not tasks:
            self.task_list.add_widget(Label(
                text="No tasks for this day",
                color=GREY,
                font_size=dp(16),
                size_hint_y=None,
                height=dp(40)
            ))
            return
        for category, task in tasks:
            self.task_list.add_widget(
                TaskRow(
                    task,
                    lambda c=category, t=task:
                    self.show_task_info(c, t)
                )
            )

    def notify_tasks_changed(self):
        if self.on_tasks_changed:
            self.on_tasks_changed()
        else:
            self.update_calendar()

    def show_task_info(self, category, task):
        task_screen = CategoryScreen(
            category=category,
            on_back=lambda: None,
            on_tasks_changed=self.notify_tasks_changed
        )
        task_screen.show_task_info(task, occurrence_only=True)
