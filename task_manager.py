
import json
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from task_data import TASKS


class TaskManager:
    _storage_path = None
    _storage_loaded = False

    @classmethod
    def configure_storage(cls, storage_path):
        """Load task history once and persist it in the app's data directory."""
        cls._storage_path = Path(storage_path)
        if cls._storage_loaded:
            return

        if cls._storage_path.exists():
            with cls._storage_path.open(encoding="utf-8") as file:
                saved_tasks = json.load(file)
            if not isinstance(saved_tasks, dict):
                raise ValueError("Saved task data must be a category mapping.")
            TASKS.clear()
            TASKS.update(saved_tasks)

        for category, tasks in TASKS.items():
            for task in tasks:
                cls._ensure_history(task, category)
        cls._storage_loaded = True
        cls._save_tasks()

    @classmethod
    def _ensure_history(cls, task, category):
        now = datetime.now().isoformat(timespec="seconds")
        task.setdefault("task_id", str(uuid4()))
        task.setdefault("created_at", now)
        task.setdefault("original_due_date", task.get("due_date"))
        task.setdefault("original_category", category)
        task.setdefault("original_priority", task.get("priority"))
        task.setdefault("original_stars", task.get("stars", 0))
        task.setdefault("postponement_history", [])
        task.setdefault("postponement_count", 0)
        task.setdefault("cancelled", False)
        if task.get("recurring"):
            task.setdefault("recurrence_id", str(uuid4()))
            task.setdefault(
                "recurrence_start",
                task.get("original_due_date") or task.get("due_date")
            )
    @classmethod
    def _save_tasks(cls):
        if cls._storage_path is None:
            return
        cls._storage_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = cls._storage_path.with_suffix(
            cls._storage_path.suffix + ".tmp"
        )
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(TASKS, file, ensure_ascii=False, indent=2)
            file.flush()
        temporary_path.replace(cls._storage_path)

    @classmethod
    def reload_storage(cls):
        """Reload a validated restore into the shared in-memory task mapping."""
        if cls._storage_path is None or not cls._storage_path.exists():
            return
        with cls._storage_path.open(encoding="utf-8") as file:
            saved_tasks = json.load(file)
        if not isinstance(saved_tasks, dict) or any(
            not isinstance(category, str)
            or not isinstance(tasks, list)
            or any(not isinstance(task, dict) for task in tasks)
            for category, tasks in saved_tasks.items()
        ):
            raise ValueError("Saved task data must be a category mapping.")
        TASKS.clear()
        TASKS.update(saved_tasks)
        for category, tasks in TASKS.items():
            for task in tasks:
                cls._ensure_history(task, category)
        cls._save_tasks()

    def get_tasks(self, category):
        """Return open category tasks, showing each recurring series once."""
        tasks = TASKS.get(category, [])
        self._apply_carry_forward(tasks)
        recurring_series = set()
        visible = []
        for task in tasks:
            if task.get("cancelled"):
                continue
            if task.get("recurrence_instance"):
                continue
            recurrence_id = task.get("recurrence_id")
            if recurrence_id:
                if recurrence_id in recurring_series:
                    continue
                recurring_series.add(recurrence_id)
            if task.get("completed") or task.get("could_not_complete"):
                continue
            visible.append(task)
        return visible

    def get_tasks_for_date(self, target_date):
        """Get unfinished tasks scheduled for a date."""
        result = []

        for category, tasks in TASKS.items():
            generated = False
            for task in tuple(tasks):
                if task.get("recurring"):
                    generated = (
                        self.generate_recurring_tasks(category, task, target_date)
                        or generated
                    )
            self._apply_carry_forward(tasks)
            if generated:
                self._save_tasks()

            for task in tasks:
                if (
                    not task.get("cancelled", False)
                    and task.get("due_date") == target_date.isoformat()
                    and not task.get("completed", False)
                    and not task.get("could_not_complete", False)
                    and target_date.isoformat()
                    not in task.get("excluded_dates", [])
                ):
                    result.append((category, task))

        return result

    def add_task(self, category, name, priority, stars, recurring=False,
                 recurrence_days=0, carry_forward=False, due_date=None):

        task = {
            "name": name,
            "priority": priority,
            "stars": stars,
            "recurring": recurring,
            "recurrence_days": recurrence_days if recurring else 0,
            "carry_forward": carry_forward,
            "due_date": due_date.isoformat() if due_date else None,
            "completed": False,
            "original_due_date": due_date.isoformat() if due_date else None,
            "original_category": category,
            "original_priority": priority,
            "original_stars": stars,
            "postponement_history": [],
            "postponement_count": 0,
            "cancelled": False
        }
        if recurring and due_date:
            task["recurrence_start"] = due_date.isoformat()
            task["recurrence_id"] = str(uuid4())
        task["task_id"] = str(uuid4())
        task["created_at"] = datetime.now().isoformat(timespec="seconds")
        TASKS[category].append(task)
        self._save_tasks()

    def update_task(self, task, name, priority, stars, recurring,
                    recurrence_days, carry_forward, old_category=None,
                    new_category=None, due_date=None):
        if (
            old_category is not None
            and new_category is not None
            and old_category != new_category
        ):
            old_tasks = TASKS.get(old_category, [])
            if task in old_tasks:
                old_tasks.remove(task)
            TASKS.setdefault(new_category, []).append(task)

        category = new_category or old_category or task.get("original_category")
        self._ensure_history(task, category)
        old_due_date = task.get("due_date")
        new_due_date = due_date.isoformat() if due_date else None
        if not task.get("original_due_date") and new_due_date:
            task["original_due_date"] = new_due_date
        if old_due_date and new_due_date and old_due_date != new_due_date:
            self._record_postponement(task, old_due_date, new_due_date, "manual")

        task.update({
            "name": name,
            "priority": priority,
            "stars": stars,
            "recurring": recurring,
            "recurrence_days": recurrence_days if recurring else 0,
            "carry_forward": carry_forward,
            "due_date": new_due_date
        })
        if recurring and new_due_date and old_due_date != new_due_date:
            task["recurrence_start"] = new_due_date
        if recurring:
            task.setdefault("recurrence_id", str(uuid4()))
        self._save_tasks()

    def complete_task(self, task):
        task["completed"] = True
        task["completed_at"] = date.today().isoformat()
        task["cancelled"] = False
        self._save_tasks()

    def mark_could_not_complete(self, task, partial_percent=0):
        task["could_not_complete"] = True
        task["partial_percent"] = partial_percent
        task["outcome_at"] = date.today().isoformat()
        self._save_tasks()

    def delete_task(self, category, task, occurrence_only=False):
        recurrence_id = task.get("recurrence_id")
        if occurrence_only and recurrence_id:
            root = next(
                (
                    item for item in TASKS.get(category, [])
                    if item.get("recurrence_id") == recurrence_id
                    and not item.get("recurrence_instance")
                ),
                task
            )
            excluded_dates = root.setdefault("excluded_dates", [])
            due_date = task.get("due_date")
            if due_date and due_date not in excluded_dates:
                excluded_dates.append(due_date)
            if task is not root:
                task["cancelled"] = True
                task["cancelled_at"] = date.today().isoformat()
            self._save_tasks()
            return
        if recurrence_id:
            today = date.today()
            for item in TASKS.get(category, []):
                if item.get("recurrence_id") != recurrence_id:
                    continue
                due_date = item.get("due_date")
                if (
                    not item.get("recurrence_instance")
                    or not due_date
                    or date.fromisoformat(due_date) >= today
                ):
                    item["cancelled"] = True
                    item["cancelled_at"] = date.today().isoformat()
            self._save_tasks()
            return
        if task in TASKS.get(category, []):
            task["cancelled"] = True
            task["cancelled_at"] = date.today().isoformat()
            self._save_tasks()

    def assign_date(self, task, target_date):
        """Assign or remove a task's date."""
        old_due_date = task.get("due_date")
        new_due_date = target_date.isoformat() if target_date else None
        if not task.get("original_due_date") and new_due_date:
            task["original_due_date"] = new_due_date
        if old_due_date and new_due_date and old_due_date != new_due_date:
            self._record_postponement(task, old_due_date, new_due_date, "manual")
        task["due_date"] = target_date.isoformat() if target_date else None
        if task.get("recurring") and new_due_date and old_due_date != new_due_date:
            task["recurrence_start"] = new_due_date
        self._save_tasks()

    @staticmethod
    def _record_postponement(task, previous_date, new_date, kind):
        history = task.setdefault("postponement_history", [])
        history.append({
            "previous_date": previous_date,
            "new_date": new_date,
            "recorded_at": datetime.now().isoformat(timespec="seconds"),
            "type": kind
        })
        task["postponement_count"] = len(history)

    def _apply_carry_forward(self, tasks):
        today = date.today()
        changed = False

        for task in tasks:
            due_date = task.get("due_date")

            if (
                task.get("carry_forward")
                and not task.get("cancelled", False)
                and not task.get("completed", False)
                and due_date
                and date.fromisoformat(due_date) < today
            ):
                self._record_postponement(
                    task, due_date, today.isoformat(), "automatic"
                )
                task["due_date"] = today.isoformat()
                changed = True
        if changed:
            self._save_tasks()

    
    def generate_recurring_tasks(self, category, task, until_date):
        """Create the occurrence for a date being queried, if it is due."""

        if (
            not task.get("recurring")
            or task.get("recurrence_instance")
            or not task.get("due_date")
            or task.get("cancelled")
        ):
            return False

        days = int(task.get("recurrence_days", 0))
        if days <= 0:
            return False

        start = date.fromisoformat(
            task.get("recurrence_start")
            or task.get("original_due_date")
            or task["due_date"]
        )
        days_since_start = (until_date - start).days
        if days_since_start <= 0 or days_since_start % days:
            return False

        occurrence_date = until_date.isoformat()
        if occurrence_date in task.get("excluded_dates", []):
            return False

        recurrence_id = task.setdefault("recurrence_id", str(uuid4()))
        task.setdefault(
            "recurrence_start",
            task.get("original_due_date") or task["due_date"]
        )
        if any(
            item.get("recurrence_id") == recurrence_id
            and item.get("due_date") == occurrence_date
            for item in TASKS.get(category, [])
        ):
            return False

        new_task = task.copy()
        new_task["due_date"] = occurrence_date
        new_task["completed"] = False
        new_task.pop("could_not_complete", None)
        new_task.pop("partial_percent", None)
        new_task.pop("excluded_dates", None)
        new_task["recurrence_instance"] = True
        new_task["task_id"] = str(uuid4())
        new_task["created_at"] = datetime.now().isoformat(timespec="seconds")
        new_task["original_due_date"] = occurrence_date
        new_task["original_category"] = category
        new_task["original_priority"] = task.get("priority")
        new_task["original_stars"] = task.get("stars", 0)
        new_task["postponement_history"] = []
        new_task["postponement_count"] = 0
        new_task["cancelled"] = False
        TASKS[category].append(new_task)
        return True

    def __init__(self):
        if self._storage_loaded:
            for category, tasks in TASKS.items():
                for task in tasks:
                    self._ensure_history(task, category)
