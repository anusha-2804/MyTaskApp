from datetime import date, timedelta
from pathlib import Path

from storage import atomic_write_json, load_json


DAY_OFF_TYPES = ("Sick day", "Vacation")

_storage_path = None
_entries = []
load_warning = None


def is_valid_entry(entry):
    if not isinstance(entry, dict) or entry.get("type") not in DAY_OFF_TYPES:
        return False
    try:
        start = date.fromisoformat(entry["start"])
        end = date.fromisoformat(entry["end"])
    except (KeyError, TypeError, ValueError):
        return False
    return start <= end


def configure_storage(storage_path):
    """Load days off. A damaged file is set aside instead of stopping the app."""
    global _storage_path, _entries, load_warning
    storage_path = Path(storage_path)
    existed = storage_path.exists()
    result = load_json(storage_path, [], list)
    load_warning = result.warning
    _entries = [
        {"start": entry["start"], "end": entry["end"], "type": entry["type"]}
        for entry in result.data if is_valid_entry(entry)
    ]
    _storage_path = storage_path if result.writable else None
    if not existed or result.warning or len(_entries) != len(result.data):
        _save()


def _save():
    if _storage_path is None:
        return
    atomic_write_json(_storage_path, _entries)


def entries():
    return list(_entries)


def add_day_off(start, end, kind):
    if start > end:
        raise ValueError("The end date must be on or after the start date.")
    if kind not in DAY_OFF_TYPES:
        raise ValueError("Choose Sick day or Vacation.")
    entry = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "type": kind
    }
    if entry not in _entries:
        _entries.append(entry)
        _entries.sort(key=lambda item: (item["start"], item["end"]))
        _save()
    return entry


def remove_day_off(entry):
    if entry in _entries:
        _entries.remove(entry)
        _save()


def is_day_off(value):
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError:
            return False
    if not isinstance(value, date):
        return False
    for entry in _entries:
        try:
            start = date.fromisoformat(entry["start"])
            end = date.fromisoformat(entry["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if start <= value <= end:
            return True
    return False


def count_non_day_off_days(start, end):
    count = 0
    current = start
    while current <= end:
        if not is_day_off(current):
            count += 1
        current += timedelta(days=1)
    return count


def elapsed_days_excluding_time_off(start, end):
    return count_non_day_off_days(start + timedelta(days=1), end)
