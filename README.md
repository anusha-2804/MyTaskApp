# SelfOrgApp

An offline task planner for Android and desktop, written in Python with
[Kivy](https://kivy.org). It needs no account, no internet connection and no
Android permissions: everything stays on the device.

## Features

- **Today**: today's tasks, drag the handle to put them in your own order.
- **Tasks**: five categories (Cleaning Chores, Finances, Shopping,
  Self-Wellness, Miscellaneous) with their open tasks.
- **Calendar**: a month view with tasks per day; register sick days and
  vacation, which are left out of your statistics.
- **Progress**: completion rate, per-category progress, trends and an
  activity heatmap.
- **Planning**: planned vs. on-time, how often and how long tasks get
  postponed, and written insights once there is enough data.
- **Notes**: free-text notes, plus Backup and Restore of all your data.

A task has a name, an Eisenhower priority (urgent / important), 1–5 stars,
an optional date, optional repetition every N days, and an optional "push
unfinished tasks to the next day" setting.

## Designs

The app has two designs; switch with **Design** on the Notes page. The
choice is saved in `settings.json` and applied immediately.

- **Midnight Iris**: violet accents on bordered, jewel-toned cards.
- **Cadence**: the calm editorial redesign made with Google Stitch:
  indigo-ink surfaces, coral primary actions, borderless grouped lists, mono
  dates and counts. On Today, tap a task's circle to mark it done.

Cadence uses Manrope, Instrument Sans and Red Hat Mono when their static
TTF files are in `fonts/` (`Manrope-Bold.ttf`, `Manrope-SemiBold.ttf`,
`InstrumentSans-Regular.ttf`, `InstrumentSans-SemiBold.ttf`,
`RedHatMono-Medium.ttf`); without them it falls back to Kivy's Roboto.

Design tokens live in `theme.py`. Read them as `theme.NAME` when building a
widget (not `from theme import NAME`, which would freeze the value of the
design active at import time); Cadence-only building blocks are in
`cadence_widgets.py`.

## Run it on your computer

Install [uv](https://docs.astral.sh/uv/), then from this folder:

```bash
uv run python main.py
```

uv installs the pinned Kivy version (see `pyproject.toml`) into a local
`.venv` the first time. Python 3.10–3.12 is supported.

## Tests and lint

```bash
uv run pytest
uv run ruff check .
```

The tests cover the task logic (recurrence, carry-forward, postponements,
loading damaged data, backup validation) and run without opening a window.
CI runs both on every push and pull request.

## Android builds

The Android package is configured in `buildozer.spec` and built by
`.github/workflows/build-android.yml`:

- Pushes to `main` build an APK, available as a workflow artifact for 30 days.
- With the signing secrets configured (`ANDROID_KEYSTORE_BASE64`,
  `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`)
  the APK is signed for release; without them (for example on a fork) a
  debug APK is built instead.
- Pushing a version tag such as `v1.1` also publishes the signed APK as a
  GitHub Release.

To build locally on Linux: `pip install buildozer==1.6.0 Cython==0.29.36`,
then `buildozer android debug`.

Install updates with the same Android application ID and signing key as the
existing copy, otherwise Android treats it as a different app and its data
is not carried over.

## Your data

Data lives in Kivy's per-app data directory as JSON files:
`task_history.json`, `days_off.json` and `notes.json`. Writes are atomic, so
a crash cannot leave a half-written file. If a file is damaged anyway, the
app keeps a copy as `<name>.corrupt-<timestamp>.json`, starts without it and
tells you.

On the Notes page, **Backup** saves everything to a JSON file you choose and
**Restore** loads one back (Android's document picker, or a file dialog on
Windows). Restoring checks the file first and changes nothing if it is not
valid.

See [docs/data-model.md](docs/data-model.md) for the file formats.
