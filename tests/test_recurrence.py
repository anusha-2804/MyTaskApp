"""Recurring tasks, carry-forward and postponements (review bugs B2, B3, B6, B8, B9)."""
import json
from datetime import timedelta

from task_data import TASKS


def named(category, name):
    return [task for task in TASKS[category] if task["name"] == name]


def due_on(store, day, name):
    return [task for _, task in store.get_tasks_for_date(day) if task["name"] == name]


def scan_month(store, today):
    """What the calendar does on every refresh: query each day of the month."""
    day = today.replace(day=1)
    while day.month == today.month:
        store.get_tasks_for_date(day)
        day += timedelta(days=1)


def test_recurring_carry_forward_task_does_not_multiply(store, today):
    store.add_task("Finances", "Daily", "Urgent + Important", 3, recurring=True,
                   recurrence_days=1, carry_forward=True,
                   due_date=today() - timedelta(days=5))
    counts = []
    for _ in range(3):
        scan_month(store, today())
        assert len(due_on(store, today(), "Daily")) == 1
        counts.append(len(named("Finances", "Daily")))
    assert counts[0] == counts[1] == counts[2]


def test_missed_weekly_occurrence_is_carried_once(store, today):
    store.add_task("Finances", "Weekly", "Urgent + Important", 3, recurring=True,
                   recurrence_days=7, carry_forward=True,
                   due_date=today() - timedelta(days=10))
    scan_month(store, today())
    scan_month(store, today())
    assert len(due_on(store, today(), "Weekly")) == 1


def test_moved_occurrence_does_not_reappear(store, today):
    store.add_task("Shopping", "Daily", "Urgent + Important", 3, recurring=True,
                   recurrence_days=1, due_date=today() - timedelta(days=1))
    [occurrence] = due_on(store, today(), "Daily")
    store.assign_date(occurrence, today() + timedelta(days=30))
    assert due_on(store, today(), "Daily") == []
    assert len(due_on(store, today() + timedelta(days=30), "Daily")) == 2


def test_series_stays_listed_after_first_occurrence_is_completed(store, today):
    store.add_task("Self-Wellness", "Series", "Urgent + Important", 3,
                   recurring=True, recurrence_days=7, due_date=today())
    [root] = named("Self-Wellness", "Series")
    store.complete_task(root)
    assert root in store.get_tasks("Self-Wellness")
    assert due_on(store, today() + timedelta(days=7), "Series")


def test_could_not_complete_is_not_carried_forward(store, today):
    task = store.add_task("Cleaning Chores", "Gave up", "Urgent + Important", 3,
                          carry_forward=True, due_date=today() - timedelta(days=3))
    store.mark_could_not_complete(task)
    store.get_tasks("Cleaning Chores")
    store.get_tasks_for_date(today())
    assert task["due_date"] == (today() - timedelta(days=3)).isoformat()
    assert task["postponement_history"] == []


def test_carry_forward_moves_open_task_to_today(store, today):
    task = store.add_task("Finances", "Late", "Urgent + Important", 3,
                          carry_forward=True, due_date=today() - timedelta(days=2))
    store.get_tasks_for_date(today())
    assert task["due_date"] == today().isoformat()
    assert task["postponement_count"] == 1


def test_moving_earlier_is_not_a_postponement(store, today):
    task = store.add_task("Shopping", "Earlier", "Urgent + Important", 3,
                          due_date=today() + timedelta(days=5))
    store.assign_date(task, today() + timedelta(days=1))
    assert task["postponement_count"] == 0
    store.assign_date(task, today() + timedelta(days=4))
    assert task["postponement_count"] == 1


def test_future_occurrences_are_previews_until_used(store, today):
    store.add_task("Finances", "Daily", "Urgent + Important", 3, recurring=True,
                   recurrence_days=1, due_date=today())
    stored = len(named("Finances", "Daily"))
    future = today() + timedelta(days=40)
    [preview] = due_on(store, future, "Daily")
    assert len(named("Finances", "Daily")) == stored

    store.complete_task(preview)
    assert len(named("Finances", "Daily")) == stored + 1
    assert due_on(store, future, "Daily") == []


def test_new_occurrence_does_not_copy_outcome_fields(store, today):
    root = store.add_task("Finances", "Daily", "Urgent + Important", 3,
                          recurring=True, recurrence_days=1, due_date=today())
    store.complete_task(root)
    store.set_today_order([root])
    today.advance()
    [occurrence] = due_on(store, today(), "Daily")
    for field in ("completed_at", "today_order", "today_order_date"):
        assert field not in occurrence


def test_delete_one_occurrence_keeps_series(store, today):
    store.add_task("Finances", "Daily", "Urgent + Important", 3, recurring=True,
                   recurrence_days=1, due_date=today() - timedelta(days=1))
    [occurrence] = due_on(store, today(), "Daily")
    store.delete_task("Finances", occurrence, occurrence_only=True)
    assert due_on(store, today(), "Daily") == []
    assert due_on(store, today() + timedelta(days=1), "Daily")
    assert any(t["name"] == "Daily" for t in store.get_tasks("Finances"))


def test_delete_series_stops_future_occurrences(store, today):
    store.add_task("Finances", "Daily", "Urgent + Important", 3, recurring=True,
                   recurrence_days=1, due_date=today())
    [root] = named("Finances", "Daily")
    store.delete_task("Finances", root)
    assert due_on(store, today() + timedelta(days=1), "Daily") == []
    assert not any(t["name"] == "Daily" for t in store.get_tasks("Finances"))


def test_changing_interval_replaces_stored_upcoming_occurrences(store, today):
    root = store.add_task("Finances", "Series", "Urgent + Important", 3,
                          recurring=True, recurrence_days=1,
                          due_date=today() - timedelta(days=1))
    assert len(due_on(store, today(), "Series")) == 1
    store.update_task(root, "Series", "Urgent + Important", 3, True, 2, False,
                      old_category="Finances", new_category="Finances",
                      due_date=today() - timedelta(days=1))
    assert due_on(store, today(), "Series") == []
    assert len(due_on(store, today() + timedelta(days=1), "Series")) == 1


def test_moving_series_to_another_category_moves_its_occurrences(store, today):
    root = store.add_task("Finances", "Series", "Urgent + Important", 3,
                          recurring=True, recurrence_days=1,
                          due_date=today() - timedelta(days=1))
    store.get_tasks_for_date(today())
    store.update_task(root, "Series", "Urgent + Important", 3, True, 1, False,
                      old_category="Finances", new_category="Shopping",
                      due_date=today() - timedelta(days=1))
    assert named("Finances", "Series") == []
    assert len(due_on(store, today(), "Series")) == 1


def test_today_order_is_saved(store, today, data_dir):
    first = store.add_task("Finances", "A", "Urgent + Important", 3, due_date=today())
    second = store.add_task("Finances", "B", "Urgent + Important", 3, due_date=today())
    store.set_today_order([second, first])
    saved = json.loads((data_dir / "task_history.json").read_text())
    orders = {t["name"]: t.get("today_order") for t in saved["Finances"]}
    assert orders["B"] == 0 and orders["A"] == 1
