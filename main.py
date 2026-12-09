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
from cadence_widgets import (
    CategoryCard,
    Dot,
    PressArea,
    StatusPill,
    empty_card,
    page_header,
    stars_widget,
    task_meta_text,
    text_label,
    title_label,
)
from cadence_widgets import GroupedRowLook
from icons import draw_category_glyph, draw_nav_icon
from task_widgets import TaskRow
import theme as T
from theme import apply_card, apply_solid_bg, category_theme, mix, with_alpha
import time_off
from time_off import (
    configure_storage, elapsed_days_excluding_time_off, is_day_off
)
from ui_components import (
    CheckCircle,
    CloseablePopup as Popup,
    ResponsiveScrollView,
    RoundedButton,
    primary_pill,
)

CATEGORY_ILLUSTRATIONS = {
    "Cleaning Chores": "sparkle",
    "Finances": "finance",
    "Shopping": "bag",
    "Self-Wellness": "wellness",
    "Miscellaneous Chores": "list",
}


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
    """Bottom navigation tab with an active pill and crisp vector icon.

    Iris: a luminous pill behind the icon. Cadence: a tonal rounded tile
    behind icon and caption, coral when active.
    """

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
            padding=(dp(2), dp(6), dp(2), dp(6)) if T.IS_CADENCE else (dp(2), dp(4), dp(2), dp(4)),
            spacing=dp(2),
            **kwargs
        )
        self.icon = icon
        self.active = False
        self.icon_color = T.TEXT_SECONDARY if T.IS_CADENCE else T.TEXT_MUTED

        if T.IS_CADENCE:
            with self.canvas.before:
                self._tile_color = Color(0, 0, 0, 0)
                self._tile = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
            self.bind(pos=self._sync_tile, size=self._sync_tile)

        self.icon_area = Widget(size_hint_y=1)
        self.icon_area.bind(pos=self.redraw_icon, size=self.redraw_icon)
        self.add_widget(self.icon_area)

        self.caption = Label(
            text=labels.get(icon, ""),
            color=self.icon_color,
            font_size=dp(11) if T.IS_CADENCE else dp(10),
            size_hint_y=None,
            height=dp(16) if T.IS_CADENCE else dp(14),
            halign="center",
            valign="middle",
        )
        self.caption.bind(size=self.caption.setter("text_size"))
        self.add_widget(self.caption)

        self.bind(on_release=lambda *_: callback())
        self.redraw_icon()

    def _sync_tile(self, *_):
        self._tile.pos = (self.x + dp(2), self.y + dp(2))
        self._tile.size = (max(0, self.width - dp(4)), max(0, self.height - dp(4)))

    def set_active(self, active):
        self.active = active
        if T.IS_CADENCE:
            self.icon_color = T.ACCENT_LIGHT if active else T.TEXT_SECONDARY
            self._tile_color.rgba = T.SURFACE_RAISED if active else (0, 0, 0, 0)
        else:
            self.icon_color = T.ACCENT_LIGHT if active else T.TEXT_MUTED
            self.caption.bold = active
        self.caption.color = self.icon_color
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
        if T.IS_CADENCE:
            size = min(dp(9.5), area.width * 0.22, area.height * 0.40)
        with area.canvas:
            if self.active and not T.IS_CADENCE:
                pill_w = min(area.width - dp(4), dp(46))
                pill_h = min(area.height - dp(2), dp(30))
                Color(*T.ACCENT_SOFT)
                RoundedRectangle(
                    pos=(cx - pill_w / 2, cy - pill_h / 2),
                    size=(pill_w, pill_h),
                    radius=[pill_h / 2],
                )
            Color(*self.icon_color)
            draw_nav_icon(self.icon, cx, cy, size)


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
        border_col = with_alpha(mix(T.BORDER, accent, 0.45), 0.72)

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
            color=T.TEXT,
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
            color=with_alpha(mix(T.TEXT_SECONDARY, accent, 0.30), 0.92),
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
            draw_category_glyph(self.illustration, cx, cy, size)


class DesignOption(ButtonBehavior, BoxLayout):
    """A pressable card previewing one design, for the design picker."""

    def __init__(self, name, selected=False, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=dp(14),
            padding=(dp(12), dp(12), dp(14), dp(12)),
            size_hint_y=None,
            height=dp(92),
            **kwargs,
        )
        self.tokens = T.DESIGNS[name]
        ring = T.ACCENT_LIGHT if selected else (T.SURFACE_RAISED if T.IS_CADENCE else T.BORDER)
        self._bg, _, _, _ = apply_card(
            self,
            bg=T.SURFACE_RAISED if T.IS_CADENCE else T.SURFACE,
            border=ring,
            radius=dp(20),
            border_width=dp(2) if selected else dp(1),
        )
        self._base = self._bg.rgba
        self.preview = Widget(size_hint_x=None, width=dp(84))
        self.preview.bind(pos=self.draw_preview, size=self.draw_preview)
        self.add_widget(self.preview)

        texts = BoxLayout(orientation="vertical", spacing=dp(2), padding=(0, dp(4)))
        texts.add_widget(title_label(
            T.DESIGN_LABELS[name], dp(16), bold=not T.IS_CADENCE,
            size_hint_y=None, height=dp(24),
        ))
        texts.add_widget(text_label(
            T.DESIGN_DESCRIPTIONS[name], dp(12), T.TEXT_SECONDARY, valign="top"
        ))
        self.add_widget(texts)
        if selected:
            self.add_widget(text_label(
                "In use", dp(11), T.ACCENT_LIGHT, bold=True,
                size_hint_x=None, width=dp(44), halign="right",
            ))

    def draw_preview(self, *_):
        t = self.tokens
        w = self.preview
        w.canvas.clear()
        x, y, width, height = w.x, w.y, w.width, w.height
        with w.canvas:
            Color(*t["BG"])
            RoundedRectangle(pos=(x, y), size=(width, height), radius=[dp(12)])
            # a card with two rows
            Color(*t["SURFACE"])
            RoundedRectangle(
                pos=(x + dp(8), y + dp(24)), size=(width - dp(16), height - dp(32)),
                radius=[t["RADIUS_CARD"] / 2.4],
            )
            for row, priority in enumerate(("Urgent + Important", "Not Urgent + Important")):
                cy = y + height - dp(20) - row * dp(14)
                Color(*t["PRIORITY_COLORS"][priority])
                Ellipse(pos=(x + dp(14), cy - dp(2.5)), size=(dp(5), dp(5)))
                Color(*t["TEXT_SECONDARY"])
                RoundedRectangle(pos=(x + dp(24), cy - dp(1.5)), size=(dp(36), dp(3)), radius=[dp(1.5)])
            # primary button
            Color(*t["ACCENT"])
            RoundedRectangle(
                pos=(x + dp(8), y + dp(7)), size=(width - dp(16), dp(12)),
                radius=[dp(6) if t is T.CADENCE else dp(4)],
            )

    def on_state(self, _instance, value):
        self._bg.rgba = mix(self._base, (1, 1, 1, 1), 0.06) if value == "down" else self._base


def is_mouse_wheel(touch):
    return "button" in touch.profile and touch.button.startswith("scroll")


class TodayTaskList(GridLayout):
    def __init__(self, on_reorder, **kwargs):
        super().__init__(
            cols=1, spacing=0 if T.IS_CADENCE else dp(10), size_hint_y=None, **kwargs
        )
        self.bind(minimum_height=self.setter("height"))
        self.ordered_rows = []
        self.on_reorder = on_reorder
        self.drag_row = None
        self.dragged = False
        if T.IS_CADENCE:
            # Cadence: every row sits in one rounded card, split by hairlines.
            self._card_parts = apply_card(
                self, bg=T.SURFACE, no_border=True, radius=T.RADIUS_CARD
            )

    def set_card_visible(self, visible):
        if T.IS_CADENCE:
            self._card_parts[0].a = 1 if visible else 0

    def _show_rows(self):
        self.clear_widgets()
        for row in self.ordered_rows:
            self.add_widget(row)
        count = len(self.ordered_rows)
        for index, row in enumerate(self.ordered_rows):
            if hasattr(row, "set_position"):
                row.set_position(index == 0, index == count - 1)

    def set_rows(self, rows):
        self.ordered_rows = rows
        self.set_card_visible(bool(rows))
        self._show_rows()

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
            self._show_rows()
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
            if T.IS_CADENCE:
                Color(*T.OUTLINE)
                left = self.center_x - dp(5)
                for row in range(3):
                    for column in range(2):
                        Ellipse(
                            pos=(
                                left + column * dp(6),
                                self.center_y - dp(7.5) + row * dp(6),
                            ),
                            size=(dp(3), dp(3)),
                        )
                return
            Color(*with_alpha(T.TEXT_MUTED, 0.72))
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


class TodayTaskRow(GroupedRowLook, BoxLayout):
    """A task on the Today page with a drag handle for reordering.

    Iris: handle on the left of a priority card. Cadence: a grouped row with
    a completion circle, title, stars and meta line, handle on the right.
    """

    def __init__(self, task, on_open, task_list, on_complete=None, category=None, **kwargs):
        if T.IS_CADENCE:
            self._init_cadence(task, on_open, task_list, on_complete, category, **kwargs)
            return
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

    def _init_cadence(self, task, on_open, task_list, on_complete, category, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=dp(4),
            size_hint_y=None,
            height=dp(68),
            padding=(dp(6), 0, dp(10), 0),
            **kwargs
        )
        self.task = task
        self.init_row_look()

        check = CheckCircle(pos_hint={"center_y": 0.5})
        if on_complete is not None:
            check.bind(on_release=lambda *_: on_complete(category, task))
        self.add_widget(check)

        body = PressArea(self, orientation="vertical", spacing=dp(2), padding=(dp(4), dp(12), dp(4), dp(12)))
        top = BoxLayout(spacing=dp(8))
        top.add_widget(title_label(task.get("name", ""), dp(16), valign="middle"))
        stars = stars_widget(task.get("stars", 0))
        if stars is not None:
            top.add_widget(stars)
        body.add_widget(top)
        meta = BoxLayout(size_hint_y=None, height=dp(16), spacing=dp(8))
        meta.add_widget(Dot(T.priority_color(task.get("priority", "")), dp(8)))
        meta.add_widget(
            text_label(
                task_meta_text(task, category), dp(11), T.TEXT_SECONDARY,
                shorten=True, shorten_from="right",
            )
        )
        body.add_widget(meta)
        body.bind(on_release=lambda *_: on_open())
        self.add_widget(body)

        self.drag_handle = TodayTaskDragHandle(task_list, self)
        self.add_widget(self.drag_handle)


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
        T.set_design(T.load_saved_design(self.user_data_dir))
        return self.build_ui()

    def build_ui(self):
        """Build every page in the active design; called again on a switch."""
        # Drop references to widgets that only one design creates.
        for name in ("today_count_badge", "today_status_pill", "today_date_label"):
            self.__dict__.pop(name, None)
        self.root_container = BoxLayout(orientation="vertical")
        apply_solid_bg(self.root_container, T.BG)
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
            on_restore_backup=self.backup_controller.restore_backup,
            on_choose_design=self.show_design_picker,
        )
        self.carousel.add_widget(self.notes_page)
        self.carousel.bind(
            index=self.update_navigation,
            current_slide=self.update_navigation,
        )
        self.root_container.add_widget(self.carousel)
        self.root_container.add_widget(self.build_navigation())
        return self.root_container

    def apply_design(self, name):
        """Switch to another design, remember it, and rebuild the interface."""
        name = T.set_design(name)
        T.save_design(self.user_data_dir, name)
        for child in list(Window.children):
            if isinstance(child, ModalView):
                child.dismiss(animation=False)
        page_index = self.carousel.index if hasattr(self, "carousel") else 0
        old_root = self.root
        new_root = self.build_ui()
        if old_root is not None:
            Window.remove_widget(old_root)
        Window.add_widget(new_root)
        self.root = new_root
        if page_index:
            self.carousel.index = page_index
        self.update_navigation()

    def show_design_picker(self):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            padding=(dp(12), dp(4), dp(12), dp(12)),
        )
        intro = text_label(
            "Choose how SelfOrgApp looks. Your tasks and notes stay the same.",
            dp(13.5),
            T.TEXT_SECONDARY,
            size_hint_y=None,
            height=dp(40),
            valign="top",
        )
        content.add_widget(intro)
        popup = Popup(
            title="Design",
            content=content,
            size_hint=(0.9, None),
            height=dp(380),
        )
        for name in T.DESIGNS:
            option = DesignOption(name, selected=(name == T.DESIGN))
            option.bind(
                on_release=lambda _opt, chosen=name: (
                    popup.dismiss(),
                    Clock.schedule_once(lambda _dt: self.apply_design(chosen), 0.05)
                    if chosen != T.DESIGN else None,
                )
            )
            content.add_widget(option)
        content.add_widget(Widget())
        popup.open()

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
            color=T.TEXT_SECONDARY,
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
            bg_color=T.ACCENT,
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
            color=T.TEXT_SECONDARY,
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
            bg_color=T.ACCENT,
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
            padding=(dp(20), dp(20), dp(20), dp(12))
            if T.IS_CADENCE else (dp(18), dp(18), dp(18), dp(12)),
            spacing=dp(12) if T.IS_CADENCE else dp(14),
        )
        apply_solid_bg(page, T.BG)
        return page

    def build_today_page(self):
        if T.IS_CADENCE:
            return self.build_today_page_cadence()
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
            color=T.ACCENT_LIGHT,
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
            color=T.TEXT,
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
            color=T.ACCENT_LIGHT,
            font_size=dp(12),
            bold=True,
            halign="center",
            valign="middle",
        )
        self.today_count_badge.bind(size=self.today_count_badge.setter("text_size"))
        apply_card(
            self.today_count_badge,
            bg=T.ACCENT_SOFT,
            border=with_alpha(T.ACCENT_LIGHT, 0.35),
            radius=dp(14),
            border_width=dp(1),
        )
        badge_holder.add_widget(self.today_count_badge)
        header.add_widget(badge_holder)
        page.add_widget(header)

        add_button = RoundedButton(
            text="+  Add a Task",
            bg_color=T.ACCENT,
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

    def build_today_page_cadence(self):
        page = self.make_page()
        self.today_status_pill = StatusPill("0/0 done", dot_color=T.TEAL)
        add_button = primary_pill("+  Add task")
        add_button.bind(on_release=lambda *_: self.show_today_add_task())
        header = page_header(
            "Your day ahead",
            meta_left=date.today().strftime("%a, %d %b %Y"),
            meta_right=self.today_status_pill,
            action=add_button,
        )
        self.today_date_label = header.meta_label
        page.add_widget(header)

        self.today_list = TodayTaskList(on_reorder=self.save_today_order)
        self.today_scroll = TodayTaskScrollView(
            self.today_list, do_scroll_x=False
        )
        self.today_scroll.add_widget(self.today_list)
        page.add_widget(self.today_scroll)
        self.refresh_today()
        return page

    def complete_from_today(self, category, task):
        self.task_manager.complete_task(task)
        Clock.schedule_once(self.refresh_all, 0.18)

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
            self.today_date_label.text = (
                date.today().strftime("%a, %d %b %Y")
                if T.IS_CADENCE
                else date.today().strftime("%A, %d %B %Y").upper()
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
        if hasattr(self, "today_count_badge"):
            count = len(tasks)
            self.today_count_badge.text = (
                f"{count} task{'s' if count != 1 else ''}"
            )
        if T.IS_CADENCE and hasattr(self, "today_status_pill"):
            from task_analytics import period_progress

            stats = period_progress(date.today(), date.today())
            done = len(stats["completed"])
            self.today_status_pill.set_text(f"{done}/{done + len(tasks)} done")
        if not tasks and T.IS_CADENCE:
            self.today_list.set_rows([])
            self.today_list.add_widget(empty_card(
                "All clear for today",
                "Tap + Add task to schedule something.",
            ))
            return
        if not tasks:
            self.today_list.set_rows([])
            empty = BoxLayout(
                orientation="vertical",
                padding=dp(24),
                spacing=dp(6),
                size_hint_y=None,
                height=dp(116),
            )
            apply_card(empty, bg=T.SURFACE, border=T.BORDER, radius=dp(18))
            t1 = Label(
                text="All clear for today",
                color=T.TEXT,
                font_size=dp(17),
                bold=True,
                halign="center",
                valign="middle",
            )
            t1.bind(size=t1.setter("text_size"))
            t2 = Label(
                text="Tap + Add a Task to schedule something.",
                color=T.TEXT_MUTED,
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
                self.today_list,
                on_complete=self.complete_from_today,
                category=category,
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
        if T.IS_CADENCE:
            self.show_categories_cadence()
            return
        header = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(58),
            spacing=dp(2),
        )
        heading = Label(
            text="Task Tracker",
            color=T.TEXT,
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
            color=T.TEXT_SECONDARY,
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
        illustrations = CATEGORY_ILLUSTRATIONS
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

    def show_categories_cadence(self):
        open_tasks = {category: self.task_manager.get_tasks(category) for category in TASKS}
        total = sum(len(tasks) for tasks in open_tasks.values())
        new_button = primary_pill("+  New")
        new_button.bind(on_release=lambda *_: self.show_today_add_task())
        count = len(TASKS)
        self.categories_page.add_widget(page_header(
            "Task tracker",
            meta_left=f"{count} categor{'y' if count == 1 else 'ies'}",
            meta_right=f"{total} task{'s' if total != 1 else ''}",
            action=new_button,
        ))

        scroll = ResponsiveScrollView(do_scroll_x=False)
        column = BoxLayout(
            orientation="vertical", spacing=dp(12), size_hint_y=None,
            padding=(0, dp(4), 0, dp(8)),
        )
        column.bind(minimum_height=column.setter("height"))
        today = date.today().isoformat()
        categories = list(TASKS)
        for start in range(0, len(categories), 2):
            pair = categories[start:start + 2]
            wide = len(pair) == 1
            row = BoxLayout(
                spacing=dp(12), size_hint_y=None, height=dp(76) if wide else dp(134)
            )
            for category in pair:
                tasks = open_tasks[category]
                urgent = sum(
                    1 for task in tasks if task.get("priority") == "Urgent + Important"
                )
                due_today = sum(1 for task in tasks if task.get("due_date") == today)
                if not tasks:
                    status = "All caught up"
                elif wide:
                    status = f"{len(tasks)} task{'s' if len(tasks) != 1 else ''}" + (
                        f" · {urgent} urgent" if urgent else ""
                    )
                elif urgent:
                    status = f"{urgent} urgent"
                elif due_today:
                    status = f"{due_today} due today"
                else:
                    status = f"{len(tasks)} active"
                card = CategoryCard(
                    category,
                    CATEGORY_ILLUSTRATIONS.get(category, "list"),
                    len(tasks),
                    status,
                    status_alert=bool(urgent) and not wide,
                    wide=wide,
                )
                card.bind(
                    on_release=lambda *_args, name=category: self.open_category(name)
                )
                row.add_widget(card)
            column.add_widget(row)
        scroll.add_widget(column)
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
            height=dp(68) if T.IS_CADENCE else dp(66),
            spacing=dp(4) if T.IS_CADENCE else dp(2),
            padding=(dp(8), dp(6), dp(8), dp(6)) if T.IS_CADENCE else (dp(8), dp(4), dp(8), dp(6))
        )
        with bar.canvas.before:
            Color(*T.NAV_BG)
            bar.background_rect = Rectangle(pos=bar.pos, size=bar.size)
        with bar.canvas.after:
            Color(*T.DIVIDER)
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
