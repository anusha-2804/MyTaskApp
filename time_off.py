import json
from datetime import date
from pathlib import Path


_storage_path = None
_entries = []


def configure_storage(storage_path):
    global _storage_path, _entries
    _storage_path = Path(storage_path)
    if _storage_path.exists():
        with _storage_path.open(encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError("Saved time-off data must be a list.")
        _entries = data
    else:
        _entries = []
        _save()


def _save():
    if _storage_path is None:
        return
    _storage_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = _storage_path.with_suffix(
        _storage_path.suffix + ".tmp"
    )
    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(_entries, file, ensure_ascii=False, indent=2)
        file.flush()
    temporary_path.replace(_storage_path)


def entries():
    return list(_entries)


def add_day_off(start, end, kind):
    if start > end:
        raise ValueError("The end date must be on or after the start date.")
    if kind not in ("Sick day", "Vacation"):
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
    from datetime import timedelta

    count = 0
    current = start
    while current <= end:
        if not is_day_off(current):
            count += 1
        current += timedelta(days=1)
    return count


def elapsed_days_excluding_time_off(start, end):
    from datetime import timedelta

    return count_non_day_off_days(start + timedelta(days=1), end)
