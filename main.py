
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp

from ui_components import RoundedButton
from category_screen import CategoryScreen
from calendar_screen import CalendarScreen


TURQUOISE = (0.10, 0.57, 0.59, 1)
DARK_BLUE = (0.10, 0.30, 0.33, 1)
LIGHT_BG = (0.95, 0.98, 0.98, 1)
LIGHT_TURQUOISE = (0.87, 0.95, 0.95, 1)


class MyTaskApp(App):

    def build(self):

        self.root_container = BoxLayout(
            orientation="vertical"
        )

        self.show_home()

        return self.root_container

    def show_home(self):

        self.root_container.clear_widgets()

        main = BoxLayout(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(15)
        )

        with main.canvas.before:
            Color(*LIGHT_BG)
            self.bg_rect = RoundedRectangle(
                pos=main.pos,
                size=main.size
            )

        main.bind(
            pos=lambda instance, value:
                setattr(self.bg_rect, "pos", value),
            size=lambda instance, value:
                setattr(self.bg_rect, "size", value)
        )

        # App title
        header = Label(
            text="My Tasks",
            font_size=dp(30),
            bold=True,
            color=TURQUOISE,
            size_hint_y=None,
            height=dp(55),
            halign="left"
        )

        header.bind(size=header.setter("text_size"))
        main.add_widget(header)

        subtitle = Label(
            text="A little progress every day.",
            font_size=dp(14),
            color=DARK_BLUE,
            size_hint_y=None,
            height=dp(25),
            halign="left"
        )

        subtitle.bind(size=subtitle.setter("text_size"))
        main.add_widget(subtitle)

        # Tomorrow and This Week
        schedule = BoxLayout(
            spacing=dp(12),
            size_hint_y=None,
            height=dp(65)
        )

        tomorrow = RoundedButton(text="Tomorrow")
        this_week = RoundedButton(text="This Week")

        tomorrow.bind(
            on_release=lambda x:
                self.show_message(
                    "Tomorrow",
                    "We'll build this feature next."
                )
        )

        this_week.bind(
            on_release=lambda x:
                self.show_message(
                    "This Week",
                    "We'll build this feature next."
                )
        )

        schedule.add_widget(tomorrow)
        schedule.add_widget(this_week)

        main.add_widget(schedule)

        # Category heading
        heading = Label(
            text="MY CATEGORIES",
            font_size=dp(14),
            bold=True,
            color=DARK_BLUE,
            size_hint_y=None,
            height=dp(35),
            halign="left"
        )

        heading.bind(size=heading.setter("text_size"))
        main.add_widget(heading)

        # Category buttons
        categories = [
            "Cleaning Chores",
            "Finances",
            "Shopping",
            "Self-Wellness",
            "Miscellaneous Chores"
        ]

        for category in categories:

            button = RoundedButton(
                text=category,
                bg_color=LIGHT_TURQUOISE,
                text_color=DARK_BLUE,
                size_hint_y=None,
                height=dp(58)
            )

            button.bind(
                on_release=lambda instance, c=category:
                    self.show_category(c)
            )

            main.add_widget(button)

        # Bottom navigation
        bottom = BoxLayout(
            spacing=dp(12),
            size_hint_y=None,
            height=dp(55)
        )

        calendar_btn = RoundedButton(text="Calendar")
        history_btn = RoundedButton(text="History")

        calendar_btn.bind(
            on_release=lambda x: self.show_calendar()
        )

        history_btn.bind(
            on_release=lambda x:
                self.show_message(
                    "History",
                    "Your completed tasks will appear here."
                )
        )

        bottom.add_widget(calendar_btn)
        bottom.add_widget(history_btn)

        main.add_widget(bottom)

        self.root_container.add_widget(main)

    def show_category(self, category):

        self.root_container.clear_widgets()

        screen = CategoryScreen(
            category=category,
            on_back=self.show_home
        )

        self.root_container.add_widget(screen)

    def show_calendar(self):

        self.root_container.clear_widgets()

        # Main calendar container
        container = BoxLayout(
            orientation="vertical",
            spacing=dp(5)
        )

        # Header with back button
        header = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            padding=[dp(16), dp(5)],
            spacing=dp(10)
        )

        back_button = RoundedButton(
            text="< Back",
            bg_color=TURQUOISE,
            size_hint_x=0.3
        )

        back_button.bind(
            on_release=lambda x: self.show_home()
        )

        title = Label(
            text="Calendar",
            color=TURQUOISE,
            font_size=dp(21),
            bold=True
        )

        header.add_widget(back_button)
        header.add_widget(title)

        container.add_widget(header)

        # Calendar interface
        calendar_screen = CalendarScreen()
        container.add_widget(calendar_screen)

        self.root_container.add_widget(container)    

    def show_message(self, title, message):

        popup = Popup(
            title=title,
            content=Label(
                text=message,
                color=DARK_BLUE
            ),
            size_hint=(0.8, 0.3)
        )

        popup.open()


if __name__ == "__main__":
    MyTaskApp().run()
