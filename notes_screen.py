import json
from pathlib import Path
from uuid import uuid4

from kivy.graphics import Color, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from ui_components import RoundedButton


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


class NoteCard(BoxLayout):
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
        self.note_id = note["id"]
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
            text=note["content"][:300].strip(),
            color=TEXT,
            font_size=dp(15),
            halign="left",
            valign="top",
            shorten=True,
            shorten_from="right"
        )
        preview.bind(size=preview.setter("text_size"))
        self.add_widget(preview)
        open_button = Button(
            text="Open Note",
            size_hint_y=None,
            height=dp(38),
            background_normal="",
            background_down="",
            background_color=(0.16, 0.12, 0.24, 0.72),
            color=TEXT,
            font_size=dp(15)
        )
        note_id = self.note_id
        open_button.bind(
            on_release=lambda *_: screen.open_note(note_id)
        )
        self.add_widget(open_button)
        self.open_button = open_button
        self.screen = screen
        self.drag_grip = grip
        self.title_label = title
        self.preview_label = preview

    def on_touch_move(self, touch):
        if touch.grab_current is self.drag_grip:
            self.screen.move_note_drag(touch)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self.drag_grip:
            touch.ungrab(self.drag_grip)
            self.screen.end_note_drag(touch)
            return True
        return super().on_touch_up(touch)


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


class NoteListScrollView(ScrollView):
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and self.simulate_touch_down(touch):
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
        self.storage_error = ""
        self.drag_touch = None
        self.drag_card = None
        self.drag_target = None
        self.editing = False
        self._editing_note_id = None
        self.note_cards = []
        self.note_list = None
        self.note_card_height = 0
        self.empty_notes_label = None
        self.note_list_view = BoxLayout(orientation="vertical")
        self.note_editor_view = BoxLayout(orientation="vertical")
        self.add_widget(self.note_list_view)
        self.add_widget(self.note_editor_view)
        self.load_notes()
        with self.canvas.before:
            Color(*BACKGROUND)
            self.background_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda widget, value: setattr(widget.background_rect, "pos", value),
            size=lambda widget, value: setattr(widget.background_rect, "size", value)
        )
        self.show_note_list(refresh=True)

    def load_notes(self):
        if not self.storage_path.exists():
            return
        try:
            data = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            self.storage_error = f"Couldn't load notes: {error}"
            return
        if not isinstance(data, list) or any(
            not isinstance(note, dict)
            or not isinstance(note.get("title"), str)
            or not isinstance(note.get("content"), str)
            for note in data
        ):
            self.storage_error = "Couldn't load notes: notes file has an invalid format."
            return
        seen_ids = set()
        changed = False
        for note in data:
            note_id = note.get("id")
            if not isinstance(note_id, str) or not note_id or note_id in seen_ids:
                note["id"] = str(uuid4())
                changed = True
            seen_ids.add(note["id"])
        if changed:
            try:
                self._write_notes(data)
            except OSError as error:
                self.storage_error = f"Couldn't update saved notes: {error}"
                return
        self.notes = data

    def _show_view(self, editor):
        self.editing = editor
        visible_view = self.note_editor_view if editor else self.note_list_view
        hidden_view = self.note_list_view if editor else self.note_editor_view
        visible_view.size_hint_y = 1
        visible_view.height = 0
        visible_view.opacity = 1
        visible_view.disabled = False
        hidden_view.size_hint_y = None
        hidden_view.height = 0
        hidden_view.opacity = 0
        hidden_view.disabled = True

    def show_note_list(self, refresh=True):
        self._show_view(False)
        if not refresh:
            return
        self.note_list_view.clear_widgets()
        self.note_cards = []
        self.empty_notes_label = None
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
        self.note_list_view.add_widget(heading)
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
        self.note_list_view.add_widget(add_row)
        if self.storage_error:
            error_label = Label(
                text=self.storage_error,
                color=(1, 0.55, 0.55, 1),
                size_hint_y=None,
                height=dp(54),
                halign="left"
            )
            error_label.bind(size=error_label.setter("text_size"))
            self.note_list_view.add_widget(error_label)
            add_button.disabled = True
            return

        card_height = max(dp(240), min(dp(380), Window.height * 0.48))
        self.note_card_height = card_height
        scroll = NoteListScrollView(do_scroll_x=False, do_scroll_y=True)
        self.note_list = GridLayout(
            cols=2,
            spacing=dp(8),
            size_hint_y=None,
            row_default_height=card_height,
            row_force_default=True
        )
        self.note_list.bind(minimum_height=self.note_list.setter("height"))
        scroll.add_widget(self.note_list)
        self.note_list_view.add_widget(scroll)

        if not self.notes:
            self.empty_notes_label = Label(
                text="Your notes will appear here.",
                color=MUTED,
                font_size=dp(17),
                size_hint_y=None,
                height=dp(60)
            )
            self.note_list.add_widget(self.empty_notes_label)
        for note in self.notes:
            self._append_note_card(note)

    def _append_note_card(self, note):
        if self.note_list is None:
            return
        if self.empty_notes_label is not None:
            self.note_list.remove_widget(self.empty_notes_label)
            self.empty_notes_label = None
        card = NoteCard(note, len(self.note_cards), self)
        card.size_hint = (1, None)
        card.height = self.note_card_height
        self.note_list.add_widget(card)
        self.note_cards.append(card)

    def begin_note_drag(self, card, grip, touch):
        self.drag_touch = touch
        self.drag_card = card
        self.drag_target = card.note_id
        touch.grab(grip)

    def move_note_drag(self, touch):
        self.drag_target = self.note_index_at(touch.pos)
        if self.drag_card:
            self.drag_card.opacity = 0.65

    def end_note_drag(self, touch):
        source = self.drag_card.note_id if self.drag_card else None
        target = self.drag_target
        if self.drag_card:
            self.drag_card.opacity = 1
        self.drag_touch = None
        self.drag_card = None
        self.drag_target = None
        if source is not None and target is not None and source != target:
            self.reorder_note(source, target)

    def note_index_at(self, position):
        for widget in self.walk():
            if isinstance(widget, NoteCard) and widget.collide_point(*position):
                return widget.note_id
        return None

    def reorder_note(self, source, target):
        updated_notes = list(self.notes)
        source_index = next(
            (index for index, note in enumerate(updated_notes)
             if note["id"] == source),
            None
        )
        target_index = next(
            (index for index, note in enumerate(updated_notes)
             if note["id"] == target),
            None
        )
        if source_index is None or target_index is None:
            return
        moved_note = updated_notes.pop(source_index)
        updated_notes.insert(target_index, moved_note)
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            self.storage_error = f"Couldn't reorder notes: {error}"
            self.show_note_list()
            return
        self.notes = updated_notes
        self.show_note_list()

    def open_note(self, note_id):
        if self.editing:
            return
        if not any(note["id"] == note_id for note in self.notes):
            self.storage_error = "Couldn't open note: it no longer exists."
            self.show_note_list(refresh=True)
            return
        self.edit_note(note_id)

    def edit_note(self, note_id=None):
        if note_id is not None and not any(
            note["id"] == note_id for note in self.notes
        ):
            return
        note = next(
            (item for item in self.notes if item["id"] == note_id), {}
        )
        self._editing_note_id = note_id
        self.note_editor_view.clear_widgets()
        self._show_view(True)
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
        back_button.bind(
            on_release=lambda *_: self.show_note_list(refresh=True)
        )
        header.add_widget(back_button)
        self.note_editor_view.add_widget(header)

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
        self.note_editor_view.add_widget(title_input)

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
        self.note_editor_view.add_widget(toolbar)

        body_text = note.get("content", "")
        body_input = TextInput(
            text=body_text,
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
        self.note_editor_view.add_widget(body_input)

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
        self.note_editor_view.add_widget(status)
        actions = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        done_button = RoundedButton(
            text="Done",
            bg_color=PURPLE
        )
        actions.add_widget(done_button)
        if note_id is not None:
            delete_button = RoundedButton(
                text="Delete Note",
                bg_color=(0.68, 0.28, 0.38, 1)
            )
            actions.add_widget(delete_button)
            delete_button.bind(
                on_release=lambda *_: self.delete_note(note_id)
            )
        else:
            actions.add_widget(Widget())
        self.note_editor_view.add_widget(actions)

        done_button.bind(
            on_release=lambda *_: self.save_note(
                note_id, title_input.text.strip(), body_input.text, status
            )
        )

    def save_note(self, note_id, title, content, status):
        if not title and not content.strip():
            status.text = "Add a title or some note text before saving."
            return
        updated_notes = list(self.notes)
        if note_id is None:
            note_data = {
                "id": str(uuid4()),
                "title": title or "Untitled Note",
                "content": content
            }
            updated_notes.append(note_data)
        else:
            index = next(
                (index for index, note in enumerate(updated_notes)
                 if note["id"] == note_id),
                None
            )
            if index is None:
                status.text = "Couldn't save note: it no longer exists."
                return
            note_data = {
                "id": note_id,
                "title": title or "Untitled Note",
                "content": content
            }
            updated_notes[index] = note_data
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            status.text = f"Couldn't save note: {error}"
            return
        self.notes = updated_notes
        self.storage_error = ""
        self.show_note_list(refresh=True)

    def _write_notes(self, notes):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.storage_path.with_suffix(
            self.storage_path.suffix + ".tmp"
        )
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(notes, file, ensure_ascii=False, indent=2)
            file.flush()
        temporary_path.replace(self.storage_path)

    def delete_note(self, note_id):
        updated_notes = [
            note for note in self.notes if note["id"] != note_id
        ]
        if len(updated_notes) == len(self.notes):
            return
        try:
            self._write_notes(updated_notes)
        except OSError as error:
            self.storage_error = f"Couldn't delete note: {error}"
            self.show_note_list(refresh=True)
            return
        self.notes = updated_notes
        self.storage_error = ""
        self.show_note_list(refresh=True)
