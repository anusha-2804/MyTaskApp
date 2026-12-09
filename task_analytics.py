from calendar import monthrange
from datetime import date, timedelta

from task_data import PRIORITY_COLORS, TASKS, display_category_name
from time_off import elapsed_days_excluding_time_off, is_day_off


PRIORITIES = tuple(PRIORITY_COLORS)
CATEGORY_COLORS = {
    "Cleaning Chores": (0.25, 0.66, 0.67, 1),
    "Finances": (0.49, 0.69, 0.86, 1),
    "Shopping": (0.72, 0.58, 0.84, 1),
    "Self-Wellness": (0.55, 0.75, 0.57, 1),
    "Miscellaneous Chores": (0.88, 0.70, 0.39, 1),
}


def all_tasks():
    return [
        (category, task)
        for category, tasks in TASKS.items()
        for task in tasks
        if not task.get("cancelled")
    ]


def task_date(task, key="original_due_date"):
    value = task.get(key)
    if not value and key == "original_due_date":
        value = task.get("due_date")
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def task_category(category, task):
    return task.get("original_category") or category


def task_priority(task):
    return task.get("original_priority") or task.get("priority")


def in_range_tasks(start, end, category=None, priority=None):
    matches = []
    for current_category, task in all_tasks():
        assigned = task_date(task)
        if (
            assigned is None
            or not start <= assigned <= end
            or is_day_off(assigned)
        ):
            continue
        if category and task_category(current_category, task) != category:
            continue
        if priority and task_priority(task) != priority:
            continue
        matches.append((current_category, task))
    return matches


def completed(task):
    return bool(task.get("completed"))


def completion_date(task):
    try:
        return date.fromisoformat(task.get("completed_at", ""))
    except (TypeError, ValueError):
        return None


def is_on_time(task):
    planned = task_date(task)
    finished = completion_date(task)
    return bool(planned and finished and finished <= planned)


def postponed_days(task):
    planned = task_date(task)
    final_date = task_date(task, "due_date")
    if planned is None or final_date is None:
        return 0
    if final_date <= planned:
        return 0
    return elapsed_days_excluding_time_off(planned, final_date)


def date_bounds(period):
    today = date.today()
    if period == "Today":
        return today, today
    if period == "This week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    return today.replace(day=1), today.replace(
        day=monthrange(today.year, today.month)[1]
    )


def period_progress(start, end):
    end = min(end, date.today())
    planned = in_range_tasks(start, end)
    completed_planned = [
        (category, task) for category, task in planned if completed(task)
    ]
    important = [
        (category, task) for category, task in planned
        if int(task.get("original_stars", task.get("stars", 0)) or 0) >= 4
    ]
    completed_important = [
        (category, task) for category, task in important if completed(task)
    ]
    additional = [
        task for _, task in all_tasks()
        if not task_date(task)
        and completed(task)
        and completion_date(task)
        and not is_day_off(completion_date(task))
        and start <= completion_date(task) <= end
    ]
    return {
        "planned": planned,
        "completed": completed_planned,
        "important": important,
        "completed_important": completed_important,
        "remaining": len(planned) - len(completed_planned),
        "additional": additional,
        "percent": (
            100 * len(completed_planned) / len(planned) if planned else None
        ),
    }


def category_progress(start, end, category):
    end = min(end, date.today())
    tasks = in_range_tasks(start, end, category=category)
    done = sum(completed(task) for _, task in tasks)
    return {
        "total": len(tasks),
        "completed": done,
        "percent": 100 * done / len(tasks) if tasks else None,
    }


def trend_periods(mode):
    today = date.today()
    if mode == "Daily":
        return [
            (today - timedelta(days=offset), today - timedelta(days=offset))
            for offset in range(6, -1, -1)
        ]
    if mode == "Monthly":
        periods = []
        for offset in range(5, -1, -1):
            month_index = today.year * 12 + today.month - 1 - offset
            year, month = divmod(month_index, 12)
            month += 1
            periods.append((
                date(year, month, 1),
                date(year, month, monthrange(year, month)[1])
            ))
        return periods
    monday = today - timedelta(days=today.weekday())
    return [
        (monday - timedelta(weeks=offset),
         monday - timedelta(weeks=offset) + timedelta(days=6))
        for offset in range(5, -1, -1)
    ]


def planning_periods(mode):
    today = date.today()
    if mode == "This week":
        start = today - timedelta(days=today.weekday())
        return [(start + timedelta(days=offset), start + timedelta(days=offset))
                for offset in range(7)]
    if mode == "This month":
        month_start = today.replace(day=1)
        weeks = []
        current = month_start
        while current <= today:
            week_end = min(
                current + timedelta(days=6 - current.weekday()), today
            )
            weeks.append((current, week_end))
            current = week_end + timedelta(days=1)
        return weeks
    return trend_periods("Monthly")


def period_label(start, end, mode):
    if mode in ("Daily", "This week"):
        return start.strftime("%a")
    if mode == "Monthly" or mode == "Last 6 months":
        return start.strftime("%b")
    return f"{start.day}-{end.day}"


def planning_summary(start, end):
    tasks = [
        (category, task) for category, task in in_range_tasks(start, end)
        if task_date(task) <= date.today()
    ]
    if len(tasks) < 5:
        return (
            "Keep using the app to discover your planning patterns. "
            "More personalised insights will appear as you schedule tasks."
        )

    done = sum(is_on_time(task) for _, task in tasks)
    rate = 100 * done / len(tasks)
    postponed = [(category, task) for category, task in tasks
                 if postponed_days(task) > 0]
    observations = []
    important_postponed = [
        task for _, task in postponed
        if int(task.get("original_stars", task.get("stars", 0)) or 0) >= 4
    ]
    if len(important_postponed) >= 3:
        observations.append(
            "Some important tasks have been postponed; consider making "
            "space for them in a future plan."
        )
    categories = {}
    for category, task in tasks:
        original_category = task_category(category, task)
        total, finished = categories.get(original_category, (0, 0))
        categories[original_category] = (
            total + 1, finished + int(is_on_time(task))
        )
    supported_categories = [
        (category, total, finished)
        for category, (total, finished) in categories.items()
        if total >= 3
    ]
    if len(supported_categories) >= 2:
        high, low = max(
            supported_categories,
            key=lambda row: row[2] / row[1]
        ), min(
            supported_categories,
            key=lambda row: row[2] / row[1]
        )
        if high[0] != low[0] and high[2] == high[1] and low[2] < low[1]:
            observations.append(
                f"You completed all planned "
                f"{display_category_name(high[0]).lower()} on time; "
                f"{display_category_name(low[0])} may need more room in "
                "your schedule."
            )
        elif low[0] != high[0] and low[2] / low[1] < 0.5:
            observations.append(
                f"{display_category_name(low[0])} has your highest proportion "
                "of tasks not completed on time."
            )
    if rate >= 75:
        observations.append(
            f"You completed {rate:.0f}% of planned tasks on time. "
            "Your schedule is matching your capacity well."
        )
    elif len(tasks) >= 7 and len(postponed) >= 3:
        observations.append(
            f"You completed {done} of {len(tasks)} tasks on time. "
            "A lighter plan may leave more room for the unexpected."
        )
    if not observations:
        observations.append(
            "Your planning patterns are becoming clearer as you record "
            "more tasks."
        )
    return " ".join(observations[:2])
