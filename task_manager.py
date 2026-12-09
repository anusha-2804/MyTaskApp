from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from storage import atomic_write_json, load_json
from task_data import BUILTIN_CATEGORIES, PRIORITY_COLORS, TASKS


DEFAULT_PRIORITY = "Not Urgent + Not Important"
DATE_FIELDS = (
    "due_date", "original_due_date", "recurrence_start",
    "completed_at", "outcome_at", "cancelled_at"
)
BOOL_FIELDS = (
    "recurring", "carry_forward", "completed", "cancelled",
    "could_not_complete", "recurrence_instance", "superseded"
)
# Fields that describe one occurrence's own outcome. A newly generated
# occurrence must not inherit them from the series it was copied from.
OCCURRENCE_ONLY_FIELDS = (
    "completed_at", "outcome_at", "cancelled_at", "today_order",
    "today_order_date", "partial_percent", "could_not_complete",
    "excluded_dates", "superseded", "_virtual"
)


def _today():
    """Today's date. Tests replace this to simulate other days."""
    return date.today()


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _valid_date(value):
    return value if _parse_date(value) is not None else None


def _to_int(value, default, low=None, high=None):
    if isinstance(value, bool):
        value = int(value)
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    if low is not None:
        number = max(low, number)
    if high is not None:
        number = min(high, number)
    return number


def _to_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "1")
    return bool(value)


def normalise_task(task, category):
    """Return a cleaned copy of a stored task, or None if it is unusable.

    Every value the app later relies on is coerced to the type it expects,
    so a damaged or hand-edited file cannot crash the app. Used when loading
    the task file and when validating a backup before restoring it.
    """
    if not isinstance(task, dict):
        return None
    task = dict(task)

    name = task.get("name")
    task["name"] = name if isinstance(name, str) else (
        "Untitled task" if name is None else str(name)
    )
    if task.get("priority") not in PRIORITY_COLORS:
        task["priority"] = DEFAULT_PRIORITY
    if "original_priority" in task and (
        task["original_priority"] not in PRIORITY_COLORS
    ):
        task["original_priority"] = task["priority"]
    task["stars"] = _to_int(task.get("stars", 0), 0, 0, 5)
    if "original_stars" in task:
        task["original_stars"] = _to_int(
            task["original_stars"], task["stars"], 0, 5
        )

    for field in BOOL_FIELDS:
        if field in task:
            task[field] = _to_bool(task[field])
    task["recurrence_days"] = _to_int(task.get("recurrence_days", 0), 0, 0)
    if "partial_percent" in task:
        task["partial_percent"] = _to_int(task["partial_percent"], 0, 0, 100)
    if "today_order" in task:
        order = _to_int(task["today_order"], None)
        if order is None:
            task.pop("today_order")
        else:
            task["today_order"] = order
    if "today_order_date" in task and not _valid_date(task["today_order_date"]):
        task.pop("today_order_date")

    for field in DATE_FIELDS:
        if field in task:
            task[field] = _valid_date(task[field])

    excluded = task.get("excluded_dates")
    if excluded is not None:
        task["excluded_dates"] = [
            value for value in excluded if _valid_date(value)
        ] if isinstance(excluded, list) else []

    history = task.get("postponement_history")
    task["postponement_history"] = [
        entry for entry in history
        if isinstance(entry, dict)
        and _valid_date(entry.get("previous_date"))
        and _valid_date(entry.get("new_date"))
    ] if isinstance(history, list) else []
    task["postponement_count"] = len(task["postponement_history"])

    for field in ("task_id", "recurrence_id"):
        if field in task and not isinstance(task[field], str):
            task[field] = str(uuid4())
    for field in ("created_at", "original_category"):
        if field in task and not isinstance(task[field], str):
            task.pop(field)

    TaskManager._ensure_history(task, category)
    return task


def normalise_task_mapping(data):
    """Clean a whole category -> tasks mapping (see normalise_task)."""
    cleaned = {}
    for category, tasks in data.items():
        if not isinstance(category, str):
            continue
        if not isinstance(tasks, list):
            tasks = []
        cleaned[category] = [
            task for task in (normalise_task(item, category) for item in tasks)
            if task is not None
        ]
    ordered = {category: cleaned.pop(category, []) for category in BUILTIN_CATEGORIES}
    ordered.update(cleaned)
    _cancel_duplicate_occurrences(ordered)
    return ordered


def _cancel_duplicate_occurrences(mapping):
    """Clean up extra copies left by the old recurring-task duplication bug.

    Occurrences are grouped by series and the date they were generated for.
    Finished copies are always kept. Of the open copies, one is kept when no
    copy was finished; the rest are cancelled (not deleted).
    """
    groups = {}
    for tasks in mapping.values():
        for task in tasks:
            if (
                task.get("recurrence_instance")
                and task.get("recurrence_id")
                and task.get("original_due_date")
                and not task.get("cancelled")
            ):
                key = (task["recurrence_id"], task["original_due_date"])
                groups.setdefault(key, []).append(task)
    today = _today().isoformat()
    for group in groups.values():
        if len(group) < 2:
            continue
        open_copies = [task for task in group if TaskManager.is_open(task)]
        keep = [] if len(open_copies) < len(group) else open_copies[:1]
        for task in open_copies:
            if task not in keep:
                task["cancelled"] = True
                task["cancelled_at"] = today
                task["superseded"] = True


class TaskManager:
    _storage_path = None
    _storage_loaded = False
    load_warning = None

    @classmethod
    def configure_storage(cls, storage_path):
        """Load task history once and persist it in the app's data directory.

        A damaged file never stops the app: it is set aside and the app
        starts from the default tasks, with ``load_warning`` explaining why.
        """
        storage_path = Path(storage_path)
        if cls._storage_loaded:
            cls._storage_path = storage_path
            return

        result = load_json(storage_path, None, dict)
        cls.load_warning = result.warning
        cleaned = normalise_task_mapping(
            result.data if result.data is not None else TASKS
        )
        TASKS.clear()
        TASKS.update(cleaned)
        cls._storage_path = storage_path if result.writable else None
        cls._storage_loaded = True
        cls._save_tasks()

    @staticmethod
    def _ensure_history(task, category):
        task.setdefault("task_id", str(uuid4()))
        task.setdefault("created_at", _now())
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
        atomic_write_json(cls._storage_path, TASKS)

    @classmethod
    def reload_storage(cls):
        """Reload a validated restore into the shared in-memory task mapping."""
        if cls._storage_path is None or not cls._storage_path.exists():
            return
        result = load_json(cls._storage_path, None, dict)
        if result.warning:
            raise ValueError(result.warning)
        cleaned = normalise_task_mapping(result.data)
        TASKS.clear()
        TASKS.update(cleaned)
        cls._save_tasks()

    @staticmethod
    def is_open(task):
        return not (
            task.get("cancelled")
            or task.get("completed")
            or task.get("could_not_complete")
        )

    # ----- queries -------------------------------------------------------

    def get_tasks(self, category):
        """Return a category's open tasks, showing each recurring series once.

        A series stays listed while it is active, whatever happened to its
        first occurrence, so it can always be edited or stopped from here.
        """
        tasks = TASKS.get(category, [])
        if self._apply_carry_forward(tasks):
            self._save_tasks()
        recurring_series = set()
        visible = []
        for task in tasks:
            if task.get("cancelled") or task.get("recurrence_instance"):
                continue
            recurrence_id = task.get("recurrence_id")
            if task.get("recurring") and recurrence_id:
                if recurrence_id not in recurring_series:
                    recurring_series.add(recurrence_id)
                    visible.append(task)
                continue
            if task.get("completed") or task.get("could_not_complete"):
                continue
            visible.append(task)
        return visible

    def get_tasks_for_date(self, target_date):
        """Get unfinished tasks scheduled for a date.

        Recurring occurrences up to today are stored. Occurrences after today
        are returned as unsaved previews, so browsing the calendar ahead does
        not fill the data file; acting on a preview saves it.
        """
        persist = target_date <= _today()
        target = target_date.isoformat()
        result = []
        changed = False

        for category, tasks in TASKS.items():
            previews = []
            for task in tuple(tasks):
                occurrence = self._new_occurrence(category, task, target_date)
                if occurrence is None:
                    continue
                if persist:
                    tasks.append(occurrence)
                    changed = True
                else:
                    occurrence["_virtual"] = True
                    previews.append(occurrence)
            changed = self._apply_carry_forward(tasks) or changed

            for task in list(tasks) + previews:
                if (
                    self.is_open(task)
                    and task.get("due_date") == target
                    and target not in task.get("excluded_dates", [])
                ):
                    result.append((category, task))

        if changed:
            self._save_tasks()
        return result

    # ----- changes -------------------------------------------------------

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
        task["created_at"] = _now()
        TASKS.setdefault(category, []).append(task)
        self._save_tasks()
        return task

    def update_task(self, task, name, priority, stars, recurring,
                    recurrence_days, carry_forward, old_category=None,
                    new_category=None, due_date=None):
        self._materialize(task)
        is_series = bool(
            task.get("recurrence_id") and not task.get("recurrence_instance")
        )
        old_schedule = (
            task.get("recurring"),
            task.get("recurrence_days"),
            task.get("recurrence_start")
        )
        moved_category = (
            old_category is not None
            and new_category is not None
            and old_category != new_category
        )
        if moved_category:
            self._move_to_category(task, old_category, new_category)
            if is_series:
                for item in self._series_occurrences(task["recurrence_id"]):
                    self._move_to_category(item, None, new_category)

        category = new_category or old_category or task.get("original_category")
        self._ensure_history(task, category)
        old_due_date = task.get("due_date")
        new_due_date = due_date.isoformat() if due_date else None
        if not task.get("original_due_date") and new_due_date:
            task["original_due_date"] = new_due_date
        self._record_date_change(task, old_due_date, new_due_date)

        task.update({
            "name": name,
            "priority": priority,
            "stars": stars,
            "recurring": recurring,
            "recurrence_days": recurrence_days if recurring else 0,
            "carry_forward": carry_forward,
            "due_date": new_due_date
        })
        if task.get("recurrence_instance"):
            self._save_tasks()
            return
        if recurring and new_due_date and old_due_date != new_due_date:
            task["recurrence_start"] = new_due_date
        if recurring:
            task.setdefault("recurrence_id", str(uuid4()))
            task.setdefault("recurrence_start", new_due_date)
        new_schedule = (
            task.get("recurring"),
            task.get("recurrence_days"),
            task.get("recurrence_start")
        )
        if is_series and new_schedule != old_schedule:
            self._supersede_future_occurrences(task)
        self._save_tasks()

    def complete_task(self, task):
        self._materialize(task)
        task["completed"] = True
        task["completed_at"] = _today().isoformat()
        task["cancelled"] = False
        self._save_tasks()

    def mark_could_not_complete(self, task, partial_percent=0):
        self._materialize(task)
        task["could_not_complete"] = True
        task["partial_percent"] = partial_percent
        task["outcome_at"] = _today().isoformat()
        self._save_tasks()

    def delete_task(self, category, task, occurrence_only=False):
        """Delete a task.

        For a recurring task, ``occurrence_only`` removes just this date and
        keeps the series; otherwise the series and its upcoming occurrences
        are cancelled while past occurrences stay in the history.
        """
        today = _today()
        recurrence_id = task.get("recurrence_id")
        if occurrence_only and recurrence_id:
            root = self._series_root(recurrence_id) or task
            excluded_dates = root.setdefault("excluded_dates", [])
            due_date = task.get("due_date")
            if due_date and due_date not in excluded_dates:
                excluded_dates.append(due_date)
            if task is not root and not task.get("_virtual"):
                task["cancelled"] = True
                task["cancelled_at"] = today.isoformat()
            self._save_tasks()
            return
        if recurrence_id:
            for item in self._all_tasks():
                if item.get("recurrence_id") != recurrence_id:
                    continue
                due = _parse_date(item.get("due_date"))
                if (
                    not item.get("recurrence_instance")
                    or due is None
                    or due >= today
                ):
                    item["cancelled"] = True
                    item["cancelled_at"] = today.isoformat()
            self._save_tasks()
            return
        if task in TASKS.get(category, []):
            task["cancelled"] = True
            task["cancelled_at"] = today.isoformat()
            self._save_tasks()

    def assign_date(self, task, target_date):
        """Assign or remove a task's date."""
        self._materialize(task)
        old_due_date = task.get("due_date")
        new_due_date = target_date.isoformat() if target_date else None
        if not task.get("original_due_date") and new_due_date:
            task["original_due_date"] = new_due_date
        self._record_date_change(task, old_due_date, new_due_date)
        task["due_date"] = new_due_date
        if (
            task.get("recurring")
            and not task.get("recurrence_instance")
            and new_due_date
            and old_due_date != new_due_date
        ):
            task["recurrence_start"] = new_due_date
            self._supersede_future_occurrences(task)
        self._save_tasks()

    def set_today_order(self, tasks):
        """Save the order the user arranged today's tasks in."""
        today_key = _today().isoformat()
        for index, task in enumerate(tasks):
            task["today_order"] = index
            task["today_order_date"] = today_key
        self._save_tasks()

    # ----- helpers -------------------------------------------------------

    @staticmethod
    def _all_tasks():
        return [task for tasks in TASKS.values() for task in tasks]

    def _series_root(self, recurrence_id):
        return next(
            (
                item for item in self._all_tasks()
                if item.get("recurrence_id") == recurrence_id
                and not item.get("recurrence_instance")
            ),
            None
        )

    def _series_occurrences(self, recurrence_id):
        return [
            item for item in self._all_tasks()
            if item.get("recurrence_id") == recurrence_id
            and item.get("recurrence_instance")
        ]

    @staticmethod
    def _move_to_category(task, old_category, new_category):
        for category, tasks in TASKS.items():
            if old_category is not None and category != old_category:
                continue
            if task in tasks:
                tasks.remove(task)
                break
        TASKS.setdefault(new_category, []).append(task)

    def _materialize(self, task):
        """Store a previewed future occurrence before the user changes it."""
        if not task.pop("_virtual", False):
            return
        if self._occurrence_exists(
            task.get("recurrence_id"), task.get("original_due_date")
        ):
            return
        category = task.get("original_category") or BUILTIN_CATEGORIES[-1]
        TASKS.setdefault(category, []).append(task)

    def _supersede_future_occurrences(self, root):
        """Cancel stored upcoming occurrences made under an old schedule.

        They are regenerated from the new schedule when their date is shown.
        """
        today = _today().isoformat()
        for item in self._series_occurrences(root.get("recurrence_id")):
            if (
                self.is_open(item)
                and (item.get("original_due_date") or "") >= today
            ):
                item["cancelled"] = True
                item["cancelled_at"] = today
                item["superseded"] = True

    def _record_date_change(self, task, old_due_date, new_due_date):
        """Count a date change as a postponement only if it moves later."""
        if old_due_date and new_due_date and new_due_date > old_due_date:
            self._record_postponement(task, old_due_date, new_due_date, "manual")

    @staticmethod
    def _record_postponement(task, previous_date, new_date, kind):
        history = task.setdefault("postponement_history", [])
        history.append({
            "previous_date": previous_date,
            "new_date": new_date,
            "recorded_at": _now(),
            "type": kind
        })
        task["postponement_count"] = len(history)

    def _apply_carry_forward(self, tasks):
        """Move unfinished "push to next day" tasks that are overdue to today.

        A recurring series is carried forward once, not once per missed
        occurrence: only its latest missed occurrence moves, and only when
        the series has nothing scheduled for today already.
        Returns True if anything changed; the caller saves.
        """
        today = _today()
        changed = False
        overdue_by_series = {}

        for task in tasks:
            due_date = _parse_date(task.get("due_date"))
            if (
                not task.get("carry_forward")
                or not self.is_open(task)
                or due_date is None
                or due_date >= today
            ):
                continue
            recurrence_id = task.get("recurrence_id")
            if task.get("recurring") and recurrence_id:
                overdue_by_series.setdefault(recurrence_id, []).append(task)
                continue
            self._carry_to(task, today)
            changed = True

        for recurrence_id, overdue in overdue_by_series.items():
            if self._series_has_occurrence_on(recurrence_id, today):
                continue
            self._carry_to(max(overdue, key=lambda item: item["due_date"]), today)
            changed = True
        return changed

    def _carry_to(self, task, day):
        self._record_postponement(
            task, task["due_date"], day.isoformat(), "automatic"
        )
        task["due_date"] = day.isoformat()

    def _series_has_occurrence_on(self, recurrence_id, day):
        iso = day.isoformat()
        for item in self._all_tasks():
            if item.get("recurrence_id") != recurrence_id or item.get("cancelled"):
                continue
            if item.get("due_date") == iso and iso not in item.get(
                "excluded_dates", []
            ):
                return True
            if (
                not item.get("recurrence_instance")
                and self._is_scheduled_occurrence(item, day)
            ):
                return True
        return False

    @staticmethod
    def _is_scheduled_occurrence(task, day):
        """Whether a series (not its first task) has an occurrence on ``day``."""
        if (
            not task.get("recurring")
            or task.get("recurrence_instance")
            or not task.get("due_date")
            or task.get("cancelled")
        ):
            return False
        days = _to_int(task.get("recurrence_days", 0), 0)
        if days <= 0:
            return False
        start = _parse_date(
            task.get("recurrence_start")
            or task.get("original_due_date")
            or task.get("due_date")
        )
        if start is None:
            return False
        days_since_start = (day - start).days
        if days_since_start <= 0 or days_since_start % days:
            return False
        return day.isoformat() not in task.get("excluded_dates", [])

    def _occurrence_exists(self, recurrence_id, occurrence_date):
        """An occurrence is identified by the date it was generated for.

        ``original_due_date`` never changes, so moving or carrying an
        occurrence forward does not make it look missing.
        """
        return any(
            item.get("recurrence_id") == recurrence_id
            and item.get("recurrence_instance")
            and not item.get("cancelled")
            and item.get("original_due_date") == occurrence_date
            for item in self._all_tasks()
        )

    def _new_occurrence(self, category, task, occurrence_day):
        """Build the occurrence of a series due on a date, if it is missing."""
        if not self._is_scheduled_occurrence(task, occurrence_day):
            return None
        recurrence_id = task.setdefault("recurrence_id", str(uuid4()))
        task.setdefault(
            "recurrence_start",
            task.get("original_due_date") or task["due_date"]
        )
        occurrence_date = occurrence_day.isoformat()
        if self._occurrence_exists(recurrence_id, occurrence_date):
            return None

        new_task = task.copy()
        for field in OCCURRENCE_ONLY_FIELDS:
            new_task.pop(field, None)
        new_task["due_date"] = occurrence_date
        new_task["completed"] = False
        new_task["recurrence_instance"] = True
        new_task["task_id"] = str(uuid4())
        new_task["created_at"] = _now()
        new_task["original_due_date"] = occurrence_date
        new_task["original_category"] = category
        new_task["original_priority"] = task.get("priority")
        new_task["original_stars"] = task.get("stars", 0)
        new_task["postponement_history"] = []
        new_task["postponement_count"] = 0
        new_task["cancelled"] = False
        return new_task

    def generate_recurring_tasks(self, category, task, until_date):
        """Store the occurrence of a series for a date, if it is due."""
        occurrence = self._new_occurrence(category, task, until_date)
        if occurrence is None:
            return False
        TASKS.setdefault(category, []).append(occurrence)
        return True
