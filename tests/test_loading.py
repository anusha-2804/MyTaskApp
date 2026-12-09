"""Damaged or unexpected data must never stop the app from starting (review bug B5)."""
import json

import time_off
from conftest import load_store
from storage import atomic_write_json, load_json
from task_data import BUILTIN_CATEGORIES, TASKS
from task_manager import TaskManager


def test_truncated_task_file_is_set_aside(data_dir, today):
    path = data_dir / "task_history.json"
    path.write_text('{"Finances": [', encoding="utf-8")
    load_store(path)
    assert TaskManager.load_warning
    assert list(data_dir.glob("task_history.corrupt-*.json"))
    assert set(BUILTIN_CATEGORIES) <= set(TASKS)
    assert json.loads(path.read_text())


def test_wrong_top_level_type_is_set_aside(data_dir, today):
    path = data_dir / "task_history.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    load_store(path)
    assert TaskManager.load_warning
    assert list(data_dir.glob("task_history.corrupt-*.json"))


def test_unknown_category_is_kept_alongside_builtins(data_dir, today):
    path = data_dir / "task_history.json"
    path.write_text(json.dumps({"Work": [{"name": "x"}]}), encoding="utf-8")
    load_store(path)
    assert list(TASKS)[: len(BUILTIN_CATEGORIES)] == list(BUILTIN_CATEGORIES)
    assert TASKS["Work"][0]["name"] == "x"


def test_bad_field_types_are_coerced(data_dir, today):
    path = data_dir / "task_history.json"
    path.write_text(json.dumps({"Finances": [
        {"name": "Bad", "recurring": True, "recurrence_days": "abc",
         "due_date": "2026-01-01", "stars": "lots", "priority": "??",
         "completed": "false", "postponement_history": "nope",
         "excluded_dates": ["not a date", "2026-02-01"]},
        "not a task",
        {"name": 42, "due_date": "31/12/2026", "stars": 9},
    ]}), encoding="utf-8")
    manager = load_store(path)
    manager.get_tasks_for_date(today())
    manager.get_tasks("Finances")
    bad, numbered = TASKS["Finances"]
    assert bad["recurrence_days"] == 0
    assert bad["stars"] == 0
    assert bad["priority"] == "Not Urgent + Not Important"
    assert bad["completed"] is False
    assert bad["postponement_history"] == []
    assert bad["excluded_dates"] == ["2026-02-01"]
    assert numbered["name"] == "42"
    assert numbered["due_date"] is None
    assert numbered["stars"] == 5


def test_duplicate_occurrences_from_old_bug_are_cleaned_up(data_dir, today):
    day = today().isoformat()
    copy = {"name": "Daily", "recurring": True, "recurrence_days": 1,
            "recurrence_id": "series", "recurrence_instance": True,
            "original_due_date": "2026-12-01", "due_date": day}
    path = data_dir / "task_history.json"
    path.write_text(json.dumps({"Finances": [
        {"name": "Daily", "recurring": True, "recurrence_days": 1,
         "recurrence_id": "series", "due_date": "2026-11-30"},
        dict(copy), dict(copy), dict(copy),
    ]}), encoding="utf-8")
    manager = load_store(path)
    open_copies = [
        t for t in TASKS["Finances"]
        if t.get("recurrence_instance") and not t["cancelled"]
    ]
    assert len(open_copies) == 1
    assert len(TASKS["Finances"]) == 4
    assert manager.get_tasks("Finances")


def test_damaged_days_off_file_is_set_aside(data_dir):
    path = data_dir / "days_off.json"
    path.write_text("{oops", encoding="utf-8")
    time_off.configure_storage(path)
    assert time_off.load_warning
    assert time_off.entries() == []


def test_invalid_days_off_entries_are_skipped(data_dir):
    path = data_dir / "days_off.json"
    path.write_text(json.dumps([
        {"start": "2026-12-01", "end": "2026-12-03", "type": "Vacation"},
        {"start": "2026-12-05", "end": "2026-12-01", "type": "Vacation"},
        {"start": "nope", "end": "2026-12-03", "type": "Sick day"},
        "x",
    ]), encoding="utf-8")
    time_off.configure_storage(path)
    assert len(time_off.entries()) == 1
    assert time_off.is_day_off("2026-12-02")


def test_atomic_write_round_trip(tmp_path):
    path = tmp_path / "nested" / "data.json"
    atomic_write_json(path, {"a": [1, 2]})
    assert load_json(path, None, dict).data == {"a": [1, 2]}
    assert [p.name for p in path.parent.iterdir()] == ["data.json"]
