# Data model

All data is stored as JSON in Kivy's per-app data directory. Files are
written atomically (temporary file, `fsync`, rename). On startup every file
is checked: a file that cannot be parsed is renamed to
`<name>.corrupt-<timestamp>.json` and the app starts without it; individual
bad values are corrected (see `normalise_task` in `task_manager.py`).

## `task_history.json`

An object mapping a category name to a list of tasks. The five built-in
categories are always present. Tasks are never removed; deleting one sets
`cancelled`, so statistics keep their history.

| Field | Type | Meaning |
|---|---|---|
| `task_id` | string | Unique id |
| `name` | string | Shown in lists |
| `priority` | string | One of the four Eisenhower labels in `task_data.PRIORITY_COLORS` |
| `stars` | int 0–5 | Importance |
| `due_date` | date or null | Current date of the task (`YYYY-MM-DD`) |
| `carry_forward` | bool | Move to today while unfinished and overdue |
| `completed`, `completed_at` | bool, date | Done, and when |
| `could_not_complete`, `partial_percent`, `outcome_at` | bool, int 0–100, date | Given up on, how far it got, and when |
| `cancelled`, `cancelled_at` | bool, date | Deleted |
| `created_at` | datetime | When it was added |
| `original_due_date`, `original_category`, `original_priority`, `original_stars` | | Values when the task was created, for statistics |
| `postponement_history` | list | One entry per move to a later date: `previous_date`, `new_date`, `recorded_at`, `type` (`manual` or `automatic`) |
| `postponement_count` | int | Length of `postponement_history` |
| `today_order`, `today_order_date` | int, date | Position on the Today page, valid on that date only |

### Recurring tasks

A recurring task is a **series**: its first task holds the schedule, and
each later date gets its own **occurrence** task.

| Field | On | Meaning |
|---|---|---|
| `recurring` | both | True for a repeating task |
| `recurrence_days` | series | Repeat every N days |
| `recurrence_id` | both | Links occurrences to their series |
| `recurrence_start` | series | The date the schedule counts from |
| `excluded_dates` | series | Dates where a single occurrence was deleted |
| `recurrence_instance` | occurrence | True for every occurrence after the first |
| `superseded` | occurrence | Cancelled because the series' schedule changed |

Rules:

- An occurrence is due on `recurrence_start + k × recurrence_days` (k ≥ 1),
  unless that date is in `excluded_dates`.
- An occurrence is identified by its series and `original_due_date`, the date
  it was generated for. Moving or carrying it forward does not cause a new
  copy to appear on the old date.
- Occurrences up to today are stored when their date is shown. Later ones
  are shown as previews and only stored when you change one.
- Carry-forward moves only the latest missed occurrence of a series to
  today, and only if nothing else of that series is due today.
- Changing a series' interval or start date cancels its stored upcoming
  occurrences (`superseded`), and they are regenerated on the new schedule.
- Deleting asks whether to remove this occurrence (adds its date to
  `excluded_dates`) or this and all future ones (cancels the series and its
  upcoming occurrences; past ones stay for statistics).

## `days_off.json`

A list of `{"start": date, "end": date, "type": "Sick day" | "Vacation"}`,
inclusive. Days off are left out of statistics and overdue reminders.

## `notes.json`

A list of `{"title": string, "content": string}` in display order.

## Backup file

```json
{
  "format": "mytaskapp-backup",
  "version": 1,
  "application_id": "com.anusha2804.mytaskapp",
  "exported_at": "2026-12-09T10:00:00+00:00",
  "data": {"tasks": {}, "days_off": [], "notes": [], "settings": {}}
}
```

`data.tasks`, `data.days_off` and `data.notes` have the formats above.
`settings` is reserved and not used by the app yet.
