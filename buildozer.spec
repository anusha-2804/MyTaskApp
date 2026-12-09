[app]

title = SelfOrgApp
package.name = mytaskapp
package.domain = com.anusha2804
version = 1.0
android.numeric_version = 1

source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,atlas,ttf,otf
source.exclude_dirs = bugged,__pycache__,.git,.github,.buildozer,build,dist,bin,venv,.venv,env,node_modules,task_app_restore_before_zip,backup,backups,Backup,Backups
source.exclude_patterns = task_history.json,days_off.json,notes.json,settings.json,*.db,*.sqlite,*.sqlite3,*.zip,*.tmp,*.log,*.jks,*.keystore,*.p12,*.pem,.env*,*backup*.json,*.backup.json

requirements = python3,kivy,pyjnius
orientation = portrait
icon.filename = %(source.dir)s/icon.png
android.presplash_color = #170D26

android.api = 33
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.archs = arm64-v8a
android.permissions =
android.sdk_path = ~/.buildozer/android/platform/android-sdk
android.skip_update = True
android.accept_sdk_license = True
android.release_artifact = apk
android.debug_artifact = apk

p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
