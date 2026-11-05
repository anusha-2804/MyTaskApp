
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle
from task_manager import TaskManager

from ui_components import RoundedButton
from task_data import TASKS, PRIORITY_COLORS


TURQUOISE = (0.10, 0.57, 0.59, 1)
DARK_BLUE = (0.10, 0.30, 0.33, 1)


class CategoryScreen(BoxLayout):

    def __init__(self, category, on_back, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            **kwargs
        )

        self.category = category
        self.on_back = on_back

        self.task_manager = TaskManager()
        
        # Set the category screen background
        with self.canvas.before:
            Color(0.95, 0.98, 0.98, 1)
            self.bg_rect = Rectangle(
                pos=self.pos,
                size=self.size
            )

        self.bind(
            pos=lambda instance, value:
                setattr(self.bg_rect, "pos", value),
            size=lambda instance, value:
                setattr(self.bg_rect, "size", value)
        )

        # Header
        header = BoxLayout(
            size_hint_y=None,
            height=dp(55),
            spacing=dp(10)
        )

        back_button = RoundedButton(
            text="< Back",
            size_hint_x=0.3,
            bg_color=TURQUOISE
        )

        back_button.bind(
            on_release=lambda x: self.on_back()
        )

        title = Label(
            text=category,
            font_size=dp(21),
            bold=True,
            color=TURQUOISE
        )

        header.add_widget(back_button)
        header.add_widget(title)

        self.add_widget(header)

        # Task heading
        heading = Label(
            text="YOUR TASKS",
            color=DARK_BLUE,
            bold=True,
            font_size=dp(14),
            size_hint_y=None,
            height=dp(35),
            halign="left"
        )

        heading.bind(size=heading.setter("text_size"))

        self.add_widget(heading)

        # Scrollable task list
        scroll = ScrollView()

        self.task_list = GridLayout(
            cols=1,
            spacing=dp(12),
            size_hint_y=None
        )

        self.task_list.bind(
            minimum_height=self.task_list.setter("height")
        )

        # Load predefined tasks
        self.refresh_task_list()


        scroll.add_widget(self.task_list)
        self.add_widget(scroll)

        # Add task button (functionality comes next)
        add_button = RoundedButton(
            text="+ Add a task",
            bg_color=TURQUOISE,
            size_hint_y=None,
            height=dp(55)
        )

        add_button.bind(
            on_release=lambda x: self.show_add_message()
        )

        self.add_widget(add_button)

    def show_task_info(self, task):

        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(10)
        )

        completed = task.get("completed", False)

        if completed:
            status = Label(
                text="This task is completed!",
                color=DARK_BLUE
            )
            content.add_widget(status)

        else:
            status = Label(
                text="Priority: " + task["priority"],
                color=DARK_BLUE
            )
            content.add_widget(status)

            complete_button = RoundedButton(
                text="Mark as completed",
                bg_color=TURQUOISE,
                size_hint_y=None,
                height=dp(45)
            )

            content.add_widget(complete_button)

        close_button = RoundedButton(
            text="Close",
            bg_color=(0.80, 0.83, 0.83, 1),
            text_color=DARK_BLUE,
            size_hint_y=None,
            height=dp(45)
        )

        content.add_widget(close_button)

        popup = Popup(
            title=task["name"],
            content=content,
            size_hint=(0.85, 0.4)
        )

        close_button.bind(on_release=popup.dismiss)

        if not completed:
            complete_button.bind(
                on_release=lambda instance: (
                    self.complete_task(task),
                    popup.dismiss()
                )
            )

        popup.open()

    def show_add_message(self):

        popup = Popup(
            title="Add a task",
            content=Label(
                text="We'll add the task creation form next!",
                color=DARK_BLUE
            ),
            size_hint=(0.8, 0.3)
        )

        popup.open()

    def refresh_task_list(self):

        self.task_list.clear_widgets()

        tasks = self.task_manager.get_tasks(self.category)

        for task in tasks:

            completed = task.get("completed", False)

            if completed:
                color = (0.80, 0.83, 0.83, 1)
                text_color = (0.45, 0.48, 0.48, 1)
            else:
                color = PRIORITY_COLORS[task["priority"]]
                text_color = DARK_BLUE

            button = RoundedButton(
                text=f'{task["name"]}\n{task["priority"]}',
                bg_color=color,
                text_color=text_color,
                size_hint_y=None,
                height=dp(75),
                font_size=dp(14)
            )

            button.bind(
                on_release=lambda instance, t=task:
                    self.show_task_info(t)
            )

            self.task_list.add_widget(button)


    def complete_task(self, task):

        self.task_manager.complete_task(task)
        self.refresh_task_list()


