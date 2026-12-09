# MyTaskApp

MyTaskApp is an offline-first Kivy task planner for Windows and Android.

## Features

- Plan tasks by category and date, including recurring tasks and automatic
  postponement.
- Review today's tasks, browse the calendar, and track progress and planning
  patterns.
- Record notes, completion outcomes, and sick or vacation days.
- Export and restore personal data with a JSON backup.
- Use the app offline; task, note, and time-off data are stored locally.

## Windows development

Use the `newanusha` Conda environment with Python 3.11 and Kivy 2.3.1:

```powershell
conda activate newanusha
python main.py
```

The active desktop app uses Kivy and Python's standard library. The Android
build uses Buildozer, python-for-android, Java 17, and the Android SDK/NDK in
GitHub Actions; these build tools are not required to run the Windows app.

## Android builds

The Android package configuration is in `buildozer.spec`; the GitHub Actions
workflow is `.github/workflows/build-android.yml`. After configuring the
repository signing secrets described in the Android packaging section of
`TECHNICAL_DOCUMENTATION.txt`, push a commit to `main` or manually run
**Build Android APK** from the repository's Actions tab. The workflow produces
a signed, arm64 APK artifact and does not publish to an app store.

Personal data is stored in Kivy's application-specific data directory. On the
Notes page, **Backup** and **Restore** use Windows file dialogs or Android's
system document picker to save/read a JSON backup outside that private
directory. Preserve the same Android application ID and signing key when
installing updates over an existing copy so its private data remains available.

For Android setup, signing secrets, building, installation, updates, and
troubleshooting, see the Android packaging section in
`TECHNICAL_DOCUMENTATION.txt`. Device-specific UI behavior should be verified
on the target phone; a Windows smoke check is not an Android device test.
