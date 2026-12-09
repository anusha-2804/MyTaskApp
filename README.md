# SelfOrgApp

An offline-first Kivy task planner for Windows and Android.


## Android builds

The Android package configuration is in `buildozer.spec`; the GitHub Actions
workflow is `.github/workflows/build-android.yml`.

Personal data is stored in Kivy's application-specific data directory. On the
Notes page, **Backup** and **Restore** use Windows file dialogs or Android's
system document picker to save/read a JSON backup outside that private
directory. Preserve the same Android application ID and signing key when
installing updates over an existing copy so its private data remains available.
