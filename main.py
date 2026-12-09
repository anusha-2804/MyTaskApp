import os
from datetime import date

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.carousel import Carousel
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.widget import Widget
from kivy.utils import platform

from calendar_screen import CalendarScreen
from category_screen import CategoryScreen
from notes_screen import NotesScreen
from personal_data_backup import PersonalDataBackup
from planning_screen import PlanningScreen
from progress_screen import ProgressTrackerScreen
from task_data import TASKS, display_category_name
from task_manager import TaskManager
from task_widgets import TaskRow
from theme import (
    ACCENT,
    ACCENT_LIGHT,
    ACCENT_SOFT,
    BG,
    BORDER,
    DIVIDER,
    NAV_BG,
    SURFACE,
    TEXT,
    TEXT_MUTED,
    TEXT_SECONDARY,
    apply_card,
    apply_solid_bg,
    category_theme,
    mix,
    with_alpha,
)
import time_off
from time_off import (
    configure_storage, elapsed_days_excluding_time_off, is_day_off
)
from ui_components import (
    CloseablePopup as Popup, ResponsiveScrollView, RoundedButton
)

BACKGROUND = BG
PURPLE = ACCENT
MUTED = TEXT_MUTED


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


class IconButton(ButtonBehavior, BoxLayout):
    """Bottom navigation tab with luminous active pill and crisp vector icon."""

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
            orientation="vertical",
            padding=(dp(2), dp(4), dp(2), dp(4)),
            spacing=dp(2),
            **kwargs
        )
        self.icon = icon
        self.active = False
        self.icon_color = TEXT_MUTED

        self.icon_area = Widget(size_hint_y=1)
        self.icon_area.bind(pos=self.redraw_icon, size=self.redraw_icon)
        self.add_widget(self.icon_area)

        self.caption = Label(
            text=labels.get(icon, ""),
            color=TEXT_MUTED,
            font_size=dp(10),
            size_hint_y=None,
            height=dp(14),
            halign="center",
            valign="middle",
        )
        self.caption.bind(size=self.caption.setter("text_size"))
        self.add_widget(self.caption)

        self.bind(on_release=lambda *_: callback())
        self.redraw_icon()

    def set_active(self, active):
        self.active = active
        self.icon_color = ACCENT_LIGHT if active else TEXT_MUTED
        self.caption.color = ACCENT_LIGHT if active else TEXT_MUTED
        self.caption.bold = active
        self.redraw_icon()

    def on_state(self, _instance, value):
        self.opacity = 0.72 if value == "down" else 1.0

    def redraw_icon(self, *_):
        area = self.icon_area
        area.canvas.clear()
        if area.width <= 0 or area.height <= 0:
            return
        cx, cy = area.center_x, area.center_y
        size = min(dp(11), area.width * 0.24, area.height * 0.34)
        with area.canvas:
            if self.active:
                pill_w = min(area.width - dp(4), dp(46))
                pill_h = min(area.height - dp(2), dp(30))
                Color(*ACCENT_SOFT)
                RoundedRectangle(
                    pos=(cx - pill_w / 2, cy - pill_h / 2),
                    size=(pill_w, pill_h),
                    radius=[pill_h / 2],
                )
            Color(*self.icon_color)
            if self.icon == "today":
                # Refined home silhouette
                Line(
                    points=(
                        cx - size * 1.05, cy + size * 0.05,
                        cx, cy + size * 0.95,
                        cx + size * 1.05, cy + size * 0.05,
                    ),
                    width=dp(1.7),
                    cap="round",
                    joint="round",
                )
                Line(
                    points=(
                        cx - size * 0.76, cy + size * 0.12,
                        cx - size * 0.76, cy - size * 0.85,
                        cx + size * 0.76, cy - size * 0.85,
                        cx + size * 0.76, cy + size * 0.12,
                    ),
                    width=dp(1.6),
                    cap="round",
                    joint="round",
                )
                Line(
                    points=(
                        cx - size * 0.22, cy - size * 0.85,
                        cx - size * 0.22, cy - size * 0.22,
                        cx + size * 0.22, cy - size * 0.22,
                        cx + size * 0.22, cy - size * 0.85,
                    ),
                    width=dp(1.4),
                    cap="round",
                    joint="round",
                )
            elif self.icon == "tasks":
                for offset in (-size * 0.60, 0, size * 0.60):
                    y = cy + offset
                    Line(
                        points=(
                            cx - size * 0.92, y + size * 0.02,
                            cx - size * 0.70, y - size * 0.20,
                            cx - size * 0.36, y + size * 0.24,
                        ),
                        width=dp(1.6),
                        cap="round",
                        joint="round",
                    )
                    Line(
                        points=(cx - size * 0.08, y, cx + size * 0.92, y),
                        width=dp(1.7),
                        cap="round",
                    )
            elif self.icon == "calendar":
                Line(
                    rounded_rectangle=(
                        cx - size * 0.92,
                        cy - size * 0.84,
                        size * 1.84,
                        size * 1.60,
                        dp(3.5),
                    ),
                    width=dp(1.6),
                )
                Line(
                    points=(
                        cx - size * 0.92, cy + size * 0.26,
                        cx + size * 0.92, cy + size * 0.26,
                    ),
                    width=dp(1.5),
                )
                for offset in (-size * 0.46, size * 0.46):
                    Line(
                        points=(
                            cx + offset, cy + size * 0.98,
                            cx + offset, cy + size * 0.56,
                        ),
                        width=dp(1.7),
                        cap="round",
                    )
                for x_offset in (-size * 0.44, 0, size * 0.44):
                    for y_offset in (-size * 0.14, -size * 0.50):
                        Ellipse(
                            pos=(cx + x_offset - dp(1.3), cy + y_offset - dp(1.3)),
                            size=(dp(2.6), dp(2.6)),
                        )
            elif self.icon == "progress":
                Line(
                    points=(
                        cx - size * 0.92, cy + size * 0.86,
                        cx - size * 0.92, cy - size * 0.84,
                        cx + size * 0.96, cy - size * 0.84,
                    ),
                    width=dp(1.6),
                    cap="round",
                    joint="round",
                )
                for x_offset, bar_height in (
                    (-size * 0.42, size * 0.68),
                    (size * 0.08, size * 1.28),
                    (size * 0.58, size * 0.96),
                ):
                    Line(
                        points=(
                            cx + x_offset, cy - size * 0.64,
                            cx + x_offset, cy - size * 0.64 + bar_height,
                        ),
                        width=dp(2.6),
                        cap="round",
                    )
            elif self.icon == "planning":
                Line(
                    rounded_rectangle=(
                        cx - size * 0.86,
                        cy - size * 0.82,
                        size * 1.72,
                        size * 1.64,
                        dp(4),
                    ),
                    width=dp(1.6),
                )
                Line(
                    points=(
                        cx - size * 0.42, cy + size * 0.02,
                        cx - size * 0.08, cy - size * 0.34,
                        cx + size * 0.48, cy + size * 0.34,
                    ),
                    width=dp(1.8),
                    cap="round",
                    joint="round",
                )
            elif self.icon == "notes":
                Line(
                    points=(
                        cx - size * 0.72, cy - size * 0.92,
                        cx + size * 0.28, cy - size * 0.92,
                        cx + size * 0.74, cy - size * 0.46,
                        cx + size * 0.74, cy + size * 0.92,
                        cx - size * 0.72, cy + size * 0.92,
                    ),
                    width=dp(1.6),
                    close=True,
                    joint="round",
                )
                Line(
                    points=(
                        cx + size * 0.28, cy - size * 0.92,
                        cx + size * 0.28, cy - size * 0.46,
                        cx + size * 0.74, cy - size * 0.46,
                    ),
                    width=dp(1.4),
                    joint="round",
                )
                for y_offset in (size * 0.40, size * 0.02, -size * 0.36):
                    Line(
                        points=(
                            cx - size * 0.38, cy + y_offset,
                            cx + (size * 0.14 if y_offset < 0 else size * 0.38), cy + y_offset,
                        ),
                        width=dp(1.3),
                        cap="round",
                    )


class CategoryTile(ButtonBehavior, BoxLayout):
    """Elevated jewel-toned rounded category card with icon badge and count."""

    def __init__(self, category, illustration, open_count=0, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=(dp(16), dp(16), dp(16), dp(14)),
            spacing=dp(8),
            **kwargs
        )
        self.category = category
        self.illustration = illustration
        card_bg, accent = category_theme(category)
        self._base_bg = card_bg
        self._accent = accent
        border_col = with_alpha(mix(BORDER, accent, 0.45), 0.72)

        with self.canvas.before:
            self._border_color = Color(*border_col)
            self._border_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(20)]
            )
            self._bg_color = Color(*card_bg)
            self._bg_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(19)]
            )
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        self.icon_widget = Widget(size_hint_y=1)
        self.icon_widget.bind(pos=self.redraw_illustration, size=self.redraw_illustration)
        self.add_widget(self.icon_widget)

        title = Label(
            text=display_category_name(category),
            color=TEXT,
            font_size=dp(16),
            bold=True,
            size_hint_y=None,
            height=dp(24),
            halign="left",
            valign="bottom",
            shorten=True,
            shorten_from="right",
        )
        title.bind(size=title.setter("text_size"))
        self.add_widget(title)

        count_text = (
            f"{open_count} open task{'s' if open_count != 1 else ''}"
            if open_count
            else "All caught up"
        )
        subtitle = Label(
            text=count_text,
            color=with_alpha(mix(TEXT_SECONDARY, accent, 0.30), 0.92),
            font_size=dp(12),
            size_hint_y=None,
            height=dp(18),
            halign="left",
            valign="top",
        )
        subtitle.bind(size=subtitle.setter("text_size"))
        self.add_widget(subtitle)

    def _sync_bg(self, *_):
        bw = dp(1)
        self._border_rect.pos = self.pos
        self._border_rect.size = self.size
        if self.width > bw * 2 and self.height > bw * 2:
            self._bg_rect.pos = (self.x + bw, self.y + bw)
            self._bg_rect.size = (self.width - bw * 2, self.height - bw * 2)
        else:
            self._bg_rect.pos = self.pos
            self._bg_rect.size = self.size

    def on_state(self, _instance, value):
        self._bg_color.rgba = (
            mix(self._base_bg, (1, 1, 1, 1), 0.08)
            if value == "down"
            else self._base_bg
        )

    def redraw_illustration(self, *_):
        w = self.icon_widget
        w.canvas.clear()
        if w.width <= 0 or w.height <= 0:
            return
        badge_d = min(dp(50), w.height * 0.86, w.width * 0.45)
        cx = w.x + badge_d / 2
        cy = w.center_y + dp(2)
        size = badge_d * 0.34
        with w.canvas:
            Color(*with_alpha(self._accent, 0.18))
            Ellipse(pos=(cx - badge_d / 2, cy - badge_d / 2), size=(badge_d, badge_d))
            Color(*with_alpha(self._accent, 0.42))
            Line(circle=(cx, cy, badge_d / 2), width=dp(1))
            Color(*self._accent)
            if self.illustration == "sparkle":
                # Clean four-point sparkle stars
                for ox, oy, r in (
                    (-size * 0.15, size * 0.05, size * 0.88),
                    (size * 0.65, size * 0.65, size * 0.34),
                    (size * 0.62, -size * 0.58, size * 0.28),
                ):
                    px, py = cx + ox, cy + oy
                    Line(
                        points=(px, py - r, px, py + r),
                        width=dp(1.8),
                        cap="round",
                    )
                    Line(
                        points=(px - r, py, px + r, py),
                        width=dp(1.8),
                        cap="round",
                    )
                    d = r * 0.42
                    Line(
                        points=(px - d, py - d, px + d, py + d),
                        width=dp(1.3),
                        cap="round",
                    )
                    Line(
                        points=(px - d, py + d, px + d, py - d),
                        width=dp(1.3),
                        cap="round",
                    )
            elif self.illustration == "finance":
                Line(
                    rounded_rectangle=(
                        cx - size * 0.92, cy - size * 0.58,
                        size * 1.84, size * 1.16, dp(3.5),
                    ),
                    width=dp(1.7),
                )
                Line(circle=(cx, cy, size * 0.28), width=dp(1.5))
                for side in (-1, 1):
                    Line(
                        points=(
                            cx + side * size * 0.62, cy - size * 0.22,
                            cx + side * size * 0.62, cy + size * 0.22,
                        ),
                        width=dp(1.4),
                        cap="round",
                    )
            elif self.illustration == "bag":
                Line(
                    points=(
                        cx - size * 0.84, cy + size * 0.48,
                        cx + size * 0.84, cy + size * 0.48,
                        cx + size * 0.72, cy - size * 0.82,
                        cx - size * 0.72, cy - size * 0.82,
                    ),
                    width=dp(1.7),
                    close=True,
                    joint="round",
                )
                Line(
                    points=(
                        cx - size * 0.40, cy + size * 0.48,
                        cx - size * 0.30, cy + size * 0.96,
                        cx + size * 0.30, cy + size * 0.96,
                        cx + size * 0.40, cy + size * 0.48,
                    ),
                    width=dp(1.7),
                    cap="round",
                    joint="round",
                )
            elif self.illustration == "wellness":
                Line(circle=(cx, cy, size * 0.86), width=dp(1.7))
                for eye_x in (-size * 0.30, size * 0.30):
                    Ellipse(
                        pos=(cx + eye_x - dp(1.8), cy + size * 0.14 - dp(1.8)),
                        size=(dp(3.6), dp(3.6)),
                    )
                smile_points = []
                for step in range(9):
                    t = -1 + step / 4
                    smile_points.extend((
                        cx + t * size * 0.38,
                        cy - size * 0.14 - (1 - t * t) * size * 0.22,
                    ))
                Line(points=smile_points, width=dp(1.7), cap="round")
            else:
                for offset in (-size * 0.56, 0, size * 0.56):
                    y = cy + offset
                    Ellipse(
                        pos=(cx - size * 0.86, y - dp(2.2)),
                        size=(dp(4.4), dp(4.4)),
                    )
                    Line(
                        points=(cx - size * 0.34, y, cx + size * 0.86, y),
                        width=dp(1.8),
                        cap="round",
                    )


def is_mouse_wheel(touch):
    return "button" in touch.profile and touch.button.startswith("scroll")


class TodayTaskList(GridLayout):
    def __init__(self, on_reorder, **kwargs):
        super().__init__(cols=1, spacing=dp(10), size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.ordered_rows = []
        self.on_reorder = on_reorder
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
        self.drag_row = None
        self.dragged = False


class TodayTaskDragHandle(Widget):
    def __init__(self, task_list, row, **kwargs):
        super().__init__(size_hint_x=None, width=dp(24), **kwargs)
        self.task_list = task_list
        self.row = row
        self.bind(pos=self.redraw_handle, size=self.redraw_handle)

    def redraw_handle(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*with_alpha(TEXT_MUTED, 0.72))
            for row in range(3):
                for column in range(2):
                    Ellipse(
                        pos=(
                            self.x + dp(5) + column * dp(7),
                            self.center_y - dp(8) + row * dp(7),
                        ),
                        size=(dp(3), dp(3)),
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
            height=dp(74),
            **kwargs
        )
        self.task = task
        self.drag_handle = TodayTaskDragHandle(task_list, self)
        self.add_widget(self.drag_handle)
        self.add_widget(TaskRow(task, on_open, height=dp(74)))


class TodayTaskScrollView(ResponsiveScrollView):
    def __init__(self, task_list, **kwargs):
        super().__init__(**kwargs)
        self.task_list = task_list

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and not is_mouse_wheel(touch):
            local_x, local_y = self.to_local(*touch.pos)
            for row in self.task_list.ordered_rows:
                if (
                    isinstance(row, TodayTaskRow)
                    and row.drag_handle.collide_point(local_x, local_y)
                ):
                    self.task_list.begin_drag(row, touch)
                    return True
        return super().on_touch_down(touch)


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
        apply_solid_bg(self.root_container, BG)
        self.carousel = Carousel(direction="right", loop=False)
        self.progress_page = None
        self.planning_page = None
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
        self.carousel.bind(
            index=self.update_navigation,
            current_slide=self.update_navigation,
        )
        self.root_container.add_widget(self.carousel)
        self.root_container.add_widget(self.build_navigation())
        return self.root_container

    def on_start(self):
        self._shown_date = date.today()
        Clock.schedule_once(self.show_storage_warnings, 0.2)
        Clock.schedule_once(self.show_launch_reminders, 0.4)
        Clock.schedule_interval(self.check_date_change, 60)

    def check_date_change(self, *_):
        """Refresh date-based pages when the app stays open past midnight."""
        today = date.today()
        if getattr(self, "_shown_date", today) != today:
            self._shown_date = today
            self.refresh_all()

    def show_storage_warnings(self, *_):
        warnings = [
            warning for warning in (
                TaskManager.load_warning,
                time_off.load_warning,
                getattr(self.notes_page, "load_warning", None)
            ) if warning
        ]
        if warnings:
            self.show_backup_message(
                "Some saved data was damaged:\n\n" + "\n\n".join(warnings)
            )

    def on_pause(self):
        self._paused_on = date.today()
        return True

    def on_resume(self):
        paused_on = getattr(self, "_paused_on", None)
        today = date.today()
        self._shown_date = today
        self.refresh_today()
        Clock.schedule_once(self.refresh_all, 0.1)
        if paused_on is not None and paused_on != today:
            Clock.schedule_once(self.show_launch_reminders, 0.4)

    def on_stop(self):
        if getattr(self, "_back_handler_bound", False):
            Window.unbind(on_keyboard=self.handle_back_button)

    def handle_back_button(self, _window, key, *_args):
        if key != 27:
            return False
        if Window.keyboard_height > 0:
            return False
        for child in reversed(Window.children):
            if isinstance(child, ModalView):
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
            self.notes_page.show_note_list()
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
            orientation="vertical", spacing=dp(14), padding=(dp(16), dp(8), dp(16), dp(14))
        )
        label = Label(
            text=message,
            color=TEXT_SECONDARY,
            font_size=dp(15),
            halign="left",
            valign="middle",
        )
        label.bind(size=label.setter("text_size"))
        content.add_widget(label)
        close_button = RoundedButton(
            text="OK",
            size_hint_y=None,
            height=dp(46),
            bg_color=ACCENT,
        )
        content.add_widget(close_button)
        popup = Popup(
            title="MyTaskApp",
            content=content,
            size_hint=(0.88, 0.36),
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
            orientation="vertical", spacing=dp(14), padding=(dp(16), dp(8), dp(16), dp(14))
        )
        message = Label(
            text="\n\n".join(messages),
            color=TEXT_SECONDARY,
            font_size=dp(15),
            halign="left",
            valign="top",
        )
        message.bind(size=message.setter("text_size"))
        content.add_widget(message)
        close_button = RoundedButton(
            text="Got it",
            size_hint_y=None,
            height=dp(46),
            bg_color=ACCENT,
        )
        content.add_widget(close_button)
        popup = Popup(
            title="A gentle check-in",
            content=content,
            size_hint=(0.90, 0.68),
            auto_dismiss=False
        )
        close_button.bind(on_release=popup.dismiss)
        popup.open()

    @staticmethod
    def make_page():
        page = BoxLayout(
            orientation="vertical",
            padding=(dp(18), dp(18), dp(18), dp(12)),
            spacing=dp(14)
        )
        apply_solid_bg(page, BG)
        return page

    def build_today_page(self):
        page = self.make_page()

        # Refined left-aligned mobile header + live task count pill
        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(64),
            spacing=dp(10),
        )
        title_col = BoxLayout(orientation="vertical", spacing=dp(2))
        date_label = Label(
            text=date.today().strftime("%A, %d %B %Y").upper(),
            color=ACCENT_LIGHT,
            font_size=dp(11),
            bold=True,
            size_hint_y=None,
            height=dp(18),
            halign="left",
            valign="middle",
        )
        date_label.bind(size=date_label.setter("text_size"))
        self.today_date_label = date_label
        title_col.add_widget(date_label)

        heading = Label(
            text="Your Day Ahead",
            color=TEXT,
            font_size=dp(28),
            bold=True,
            size_hint_y=None,
            height=dp(38),
            halign="left",
            valign="middle",
        )
        heading.bind(size=heading.setter("text_size"))
        title_col.add_widget(heading)
        header.add_widget(title_col)

        badge_holder = BoxLayout(
            size_hint=(None, 1),
            width=dp(88),
            padding=(0, dp(16), 0, dp(14)),
        )
        self.today_count_badge = Label(
            text="0 tasks",
            color=ACCENT_LIGHT,
            font_size=dp(12),
            bold=True,
            halign="center",
            valign="middle",
        )
        self.today_count_badge.bind(size=self.today_count_badge.setter("text_size"))
        apply_card(
            self.today_count_badge,
            bg=ACCENT_SOFT,
            border=with_alpha(ACCENT_LIGHT, 0.35),
            radius=dp(14),
            border_width=dp(1),
        )
        badge_holder.add_widget(self.today_count_badge)
        header.add_widget(badge_holder)
        page.add_widget(header)

        add_button = RoundedButton(
            text="+  Add a Task",
            bg_color=ACCENT,
            radius=dp(15),
            font_size=dp(15),
            size_hint_y=None,
            height=dp(48),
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
            ).upper()
        self.today_list.clear_widgets()
        tasks = self.task_manager.get_tasks_for_date(date.today())
        tasks = sorted(
            enumerate(tasks),
            key=lambda indexed: (
                indexed[1][1].get("today_order_date") != date.today().isoformat(),
                indexed[1][1].get("today_order", indexed[0])
            )
        )
        if hasattr(self, "today_count_badge"):
            count = len(tasks)
            self.today_count_badge.text = (
                f"{count} task{'s' if count != 1 else ''}"
            )
        if not tasks:
            self.today_list.set_rows([])
            empty = BoxLayout(
                orientation="vertical",
                padding=dp(24),
                spacing=dp(6),
                size_hint_y=None,
                height=dp(116),
            )
            apply_card(empty, bg=SURFACE, border=BORDER, radius=dp(18))
            t1 = Label(
                text="All clear for today",
                color=TEXT,
                font_size=dp(17),
                bold=True,
                halign="center",
                valign="middle",
            )
            t1.bind(size=t1.setter("text_size"))
            t2 = Label(
                text="Tap + Add a Task to schedule something.",
                color=TEXT_MUTED,
                font_size=dp(13),
                halign="center",
                valign="middle",
            )
            t2.bind(size=t2.setter("text_size"))
            empty.add_widget(t1)
            empty.add_widget(t2)
            self.today_list.add_widget(empty)
            return
        rows = []
        for _, (category, task) in tasks:
            rows.append(TodayTaskRow(
                task,
                lambda c=category, t=task: self.show_task_info(c, t),
                self.today_list
            ))
        self.today_list.set_rows(rows)

    def save_today_order(self, rows):
        self.task_manager.set_today_order([row.task for row in rows])

    def build_categories_page(self):
        self.categories_page = self.make_page()
        self.show_categories()
        return self.categories_page

    def show_categories(self):
        self.categories_page.clear_widgets()
        header = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(58),
            spacing=dp(2),
        )
        heading = Label(
            text="Task Tracker",
            color=TEXT,
            font_size=dp(28),
            bold=True,
            size_hint_y=None,
            height=dp(36),
            halign="left",
            valign="middle",
        )
        heading.bind(size=heading.setter("text_size"))
        sub = Label(
            text="Choose a category to view or add tasks",
            color=TEXT_SECONDARY,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(20),
            halign="left",
            valign="middle",
        )
        sub.bind(size=sub.setter("text_size"))
        header.add_widget(heading)
        header.add_widget(sub)
        self.categories_page.add_widget(header)

        scroll = ResponsiveScrollView(do_scroll_x=False)
        grid = GridLayout(
            cols=2,
            spacing=dp(12),
            padding=(0, dp(4), 0, dp(8)),
            size_hint_y=None,
            row_default_height=dp(146),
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
            open_count = len(self.task_manager.get_tasks(category))
            tile = CategoryTile(
                category,
                illustrations.get(category, "list"),
                open_count=open_count,
            )
            tile.bind(
                on_release=lambda *_args, name=category:
                self.open_category(name)
            )
            grid.add_widget(tile)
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
            height=dp(66),
            spacing=dp(2),
            padding=(dp(8), dp(4), dp(8), dp(6))
        )
        with bar.canvas.before:
            Color(*NAV_BG)
            bar.background_rect = Rectangle(pos=bar.pos, size=bar.size)
        with bar.canvas.after:
            Color(*DIVIDER)
            bar.top_line = Rectangle(
                pos=(bar.x, bar.top - dp(1)),
                size=(bar.width, dp(1)),
            )

        def _sync_bar(*_):
            bar.background_rect.pos = bar.pos
            bar.background_rect.size = bar.size
            bar.top_line.pos = (bar.x, bar.top - dp(1))
            bar.top_line.size = (bar.width, dp(1))

        bar.bind(pos=_sync_bar, size=_sync_bar)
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
        elif self.carousel.index == 4 and self.planning_page is None:
            self.planning_page = PlanningScreen()
            self.planning_placeholder.add_widget(self.planning_page)
        for button, page_index in getattr(self, "nav_buttons", []):
            button.set_active(self.carousel.index == page_index)

    def show_task_info(self, category, task):
        task_screen = CategoryScreen(
            category=category,
            on_back=lambda: None,
            on_tasks_changed=self.refresh_all
        )
        task_screen.show_task_info(task)

    def refresh_all(self, *_):
        self.refresh_today()
        if hasattr(self, "categories_page"):
            showing_category = any(
                isinstance(child, CategoryScreen)
                for child in self.categories_page.children
            )
            if not showing_category:
                self.show_categories()
        if self.progress_page is not None:
            self.progress_page.refresh()
        if self.planning_page is not None:
            self.planning_page.refresh()
        calendar_screen = self.carousel.slides[2]
        calendar_screen.update_calendar()

    def show_home(self):
        self.carousel.load_slide(self.carousel.slides[0])


if __name__ == "__main__":
    MyTaskApp().run()
