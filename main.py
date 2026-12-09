import os
from datetime import date

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.carousel import Carousel
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

from calendar_screen import CalendarScreen
from category_screen import CategoryScreen
from notes_screen import NotesScreen
from personal_data_backup import PersonalDataBackup
from planning_screen import PlanningScreen
from progress_screen import ProgressTrackerScreen
from task_data import CATEGORY_COLORS, TASKS, display_category_name
from task_manager import TaskManager
from task_widgets import TaskRow
from time_off import (
    configure_storage, elapsed_days_excluding_time_off, is_day_off
)
from ui_components import (
    CloseablePopup as Popup, ResponsiveScrollView, RoundedButton
)

BACKGROUND = (0.09, 0.05, 0.15, 1)
SURFACE = (0.16, 0.10, 0.24, 1)
PURPLE = (0.55, 0.36, 0.78, 1)
TEXT = (0.95, 0.92, 1, 1)
MUTED = (0.72, 0.66, 0.79, 1)


def overdue_task_reminders(today=None):
    today = today or date.today()
    if is_day_off(today):
        return []
    reminders_by_task = {}
    for tasks in TASKS.values():
        for task in tasks:
            if (
                task.get("cancelled")
                or task.get("completed")
                or task.get("could_not_complete")
                or (
                    task.get("recurring")
                    and not task.get("recurrence_instance")
                )
            ):
                continue
            original_value = (
                task.get("original_due_date") or task.get("due_date")
            )
            current_value = task.get("due_date")
            try:
                original = date.fromisoformat(original_value)
                current = date.fromisoformat(current_value)
            except (TypeError, ValueError):
                continue
            if is_day_off(original) or is_day_off(current):
                continue
            if original > today and current > today:
                continue
            delayed_days = max(
                elapsed_days_excluding_time_off(original, today),
                elapsed_days_excluding_time_off(original, current)
            )
            priority = (
                task.get("original_priority") or task.get("priority")
            )
            threshold = 2 if priority == "Urgent + Important" else 4
            if delayed_days > threshold:
                key = task.get("recurrence_id") or task.get("task_id") or id(task)
                previous = reminders_by_task.get(key)
                if previous is None or delayed_days > previous[0]:
                    reminders_by_task[key] = (delayed_days, task)
    return sorted(
        reminders_by_task.values(),
        key=lambda item: (-item[0], item[1].get("name", ""))
    )


class IconButton(Button):
    def __init__(self, icon, callback, **kwargs):
        labels = {
            "today": "Today",
            "tasks": "Tasks",
            "calendar": "Calendar",
            "progress": "Progress",
            "planning": "Planning",
            "notes": "Notes"
        }
        super().__init__(
            text=labels.get(icon, ""),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            font_size=dp(9),
            halign="center",
            valign="bottom",
            **kwargs
        )
        self.icon = icon
        self.icon_color = MUTED
        self.bind(pos=self.redraw_icon, size=self.redraw_icon)
        self.bind(size=lambda *_: setattr(self, "text_size", self.size))
        self.text_size = self.size
        self.bind(on_release=lambda *_: callback())
        self.redraw_icon()

    def redraw_icon(self, *_):
        self.canvas.after.clear()
        if self.width <= 0 or self.height <= 0:
            return
        cx, cy = self.center_x, self.center_y + dp(8)
        size = min(dp(18), self.width * 0.3, self.height * 0.32)
        with self.canvas.after:
            Color(*self.icon_color)
            if self.icon == "tasks":
                for offset in (-size * 0.55, 0, size * 0.55):
                    y = cy + offset
                    Line(points=(cx - size * 0.78, y, cx - size * 0.58, y - size * 0.16,
                                 cx - size * 0.34, y + size * 0.2), width=dp(1.7))
                    Line(points=(cx - size * 0.12, y, cx + size * 0.78, y),
                         width=dp(1.7))
            elif self.icon == "today":
                Line(points=(cx - size, cy, cx, cy + size * 0.85,
                             cx + size, cy), width=dp(1.8))
                Line(points=(cx - size * 0.72, cy - size * 0.2,
                             cx - size * 0.72, cy - size,
                             cx + size * 0.72, cy - size,
                             cx + size * 0.72, cy - size * 0.2),
                     width=dp(1.8), close=True)
                Line(rectangle=(cx - size * 0.22, cy - size,
                                size * 0.44, size * 0.62),
                     width=dp(1.5))
            elif self.icon == "calendar":
                Line(
                    points=(cx - size, cy - size * 0.82,
                            cx + size, cy - size * 0.82,
                            cx + size, cy + size * 0.82,
                            cx - size, cy + size * 0.82),
                    width=dp(1.7),
                    close=True
                )
                Line(points=(cx - size, cy + size * 0.28,
                             cx + size, cy + size * 0.28), width=dp(1.7))
                for offset in (-size * 0.48, size * 0.48):
                    Line(points=(cx + offset, cy + size * 0.98,
                                 cx + offset, cy + size * 0.62), width=dp(1.7))
                for x_offset in (-size * 0.45, 0, size * 0.45):
                    for y_offset in (-size * 0.18, -size * 0.52):
                        Ellipse(pos=(cx + x_offset - dp(1.2),
                                     cy + y_offset - dp(1.2)),
                                size=(dp(2.4), dp(2.4)))
            elif self.icon == "progress":
                Line(points=(cx - size, cy - size, cx - size, cy + size,
                             cx + size, cy + size), width=dp(1.7))
                for x_offset, bar_height in ((-size * 0.52, size * 0.7),
                                             (0, size * 1.25),
                                             (size * 0.52, size * 0.95)):
                    Line(points=(cx + x_offset, cy - size * 0.86,
                                 cx + x_offset, cy - size * 0.86 + bar_height),
                         width=dp(3))
            elif self.icon == "planning":
                Line(
                    points=(cx - size * 0.78, cy + size * 0.62,
                            cx + size * 0.78, cy + size * 0.62,
                            cx + size * 0.78, cy - size * 0.72,
                            cx - size * 0.78, cy - size * 0.72),
                    width=dp(1.6), close=True
                )
                Line(points=(cx - size * 0.42, cy + size * 0.20,
                             cx - size * 0.08, cy - size * 0.12,
                             cx + size * 0.48, cy + size * 0.30),
                     width=dp(1.8))
            elif self.icon == "notes":
                Line(points=(
                    cx - size * 0.68, cy - size,
                    cx + size * 0.25, cy - size,
                    cx + size * 0.68, cy - size * 0.56,
                    cx + size * 0.68, cy + size,
                    cx - size * 0.68, cy + size
                ), width=dp(1.7), close=True)
                Line(points=(
                    cx + size * 0.25, cy - size,
                    cx + size * 0.25, cy - size * 0.56,
                    cx + size * 0.68, cy - size * 0.56
                ), width=dp(1.5))
                for y_offset in (size * 0.35, 0, -size * 0.35):
                    Line(points=(cx - size * 0.38, cy + y_offset,
                                 cx + size * 0.38, cy + y_offset),
                         width=dp(1.2))
            elif self.icon in ("left", "right"):
                direction = -1 if self.icon == "left" else 1
                Line(points=(cx + direction * size * 0.45, cy + size * 0.75,
                             cx - direction * size * 0.35, cy,
                             cx + direction * size * 0.45, cy - size * 0.75),
                     width=dp(2), joint="miter")


class CategoryTile(Button):
    def __init__(self, category, illustration, tile_color):
        super().__init__(
            text=display_category_name(category),
            color=TEXT,
            font_name="Roboto",
            font_size=dp(17),
            bold=True,
            halign="center",
            valign="bottom",
            background_normal="",
            background_down="",
            background_color=tile_color
        )
        self.illustration = illustration
        self.bind(pos=self.redraw_illustration, size=self.redraw_illustration)
        self.bind(size=self.layout_text)
        self.layout_text()
        self.redraw_illustration()

    def layout_text(self, *_):
        self.text_size = (max(0, self.width - dp(16)), self.height * 0.42)

    def redraw_illustration(self, *_):
        self.canvas.after.clear()
        if self.width <= 0 or self.height <= 0:
            return
        cx = self.center_x
        cy = self.y + self.height * 0.69
        size = min(dp(20), self.width * 0.17, self.height * 0.18)
        with self.canvas.after:
            Color(0.98, 0.95, 1, 0.95)
            if self.illustration == "sparkle":
                bottle_x = cx - size * 0.72
                Line(points=(
                    bottle_x - size * 0.25, cy - size * 0.72,
                    bottle_x - size * 0.30, cy + size * 0.35,
                    bottle_x - size * 0.16, cy + size * 0.55,
                    bottle_x + size * 0.24, cy + size * 0.55,
                    bottle_x + size * 0.34, cy + size * 0.38,
                    bottle_x + size * 0.29, cy - size * 0.72,
                    bottle_x - size * 0.25, cy - size * 0.72
                ), width=dp(1.7), close=True)
                Line(points=(
                    bottle_x - size * 0.17, cy - size * 0.72,
                    bottle_x - size * 0.12, cy - size * 0.98,
                    bottle_x + size * 0.26, cy - size * 0.98,
                    bottle_x + size * 0.42, cy - size * 0.85,
                    bottle_x + size * 0.70, cy - size * 0.85,
                    bottle_x + size * 0.70, cy - size * 0.68,
                    bottle_x + size * 0.31, cy - size * 0.68
                ), width=dp(1.7), close=True)
                Line(points=(bottle_x + size * 0.70, cy - size * 0.78,
                             bottle_x + size * 0.93, cy - size * 0.78),
                     width=dp(1.4))
                for x, y, radius in (
                    (cx + size * 0.65, cy, size * 0.78),
                    (cx + size * 0.08, cy - size * 0.30, size * 0.34)
                ):
                    Line(points=(x, y + radius, x, y - radius), width=dp(2))
                    Line(points=(x - radius, y, x + radius, y), width=dp(2))
                    Line(points=(x - radius * 0.55, y - radius * 0.55,
                                 x + radius * 0.55, y + radius * 0.55), width=dp(1.5))
                    Line(points=(x - radius * 0.55, y + radius * 0.55,
                                 x + radius * 0.55, y - radius * 0.55), width=dp(1.5))
            elif self.illustration == "finance":
                for offset_x, offset_y in (
                    (-size * 0.20, -size * 0.12),
                    (size * 0.14, size * 0.10)
                ):
                    x = cx + offset_x
                    y = cy + offset_y
                    Line(rectangle=(
                        x - size * 0.78, y - size * 0.42,
                        size * 1.56, size * 0.84
                    ), width=dp(1.8))
                    Line(ellipse=(
                        x - size * 0.22, y - size * 0.22,
                        size * 0.44, size * 0.44
                    ), width=dp(1.4))
                    for side in (-1, 1):
                        Line(points=(
                            x + side * size * 0.58, y - size * 0.20,
                            x + side * size * 0.58, y + size * 0.20
                        ), width=dp(1.2))
            elif self.illustration == "bag":
                Line(points=(cx - size, cy + size * 0.7,
                             cx + size, cy + size * 0.7,
                             cx + size * 0.86, cy - size * 0.7,
                             cx - size * 0.86, cy - size * 0.7),
                     width=dp(1.8), close=True)
                Line(points=(cx - size * 0.48, cy + size * 0.75,
                             cx - size * 0.35, cy + size * 1.12,
                             cx + size * 0.35, cy + size * 1.12,
                             cx + size * 0.48, cy + size * 0.75),
                     width=dp(2))
            elif self.illustration == "wellness":
                Line(circle=(cx, cy, size * 0.92), width=dp(1.8))
                for eye_x in (-size * 0.34, size * 0.34):
                    eye_points = []
                    for step in range(7):
                        t = -1 + step / 3
                        eye_points.extend((
                            cx + eye_x + t * size * 0.14,
                            cy + size * 0.12 + (1 - t * t) * size * 0.10
                        ))
                    Line(points=eye_points, width=dp(1.8))
                smile_points = []
                for step in range(9):
                    t = -1 + step / 4
                    smile_points.extend((
                        cx + t * size * 0.40,
                        cy - size * 0.18 - (1 - t * t) * size * 0.20
                    ))
                Line(points=smile_points, width=dp(1.8))
            else:
                for offset in (-size * 0.65, 0, size * 0.65):
                    y = cy + offset
                    Line(rectangle=(cx - size, y - size * 0.2,
                                    size * 0.4, size * 0.4),
                         width=dp(1.6))
                    Line(points=(cx - size * 0.35, y,
                                 cx + size, y), width=dp(1.8))


class TodayTaskList(GridLayout):
    def __init__(self, on_reorder, **kwargs):
        super().__init__(cols=1, spacing=dp(10), size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.ordered_rows = []
        self.on_reorder = on_reorder
        self.drag_touch = None
        self.drag_row = None
        self.dragged = False

    def set_rows(self, rows):
        self.ordered_rows = rows
        self.clear_widgets()
        for row in self.ordered_rows:
            self.add_widget(row)

    def begin_drag(self, row, touch):
        if row not in self.ordered_rows:
            return False
        self.drag_touch = touch
        self.drag_row = row
        self.dragged = False
        touch.grab(row.drag_handle)
        return True

    def move_drag(self, touch):
        if self.drag_row is None:
            return
        if abs(touch.y - touch.oy) > dp(5):
            self.dragged = True
        if not self.dragged:
            return

        source_index = self.ordered_rows.index(self.drag_row)
        target_index = sum(1 for row in self.ordered_rows if touch.y < row.center_y)
        target_index = min(target_index, len(self.ordered_rows) - 1)
        if source_index != target_index:
            self.ordered_rows.pop(source_index)
            self.ordered_rows.insert(target_index, self.drag_row)
            self.clear_widgets()
            for row in self.ordered_rows:
                self.add_widget(row)
            self.do_layout()

    def end_drag(self, touch):
        if self.dragged:
            self.on_reorder(self.ordered_rows)
        self.drag_touch = None
        self.drag_row = None
        self.dragged = False


class TodayTaskDragHandle(Widget):
    def __init__(self, task_list, row, **kwargs):
        super().__init__(size_hint_x=None, width=dp(42), **kwargs)
        self.task_list = task_list
        self.row = row
        self.bind(pos=self.redraw_handle, size=self.redraw_handle)

    def redraw_handle(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*MUTED)
            for row in range(3):
                for column in range(2):
                    Ellipse(
                        pos=(self.x + dp(12) + column * dp(8),
                             self.center_y - dp(9) + row * dp(8)),
                        size=(dp(3), dp(3))
                    )

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.task_list.begin_drag(self.row, touch)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self.task_list.move_drag(touch)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.task_list.end_drag(touch)
            return True
        return super().on_touch_up(touch)


class TodayTaskRow(BoxLayout):
    def __init__(self, task, on_open, task_list, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=dp(4),
            size_hint_y=None,
            height=dp(76),
            **kwargs
        )
        self.task = task
        self.drag_handle = TodayTaskDragHandle(task_list, self)
        self.add_widget(self.drag_handle)
        self.add_widget(TaskRow(task, on_open))


class TodayTaskScrollView(ResponsiveScrollView):
    def __init__(self, task_list, **kwargs):
        super().__init__(**kwargs)
        self.task_list = task_list

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            for row in self.task_list.ordered_rows:
                if (
                    isinstance(row, TodayTaskRow)
                    and row.drag_handle.collide_point(*touch.pos)
                ):
                    self.task_list.begin_drag(row, touch)
                    return True
        return super().on_touch_down(touch)


class TouchRoutedCarousel(Carousel):
    def _change_touch_mode(self, *args):
        touch = self._touch
        if touch is None:
            return
        touch_data = touch.ud.get(self._get_uid())
        if touch_data is None or touch_data["mode"] != "unknown":
            return super()._change_touch_mode(*args)

        self._start_animation()
        touch.ungrab(self)
        self._touch = None
        current_position = touch.pos
        touch.pos = (touch.ox, touch.oy)
        try:
            super(Carousel, self).on_touch_down(touch)
        finally:
            touch.pos = current_position

    def on_touch_move(self, touch):
        if self._touch is touch and not self.touch_mode_change:
            touch_data = touch.ud.get(self._get_uid())
            if (
                touch_data is not None
                and touch_data["mode"] == "unknown"
                and self.direction in ("right", "left")
                and abs(touch.y - touch.oy) > self.scroll_distance
                and abs(touch.y - touch.oy) + 0.5
                >= abs(touch.x - touch.ox)
                and self._touch_over_vertical_scroll(touch.pos)
            ):
                self.touch_mode_change = True
                self._change_touch_mode()
        return super().on_touch_move(touch)

    def _touch_over_vertical_scroll(self, position):
        if self.index is None:
            return False
        slide = self.slides[self.index]
        for widget in slide.walk():
            if (
                not isinstance(widget, ScrollView)
                or not widget.do_scroll_y
                or widget._viewport is None
                or widget._viewport.height <= widget.height
            ):
                continue
            left, bottom = widget.to_window(widget.x, widget.y)
            if (
                left <= position[0] <= left + widget.width
                and bottom <= position[1] <= bottom + widget.height
            ):
                return True
        return False


class MyTaskApp(App):
    def build(self):
        if platform == "android":
            Window.softinput_mode = "resize"
            Window.bind(on_keyboard=self.handle_back_button)
            self._back_handler_bound = True
        TaskManager.configure_storage(
            os.path.join(self.user_data_dir, "task_history.json")
        )
        configure_storage(os.path.join(self.user_data_dir, "days_off.json"))
        self.task_manager = TaskManager()
        self.backup_controller = PersonalDataBackup(
            self.user_data_dir,
            on_restored=self.refresh_after_backup_restore,
            on_message=self.show_backup_message
        )
        self.root_container = BoxLayout(orientation="vertical")
        self.carousel = TouchRoutedCarousel(direction="right", loop=False)
        self.progress_page = None
        self.planning_page = None
        self._calendar_date_stale = False
        self._progress_date_stale = False
        self._planning_date_stale = False
        self.carousel.add_widget(self.build_today_page())
        self.carousel.add_widget(self.build_categories_page())
        self.carousel.add_widget(CalendarScreen(on_tasks_changed=self.refresh_all))
        self.carousel.add_widget(self.build_progress_page())
        self.carousel.add_widget(self.build_planning_page())
        self.notes_page = NotesScreen(
            self.user_data_dir,
            on_export_backup=self.backup_controller.export_backup,
            on_restore_backup=self.backup_controller.restore_backup
        )
        self.carousel.add_widget(self.notes_page)
        self.carousel.bind(index=self.update_navigation)
        self.root_container.add_widget(self.carousel)
        self.root_container.add_widget(self.build_navigation())
        return self.root_container

    def on_start(self):
        Clock.schedule_once(self.show_launch_reminders, 0.4)

    def on_pause(self):
        self._paused_on = date.today()
        return True

    def on_resume(self):
        paused_on = getattr(self, "_paused_on", None)
        today = date.today()
        if paused_on is None or paused_on == today:
            return

        self._paused_on = today
        self._calendar_date_stale = True
        self._progress_date_stale = True
        self._planning_date_stale = True
        Clock.schedule_once(self.refresh_after_date_change, 0.2)
        Clock.schedule_once(self.show_launch_reminders, 0.4)

    def refresh_after_date_change(self, *_):
        self.refresh_today()
        self._refresh_visible_date_dependent_page()

    def _refresh_visible_date_dependent_page(self):
        if not hasattr(self, "carousel"):
            return
        page_index = self.carousel.index
        if page_index == 2 and self._calendar_date_stale:
            self.carousel.slides[2].update_calendar()
            self._calendar_date_stale = False
        elif page_index == 3 and self._progress_date_stale:
            self._refresh_analytics_page(
                self.progress_page, "_progress_date_stale"
            )
        elif page_index == 4 and self._planning_date_stale:
            self._refresh_analytics_page(
                self.planning_page, "_planning_date_stale"
            )

    def _refresh_analytics_page(self, page, stale_attribute):
        if page is None:
            return
        scroll_y = page.scroll.scroll_y
        page.refresh()
        setattr(self, stale_attribute, False)
        Clock.schedule_once(
            lambda _dt: setattr(page.scroll, "scroll_y", scroll_y), 0
        )

    def on_stop(self):
        if getattr(self, "_back_handler_bound", False):
            Window.unbind(on_keyboard=self.handle_back_button)

    def handle_back_button(self, _window, key, *_args):
        if key != 27:
            return False
        if Window.keyboard_height > 0:
            return False
        for child in reversed(Window.children):
            if isinstance(child, Popup):
                child.dismiss()
                return True
        if self.carousel.index == 1:
            category_screen = next(
                (
                    child for child in self.categories_page.children
                    if isinstance(child, CategoryScreen)
                ),
                None
            )
            if category_screen is not None:
                self.show_categories()
                return True
        if self.carousel.index == 5 and self.notes_page.editing:
            self.notes_page.show_note_list(refresh=False)
            return True
        if self.carousel.index != 0:
            self.show_home()
            return True
        return False

    def refresh_after_backup_restore(self):
        self.notes_page.load_notes()
        self.notes_page.show_note_list()
        self.show_categories()
        self.refresh_all()

    def show_backup_message(self, message):
        content = BoxLayout(
            orientation="vertical", spacing=dp(12), padding=dp(16)
        )
        label = Label(text=message, color=TEXT, halign="left", valign="middle")
        label.bind(size=label.setter("text_size"))
        content.add_widget(label)
        close_button = Button(
            text="OK",
            size_hint_y=None,
            height=dp(44),
            background_normal="",
            background_color=PURPLE,
            color=TEXT
        )
        content.add_widget(close_button)
        popup = Popup(
            title="MyTaskApp",
            content=content,
            size_hint=(0.9, 0.36),
            auto_dismiss=True
        )
        close_button.bind(on_release=popup.dismiss)
        popup.open()

    def show_launch_reminders(self, *_):
        reminders = overdue_task_reminders()
        if not reminders:
            return

        messages = []
        for days, task in reminders:
            if task.get("original_priority") == "Urgent + Important" or (
                task.get("priority") == "Urgent + Important"
            ):
                messages.append(
                    f"{task.get('name', 'This task')} has been waiting "
                    f"{days} days. If you have the capacity, taking one small "
                    "step today may help you feel more settled."
                )
            else:
                messages.append(
                    f"{task.get('name', 'This task')} has been postponed "
                    f"for {days} days. You deserve a little breathing room—"
                    "consider choosing one manageable next step."
                )
        content = BoxLayout(
            orientation="vertical", spacing=dp(12), padding=dp(18)
        )
        content.add_widget(Label(
            text="A gentle check-in",
            color=TEXT, font_size=dp(20), bold=True,
            size_hint_y=None, height=dp(34)
        ))
        message = Label(
            text="\n\n".join(messages),
            color=TEXT, font_size=dp(15),
            halign="left", valign="middle"
        )
        message.bind(size=message.setter("text_size"))
        content.add_widget(message)
        close_button = Button(
            text="Got it",
            size_hint_y=None,
            height=dp(44),
            background_normal="",
            background_color=PURPLE,
            color=TEXT
        )
        content.add_widget(close_button)
        popup = Popup(
            title="",
            content=content,
            size_hint=(0.9, 0.72),
            background_color=SURFACE,
            separator_height=0,
            auto_dismiss=False
        )
        close_button.bind(on_release=popup.dismiss)
        popup.open()

    @staticmethod
    def make_page():
        page = BoxLayout(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(14)
        )
        with page.canvas.before:
            Color(*BACKGROUND)
            page.background_rect = Rectangle(pos=page.pos, size=page.size)
        page.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        return page

    def build_today_page(self):
        page = self.make_page()
        heading = Label(
            text="Here's Your Day Ahead Today!",
            color=TEXT,
            font_name="Roboto",
            font_size=dp(31),
            bold=True,
            size_hint_y=None,
            height=dp(82),
            halign="center",
            valign="middle"
        )
        heading.bind(size=heading.setter("text_size"))
        page.add_widget(heading)
        date_label = Label(
            text=date.today().strftime("%A, %d %B %Y"),
            color=MUTED,
            font_size=dp(17),
            size_hint_y=None,
            height=dp(28),
            halign="center"
        )
        date_label.bind(size=date_label.setter("text_size"))
        self.today_date_label = date_label
        page.add_widget(date_label)
        add_button = RoundedButton(
            text="+ Add a Task",
            bg_color=PURPLE,
            size_hint_y=None,
            height=dp(44)
        )
        add_button.bind(on_release=lambda *_: self.show_today_add_task())
        page.add_widget(add_button)
        self.today_list = TodayTaskList(on_reorder=self.save_today_order)
        self.today_scroll = TodayTaskScrollView(
            self.today_list, do_scroll_x=False
        )
        self.today_scroll.add_widget(self.today_list)
        page.add_widget(self.today_scroll)
        self.refresh_today()
        return page

    def show_today_add_task(self):
        task_screen = CategoryScreen(
            category=next(iter(TASKS)),
            on_back=lambda: None,
            on_tasks_changed=self.refresh_all
        )
        task_screen.show_task_form(
            due_date=date.today(),
            select_category=True
        )

    def refresh_today(self, *_):
        if not hasattr(self, "today_list"):
            return
        if hasattr(self, "today_date_label"):
            self.today_date_label.text = date.today().strftime(
                "%A, %d %B %Y"
            )
        self.today_list.clear_widgets()
        tasks = self.task_manager.get_tasks_for_date(date.today())
        tasks = sorted(
            enumerate(tasks),
            key=lambda indexed: (
                indexed[1][1].get("today_order_date") != date.today().isoformat(),
                indexed[1][1].get("today_order", indexed[0])
            )
        )
        if not tasks:
            self.today_list.set_rows([])
            self.today_list.add_widget(Label(
                text="No tasks scheduled for today.",
                color=MUTED,
                size_hint_y=None,
                height=dp(60)
            ))
            return
        rows = []
        for _, (category, task) in tasks:
            rows.append(TodayTaskRow(
                task,
                lambda c=category, t=task: self.show_task_info(c, t),
                self.today_list
            ))
        self.today_list.set_rows(rows)

    @staticmethod
    def save_today_order(rows):
        today_key = date.today().isoformat()
        for index, row in enumerate(rows):
            row.task["today_order"] = index
            row.task["today_order_date"] = today_key

    def build_categories_page(self):
        self.categories_page = self.make_page()
        self.show_categories()
        return self.categories_page

    def show_categories(self):
        self.categories_page.clear_widgets()
        heading = Label(
            text="Task Tracker",
            color=TEXT,
            font_size=dp(26),
            bold=True,
            size_hint_y=None,
            height=dp(48)
        )
        self.categories_page.add_widget(heading)
        scroll = ResponsiveScrollView(do_scroll_x=False)
        grid = GridLayout(
            cols=2,
            spacing=dp(12),
            padding=dp(4),
            size_hint_y=None,
            row_default_height=dp(150),
            row_force_default=True
        )
        grid.bind(minimum_height=grid.setter("height"))
        illustrations = {
            "Cleaning Chores": "sparkle",
            "Finances": "finance",
            "Shopping": "bag",
            "Self-Wellness": "wellness",
            "Miscellaneous Chores": "list",
        }
        for category in TASKS:
            button = CategoryTile(
                category,
                illustrations.get(category, "list"),
                CATEGORY_COLORS[category]
            )
            button.bind(
                on_release=lambda *_args, name=category:
                self.open_category(name)
            )
            grid.add_widget(button)
        scroll.add_widget(grid)
        self.categories_page.add_widget(scroll)

    def open_category(self, category):
        self.categories_page.clear_widgets()
        self.categories_page.add_widget(CategoryScreen(
            category=category,
            on_back=self.show_categories,
            on_tasks_changed=self.refresh_all
        ))

    def build_progress_page(self):
        self.progress_placeholder = BoxLayout()
        return self.progress_placeholder

    def build_planning_page(self):
        self.planning_placeholder = BoxLayout()
        return self.planning_placeholder

    def build_navigation(self):
        bar = BoxLayout(
            size_hint_y=None,
            height=dp(62),
            spacing=dp(8),
            padding=(dp(10), dp(6))
        )
        with bar.canvas.before:
            Color(*SURFACE)
            bar.background_rect = Rectangle(pos=bar.pos, size=bar.size)
        bar.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        self.nav_buttons = []
        for icon, page_index in (
            ("today", 0),
            ("tasks", 1),
            ("calendar", 2),
            ("progress", 3),
            ("planning", 4),
            ("notes", 5)
        ):
            button = IconButton(
                icon,
                lambda index=page_index: self.carousel.load_slide(
                    self.carousel.slides[index]
                )
            )
            self.nav_buttons.append((button, page_index))
            bar.add_widget(button)
        self.update_navigation()
        return bar

    def update_navigation(self, *_):
        if self.carousel.index == 3 and self.progress_page is None:
            self.progress_page = ProgressTrackerScreen()
            self.progress_placeholder.add_widget(self.progress_page)
            self._progress_date_stale = False
        elif self.carousel.index == 4 and self.planning_page is None:
            self.planning_page = PlanningScreen()
            self.planning_placeholder.add_widget(self.planning_page)
            self._planning_date_stale = False
        self._refresh_visible_date_dependent_page()
        for button, page_index in getattr(self, "nav_buttons", []):
            button.icon_color = PURPLE if self.carousel.index == page_index else MUTED
            button.color = button.icon_color
            button.redraw_icon()

    def show_task_info(self, category, task):
        task_screen = CategoryScreen(
            category=category,
            on_back=lambda: None,
            on_tasks_changed=self.refresh_all
        )
        task_screen.show_task_info(task)

    def refresh_all(self, *_):
        self.refresh_today()
        if self.progress_page is not None:
            self.progress_page.refresh()
            self._progress_date_stale = False
        if self.planning_page is not None:
            self.planning_page.refresh()
            self._planning_date_stale = False
        calendar_screen = self.carousel.slides[2]
        calendar_screen.update_calendar()
        self._calendar_date_stale = False

    def show_home(self):
        self.carousel.load_slide(self.carousel.slides[0])

    def show_calendar(self):
        self.carousel.load_slide(self.carousel.slides[2])

if __name__ == "__main__":
    MyTaskApp().run()
