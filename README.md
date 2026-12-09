# MyTaskApp

MyTaskApp is an offline-first Kivy task planner for Windows and Android.

## Windows development

Use the `newanusha` Conda environment with Python 3.11 and Kivy 2.3.1:

```powershell
conda activate newanusha
python main.py
```

The active desktop app uses Kivy and Python's standard library. The Android
build uses Buildozer, python-for-android, Java 17 and the Android SDK/NDK in
GitHub Actions; they are not required to run the Windows app.

## Android builds

The Android package configuration is in `buildozer.spec`. Push a commit to
`main`, or manually run **Build Android APK** from the repository's Actions
tab. Before the workflow can build, configure the signing secrets described in
the Android packaging section of `TECHNICAL_DOCUMENTATION.txt`. The workflow
produces a signed, arm64 APK artifact; it does not publish to an app store.

Personal data is stored in Kivy's application-specific data directory. On the
Notes page, **Backup** and **Restore** use Windows file dialogs or Android's
system document picker to save/read a JSON backup outside that private
directory.
