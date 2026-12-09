import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

from kivy.clock import mainthread
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.utils import platform

from task_data import TASKS
from task_manager import TaskManager, normalise_task_mapping
from time_off import configure_storage, is_valid_entry
from ui_components import CloseablePopup as Popup


BACKUP_FORMAT = "mytaskapp-backup"
BACKUP_VERSION = 1
ANDROID_EXPORT_REQUEST = 4101
ANDROID_IMPORT_REQUEST = 4102


class BackupError(ValueError):
    pass


def _read_json(path, default):
    path = Path(path)
    if not path.exists():
        return default
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise BackupError(f"Couldn't read {path.name}: {error}") from error


def make_backup(storage_dir):
    storage_dir = Path(storage_dir)
    tasks = _read_json(storage_dir / "task_history.json", TASKS)
    days_off = _read_json(storage_dir / "days_off.json", [])
    notes = _read_json(storage_dir / "notes.json", [])
    settings = _read_json(storage_dir / "settings.json", {})
    payload = {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "application_id": "com.anusha2804.mytaskapp",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "data": {
            "tasks": tasks,
            "days_off": days_off,
            "notes": notes,
            "settings": settings
        }
    }
    serialized = json.dumps(
        payload, ensure_ascii=False, indent=2
    ).encode("utf-8")
    _validate_backup(serialized)
    return serialized


def _validate_backup(payload):
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BackupError(f"Backup is not valid UTF-8 JSON: {error}") from error

    if (
        not isinstance(data, dict)
        or data.get("format") != BACKUP_FORMAT
        or data.get("version") != BACKUP_VERSION
        or not isinstance(data.get("data"), dict)
    ):
        raise BackupError("This is not a supported MyTaskApp backup.")

    personal_data = data["data"]
    tasks = personal_data.get("tasks")
    days_off = personal_data.get("days_off")
    notes = personal_data.get("notes")
    settings = personal_data.get("settings", {})

    if not isinstance(tasks, dict) or any(
        not isinstance(category, str)
        or category not in TASKS
        or not isinstance(items, list)
        or any(not isinstance(task, dict) for task in items)
        for category, items in tasks.items()
    ):
        raise BackupError("Backup task data has an invalid format.")
    for items in tasks.values():
        for task in items:
            if not isinstance(task.get("name"), str):
                raise BackupError("A task in the backup has no valid name.")
            for field in (
                "due_date", "original_due_date", "recurrence_start",
                "completed_at", "outcome_at", "cancelled_at"
            ):
                value = task.get(field)
                if value is not None:
                    try:
                        date.fromisoformat(value)
                    except (TypeError, ValueError) as error:
                        raise BackupError(
                            f"A task contains an invalid {field} date."
                        ) from error

    # Coerce field types (stars, flags, recurrence interval, history...) the
    # same way the app does on startup, so a backup that passes validation
    # can never crash the app after it is restored.
    tasks = normalise_task_mapping(tasks)

    if not isinstance(days_off, list):
        raise BackupError("Backup time-off data has an invalid format.")
    for entry in days_off:
        if not isinstance(entry, dict):
            raise BackupError("Backup time-off data has an invalid entry.")
        if not is_valid_entry(entry):
            raise BackupError("Backup time-off range or type is invalid.")

    if not isinstance(notes, list) or any(
        not isinstance(note, dict)
        or not isinstance(note.get("title"), str)
        or not isinstance(note.get("content"), str)
        for note in notes
    ):
        raise BackupError("Backup notes have an invalid format.")

    if not isinstance(settings, dict):
        raise BackupError("Backup settings have an invalid format.")

    normalized = {
        "task_history.json": tasks,
        "days_off.json": days_off,
        "notes.json": notes,
        "settings.json": settings
    }
    return {
        name: json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        for name, value in normalized.items()
    }


def _stage_file(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="wb",
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        delete=False
    )
    try:
        with handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        Path(handle.name).unlink(missing_ok=True)
        raise
    return Path(handle.name)


def restore_backup(payload, storage_dir):
    replacement_data = _validate_backup(payload)
    storage_dir = Path(storage_dir)
    destinations = {
        storage_dir / name: content
        for name, content in replacement_data.items()
    }
    previous_data = {
        path: path.read_bytes() if path.exists() else None
        for path in destinations
    }
    staged = {}
    replaced = []

    try:
        for path, content in destinations.items():
            staged[path] = _stage_file(path, content)
        for path, temporary_path in staged.items():
            os.replace(temporary_path, path)
            replaced.append(path)
    except OSError as error:
        rollback_errors = []
        for path in reversed(replaced):
            previous = previous_data[path]
            try:
                if previous is None:
                    path.unlink(missing_ok=True)
                else:
                    rollback_path = _stage_file(path, previous)
                    os.replace(rollback_path, path)
            except OSError as rollback_error:
                rollback_errors.append(f"{path.name}: {rollback_error}")
        details = (
            " Rollback errors: " + "; ".join(rollback_errors)
            if rollback_errors else ""
        )
        raise BackupError(f"Couldn't restore backup: {error}.{details}") from error
    finally:
        for temporary_path in staged.values():
            temporary_path.unlink(missing_ok=True)


class PersonalDataBackup:
    def __init__(self, storage_dir, on_restored=None, on_message=None):
        self.storage_dir = Path(storage_dir)
        self.on_restored = on_restored
        self.on_message = on_message
        self._request_mode = None
        if platform == "android":
            from android import activity

            activity.bind(on_activity_result=self._on_android_activity_result)

    def export_backup(self):
        try:
            payload = make_backup(self.storage_dir)
            self._pending_payload = payload
            if platform == "android":
                self._start_android_document_picker("export")
            elif platform == "win":
                self._save_with_windows_dialog(payload)
            else:
                raise BackupError(
                    "Backup export is supported on Android and Windows."
                )
        except (BackupError, OSError, RuntimeError) as error:
            self._message(f"Couldn't export backup: {error}")

    def restore_backup(self):
        self._confirm_restore()

    def _confirm_restore(self):
        content = BoxLayout(
            orientation="vertical", spacing=dp(12), padding=dp(16)
        )
        content.add_widget(Label(
            text=(
                "Restoring replaces the tasks, notes, history, time-off "
                "records and settings currently on this device."
            ),
            halign="left",
            valign="middle"
        ))
        actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        popup = Popup(
            title="Restore backup?",
            content=content,
            size_hint=(0.9, 0.42),
            auto_dismiss=True
        )
        cancel = Button(text="Cancel")
        choose = Button(text="Choose backup")
        actions.add_widget(cancel)
        actions.add_widget(choose)
        content.add_widget(actions)
        cancel.bind(on_release=popup.dismiss)
        choose.bind(on_release=lambda *_: (popup.dismiss(), self._choose_backup()))
        popup.open()

    def _choose_backup(self):
        try:
            if platform == "android":
                self._start_android_document_picker("restore")
            elif platform == "win":
                self._restore_with_windows_dialog()
            else:
                raise BackupError(
                    "Backup restore is supported on Android and Windows."
                )
        except (BackupError, OSError, RuntimeError) as error:
            self._message(f"Couldn't restore backup: {error}")

    def _save_with_windows_dialog(self, payload):
        import tkinter as tk
        from tkinter import TclError, filedialog

        try:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            try:
                filename = filedialog.asksaveasfilename(
                    parent=root,
                    title="Save MyTaskApp backup",
                    defaultextension=".json",
                    filetypes=[
                        ("MyTaskApp backup", "*.json"),
                        ("All files", "*.*")
                    ]
                )
            finally:
                root.destroy()
        except TclError as error:
            raise BackupError(f"Couldn't open the Windows file dialog: {error}") from error
        if not filename:
            return
        Path(filename).write_bytes(payload)
        self._message("Backup saved successfully.")

    def _restore_with_windows_dialog(self):
        import tkinter as tk
        from tkinter import TclError, filedialog

        try:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            try:
                filename = filedialog.askopenfilename(
                    parent=root,
                    title="Choose a MyTaskApp backup",
                    filetypes=[
                        ("MyTaskApp backup", "*.json"),
                        ("All files", "*.*")
                    ]
                )
            finally:
                root.destroy()
        except TclError as error:
            raise BackupError(f"Couldn't open the Windows file dialog: {error}") from error
        if filename:
            self._restore_bytes(Path(filename).read_bytes())

    def _start_android_document_picker(self, mode):
        from jnius import JavaException, autoclass

        intent_class = autoclass("android.content.Intent")
        activity_class = autoclass("org.kivy.android.PythonActivity")
        intent_action = (
            intent_class.ACTION_CREATE_DOCUMENT
            if mode == "export"
            else intent_class.ACTION_OPEN_DOCUMENT
        )
        intent = intent_class(intent_action)
        intent.addCategory(intent_class.CATEGORY_OPENABLE)
        intent.setType("application/json")
        if mode == "export":
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            intent.putExtra(
                intent_class.EXTRA_TITLE,
                f"MyTaskApp-backup-{timestamp}.json"
            )
            request_code = ANDROID_EXPORT_REQUEST
        else:
            request_code = ANDROID_IMPORT_REQUEST
        self._request_mode = mode
        try:
            activity_class.mActivity.startActivityForResult(intent, request_code)
        except JavaException as error:
            self._request_mode = None
            raise BackupError(
                f"Couldn't open Android's document picker: {error}"
            ) from error

    @mainthread
    def _on_android_activity_result(self, request_code, result_code, intent):
        # Android delivers this on its own activity thread; @mainthread runs
        # it on Kivy's thread, which is the only one allowed to touch the UI.
        modes = {
            ANDROID_EXPORT_REQUEST: "export",
            ANDROID_IMPORT_REQUEST: "restore"
        }
        mode = modes.get(request_code)
        if mode is None:
            return
        self._request_mode = None
        try:
            from jnius import JavaException, autoclass

            if result_code != -1 or intent is None:
                self._message("Backup operation canceled.")
                return
            uri = intent.getData()
            if uri is None:
                self._message("The document picker returned no file.")
                return
            activity_class = autoclass("org.kivy.android.PythonActivity")
            content_resolver = activity_class.mActivity.getContentResolver()
            if mode == "export":
                self._write_android_document(content_resolver, uri)
                self._message("Backup saved successfully.")
            else:
                payload = self._read_android_document(content_resolver, uri)
                self._restore_bytes(payload)
        except (
            BackupError, OSError, RuntimeError, ValueError, JavaException
        ) as error:
            self._message(f"Couldn't process backup: {error}")

    def _write_android_document(self, content_resolver, uri):
        from jnius import autoclass

        stream = content_resolver.openOutputStream(uri)
        if stream is None:
            raise BackupError("Couldn't open the selected backup destination.")
        try:
            java_string = autoclass("java.lang.String")(self._pending_payload.decode("utf-8"))
            stream.write(java_string.getBytes("UTF-8"))
            stream.flush()
        finally:
            stream.close()

    @staticmethod
    def _read_android_document(content_resolver, uri):
        from jnius import autoclass, jarray

        stream = content_resolver.openInputStream(uri)
        if stream is None:
            raise BackupError("Couldn't open the selected backup.")
        output = autoclass("java.io.ByteArrayOutputStream")()
        buffer = jarray("b")([0] * 8192)
        try:
            while True:
                count = stream.read(buffer)
                if count < 0:
                    break
                output.write(buffer, 0, count)
        finally:
            stream.close()
        java_bytes = output.toByteArray()
        raw_bytes = bytes(value & 0xFF for value in java_bytes)
        return raw_bytes

    def _restore_bytes(self, payload):
        restore_backup(payload, self.storage_dir)
        TaskManager.reload_storage()
        configure_storage(self.storage_dir / "days_off.json")
        if self.on_restored:
            self.on_restored()
        self._message("Backup restored successfully.")

    def _message(self, text):
        if self.on_message:
            self.on_message(text)
