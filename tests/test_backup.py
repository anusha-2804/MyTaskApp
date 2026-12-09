"""Backup validation must not let damaged data through (review bug B5)."""
import json

import pytest

from personal_data_backup import BackupError, _validate_backup


def backup(tasks, days_off=None, notes=None):
    return json.dumps({
        "format": "mytaskapp-backup",
        "version": 1,
        "data": {"tasks": tasks, "days_off": days_off or [], "notes": notes or []},
    }).encode("utf-8")


def test_bad_field_types_are_coerced_before_restore(store):
    files = _validate_backup(backup({"Finances": [
        {"name": "t", "stars": "abc", "recurring": "yes", "recurrence_days": "x"}
    ]}))
    restored = json.loads(files["task_history.json"])
    task = restored["Finances"][0]
    assert task["stars"] == 0
    assert task["recurring"] is True
    assert task["recurrence_days"] == 0
    assert set(restored) >= {"Finances", "Shopping"}


def test_unknown_category_is_rejected(store):
    with pytest.raises(BackupError):
        _validate_backup(backup({"Nope": [{"name": "t"}]}))


def test_invalid_day_off_is_rejected(store):
    with pytest.raises(BackupError):
        _validate_backup(backup({}, days_off=[
            {"start": "2026-12-05", "end": "2026-12-01", "type": "Vacation"}
        ]))
