from pathlib import Path

from kivy.graphics import Color, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from storage import atomic_write_json, load_json
from ui_components import (
    CloseablePopup as Popup, ResponsiveScrollView, RoundedButton
)


BACKGROUND = (0.09, 0.05, 0.15, 1)
SURFACE = (0.16, 0.10, 0.24, 1)
PURPLE = (0.72, 0.56, 0.92, 1)
TEXT = (0.95, 0.92, 1, 1)
MUTED = (0.72, 0.66, 0.79, 1)
INPUT_BG = (0.29, 0.19, 0.41, 1)
NOTES_FILE = "notes.json"
NOTE_COLORS = (
    (0.28, 0.25, 0.38, 1),
    (0.25, 0.33, 0.38, 1),
    (0.36, 0.27, 0.34, 1),
    (0.31, 0.35, 0.28, 1),
    (0.39, 0.31, 0.24, 1),
    (0.27, 0.30, 0.40, 1),
)


class NoteCard(ButtonBehavior, BoxLayout):
    """A note preview. Tap it to open the note; drag the grip to reorder."""

    def __init__(self, note, index, screen, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=dp(12),
            spacing=dp(8),
            size_hint_y=None,
            height=dp(220),
            **kwargs
        )
        self.note_index = index
        with self.canvas.before:
            Color(*NOTE_COLORS[index % len(NOTE_COLORS)])
            self.background_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        heading = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        title = Label(
            text=note["title"].strip() or "Untitled Note",
            color=TEXT,
            font_size=dp(18),
            bold=True,
            halign="left",
            valign="middle"
        )
        title.bind(size=title.setter("text_size"))
        heading.add_widget(title)
        grip = NoteDragGrip(screen, self)
        heading.add_widget(grip)
        self.add_widget(heading)

        preview = Label(
            text=note["content"].strip(),
            color=TEXT,
            font_size=dp(15),
            halign="left",
            valign="top",
            shorten=True,
            shorten_from="right"
        )
        preview.bind(size=preview.setter("text_size"))
        self.add_widget(preview)
        self.screen = screen
        self.drag_grip = grip
        self.bind(on_release=lambda *_: screen.edit_note(self.note_index))

    def on_state(self, _instance, value):
        self.opacity = 0.8 if value == "down" else 1


class NoteDragGrip(Widget):
    def __init__(self, screen, card, **kwargs):
        super().__init__(size_hint_x=None, width=dp(36), **kwargs)
        self.screen = screen
        self.card = card
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*TEXT)
            dot_size = dp(3)
            for row in range(3):
                for column in range(2):
                    Ellipse(
                        pos=(self.x + dp(11) + column * dp(8),
                             self.center_y - dp(8) + row * dp(8)),
                        size=(dot_size, dot_size)
                    )

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.screen.begin_note_drag(self.card, self, touch)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self.screen.move_note_drag(touch)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.screen.end_note_drag(touch)
            return True
        return super().on_touch_up(touch)


class NoteScrollView(ResponsiveScrollView):
    def __init__(self, screen, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen

    def on_touch_down(self, touch):
        # A press on a drag grip starts reordering at once, instead of
        # waiting for the ScrollView to decide it is not a scroll. Anything
        # else (taps, swipes, the mouse wheel) goes to the ScrollView.
        # Cards live in the scrolled content: convert the touch first.
        is_wheel = "button" in touch.profile and touch.button.startswith("scroll")
        if self.collide_point(*touch.pos) and not is_wheel:
            local_x, local_y = self.to_local(*touch.pos)
            for card in self.screen.note_list.children:
                if (
                    isinstance(card, NoteCard)
                    and card.drag_grip.collide_point(local_x, local_y)
                ):
                    self.screen.begin_note_drag(card, card.drag_grip, touch)
                    return True
        return super().on_touch_down(touch)


class NotesScreen(BoxLayout):
    def __init__(
        self, storage_dir, on_export_backup=None, on_restore_backup=None,
        **kwargs
    ):
        super().__init__(orientation="vertical", padding=(dp(8), dp(20)),
                         spacing=dp(14), **kwargs)
        self.storage_path = Path(storage_dir) / NOTES_FILE
        self.on_export_backup = on_export_backup
        self.on_restore_backup = on_restore_backup
        self.notes = []
        # storage_error: notes could not be loaded or set aside, so editing
        # is disabled to avoid overwriting them. status_message: a one-off
        # problem (a failed save) shown above the list.
        self.storage_error = ""
        self.status_message = ""
        self.load_warning = None
        self.drag_card = None
        self.drag_target = None
        self.editing = False
        self.load_notes()
        with self.canvas.before:
            Color(*BACKGROUND)
            self.background_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        self.show_note_list()

    def load_notes(self):
        """Load notes; a damaged file is set aside and the list starts empty."""
        self.storage_error = ""
        self.status_message = ""
        result = load_json(self.storage_path, [], list)
        self.load_warning = result.warning
        if not result.writable:
            self.notes = []
            self.storage_error = f"Couldn't load notes: {result.warning}"
            return
        self.notes = [
            note for note in result.data
            if isinstance(note, dict)
            and isinstance(note.get("title"), str)
            and isinstance(note.get("content"), str)
        ]
        if len(self.notes) != len(result.data):
            skipped = len(result.data) - len(self.notes)
            self.load_warning = (
                f"{skipped} damaged note{'s' if skipped != 1 else ''} "
                "could not be read and were skipped."
            )

    def reset_view(self):
        self.clear_widgets()

    def show_note_list(self):
        self.editing = False
        self.reset_view()
        heading = Label(
            text="Notes",
            color=TEXT,
            font_size=dp(28),
            bold=True,
            size_hint_y=None,
            height=dp(52),
            halign="center",
            valign="middle"
        )
        heading.bind(size=heading.setter("text_size"))
        self.add_widget(heading)
        add_row = AnchorLayout(
            anchor_x="right",
            size_hint_y=None,
            height=dp(48)
        )
        action_buttons = BoxLayout(
            size_hint=(None, 1), width=dp(220), spacing=dp(7)
        )
        backup_button = Button(
            text="Backup",
            font_size=dp(13),
            color=TEXT,
            background_normal="",
            background_down="",
            background_color=SURFACE
        )
        restore_button = Button(
            text="Restore",
            font_size=dp(13),
            color=TEXT,
            background_normal="",
            background_down="",
            background_color=SURFACE
        )
        add_button = Button(
            text="+",
            size_hint=(None, 1),
            width=dp(52),
            font_size=dp(32),
            bold=True,
            color=TEXT,
            background_normal="",
            background_down="",
            background_color=PURPLE
        )
        add_button.bind(on_release=lambda *_: self.edit_note())
        if self.on_export_backup:
            backup_button.bind(
                on_release=lambda *_: self.on_export_backup()
            )
        else:
            backup_button.disabled = True
        if self.on_restore_backup:
            restore_button.bind(
                on_release=lambda *_: self.on_restore_backup()
            )
        else:
            restore_button.disabled = True
        action_buttons.add_widget(backup_button)
        action_buttons.add_widget(restore_button)
        action_buttons.add_widget(add_button)
        add_row.add_widget(action_buttons)
        self.add_widget(add_row)
        message = self.storage_error or self.status_message
        self.status_message = ""
        if message:
            error_label = Label(
                text=message,
                color=(1, 0.55, 0.55, 1),
                size_hint_y=None,
                height=dp(54),
                halign="left"
            )
            error_label.bind(size=error_label.setter("text_size"))
            self.add_widget(error_label)
        if self.storage_error:
            add_button.disabled = True
            return

        card_height = max(dp(240), min(dp(380), Window.height * 0.48))
        scroll = NoteScrollView(self, do_scroll_x=False)
        self.note_list = GridLayout(
            cols=2,
            spacing=dp(8),
            size_hint_y=None,
            row_default_height=card_height,
            row_force_default=True
        )
        self.note_list.bind(minimum_height=self.note_list.setter("height"))
        scroll.add_widget(self.note_list)
        self.add_widget(scroll)

        if not self.notes:
            self.note_list.add_widget(Label(
                text="Your notes will appear here.",
                color=MUTED,
                font_size=dp(17),
                size_hint_y=None,
                height=dp(60)
            ))
        for index, note in enumerate(self.notes):
            card = NoteCard(note, index, self)
            card.size_hint = (1, None)
            card.height = card_height
            self.note_list.add_widget(card)

    def begin_note_drag(self, card, grip, touch):
        self.drag_card = card
        self.drag_target = card.note_index
        touch.grab(grip)

    def move_note_drag(self, touch):
        self.drag_target = self.note_index_at(touch.pos)
        if self.drag_card:
            self.drag_card.opacity = 0.65

    def end_note_drag(self, touch):
        source = self.drag_card.note_index if self.drag_card else None
        target = self.drag_target
        if self.drag_card:
            self.drag_card.opacity = 1
        self.drag_card = None
        self.drag_target = None
        if source is not None and target is not None and source != target:
            self.reorder_note(source, target)

    def note_index_at(self, position):
        for widget in self.walk():
            if isinstance(widget, NoteCard) and widget.collide_point(*position):
                return widget.note_index
        return None

    def reorder_note(self, source, target):
        updated_notes = list(self.notes)
        moved_note = updated_notes.pop(source)
        updated_notes.insert(target, moved_note)
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            self.status_message = f"Couldn't reorder notes: {error}"
            self.show_note_list()
            return
        self.notes = updated_notes
        self.show_note_list()

    def edit_note(self, index=None):
        note = self.notes[index] if index is not None else {}
        self.editing = True
        self.reset_view()
        header = BoxLayout(size_hint_y=None, height=dp(52))
        heading = Label(
            text="Notes",
            color=TEXT,
            font_size=dp(24),
            bold=True,
            halign="center"
        )
        heading.bind(size=heading.setter("text_size"))
        header.add_widget(heading)
        back_button = Button(
            text="<",
            size_hint=(None, 1),
            width=dp(48),
            font_size=dp(24),
            color=TEXT,
            background_normal="",
            background_down="",
            background_color=PURPLE
        )
        back_button.bind(on_release=lambda *_: self.show_note_list())
        header.add_widget(back_button)
        self.add_widget(header)

        title_input = TextInput(
            text=note.get("title", ""),
            hint_text="Note Title",
            multiline=False,
            size_hint_y=None,
            height=dp(54),
            font_size=dp(20),
            foreground_color=TEXT,
            hint_text_color=MUTED,
            cursor_color=PURPLE,
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            padding=(dp(14), dp(14))
        )
        self.add_widget(title_input)

        toolbar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        list_button = RoundedButton(
            text="Add List Item",
            bg_color=SURFACE,
            size_hint_x=None,
            width=dp(160)
        )
        toolbar.add_widget(list_button)
        toolbar.add_widget(Label(
            text="Write freely, or add list items.",
            color=MUTED,
            font_size=dp(14),
            halign="left"
        ))
        self.add_widget(toolbar)

        body_input = TextInput(
            text=note.get("content", ""),
            hint_text="Start writing...",
            multiline=True,
            font_size=dp(18),
            foreground_color=TEXT,
            hint_text_color=MUTED,
            cursor_color=PURPLE,
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            padding=(dp(14), dp(14))
        )
        self.add_widget(body_input)

        def add_list_item(*_):
            body_input.insert_text("\n- ")
            body_input.focus = True

        list_button.bind(on_release=add_list_item)

        status = Label(
            text="",
            color=(1, 0.55, 0.55, 1),
            size_hint_y=None,
            height=dp(26)
        )
        self.add_widget(status)
        actions = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        done_button = RoundedButton(
            text="Done",
            bg_color=PURPLE
        )
        actions.add_widget(done_button)
        if index is not None:
            delete_button = RoundedButton(
                text="Delete Note",
                bg_color=(0.68, 0.28, 0.38, 1)
            )
            actions.add_widget(delete_button)
            delete_button.bind(
                on_release=lambda *_: self.confirm_delete_note(index)
            )
        else:
            actions.add_widget(Widget())
        self.add_widget(actions)

        done_button.bind(on_release=lambda *_: self.save_note(
            index, title_input.text.strip(), body_input.text, status
        ))

    def save_note(self, index, title, content, status):
        if not title and not content.strip():
            status.text = "Add a title or some note text before saving."
            return
        updated_notes = list(self.notes)
        note_data = {"title": title or "Untitled Note", "content": content}
        if index is None:
            updated_notes.append(note_data)
        else:
            updated_notes[index] = note_data
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            status.text = f"Couldn't save note: {error}"
            return
        self.notes = updated_notes
        self.show_note_list()

    def _write_notes(self, notes):
        atomic_write_json(self.storage_path, notes)

    def confirm_delete_note(self, index):
        content = BoxLayout(
            orientation="vertical", spacing=dp(12), padding=dp(16)
        )
        title = self.notes[index]["title"].strip() or "Untitled Note"
        question = Label(
            text=f"Delete \"{title}\"?\n\nThis cannot be undone.",
            color=TEXT,
            font_size=dp(16),
            halign="center",
            valign="middle"
        )
        question.bind(size=question.setter("text_size"))
        content.add_widget(question)
        buttons = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        cancel_button = RoundedButton(text="Cancel", bg_color=SURFACE)
        delete_button = RoundedButton(
            text="Delete", bg_color=(0.68, 0.28, 0.38, 1)
        )
        buttons.add_widget(cancel_button)
        buttons.add_widget(delete_button)
        content.add_widget(buttons)
        popup = Popup(
            title="Delete note",
            title_color=TEXT,
            content=content,
            size_hint=(0.85, 0.36),
            background_color=SURFACE,
            background="",
            separator_height=0
        )
        cancel_button.bind(on_release=lambda *_: popup.dismiss())
        delete_button.bind(
            on_release=lambda *_: (popup.dismiss(), self.delete_note(index))
        )
        popup.open()

    def delete_note(self, index):
        updated_notes = [
            note for note_index, note in enumerate(self.notes)
            if note_index != index
        ]
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            self.status_message = f"Couldn't delete note: {error}"
            self.show_note_list()
            return
        self.notes = updated_notes
        self.show_note_list()
