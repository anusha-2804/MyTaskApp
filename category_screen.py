import calendar
from datetime import date
from kivy.clock import Clock

from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from task_data import (
    CATEGORY_COLORS, PRIORITY_COLORS, TASKS, display_category_name
)
from task_manager import TaskManager
from task_widgets import StarDisplay, TaskRow
from ui_components import (
    CloseablePopup as Popup, ResponsiveScrollView, RoundedButton
)


TURQUOISE = (0.72, 0.56, 0.92, 1)
DARK_BLUE = (0.95, 0.92, 1, 1)
BACKGROUND = (0.09, 0.05, 0.15, 1)
SPINNER_BG = (0.25, 0.16, 0.36, 1)
POPUP_BG = (0.11, 0.06, 0.18, 1)
INPUT_BG = (0.29, 0.19, 0.41, 1)
TITLE_BG = (0.90, 0.82, 0.98, 1)
STAR_COLOR = (0.95, 0.66, 0.16, 1)
STAR_OPTION_COLORS = {
    "1 star": (1.00, 0.84, 0.84, 1),
    "2 stars": (0.99, 0.75, 0.77, 1),
    "3 stars": (0.97, 0.66, 0.70, 1),
    "4 stars": (0.93, 0.56, 0.62, 1),
    "5 stars": (0.88, 0.46, 0.54, 1),
}


class ColoredSpinnerOption(SpinnerOption):
    option_colors = {}
    option_text_color = DARK_BLUE

    def __init__(self, **kwargs):
        label = kwargs.get("text", "")
        kwargs["background_normal"] = ""
        kwargs["background_down"] = ""
        kwargs["background_color"] = self.option_colors.get(label, SPINNER_BG)
        kwargs["color"] = self.option_text_color
        kwargs["font_size"] = dp(16)
        super().__init__(**kwargs)


class CategorySpinnerOption(ColoredSpinnerOption):
    option_colors = CATEGORY_COLORS
    option_text_color = (1, 1, 1, 1)


class RecurringChoice(BoxLayout):
    text = StringProperty("No")
    option_colors = {
        "No": (0.36, 0.25, 0.45, 1),
        "Yes": (0.29, 0.55, 0.42, 1),
    }

    def __init__(self, **kwargs):
        super().__init__(orientation="horizontal", spacing=dp(6), **kwargs)
        self.choice_buttons = {}
        for choice in ("No", "Yes"):
            button = Button(
                text=choice,
                background_normal="",
                background_down="",
                color=(1, 1, 1, 1),
                font_size=dp(16),
                bold=True
            )
            button.bind(
                on_release=lambda _button, value=choice:
                setattr(self, "text", value)
            )
            self.choice_buttons[choice] = button
            self.add_widget(button)
        self.bind(text=self.update_choices)
        self.update_choices()

    unselected_color = (0.20, 0.13, 0.29, 1)
    unselected_text = (0.72, 0.66, 0.79, 1)

    def update_choices(self, *_):
        # Only the selected choice is coloured, so it is clear which one is on.
        for choice, button in self.choice_buttons.items():
            selected = choice == self.text
            button.background_color = (
                self.option_colors[choice] if selected
                else self.unselected_color
            )
            button.color = (1, 1, 1, 1) if selected else self.unselected_text


class PrioritySpinnerOption(ColoredSpinnerOption):
    option_colors = PRIORITY_COLORS
    option_text_color = (0.16, 0.10, 0.24, 1)

    def __init__(self, **kwargs):
        kwargs.setdefault("height", dp(58))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.bind(size=self.update_text_bounds)
        self.update_text_bounds()

    def update_text_bounds(self, *_):
        self.text_size = (max(0, self.width - dp(16)), max(0, self.height - dp(8)))


class StarSpinnerOption(ColoredSpinnerOption):
    option_colors = STAR_OPTION_COLORS
    option_text_color = (0.16, 0.10, 0.24, 1)


class RoundedSpinner(Spinner):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = kwargs.get("color", DARK_BLUE)
        self.bold = True
        self.font_size = dp(16)
        self.halign = "center"
        self.valign = "middle"

        with self.canvas.before:
            self.bg_color = Color(*SPINNER_BG)
            self.bg_rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(14)]
            )

        self.bind(pos=self.update_bg, size=self.update_bg)
        self.bind(size=self.update_text_bounds)
        self.update_text_bounds()

    def update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def update_text_bounds(self, *_):
        self.text_size = (max(0, self.width - dp(18)), max(0, self.height - dp(8)))


class CategoryScreen(BoxLayout):

    def __init__(self, category, on_back, on_tasks_changed=None, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            **kwargs
        )
        self.category = category
        self.on_back = on_back
        self.on_tasks_changed = on_tasks_changed
        self.task_manager = TaskManager()

        with self.canvas.before:
            Color(*BACKGROUND)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(
            pos=lambda instance, value: setattr(self.bg_rect, "pos", value),
            size=lambda instance, value: setattr(self.bg_rect, "size", value)
        )

        header = FloatLayout(size_hint_y=None, height=dp(55))
        back_button = RoundedButton(
            text="<",
            size_hint=(None, None),
            size=(dp(42), dp(40)),
            pos_hint={"x": 0, "center_y": 0.5},
            bg_color=TURQUOISE
        )
        back_button.bind(on_release=lambda instance: self.on_back())
        header.add_widget(back_button)
        category_title = Label(
            text=display_category_name(category),
            font_size=dp(23),
            bold=True,
            color=BACKGROUND,
            size_hint=(None, None),
            height=dp(42),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            halign="center",
            valign="middle"
        )
        with category_title.canvas.before:
            Color(*TITLE_BG)
            category_title.background_rect = RoundedRectangle(
                pos=category_title.pos,
                size=category_title.size,
                radius=[dp(12)]
            )

        def resize_category_title(*_):
            category_title.width = min(
                header.width - dp(60),
                category_title.texture_size[0] + dp(28)
            )

        def update_category_title_background(widget, *_):
            widget.background_rect.pos = widget.pos
            widget.background_rect.size = widget.size

        category_title.bind(
            texture_size=resize_category_title,
            pos=update_category_title_background,
            size=update_category_title_background
        )
        header.bind(size=resize_category_title)
        header.add_widget(category_title)
        resize_category_title()
        self.add_widget(header)

        heading = Label(
            text="YOUR TASKS",
            color=DARK_BLUE,
            bold=True,
            font_size=dp(16),
            size_hint_y=None,
            height=dp(35),
            halign="left"
        )
        heading.bind(size=heading.setter("text_size"))
        self.add_widget(heading)

        scroll = ResponsiveScrollView()
        self.task_list = GridLayout(
            cols=1,
            spacing=dp(12),
            size_hint_y=None
        )
        self.task_list.bind(
            minimum_height=self.task_list.setter("height")
        )
        scroll.add_widget(self.task_list)
        self.add_widget(scroll)

        self.add_widget(self.build_legend())

        add_button = RoundedButton(
            text="+ Add a Task",
            bg_color=TURQUOISE,
            size_hint_y=None,
            height=dp(55)
        )
        add_button.bind(on_release=lambda instance: self.show_add_task())
        self.add_widget(add_button)

        self.refresh_task_list()

    def build_legend(self):
        legend = BoxLayout(
            orientation="vertical",
            spacing=dp(4),
            size_hint_y=None,
            height=dp(94)
        )
        title = Label(
            text="PRIORITY LEGEND",
            color=DARK_BLUE,
            bold=True,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(20),
            halign="left"
        )
        title.bind(size=title.setter("text_size"))
        legend.add_widget(title)

        entries = BoxLayout(
            spacing=dp(6),
            size_hint_y=None,
            height=dp(62)
        )
        for priority, color in PRIORITY_COLORS.items():
            entry = BoxLayout(orientation="vertical", spacing=dp(2))
            swatch = Label(text=" ", size_hint_y=None, height=dp(22))
            with swatch.canvas.before:
                Color(*color)
                swatch_rect = Rectangle(
                    pos=swatch.pos,
                    size=swatch.size
                )
            swatch.bind(
                pos=lambda instance, value, rect=swatch_rect:
                setattr(rect, "pos", value),
                size=lambda instance, value, rect=swatch_rect:
                setattr(rect, "size", value)
            )
            label = Label(
                text=priority.replace(" + ", "\n+ "),
                color=DARK_BLUE,
                font_size=dp(10),
                halign="center",
                valign="middle"
            )
            label.bind(size=label.setter("text_size"))
            entry.add_widget(swatch)
            entry.add_widget(label)
            entries.add_widget(entry)

        legend.add_widget(entries)
        return legend

    def show_task_info(self, task):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(15)
        )
        with content.canvas.before:
            Color(*POPUP_BG)
            content.background_rect = RoundedRectangle(
                pos=content.pos,
                size=content.size,
                radius=[dp(18)]
            )
        content.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        task_title = Label(
            text=task["name"],
            color=DARK_BLUE,
            bold=True,
            font_size=dp(22),
            size_hint_y=None,
            height=dp(40),
            halign="center",
            valign="middle"
        )
        task_title.bind(size=task_title.setter("text_size"))
        content.add_widget(task_title)

        if task.get("recurring") and task.get("recurrence_days"):
            days = task["recurrence_days"]
            content.add_widget(Label(
                text=f"Repeats every {days} day{'s' if days != 1 else ''}",
                color=(0.72, 0.66, 0.79, 1),
                font_size=dp(15),
                size_hint_y=None,
                height=dp(24)
            ))

        completed = task.get("completed", False)
        could_not_complete = task.get("could_not_complete", False)
        if completed:
            content.add_widget(
                Label(text="This task is completed!", color=DARK_BLUE)
            )
        elif could_not_complete:
            percentage = task.get("partial_percent", 0)
            status_text = (
                f"Could not complete - {percentage}% finished"
                if percentage else "Could not complete"
            )
            content.add_widget(Label(text=status_text, color=DARK_BLUE))
        else:
            content.add_widget(StarDisplay(stars=task.get("stars", 0)))
            complete_button = RoundedButton(
                text="Mark as Completed",
                bg_color=TURQUOISE,
                size_hint_y=None,
                height=dp(45)
            )
            content.add_widget(complete_button)
            could_not_complete_button = RoundedButton(
                text="Could Not Complete",
                bg_color=(0.80, 0.48, 0.30, 1),
                size_hint_y=None,
                height=dp(45)
            )
            content.add_widget(could_not_complete_button)

        edit_button = RoundedButton(
            text="Edit Task",
            bg_color=TURQUOISE,
            size_hint_y=None,
            height=dp(45)
        )
        delete_button = RoundedButton(
            text="Delete Task",
            bg_color=(0.80, 0.30, 0.30, 1),
            size_hint_y=None,
            height=dp(45)
        )
        close_button = RoundedButton(
            text="Close",
            bg_color=(0.80, 0.83, 0.83, 1),
            text_color=DARK_BLUE,
            size_hint_y=None,
            height=dp(45)
        )
        content.add_widget(edit_button)
        content.add_widget(delete_button)
        content.add_widget(close_button)

        popup = Popup(
            title="",
            content=content,
            size_hint=(0.85, 0.70),
            background_color=POPUP_BG,
            background="",
            separator_height=0
        )
        close_button.bind(on_release=popup.dismiss)
        edit_button.bind(
            on_release=lambda instance: (
                popup.dismiss(),
                self.show_task_form(task)
            )
        )
        delete_button.bind(
            on_release=lambda *_: self.confirm_delete(task, popup)
        )
        if not completed and not could_not_complete:
            could_not_complete_button.bind(
                on_release=lambda *_: self.show_could_not_complete(
                    task,
                    popup
                )
            )
        if not completed:
            if not could_not_complete:
                complete_button.bind(
                    on_release=lambda *_: (
                        self.complete_task(task),
                        popup.dismiss()
                    )
                )
        popup.open()

    def confirm_delete(self, task, task_popup):
        """Ask before deleting; for a recurring task, ask how much to delete."""
        recurring = bool(task.get("recurrence_id") and task.get("recurring"))
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(16)
        )
        question = Label(
            text=(
                f"Delete \"{task.get('name', 'this task')}\"?"
                + (
                    "\n\nThis task repeats. Delete only this occurrence, "
                    "or this one and all future occurrences?"
                    if recurring else "\n\nThis cannot be undone."
                )
            ),
            color=DARK_BLUE,
            font_size=dp(16),
            halign="center",
            valign="middle"
        )
        question.bind(size=question.setter("text_size"))
        content.add_widget(question)
        confirm_popup = Popup(
            title="Delete task",
            title_color=DARK_BLUE,
            content=content,
            size_hint=(0.88, 0.52 if recurring else 0.40),
            background_color=POPUP_BG,
            background="",
            separator_height=0
        )

        def delete(occurrence_only):
            self.task_manager.delete_task(
                self.category,
                task,
                occurrence_only=occurrence_only
            )
            confirm_popup.dismiss()
            task_popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        choices = (
            (("This occurrence", True), ("All future", False))
            if recurring else (("Delete", False),)
        )
        for text, occurrence_only in choices:
            button = RoundedButton(
                text=text,
                bg_color=(0.80, 0.30, 0.30, 1),
                size_hint_y=None,
                height=dp(45)
            )
            button.bind(
                on_release=lambda _button, value=occurrence_only: delete(value)
            )
            content.add_widget(button)
        cancel_button = RoundedButton(
            text="Cancel",
            bg_color=SPINNER_BG,
            size_hint_y=None,
            height=dp(45)
        )
        cancel_button.bind(on_release=lambda *_: confirm_popup.dismiss())
        content.add_widget(cancel_button)
        confirm_popup.open()

    def show_could_not_complete(self, task, task_popup):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(16)
        )
        question = Label(
            text="Was it partially finished?",
            color=DARK_BLUE,
            font_size=dp(19),
            bold=True,
            size_hint_y=None,
            height=dp(36)
        )
        content.add_widget(question)

        choice_row = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(10)
        )
        no_button = RoundedButton(text="No", bg_color=SPINNER_BG)
        yes_button = RoundedButton(text="Yes", bg_color=(0.29, 0.55, 0.42, 1))
        choice_row.add_widget(no_button)
        choice_row.add_widget(yes_button)
        content.add_widget(choice_row)

        percentage_label = Label(
            text="How much was completed? Enter a percentage (1-99).",
            color=DARK_BLUE,
            size_hint_y=None,
            height=0,
            opacity=0
        )
        percentage_input = TextInput(
            hint_text="Percentage",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=0,
            font_size=dp(18),
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            foreground_color=DARK_BLUE,
            hint_text_color=(0.72, 0.66, 0.79, 1),
            cursor_color=TURQUOISE,
            opacity=0,
            disabled=True
        )
        content.add_widget(percentage_label)
        content.add_widget(percentage_input)
        error = Label(
            text="",
            color=(1, 0.55, 0.55, 1),
            size_hint_y=None,
            height=dp(26)
        )
        content.add_widget(error)
        outcome_popup = Popup(
            title="Task outcome",
            title_color=DARK_BLUE,
            content=content,
            size_hint=(0.88, 0.42),
            background_color=POPUP_BG,
            background="",
            separator_height=0
        )

        def save_outcome(partial_percent):
            self.task_manager.mark_could_not_complete(
                task,
                partial_percent
            )
            outcome_popup.dismiss()
            task_popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        no_button.bind(on_release=lambda *_: save_outcome(0))

        def show_percentage(*_):
            percentage_label.height = dp(32)
            percentage_label.opacity = 1
            percentage_input.height = dp(46)
            percentage_input.opacity = 1
            percentage_input.disabled = False
            percentage_input.focus = True
            outcome_popup.size_hint_y = None
            outcome_popup.height = Window.height * 0.56
            save_button.height = dp(44)
            save_button.opacity = 1
            save_button.disabled = False

        def save_partial(*_):
            try:
                percentage = int(percentage_input.text)
            except ValueError:
                error.text = "Enter a percentage from 1 to 99."
                return
            if not 1 <= percentage <= 99:
                error.text = "Enter a percentage from 1 to 99."
                return
            save_outcome(percentage)

        yes_button.bind(on_release=show_percentage)
        save_button = RoundedButton(
            text="Save",
            bg_color=TURQUOISE,
            size_hint_y=None,
            height=0,
            opacity=0,
            disabled=True
        )
        content.add_widget(save_button)
        save_button.bind(on_release=save_partial)
        outcome_popup.open()

    def show_add_task(self):
        self.show_task_form()

    def show_date_picker(self, initial_date, on_select):
        selected_month = [initial_date or date.today()]
        popup_content = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=dp(12)
        )
        month_header = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        month_label = Label(color=DARK_BLUE, bold=True, font_size=dp(19))
        previous = RoundedButton(
            text="<",
            bg_color=TURQUOISE,
            size_hint_x=None,
            width=dp(48)
        )
        next_button = RoundedButton(
            text=">",
            bg_color=TURQUOISE,
            size_hint_x=None,
            width=dp(48)
        )
        month_header.add_widget(previous)
        month_header.add_widget(month_label)
        month_header.add_widget(next_button)
        popup_content.add_widget(month_header)

        weekdays = GridLayout(cols=7, size_hint_y=None, height=dp(28))
        for weekday in ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"):
            weekdays.add_widget(Label(
                text=weekday,
                color=DARK_BLUE,
                font_size=dp(13)
            ))
        popup_content.add_widget(weekdays)
        days_grid = GridLayout(cols=7, spacing=dp(4))
        popup_content.add_widget(days_grid)
        date_popup = Popup(
            title="Choose a date",
            title_color=DARK_BLUE,
            content=popup_content,
            size_hint=(0.9, 0.72),
            background_color=POPUP_BG,
            background="",
            separator_color=TURQUOISE
        )

        def display_month(*_):
            month_start = selected_month[0].replace(day=1)
            month_label.text = month_start.strftime("%B %Y")
            days_grid.clear_widgets()
            weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
                month_start.year,
                month_start.month
            )
            days_grid.rows = len(weeks)
            for week in weeks:
                for day in week:
                    if day == 0:
                        days_grid.add_widget(Widget())
                        continue
                    chosen_date = date(month_start.year, month_start.month, day)
                    day_button = Button(
                        text=str(day),
                        background_normal="",
                        background_down="",
                        background_color=(
                            TURQUOISE if chosen_date == initial_date
                            else SPINNER_BG
                        ),
                        color=DARK_BLUE,
                        font_size=dp(16)
                    )
                    day_button.bind(
                        on_release=lambda _button, value=chosen_date:
                        (on_select(value), date_popup.dismiss())
                    )
                    days_grid.add_widget(day_button)

        def change_month(amount):
            current = selected_month[0]
            month_index = current.month - 1 + amount
            year = current.year + month_index // 12
            month = month_index % 12 + 1
            selected_month[0] = date(year, month, 1)
            display_month()

        previous.bind(on_release=lambda *_: change_month(-1))
        next_button.bind(on_release=lambda *_: change_month(1))
        display_month()
        date_popup.open()

    def show_task_form(self, task=None, due_date=None,
                       select_category=False):
        is_edit = task is not None
        selected_due_date = (
            date.fromisoformat(task["due_date"])
            if task and task.get("due_date")
            else due_date
        )
        if isinstance(selected_due_date, str):
            selected_due_date = date.fromisoformat(selected_due_date)
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=(dp(15), dp(22), dp(15), dp(15)),
            size_hint_y=None
        )
        content.bind(minimum_height=content.setter("height"))
        scroll = ResponsiveScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(5),
            scroll_type=["bars", "content"]
        )
        scroll.add_widget(content)
        popup_content = BoxLayout()
        with popup_content.canvas.before:
            Color(*POPUP_BG)
            popup_content.background_rect = RoundedRectangle(
                pos=popup_content.pos,
                size=popup_content.size,
                radius=[dp(18)]
            )
        popup_content.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        popup_content.add_widget(scroll)

        category_input = RoundedSpinner(
            text=(
                self.category
                if is_edit or not select_category
                else "Select category"
            ),
            values=tuple(TASKS),
            option_cls=CategorySpinnerOption
        )
        date_input = Button(
            text=(
                selected_due_date.strftime("%d %b %Y")
                if selected_due_date else "(optional)"
            ),
            background_normal="",
            background_down="",
            background_color=SPINNER_BG,
            color=DARK_BLUE,
            font_size=dp(15)
        )
        clear_date_button = Button(
            text="Clear",
            size_hint_x=None,
            width=dp(62),
            background_normal="",
            background_down="",
            background_color=(0.36, 0.25, 0.45, 1),
            color=DARK_BLUE,
            font_size=dp(14)
        )
        date_row_input = BoxLayout(spacing=dp(6))
        date_row_input.add_widget(date_input)
        date_row_input.add_widget(clear_date_button)

        def set_selected_date(value):
            nonlocal selected_due_date
            selected_due_date = value
            date_input.text = (
                value.strftime("%d %b %Y")
                if value else "(optional)"
            )

        date_input.bind(
            on_release=lambda *_: self.show_date_picker(
                selected_due_date,
                set_selected_date
            )
        )
        clear_date_button.bind(on_release=lambda *_: set_selected_date(None))

        name_input = TextInput(
            text=task.get("name", "") if task else "",
            hint_text="Task name",
            multiline=False,
            size_hint_y=None,
            height=dp(50),
            font_name="Roboto",
            font_size=dp(18),
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            foreground_color=DARK_BLUE,
            hint_text_color=(0.72, 0.66, 0.79, 1),
            cursor_color=TURQUOISE,
            padding=(dp(12), dp(14))
        )
        priority_input = RoundedSpinner(
            text=task.get("priority", "Select priority")
            if task else "Select priority",
            values=tuple(PRIORITY_COLORS),
            option_cls=PrioritySpinnerOption
        )
        priority_input.height = dp(58)
        current_stars = task.get("stars", 1) if task else 1
        stars_input = RoundedSpinner(
            text=f"{current_stars} star"
            f"{'s' if current_stars != 1 else ''}",
            values=tuple(
                f"{number} star{'s' if number != 1 else ''}"
                for number in range(1, 6)
            ),
            color=STAR_COLOR,
            option_cls=StarSpinnerOption
        )
        recurring_input = RecurringChoice(
            text="Yes" if task and task.get("recurring") else "No"
        )

        old_frequency = task.get("recurrence_days", 14) if task else 7
        recurrence_days_input = TextInput(
            text=str(old_frequency) if task and task.get("recurring") else "",
            hint_text="Number of days",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=dp(45),
            font_name="Roboto",
            font_size=dp(17),
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            foreground_color=DARK_BLUE,
            hint_text_color=(0.72, 0.66, 0.79, 1),
            cursor_color=TURQUOISE,
            padding=(dp(12), dp(12)),
            disabled=recurring_input.text != "Yes"
        )
        recurrence_row = BoxLayout(
            orientation="vertical",
            spacing=dp(5),
            size_hint_y=None,
            height=dp(70) if recurring_input.text == "Yes" else 0,
            opacity=1 if recurring_input.text == "Yes" else 0
        )
        recurrence_row.add_widget(
            Label(
                text="Repeat Every How Many Days?",
                color=DARK_BLUE,
                bold=True,
                size_hint_y=None,
                height=dp(24),
                halign="left"
            )
        )
        recurrence_row.add_widget(recurrence_days_input)

        def update_recurrence_visibility(instance, value):
            visible = value == "Yes"
            recurrence_row.height = dp(70) if visible else 0
            recurrence_row.opacity = 1 if visible else 0
            recurrence_days_input.disabled = not visible
            if not visible:
                recurrence_days_input.text = ""

        def defer_recurrence_visibility(instance, value):
            Clock.schedule_once(
                lambda _dt: update_recurrence_visibility(instance, value), 0
            )

        recurring_input.bind(text=defer_recurrence_visibility)

        carry_forward_input = CheckBox(
            active=task.get("carry_forward", False) if task else False,
            size_hint_x=None,
            width=dp(45)
        )
        carry_forward_row = BoxLayout(
            size_hint_y=None,
            height=dp(40)
        )
        carry_forward_row.add_widget(carry_forward_input)
        carry_forward_row.add_widget(
            Label(
                text="Push unfinished tasks to the next day",
                color=DARK_BLUE,
                font_size=dp(14)
            )
        )

        error = Label(
            color=(1, 0.55, 0.55, 1),
            size_hint_y=None,
            height=dp(25)
        )
        save_button = RoundedButton(
            text="Save Changes" if is_edit else "Add Task",
            bg_color=TURQUOISE,
            size_hint_y=None,
            height=dp(48)
        )

        content.add_widget(name_input)
        content.add_widget(self.create_row("Category?", category_input))
        content.add_widget(self.create_row(
            "Priority?", priority_input, row_height=dp(62)
        ))
        content.add_widget(self.create_row("Importance?", stars_input))
        content.add_widget(self.create_row("Date?", date_row_input))
        content.add_widget(self.create_row("Recurring?", recurring_input))
        content.add_widget(recurrence_row)
        content.add_widget(carry_forward_row)
        content.add_widget(error)
        content.add_widget(save_button)

        popup = Popup(
            title="",
            content=popup_content,
            size_hint=(0.88, 0.96),
            background_color=POPUP_BG,
            background="",
            title_color=DARK_BLUE,
            separator_color=TURQUOISE,
            separator_height=0
        )

        def save_task(instance):
            name = name_input.text.strip()
            if not name:
                error.text = "Enter a task name."
                return
            if category_input.text == "Select category":
                error.text = "Select a category."
                return
            if priority_input.text == "Select priority":
                error.text = "Select a priority."
                return

            recurring = recurring_input.text == "Yes"
            if recurring:
                if selected_due_date is None:
                    error.text = "Choose a start date for recurring tasks."
                    return
                try:
                    recurrence_days = int(recurrence_days_input.text)
                    if recurrence_days < 1:
                        raise ValueError
                except ValueError:
                    error.text = "Enter a number of days (minimum 1)."
                    return
            else:
                recurrence_days = 0

            stars = int(stars_input.text.split()[0])
            if is_edit:
                self.task_manager.update_task(
                    task,
                    name,
                    priority_input.text,
                    stars,
                    recurring,
                    recurrence_days,
                    carry_forward_input.active,
                    old_category=self.category,
                    new_category=category_input.text,
                    due_date=selected_due_date
                )
            else:
                self.task_manager.add_task(
                    category_input.text,
                    name,
                    priority_input.text,
                    stars,
                    recurring,
                    recurrence_days,
                    carry_forward_input.active,
                    due_date=selected_due_date
                )
            popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        save_button.bind(on_release=save_task)
        popup.open()

    def notify_tasks_changed(self):
        if self.on_tasks_changed:
            self.on_tasks_changed()

    @staticmethod
    def create_row(question, widget, row_height=dp(48)):
        row = BoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=row_height
        )
        label = Label(
            text=question,
            color=DARK_BLUE,
            bold=True,
            font_size=dp(16),
            size_hint_x=0.45,
            halign="left",
            valign="middle"
        )
        label.bind(size=label.setter("text_size"))
        widget.size_hint_x = 0.55
        row.add_widget(label)
        row.add_widget(widget)
        return row

    def refresh_task_list(self):
        self.task_list.clear_widgets()
        tasks = self.task_manager.get_tasks(self.category)
        if not tasks:
            self.task_list.add_widget(Label(
                text="No open tasks in this category.",
                color=(0.72, 0.66, 0.79, 1),
                size_hint_y=None,
                height=dp(60)
            ))
            return
        for task in tasks:
            self.task_list.add_widget(
                TaskRow(
                    task,
                    lambda selected_task=task:
                    self.show_task_info(selected_task)
                )
            )

    def complete_task(self, task):
        self.task_manager.complete_task(task)
        self.refresh_task_list()
        self.notify_tasks_changed()
