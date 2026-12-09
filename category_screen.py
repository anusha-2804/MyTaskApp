import calendar
from datetime import date

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.spinner import SpinnerOption
from kivy.uix.widget import Widget

from task_data import (
    CATEGORY_COLORS, PRIORITY_COLORS, TASKS, display_category_name
)
from task_manager import TaskManager
from task_widgets import StarDisplay, TaskRow
import theme as T
from theme import apply_card, apply_solid_bg, category_theme, mix, with_alpha
from ui_components import (
    CloseablePopup as Popup,
    ResponsiveScrollView,
    RoundedButton,
    StyledSpinner,
    StyledTextInput,
    ToggleSwitch,
    VectorIconButton,
    chip_button,
    headline_label,
    popup_input_bg,
    primary_pill,
)



def option_tint(color, iris_amount):
    """Background for a coloured dropdown option in the active design."""
    if T.IS_CADENCE:
        return mix(T.SURFACE_RAISED, color, 0.26)
    return mix(T.SURFACE_ELEVATED, color, iris_amount)


class ColoredSpinnerOption(SpinnerOption):
    """Dropdown option tinted by what it represents (category, priority, stars)."""

    def option_colors(self):
        return {}

    def option_text_color(self):
        return T.TEXT

    def __init__(self, **kwargs):
        label = kwargs.get("text", "")
        kwargs["background_normal"] = ""
        kwargs["background_down"] = ""
        kwargs["background_color"] = self.option_colors().get(
            label, T.SURFACE_RAISED if T.IS_CADENCE else T.SURFACE_ELEVATED
        )
        kwargs["color"] = self.option_text_color()
        kwargs["font_size"] = dp(15)
        kwargs.setdefault("bold", True)
        kwargs.setdefault("height", dp(46))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.bind(size=self._sync_text)
        self._sync_text()

    def _sync_text(self, *_):
        self.text_size = (max(0, self.width - dp(16)), max(0, self.height - dp(6)))


class CategorySpinnerOption(ColoredSpinnerOption):
    def option_colors(self):
        if T.IS_CADENCE:
            return dict(CATEGORY_COLORS)
        return {
            cat: mix(T.SURFACE_ELEVATED, col, 0.45)
            for cat, col in CATEGORY_COLORS.items()
        }


class PrioritySpinnerOption(ColoredSpinnerOption):
    def option_colors(self):
        if T.IS_CADENCE:
            return {
                priority: option_tint(color, 0)
                for priority, color in PRIORITY_COLORS.items()
            }
        return PRIORITY_COLORS

    def option_text_color(self):
        return T.TEXT if T.IS_CADENCE else T.TEXT_DARK

    def __init__(self, **kwargs):
        kwargs.setdefault("height", dp(50))
        super().__init__(**kwargs)


class StarSpinnerOption(ColoredSpinnerOption):
    def option_colors(self):
        return {
            f"{number} star{'s' if number != 1 else ''}": option_tint(
                T.GOLD, 0.06 + 0.08 * number
            ) if not T.IS_CADENCE else mix(T.SURFACE_RAISED, T.GOLD, 0.04 * number)
            for number in range(1, 6)
        }

    def option_text_color(self):
        return T.GOLD


class RoundedSpinner(StyledSpinner):
    """Form dropdown with centered label and subtle chevron."""

    def __init__(self, **kwargs):
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("font_size", dp(15))
        super().__init__(**kwargs)


class RecurringChoice(BoxLayout):
    """Segmented pill toggle ('No' | 'Yes') inside a rounded dark track."""

    text = StringProperty("No")

    def __init__(self, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=dp(2) if T.IS_CADENCE else dp(4),
            padding=dp(3) if T.IS_CADENCE else dp(4),
            **kwargs,
        )
        if T.IS_CADENCE:
            apply_card(self, bg=T.SURFACE_LOW, no_border=True, radius=dp(17))
        else:
            apply_card(
                self, bg=T.INPUT_BG, border=T.BORDER, radius=dp(12), border_width=dp(1)
            )
        self.choice_buttons = {}
        for choice in ("No", "Yes"):
            button = RoundedButton(
                text=choice,
                bg_color=T.SURFACE_RAISED,
                text_color=T.TEXT_MUTED,
                radius="pill" if T.IS_CADENCE else dp(9),
                font_size=dp(12) if T.IS_CADENCE else dp(14),
                bold=not T.IS_CADENCE,
            )
            button.bind(
                on_release=lambda _button, value=choice: setattr(self, "text", value)
            )
            self.choice_buttons[choice] = button
            self.add_widget(button)
        self.bind(text=self.update_choices)
        self.update_choices()

    def update_choices(self, *_):
        for choice, button in self.choice_buttons.items():
            selected = choice == self.text
            if selected and T.IS_CADENCE:
                button.set_bg_color(T.SURFACE_RAISED)
                button.color = T.TEXT
            elif selected:
                button.set_bg_color(T.ACCENT if choice == "No" else T.SUCCESS)
                button.color = T.TEXT_ON_ACCENT
            else:
                button.set_bg_color((0, 0, 0, 0))
                button.color = T.TEXT_SECONDARY if T.IS_CADENCE else T.TEXT_MUTED


class RoundedCalendarDay(Button):
    """Rounded day button for the modal date picker."""

    def __init__(self, day, selected=False, is_today=False, **kwargs):
        super().__init__(
            text=str(day),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=T.TEXT_ON_ACCENT if selected else T.TEXT,
            font_size=dp(15),
            bold=selected or is_today,
            **kwargs,
        )
        self._selected = selected
        self._is_today = is_today
        if T.IS_CADENCE:
            self.font_name = T.FONT_MONO
            self.font_size = dp(13)
            self.bold = False
            fill = T.ACCENT if selected else (0, 0, 0, 0)
        else:
            fill = T.ACCENT if selected else T.SURFACE_RAISED
        border = T.ACCENT_LIGHT if is_today and not selected else (0, 0, 0, 0)
        with self.canvas.before:
            self._ring = Color(*border)
            self._ring_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self._bg = Color(*fill)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        bw = dp(1.2)
        if T.IS_CADENCE:
            # Circular day cells
            d = min(self.width, self.height)
            x, y = self.center_x - d / 2, self.center_y - d / 2
            self._ring_rect.pos = (x, y)
            self._ring_rect.size = (d, d)
            self._ring_rect.radius = [d / 2]
            inset = bw if self._is_today and not self._selected else 0
            self._rect.pos = (x + inset, y + inset)
            self._rect.size = (d - inset * 2, d - inset * 2)
            self._rect.radius = [d / 2 - inset]
            if inset:
                self._bg.rgba = T.SURFACE
            return
        self._ring_rect.pos = self.pos
        self._ring_rect.size = self.size
        if self._is_today and not self._selected and self.width > bw * 2 and self.height > bw * 2:
            self._rect.pos = (self.x + bw, self.y + bw)
            self._rect.size = (self.width - bw * 2, self.height - bw * 2)
            self._rect.radius = [dp(8.8)]
        else:
            self._rect.pos = self.pos
            self._rect.size = self.size
            self._rect.radius = [dp(10)]


class CategoryScreen(BoxLayout):

    def __init__(self, category, on_back, on_tasks_changed=None, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=(dp(18), dp(16), dp(18), dp(12)),
            spacing=dp(12),
            **kwargs,
        )
        self.category = category
        self.on_back = on_back
        self.on_tasks_changed = on_tasks_changed
        self.task_manager = TaskManager()
        apply_solid_bg(self, T.BG)
        if T.IS_CADENCE:
            # The Tasks page around this screen already has the page margins.
            self.padding = 0
            self._build_cadence()
            return

        card_bg, cat_accent = category_theme(category)

        # Clean header with circular back button + category pill title
        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(48),
            spacing=dp(12),
        )
        back_button = VectorIconButton(
            icon="left",
            size=(dp(40), dp(40)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
            pos_hint={"center_y": 0.5},
        )
        back_button.bind(on_release=lambda *_: self.on_back())
        header.add_widget(back_button)

        title_pill = BoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            padding=(dp(14), dp(6)),
            size_hint_y=None,
            height=dp(40),
            pos_hint={"center_y": 0.5},
        )
        apply_card(
            title_pill,
            bg=card_bg,
            border=with_alpha(cat_accent, 0.50),
            radius=dp(14),
            border_width=dp(1),
        )
        dot = Widget(
            size_hint=(None, None),
            size=(dp(9), dp(9)),
            pos_hint={"center_y": 0.5},
        )
        with dot.canvas:
            Color(*cat_accent)
            dot._circle = Ellipse(pos=dot.pos, size=dot.size)
        dot.bind(pos=lambda w, v: setattr(w._circle, "pos", v))
        title_pill.add_widget(dot)

        category_title = Label(
            text=display_category_name(category),
            font_size=dp(19),
            bold=True,
            color=T.TEXT,
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        category_title.bind(size=category_title.setter("text_size"))
        title_pill.add_widget(category_title)
        header.add_widget(title_pill)
        self.add_widget(header)

        heading = Label(
            text="OPEN TASKS",
            color=T.TEXT_MUTED,
            bold=True,
            font_size=dp(11),
            size_hint_y=None,
            height=dp(20),
            halign="left",
            valign="middle",
        )
        heading.bind(size=heading.setter("text_size"))
        self.add_widget(heading)

        scroll = ResponsiveScrollView(do_scroll_x=False)
        self.task_list = GridLayout(
            cols=1,
            spacing=dp(10),
            size_hint_y=None,
        )
        self.task_list.bind(minimum_height=self.task_list.setter("height"))
        scroll.add_widget(self.task_list)
        self.add_widget(scroll)

        self.add_widget(self.build_legend())

        add_button = RoundedButton(
            text="+  Add a Task",
            bg_color=T.ACCENT,
            radius=dp(15),
            size_hint_y=None,
            height=dp(48),
        )
        add_button.bind(on_release=lambda *_: self.show_add_task())
        self.add_widget(add_button)

        self.refresh_task_list()

    def _build_cadence(self):
        from cadence_widgets import GroupedList, legend_card, section_row, text_label

        header = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(12))
        back_button = VectorIconButton(
            icon="left",
            size=(dp(40), dp(40)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=None,
            pos_hint={"center_y": 0.5},
        )
        back_button.bind(on_release=lambda *_: self.on_back())
        header.add_widget(back_button)
        titles = BoxLayout(orientation="vertical", spacing=0)
        titles.add_widget(text_label(
            "Category", dp(11), T.TEXT_SECONDARY, size_hint_y=None, height=dp(16)
        ))
        titles.add_widget(headline_label(
            display_category_name(self.category), dp(24), shorten=True, shorten_from="right"
        ))
        header.add_widget(titles)
        add_button = primary_pill("+  Add task", pos_hint={"center_y": 0.5})
        add_button.bind(on_release=lambda *_: self.show_add_task())
        header.add_widget(add_button)
        self.add_widget(header)

        self.section = section_row("Your tasks", "")
        self.add_widget(self.section)

        scroll = ResponsiveScrollView(do_scroll_x=False)
        column = BoxLayout(orientation="vertical", spacing=dp(16), size_hint_y=None)
        column.bind(minimum_height=column.setter("height"))
        self.task_list = GroupedList()
        column.add_widget(self.task_list)
        column.add_widget(legend_card())
        scroll.add_widget(column)
        self.add_widget(scroll)
        self.refresh_task_list()

    def build_legend(self):
        legend = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=(dp(12), dp(8), dp(12), dp(8)),
            size_hint_y=None,
            height=dp(72),
        )
        apply_card(legend, bg=T.SURFACE, border=T.BORDER, radius=dp(14), border_width=dp(1))

        title = Label(
            text="PRIORITY LEGEND",
            color=T.TEXT_MUTED,
            bold=True,
            font_size=dp(10),
            size_hint_y=None,
            height=dp(14),
            halign="left",
            valign="middle",
        )
        title.bind(size=title.setter("text_size"))
        legend.add_widget(title)

        grid = GridLayout(cols=2, spacing=(dp(8), dp(4)), size_hint_y=1)
        for priority, color in PRIORITY_COLORS.items():
            entry = BoxLayout(orientation="horizontal", spacing=dp(6))
            dot = Widget(
                size_hint=(None, None),
                size=(dp(8), dp(8)),
                pos_hint={"center_y": 0.5},
            )
            with dot.canvas:
                Color(*color)
                dot._circle = Ellipse(pos=dot.pos, size=dot.size)
            dot.bind(pos=lambda w, v: setattr(w._circle, "pos", v))
            lbl = Label(
                text=priority,
                color=T.TEXT_SECONDARY,
                font_size=dp(10.5),
                halign="left",
                valign="middle",
                shorten=True,
                shorten_from="right",
            )
            lbl.bind(size=lbl.setter("text_size"))
            entry.add_widget(dot)
            entry.add_widget(lbl)
            grid.add_widget(entry)

        legend.add_widget(grid)
        return legend

    def show_task_info(self, task):
        if T.IS_CADENCE:
            self._show_task_info_cadence(task)
            return
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            padding=(dp(16), dp(2), dp(16), dp(14)),
        )

        # Priority pill badge
        priority = task.get("priority", "")
        p_color = PRIORITY_COLORS.get(priority, T.ACCENT_LIGHT)
        badge_row = BoxLayout(size_hint_y=None, height=dp(26))
        badge_row.add_widget(Widget())
        badge = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            padding=(dp(10), dp(4)),
            size_hint=(None, 1),
            width=dp(168),
        )
        apply_card(
            badge,
            bg=with_alpha(p_color, 0.16),
            border=with_alpha(p_color, 0.48),
            radius=dp(13),
            border_width=dp(1),
        )
        b_dot = Widget(
            size_hint=(None, None),
            size=(dp(7), dp(7)),
            pos_hint={"center_y": 0.5},
        )
        with b_dot.canvas:
            Color(*p_color)
            b_dot._c = Ellipse(pos=b_dot.pos, size=b_dot.size)
        b_dot.bind(pos=lambda w, v: setattr(w._c, "pos", v))
        badge.add_widget(b_dot)
        b_lbl = Label(
            text=T.PRIORITY_SHORT_LABELS.get(priority, priority or "Task"),
            color=mix(T.TEXT, p_color, 0.35),
            font_size=dp(12),
            bold=True,
            halign="center",
            valign="middle",
        )
        b_lbl.bind(size=b_lbl.setter("text_size"))
        badge.add_widget(b_lbl)
        badge_row.add_widget(badge)
        badge_row.add_widget(Widget())
        content.add_widget(badge_row)

        task_title = Label(
            text=task["name"],
            color=T.TEXT,
            bold=True,
            font_size=dp(22),
            size_hint_y=None,
            height=dp(36),
            halign="center",
            valign="middle",
        )
        task_title.bind(size=task_title.setter("text_size"))
        content.add_widget(task_title)

        if task.get("recurring") and task.get("recurrence_days"):
            days = task["recurrence_days"]
            rec_lbl = Label(
                text=f"Repeats every {days} day{'s' if days != 1 else ''}",
                color=T.TEXT_SECONDARY,
                font_size=dp(13),
                size_hint_y=None,
                height=dp(20),
                halign="center",
                valign="middle",
            )
            rec_lbl.bind(size=rec_lbl.setter("text_size"))
            content.add_widget(rec_lbl)

        completed = task.get("completed", False)
        could_not_complete = task.get("could_not_complete", False)
        if completed:
            content.add_widget(
                Label(
                    text="This task is completed!",
                    color=T.SUCCESS,
                    bold=True,
                    font_size=dp(15),
                )
            )
        elif could_not_complete:
            percentage = task.get("partial_percent", 0)
            status_text = (
                f"Could not complete — {percentage}% finished"
                if percentage else "Could not complete"
            )
            content.add_widget(
                Label(text=status_text, color=T.WARNING, bold=True, font_size=dp(15))
            )
        else:
            stars = int(task.get("stars", 0) or 0)
            if stars > 0:
                content.add_widget(
                    StarDisplay(
                        stars=stars,
                        align="center",
                        max_diameter=dp(28),
                        size_hint_y=None,
                        height=dp(42),
                    )
                )
            else:
                content.add_widget(Widget(size_hint_y=None, height=dp(8)))
            complete_button = RoundedButton(
                text="Mark as Completed",
                bg_color=T.ACCENT,
                size_hint_y=None,
                height=dp(46),
            )
            content.add_widget(complete_button)
            could_not_complete_button = RoundedButton(
                text="Could Not Complete",
                bg_color=mix(T.SURFACE_RAISED, T.WARNING, 0.22),
                text_color=mix(T.TEXT, T.WARNING, 0.55),
                border_color=with_alpha(T.WARNING, 0.55),
                size_hint_y=None,
                height=dp(44),
            )
            content.add_widget(could_not_complete_button)

        edit_button = RoundedButton(
            text="Edit Task",
            bg_color=T.SURFACE_RAISED,
            text_color=T.TEXT,
            border_color=T.BORDER_STRONG,
            size_hint_y=None,
            height=dp(44),
        )
        delete_button = RoundedButton(
            text="Delete Task",
            bg_color=mix(T.SURFACE_RAISED, T.DANGER, 0.22),
            text_color=mix(T.TEXT, T.DANGER, 0.60),
            border_color=with_alpha(T.DANGER, 0.55),
            size_hint_y=None,
            height=dp(44),
        )
        close_button = RoundedButton(
            text="Close",
            bg_color=T.SURFACE,
            text_color=T.TEXT_SECONDARY,
            border_color=T.BORDER,
            size_hint_y=None,
            height=dp(42),
        )
        content.add_widget(edit_button)
        content.add_widget(delete_button)
        content.add_widget(close_button)

        has_recurrence = bool(task.get("recurring") and task.get("recurrence_days"))
        if not completed and not could_not_complete:
            target_h = dp(520) if has_recurrence else dp(492)
        else:
            target_h = dp(374) if has_recurrence else dp(348)
        popup = Popup(
            title="",
            content=content,
            size_hint=(0.88, None),
            height=min(Window.height * 0.88, target_h),
        )
        close_button.bind(on_release=popup.dismiss)
        edit_button.bind(
            on_release=lambda *_: (popup.dismiss(), self.show_task_form(task))
        )
        delete_button.bind(
            on_release=lambda *_: self.confirm_delete(task, popup)
        )
        if not completed and not could_not_complete:
            could_not_complete_button.bind(
                on_release=lambda *_: self.show_could_not_complete(task, popup)
            )
            complete_button.bind(
                on_release=lambda *_: (self.complete_task(task), popup.dismiss())
            )
        popup.open()

    def _show_task_info_cadence(self, task):
        from cadence_widgets import PRIORITY_CAPTIONS, text_label

        recurring = bool(task.get("recurring") and task.get("recurrence_days"))
        if recurring:
            days = task["recurrence_days"]
            subtitle = f"Repeats every {days} day{'s' if days != 1 else ''}"
        else:
            subtitle = PRIORITY_CAPTIONS.get(task.get("priority", ""), "")
            if task.get("due_date"):
                subtitle += f" · {date.fromisoformat(task['due_date']):%d %b %Y}"
        stars = int(task.get("stars", 0) or 0)
        star_row = None
        if stars > 0:
            star_row = StarDisplay(
                stars=stars, align="left", max_diameter=dp(18),
                size_hint_y=None, height=dp(26),
            )
            star_row.x -= dp(2)

        content = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=(dp(8), dp(10), dp(8), dp(8)),
        )
        completed = task.get("completed", False)
        could_not_complete = task.get("could_not_complete", False)

        def pill(text, bg, fg):
            return RoundedButton(
                text=text, bg_color=bg, text_color=fg, radius="pill",
                font_size=dp(14), size_hint_y=None, height=dp(48),
            )

        buttons = []
        if completed or could_not_complete:
            percentage = task.get("partial_percent", 0)
            status = (
                "Completed" if completed
                else f"Could not complete — {percentage}% finished" if percentage
                else "Could not complete"
            )
            content.add_widget(text_label(
                status, dp(14), T.SUCCESS if completed else T.WARNING, bold=True,
                size_hint_y=None, height=dp(28),
            ))
        else:
            complete_button = pill("Mark as completed", T.TEAL, T.TEXT_ON_SUCCESS)
            could_not_complete_button = pill("Could not complete", T.SURFACE_RAISED, T.TEXT)
            buttons += [complete_button, could_not_complete_button]
        edit_button = pill("Edit task", T.SURFACE_RAISED, T.TEXT)
        delete_button = pill("Delete task", T.ERROR_CONTAINER, T.ON_ERROR_CONTAINER)
        buttons += [edit_button, delete_button]
        for button in buttons:
            content.add_widget(button)
        content.add_widget(Widget())

        header_h = dp(40) + dp(20) + (dp(30) if star_row is not None else 0)
        body_h = len(buttons) * dp(48) + (len(buttons) - 1) * dp(8) + dp(18)
        if completed or could_not_complete:
            body_h += dp(36)
        popup = Popup(
            title=task["name"],
            subtitle=subtitle,
            header_extra=star_row,
            content=content,
            size_hint=(0.9, None),
            height=min(Window.height * 0.9, header_h + body_h + dp(60)),
        )
        edit_button.bind(
            on_release=lambda *_: (popup.dismiss(), self.show_task_form(task))
        )
        delete_button.bind(on_release=lambda *_: self.confirm_delete(task, popup))
        if not completed and not could_not_complete:
            could_not_complete_button.bind(
                on_release=lambda *_: self.show_could_not_complete(task, popup)
            )
            complete_button.bind(
                on_release=lambda *_: (self.complete_task(task), popup.dismiss())
            )
        popup.open()

    def confirm_delete(self, task, task_popup):
        """Ask before deleting; for a recurring task, ask how much to delete."""
        recurring = bool(task.get("recurrence_id") and task.get("recurring"))
        cadence = T.IS_CADENCE
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(8) if cadence else dp(10),
            padding=(dp(8), dp(4), dp(8), dp(8)) if cadence else (dp(16), dp(4), dp(16), dp(14)),
        )
        explanation = (
            "This task repeats. Delete only this occurrence, "
            "or this one and all future occurrences?"
            if recurring else "This cannot be undone."
        )
        question = Label(
            text=(
                explanation if cadence
                else f"Delete \"{task.get('name', 'this task')}\"?\n\n" + explanation
            ),
            color=T.TEXT_SECONDARY,
            font_size=dp(14) if cadence else dp(15),
            halign="left" if cadence else "center",
            valign="top" if cadence else "middle",
        )
        question.bind(size=question.setter("text_size"))
        content.add_widget(question)

        confirm_popup = Popup(
            title=(
                f"Delete \u201c{task.get('name', 'this task')}\u201d?" if cadence else "Delete task"
            ),
            content=content,
            size_hint=(0.9 if cadence else 0.88, None),
            height=(dp(340) if recurring else dp(260)) if cadence
            else (dp(396) if recurring else dp(304)),
        )

        def delete(occurrence_only):
            self.task_manager.delete_task(
                self.category,
                task,
                occurrence_only=occurrence_only,
            )
            confirm_popup.dismiss()
            task_popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        choices = (
            (("This occurrence", True),
             ("All future" if cadence else "All future occurrences", False))
            if recurring else (("Delete task", False),)
        )
        for text, occurrence_only in choices:
            button = RoundedButton(
                text=text,
                bg_color=T.ERROR_CONTAINER,
                text_color=T.ON_ERROR_CONTAINER,
                font_size=dp(14) if cadence else dp(15),
                size_hint_y=None,
                height=dp(48) if cadence else dp(44),
            )
            button.bind(
                on_release=lambda _button, value=occurrence_only: delete(value)
            )
            content.add_widget(button)

        cancel_button = RoundedButton(
            text="Cancel",
            bg_color=T.SURFACE_RAISED,
            text_color=T.TEXT,
            border_color=T.BORDER,
            font_size=dp(14) if cadence else dp(15),
            size_hint_y=None,
            height=dp(48) if cadence else dp(44),
        )
        cancel_button.bind(on_release=lambda *_: confirm_popup.dismiss())
        content.add_widget(cancel_button)
        confirm_popup.open()

    def show_could_not_complete(self, task, task_popup):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=(dp(16), dp(6), dp(16), dp(14)),
        )
        question = Label(
            text="Was it partially finished?",
            color=T.TEXT,
            font_size=dp(17),
            bold=True,
            size_hint_y=None,
            height=dp(30),
            halign="center",
            valign="middle",
        )
        question.bind(size=question.setter("text_size"))
        content.add_widget(question)

        choice_row = BoxLayout(
            size_hint_y=None,
            height=dp(46),
            spacing=dp(10),
        )
        no_button = RoundedButton(
            text="No",
            bg_color=T.SURFACE_RAISED,
            text_color=T.TEXT,
            border_color=T.BORDER,
        )
        yes_button = RoundedButton(
            text="Yes", bg_color=T.SUCCESS, text_color=T.TEXT_ON_SUCCESS
        )
        choice_row.add_widget(no_button)
        choice_row.add_widget(yes_button)
        content.add_widget(choice_row)

        percentage_label = Label(
            text="How much was completed? Enter a percentage (1–99).",
            color=T.TEXT_SECONDARY,
            font_size=dp(13),
            size_hint_y=None,
            height=0,
            opacity=0,
            halign="left",
            valign="middle",
        )
        percentage_label.bind(size=percentage_label.setter("text_size"))
        percentage_input = StyledTextInput(
            bg_color=popup_input_bg(),
            hint_text="Percentage (1-99)",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=0,
            font_size=dp(16),
            opacity=0,
            disabled=True,
        )
        content.add_widget(percentage_label)
        content.add_widget(percentage_input)
        error = Label(
            text="",
            color=T.DANGER,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(22),
        )
        content.add_widget(error)
        outcome_popup = Popup(
            title="Task outcome",
            content=content,
            size_hint=(0.88, None),
            height=dp(240),
        )

        def save_outcome(partial_percent):
            self.task_manager.mark_could_not_complete(task, partial_percent)
            outcome_popup.dismiss()
            task_popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        no_button.bind(on_release=lambda *_: save_outcome(0))

        def show_percentage(*_):
            percentage_label.height = dp(32)
            percentage_label.opacity = 1
            percentage_input.height = dp(48)
            percentage_input.opacity = 1
            percentage_input.disabled = False
            percentage_input.focus = True
            outcome_popup.height = min(Window.height * 0.60, dp(380))
            save_button.height = dp(46)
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
            bg_color=T.ACCENT,
            size_hint_y=None,
            height=0,
            opacity=0,
            disabled=True,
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
            spacing=dp(10),
            padding=(dp(14), dp(6), dp(14), dp(14)),
        )
        month_header = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        month_label = Label(color=T.TEXT, bold=True, font_size=dp(17))
        previous = VectorIconButton(
            icon="left",
            size=(dp(38), dp(38)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
        )
        next_button = VectorIconButton(
            icon="right",
            size=(dp(38), dp(38)),
            bg_color=T.SURFACE_RAISED,
            icon_color=T.TEXT,
            border_color=T.BORDER,
        )
        month_header.add_widget(previous)
        month_header.add_widget(month_label)
        month_header.add_widget(next_button)
        popup_content.add_widget(month_header)

        weekdays = GridLayout(cols=7, size_hint_y=None, height=dp(24))
        for weekday in ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"):
            weekdays.add_widget(
                Label(text=weekday, color=T.TEXT_MUTED, font_size=dp(12), bold=True)
            )
        popup_content.add_widget(weekdays)
        days_grid = GridLayout(cols=7, spacing=dp(5))
        popup_content.add_widget(days_grid)
        date_popup = Popup(
            title="Choose a date",
            content=popup_content,
            size_hint=(0.90, None),
            height=dp(420),
        )

        def display_month(*_):
            month_start = selected_month[0].replace(day=1)
            month_label.text = month_start.strftime("%B %Y")
            days_grid.clear_widgets()
            weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
                month_start.year, month_start.month
            )
            days_grid.rows = len(weeks)
            today = date.today()
            for week in weeks:
                for day in week:
                    if day == 0:
                        days_grid.add_widget(Widget())
                        continue
                    chosen_date = date(month_start.year, month_start.month, day)
                    day_button = RoundedCalendarDay(
                        day,
                        selected=(chosen_date == initial_date),
                        is_today=(chosen_date == today),
                    )
                    day_button.bind(
                        on_release=lambda _button, value=chosen_date: (
                            on_select(value),
                            date_popup.dismiss(),
                        )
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

    def show_task_form(self, task=None, due_date=None, select_category=False):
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
            padding=(dp(14), dp(8), dp(14), dp(14)),
            size_hint_y=None,
        )
        content.bind(minimum_height=content.setter("height"))
        scroll = ResponsiveScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_type=["bars", "content"],
        )
        scroll.add_widget(content)

        name_input = StyledTextInput(
            text=task.get("name", "") if task else "",
            hint_text="What needs to be done?",
            multiline=False,
            size_hint_y=None,
            height=dp(50),
            font_size=dp(16),
        )

        cadence = T.IS_CADENCE
        spinner_cls = (lambda **kw: StyledSpinner(chip=True, **kw)) if cadence else RoundedSpinner
        category_input = spinner_cls(
            text=(
                self.category
                if is_edit or not select_category
                else "Select category"
            ),
            values=tuple(TASKS),
            option_cls=CategorySpinnerOption,
        )

        priority_input = spinner_cls(
            text=task.get("priority", "Select priority")
            if task else "Select priority",
            values=tuple(PRIORITY_COLORS),
            option_cls=PrioritySpinnerOption,
        )

        current_stars = task.get("stars", 1) if task else 1
        stars_input = spinner_cls(
            text=f"{current_stars} star{'s' if current_stars != 1 else ''}",
            values=tuple(
                f"{number} star{'s' if number != 1 else ''}"
                for number in range(1, 6)
            ),
            color=T.GOLD,
            option_cls=StarSpinnerOption,
            **({"font_name": T.FONT_MONO} if cadence else {}),
        )

        date_text = (
            selected_due_date.strftime("%d %b %Y")
            if selected_due_date else "(optional)"
        )
        if cadence:
            date_input = chip_button(date_text, font_name=T.FONT_MONO)
            date_input.color = T.TEXT
            clear_date_button = chip_button("Clear")
        else:
            date_input = RoundedButton(
                text=date_text,
                bg_color=T.SURFACE_RAISED,
                text_color=T.TEXT,
                border_color=T.BORDER,
                radius=dp(12),
                font_size=dp(14),
            )
            clear_date_button = RoundedButton(
                text="Clear",
                size_hint_x=None,
                width=dp(62),
                bg_color=T.SURFACE,
                text_color=T.TEXT_SECONDARY,
                border_color=T.BORDER,
                radius=dp(12),
                font_size=dp(13),
            )
        date_row_input = BoxLayout(spacing=dp(6))
        date_row_input.add_widget(date_input)
        date_row_input.add_widget(clear_date_button)

        def set_selected_date(value):
            nonlocal selected_due_date
            selected_due_date = value
            date_input.text = (
                value.strftime("%d %b %Y") if value else "(optional)"
            )

        date_input.bind(
            on_release=lambda *_: self.show_date_picker(
                selected_due_date, set_selected_date
            )
        )
        clear_date_button.bind(on_release=lambda *_: set_selected_date(None))

        recurring_input = RecurringChoice(
            text="Yes" if task and task.get("recurring") else "No",
            **({"size_hint": (None, None), "size": (dp(100), dp(34))} if cadence else {}),
        )

        old_frequency = task.get("recurrence_days", 14) if task else 7
        recurrence_days_input = StyledTextInput(
            text=str(old_frequency) if task and task.get("recurring") else "",
            hint_text="Number of days (e.g. 7)",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=dp(46),
            font_size=dp(15),
            disabled=recurring_input.text != "Yes",
        )
        recurrence_row = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(72) if recurring_input.text == "Yes" else 0,
            opacity=1 if recurring_input.text == "Yes" else 0,
        )
        rec_prompt = Label(
            text="Repeat every how many days?",
            color=T.TEXT_SECONDARY,
            bold=True,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(20),
            halign="left",
            valign="middle",
        )
        rec_prompt.bind(size=rec_prompt.setter("text_size"))
        recurrence_row.add_widget(rec_prompt)
        recurrence_row.add_widget(recurrence_days_input)

        def update_recurrence_visibility(_instance, value):
            visible = value == "Yes"
            recurrence_row.height = dp(72) if visible else 0
            recurrence_row.opacity = 1 if visible else 0
            recurrence_days_input.disabled = not visible
            if not visible:
                recurrence_days_input.text = ""

        def defer_recurrence_visibility(instance, value):
            Clock.schedule_once(
                lambda _dt: update_recurrence_visibility(instance, value), 0
            )

        recurring_input.bind(text=defer_recurrence_visibility)

        carry_forward_input = ToggleSwitch(
            active=task.get("carry_forward", False) if task else False,
            pos_hint={"center_y": 0.5},
        )
        error = Label(
            color=T.DANGER,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(20),
        )
        save_button = RoundedButton(
            text=("Save changes" if cadence else "Save Changes") if is_edit
            else ("Add task" if cadence else "Add Task"),
            bg_color=T.ACCENT,
            radius="pill" if cadence else dp(14),
            size_hint_y=None,
            height=dp(52) if cadence else dp(48),
            font_size=dp(15),
        )
        if cadence:
            popup = self._task_form_cadence_layout(
                is_edit, content, scroll, name_input, category_input,
                priority_input, stars_input, date_row_input, recurring_input,
                recurrence_row, carry_forward_input, error, save_button,
            )
        else:
            carry_forward_row = BoxLayout(
                orientation="horizontal",
                spacing=dp(12),
                padding=(dp(12), dp(8)),
                size_hint_y=None,
                height=dp(52),
            )
            apply_card(
                carry_forward_row,
                bg=T.SURFACE,
                border=T.BORDER,
                radius=dp(12),
                border_width=dp(1),
            )
            cf_label = Label(
                text="Carry unfinished task to next day",
                color=T.TEXT_SECONDARY,
                font_size=dp(13.5),
                halign="left",
                valign="middle",
            )
            cf_label.bind(size=cf_label.setter("text_size"))
            carry_forward_row.add_widget(cf_label)
            carry_forward_row.add_widget(carry_forward_input)

            content.add_widget(name_input)
            content.add_widget(self.create_row("Category", category_input))
            content.add_widget(self.create_row("Priority", priority_input, row_height=dp(52)))
            content.add_widget(self.create_row("Importance", stars_input))
            content.add_widget(self.create_row("Due date", date_row_input))
            content.add_widget(self.create_row("Recurring", recurring_input))
            content.add_widget(recurrence_row)
            content.add_widget(carry_forward_row)
            content.add_widget(error)
            content.add_widget(save_button)

            popup = Popup(
                title="Edit Task" if is_edit else "New Task",
                content=scroll,
                size_hint=(0.92, None),
                height=min(Window.height * 0.88, dp(656)),
            )

        def save_task(_instance):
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
                    due_date=selected_due_date,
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
                    due_date=selected_due_date,
                )
            popup.dismiss()
            self.refresh_task_list()
            self.notify_tasks_changed()

        save_button.bind(on_release=save_task)
        popup.open()

    def _task_form_cadence_layout(
        self, is_edit, content, scroll, name_input, category_input,
        priority_input, stars_input, date_row_input, recurring_input,
        recurrence_row, carry_forward_input, error, save_button,
    ):
        """Lay out the task form as Stitch's full-screen "New task" sheet."""
        from cadence_widgets import GroupedList, GroupedRow, text_label

        content.padding = (dp(8), dp(10), dp(8), dp(8))
        content.spacing = dp(16)
        name_input.height = dp(54)
        name_input.input.font_name = T.FONT_DISPLAY
        name_input.input.hint_text = "Task name"
        content.add_widget(name_input)

        rows = GroupedList()
        form_rows = []
        date_row_input.size_hint_x = None

        def fit_date_row(*_):
            date_row_input.width = (
                sum(child.width for child in date_row_input.children) + dp(6)
            )

        for child in date_row_input.children:
            child.pos_hint = {"center_y": 0.5}
            child.bind(width=fit_date_row)
        fit_date_row()
        for question, control in (
            ("Category", category_input),
            ("Priority", priority_input),
            ("Importance", stars_input),
            ("Date", date_row_input),
            ("Recurring", recurring_input),
        ):
            row = GroupedRow(height=dp(54))
            row.add_widget(text_label(question, dp(14), T.TEXT, bold=True))
            control.pos_hint = {"center_y": 0.5}
            row.add_widget(control)
            form_rows.append(row)
        rows.set_rows(form_rows)
        content.add_widget(rows)
        content.add_widget(recurrence_row)

        check_row = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(14), padding=(dp(8), 0))
        check_row.add_widget(carry_forward_input)
        check_row.add_widget(text_label(
            "Push unfinished tasks to the next day", dp(14), T.TEXT_SECONDARY
        ))
        content.add_widget(check_row)
        content.add_widget(error)

        sheet = BoxLayout(orientation="vertical", spacing=dp(10), padding=(0, 0, 0, dp(6)))
        sheet.add_widget(scroll)
        button_holder = BoxLayout(size_hint_y=None, height=dp(52), padding=(dp(8), 0))
        button_holder.add_widget(save_button)
        sheet.add_widget(button_holder)
        return Popup(
            title="Edit task" if is_edit else "New task",
            content=sheet,
            full_screen=True,
        )

    def notify_tasks_changed(self):
        if self.on_tasks_changed:
            self.on_tasks_changed()

    @staticmethod
    def create_row(question, widget, row_height=dp(46)):
        row = BoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=row_height,
        )
        label = Label(
            text=question,
            color=T.TEXT_SECONDARY,
            bold=True,
            font_size=dp(14),
            size_hint_x=0.38,
            halign="left",
            valign="middle",
        )
        label.bind(size=label.setter("text_size"))
        widget.size_hint_x = 0.62
        row.add_widget(label)
        row.add_widget(widget)
        return row

    def refresh_task_list(self):
        if T.IS_CADENCE:
            self._refresh_cadence_list()
            return
        self.task_list.clear_widgets()
        tasks = self.task_manager.get_tasks(self.category)
        if not tasks:
            empty = BoxLayout(
                orientation="vertical",
                padding=dp(20),
                size_hint_y=None,
                height=dp(88),
            )
            apply_card(empty, bg=T.SURFACE, border=T.BORDER, radius=dp(16))
            lbl = Label(
                text="No open tasks in this category.",
                color=T.TEXT_MUTED,
                font_size=dp(14),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lbl.setter("text_size"))
            empty.add_widget(lbl)
            self.task_list.add_widget(empty)
            return
        for task in tasks:
            self.task_list.add_widget(
                TaskRow(
                    task,
                    lambda selected_task=task: self.show_task_info(selected_task),
                )
            )

    def _refresh_cadence_list(self):
        from cadence_widgets import CompactTaskRow, empty_card

        tasks = self.task_manager.get_tasks(self.category)
        count_label = self.section.count_label
        count_label.text = f"{len(tasks)} item{'s' if len(tasks) != 1 else ''}"
        if not tasks:
            self.task_list.set_rows([])
            self.task_list.add_widget(empty_card(
                "No open tasks", "Tap + Add task to plan something here."
            ))
            return
        self.task_list.set_rows([
            CompactTaskRow(
                task,
                lambda selected_task=task: self.show_task_info(selected_task),
                trailing="caption",
            )
            for task in tasks
        ])

    def complete_task(self, task):
        self.task_manager.complete_task(task)
        self.refresh_task_list()
        self.notify_tasks_changed()
