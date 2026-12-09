from pathlib import Path

from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from storage import atomic_write_json, load_json
from theme import (
    ACCENT,
    BG,
    BORDER,
    BORDER_STRONG,
    DANGER,
    NOTE_THEMES,
    SURFACE,
    SURFACE_RAISED,
    TEXT,
    TEXT_MUTED,
    TEXT_ON_ACCENT,
    TEXT_SECONDARY,
    apply_card,
    apply_solid_bg,
    mix,
    with_alpha,
)
from ui_components import (
    CloseablePopup as Popup,
    ResponsiveScrollView,
    RoundedButton,
    StyledTextInput,
    VectorIconButton,
)

BACKGROUND = BG
PURPLE = ACCENT
MUTED = TEXT_MUTED
NOTES_FILE = "notes.json"


def _format_preview(content, max_lines=5, max_chars=130):
    """Preserve line breaks cleanly in note previews without Kivy's single-line shorten."""
    cleaned = content.strip()
    if not cleaned:
        return "Empty note"
    lines = [line.rstrip() for line in cleaned.splitlines()]
    truncated = False
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        truncated = True
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = text[: max_chars - 1].rstrip()
        truncated = True
    return text + ("…" if truncated else "")


class NoteCard(ButtonBehavior, BoxLayout):
    """Rounded dark note card with top accent bar, title, and multi-line preview."""

    def __init__(self, note, index, screen, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=(dp(14), dp(12), dp(12), dp(14)),
            spacing=dp(8),
            size_hint_y=None,
            height=dp(178),
            **kwargs,
        )
        self.note_index = index
        card_bg, accent = NOTE_THEMES[index % len(NOTE_THEMES)]
        self._base_bg = card_bg
        border_col = with_alpha(mix(BORDER, accent, 0.40), 0.72)

        with self.canvas.before:
            self._border_color = Color(*border_col)
            self._border_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(18)]
            )
            self._bg_color = Color(*card_bg)
            self._bg_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(17)]
            )
            Color(*accent)
            self._accent_bar = RoundedRectangle(
                pos=(self.x + dp(14), self.top - dp(4)),
                size=(dp(34), dp(3.5)),
                radius=[dp(2)],
            )
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        heading = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(4))
        title = Label(
            text=note["title"].strip() or "Untitled Note",
            color=TEXT,
            font_size=dp(16),
            bold=True,
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        title.bind(size=title.setter("text_size"))
        heading.add_widget(title)
        grip = NoteDragGrip(screen, self)
        heading.add_widget(grip)
        self.add_widget(heading)

        has_content = bool(note["content"].strip())
        preview = Label(
            text=_format_preview(note["content"]),
            color=TEXT_SECONDARY if has_content else TEXT_MUTED,
            font_size=dp(13),
            line_height=1.28,
            halign="left",
            valign="top",
        )
        preview.bind(size=preview.setter("text_size"))
        self.add_widget(preview)
        self.screen = screen
        self.drag_grip = grip
        self.bind(on_release=lambda *_: screen.edit_note(self.note_index))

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
        self._accent_bar.pos = (self.x + dp(14), self.top - dp(4.5))

    def on_state(self, _instance, value):
        self._bg_color.rgba = (
            mix(self._base_bg, (1, 1, 1, 1), 0.08)
            if value == "down"
            else self._base_bg
        )


class NoteDragGrip(Widget):
    def __init__(self, screen, card, **kwargs):
        super().__init__(size_hint_x=None, width=dp(26), **kwargs)
        self.screen = screen
        self.card = card
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*with_alpha(TEXT_SECONDARY, 0.55))
            dot_size = dp(2.8)
            for row in range(3):
                for column in range(2):
                    Ellipse(
                        pos=(
                            self.x + dp(7) + column * dp(6.5),
                            self.center_y - dp(7) + row * dp(6.5),
                        ),
                        size=(dot_size, dot_size),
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
        super().__init__(
            orientation="vertical",
            padding=(dp(16), dp(16), dp(16), dp(12)),
            spacing=dp(14),
            **kwargs,
        )
        self.storage_path = Path(storage_dir) / NOTES_FILE
        self.on_export_backup = on_export_backup
        self.on_restore_backup = on_restore_backup
        self.notes = []
        self.storage_error = ""
        self.status_message = ""
        self.load_warning = None
        self.drag_card = None
        self.drag_target = None
        self.editing = False
        self.load_notes()
        apply_solid_bg(self, BG)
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

        header = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        heading = Label(
            text="Notes",
            color=TEXT,
            font_size=dp(28),
            bold=True,
            halign="left",
            valign="middle",
        )
        heading.bind(size=heading.setter("text_size"))
        header.add_widget(heading)

        backup_button = RoundedButton(
            text="Backup",
            size_hint=(None, None),
            size=(dp(68), dp(36)),
            pos_hint={"center_y": 0.5},
            font_size=dp(12),
            bg_color=SURFACE_RAISED,
            text_color=TEXT_SECONDARY,
            border_color=BORDER,
            radius=dp(11),
        )
        restore_button = RoundedButton(
            text="Restore",
            size_hint=(None, None),
            size=(dp(68), dp(36)),
            pos_hint={"center_y": 0.5},
            font_size=dp(12),
            bg_color=SURFACE_RAISED,
            text_color=TEXT_SECONDARY,
            border_color=BORDER,
            radius=dp(11),
        )
        add_button = VectorIconButton(
            icon="plus",
            size=(dp(38), dp(38)),
            pos_hint={"center_y": 0.5},
            bg_color=ACCENT,
            icon_color=TEXT_ON_ACCENT,
            border_color=None,
            radius=dp(12),
        )
        add_button.bind(on_release=lambda *_: self.edit_note())
        if self.on_export_backup:
            backup_button.bind(on_release=lambda *_: self.on_export_backup())
        else:
            backup_button.disabled = True
        if self.on_restore_backup:
            restore_button.bind(on_release=lambda *_: self.on_restore_backup())
        else:
            restore_button.disabled = True

        header.add_widget(backup_button)
        header.add_widget(restore_button)
        header.add_widget(add_button)
        self.add_widget(header)

        message = self.storage_error or self.status_message
        self.status_message = ""
        if message:
            error_label = Label(
                text=message,
                color=DANGER,
                font_size=dp(13),
                size_hint_y=None,
                height=dp(44),
                halign="left",
                valign="middle",
            )
            error_label.bind(size=error_label.setter("text_size"))
            self.add_widget(error_label)
        if self.storage_error:
            add_button.disabled = True
            return

        card_height = dp(178)
        scroll = NoteScrollView(self, do_scroll_x=False)
        self.note_list = GridLayout(
            cols=2,
            spacing=dp(12),
            padding=(0, dp(2), 0, dp(8)),
            size_hint_y=None,
            row_default_height=card_height,
            row_force_default=True,
        )
        self.note_list.bind(minimum_height=self.note_list.setter("height"))
        scroll.add_widget(self.note_list)
        self.add_widget(scroll)

        if not self.notes:
            self.note_list.cols = 1
            empty = BoxLayout(
                orientation="vertical",
                padding=dp(24),
                spacing=dp(6),
                size_hint_y=None,
                height=dp(116),
            )
            apply_card(empty, bg=SURFACE, border=BORDER, radius=dp(18))
            t1 = Label(
                text="No notes yet",
                color=TEXT,
                font_size=dp(16),
                bold=True,
                halign="center",
                valign="middle",
            )
            t1.bind(size=t1.setter("text_size"))
            t2 = Label(
                text="Tap + to jot down an idea or checklist.",
                color=TEXT_MUTED,
                font_size=dp(13),
                halign="center",
                valign="middle",
            )
            t2.bind(size=t2.setter("text_size"))
            empty.add_widget(t1)
            empty.add_widget(t2)
            self.note_list.row_default_height = dp(116)
            self.note_list.add_widget(empty)
            return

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

        header = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(12))
        back_button = VectorIconButton(
            icon="left",
            size=(dp(40), dp(40)),
            bg_color=SURFACE_RAISED,
            icon_color=TEXT,
            border_color=BORDER,
            pos_hint={"center_y": 0.5},
        )
        back_button.bind(on_release=lambda *_: self.show_note_list())
        header.add_widget(back_button)
        heading = Label(
            text="Edit Note" if index is not None else "New Note",
            color=TEXT,
            font_size=dp(21),
            bold=True,
            halign="left",
            valign="middle",
        )
        heading.bind(size=heading.setter("text_size"))
        header.add_widget(heading)
        self.add_widget(header)

        title_input = StyledTextInput(
            text=note.get("title", ""),
            hint_text="Note title",
            multiline=False,
            size_hint_y=None,
            height=dp(52),
            font_size=dp(19),
            radius=dp(14),
        )
        self.add_widget(title_input)

        toolbar = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
        list_button = RoundedButton(
            text="+ List Item",
            bg_color=SURFACE_RAISED,
            text_color=TEXT,
            border_color=BORDER_STRONG,
            radius=dp(11),
            font_size=dp(13),
            size_hint_x=None,
            width=dp(116),
        )
        toolbar.add_widget(list_button)
        hint_lbl = Label(
            text="Write freely, or add bullet points.",
            color=TEXT_MUTED,
            font_size=dp(12.5),
            halign="left",
            valign="middle",
        )
        hint_lbl.bind(size=hint_lbl.setter("text_size"))
        toolbar.add_widget(hint_lbl)
        self.add_widget(toolbar)

        body_input = StyledTextInput(
            text=note.get("content", ""),
            hint_text="Start writing...",
            multiline=True,
            font_size=dp(16),
            radius=dp(16),
            padding=(dp(4), dp(12)),
        )
        self.add_widget(body_input)

        def add_list_item(*_):
            body_input.insert_text("\n- ")
            body_input.focus = True

        list_button.bind(on_release=add_list_item)

        status = Label(
            text="",
            color=DANGER,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(18),
        )
        self.add_widget(status)

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        done_button = RoundedButton(
            text="Save Note",
            bg_color=ACCENT,
            radius=dp(14),
        )
        actions.add_widget(done_button)
        if index is not None:
            delete_button = RoundedButton(
                text="Delete",
                bg_color=mix(SURFACE_RAISED, DANGER, 0.24),
                text_color=mix(TEXT, DANGER, 0.60),
                border_color=with_alpha(DANGER, 0.55),
                radius=dp(14),
                size_hint_x=0.62,
            )
            actions.add_widget(delete_button)
            delete_button.bind(
                on_release=lambda *_: self.confirm_delete_note(index)
            )
        self.add_widget(actions)

        done_button.bind(
            on_release=lambda *_: self.save_note(
                index, title_input.text.strip(), body_input.text, status
            )
        )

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
            orientation="vertical",
            spacing=dp(12),
            padding=(dp(16), dp(6), dp(16), dp(14)),
        )
        title = self.notes[index]["title"].strip() or "Untitled Note"
        question = Label(
            text=f'Delete "{title}"?\n\nThis cannot be undone.',
            color=TEXT_SECONDARY,
            font_size=dp(15),
            halign="center",
            valign="middle",
        )
        question.bind(size=question.setter("text_size"))
        content.add_widget(question)
        buttons = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        cancel_button = RoundedButton(
            text="Cancel",
            bg_color=SURFACE_RAISED,
            text_color=TEXT,
            border_color=BORDER,
        )
        delete_button = RoundedButton(
            text="Delete",
            bg_color=DANGER,
            text_color=TEXT_ON_ACCENT,
        )
        buttons.add_widget(cancel_button)
        buttons.add_widget(delete_button)
        content.add_widget(buttons)
        popup = Popup(
            title="Delete note",
            content=content,
            size_hint=(0.86, None),
            height=dp(240),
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
