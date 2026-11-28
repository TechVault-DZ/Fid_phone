[app]
title = Find My Phone
package.name = findphone
package.domain = org.findphone
source.dir = .
source.include_exts = py,png,jpg,kv,ttf,json
source.exclude_dirs = bin, .buildozer, venv, __pycache__, .git, .github
# ملاحظة: service.py يجب أن يبقى مضمّنا (هو خدمة الإنذار)
source.exclude_patterns = *.db, *.log, license_tool.py
version = 1.3

icon.filename = %(source.dir)s/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/icon_fg.png
icon.adaptive_background.filename = %(source.dir)s/icon_bg.png
presplash.filename = %(source.dir)s/presplash.png
presplash.color = #0B0E16

# android : مطلوبة لوحدة android.broadcast في service.py
# arabic-reshaper / python-bidi==0.4.2 / six : عرض الحروف العربية (نقية بلا Rust)
requirements = python3,kivy==2.3.0,pyjnius,android,arabic-reshaper,python-bidi==0.4.2,six

orientation = portrait
fullscreen = 0

# الخدمة الخلفية (ServiceAlarm): Foreground + تعيد تشغيل نفسها إن أُغلقت
services = Alarm:service.py:foreground:sticky

android.api = 33
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

android.permissions = RECEIVE_SMS, READ_SMS, WRITE_EXTERNAL_STORAGE, READ_EXTERNAL_STORAGE, FOREGROUND_SERVICE, WAKE_LOCK, VIBRATE, POST_NOTIFICATIONS, MODIFY_AUDIO_SETTINGS, ACCESS_NOTIFICATION_POLICY, REQUEST_IGNORE_BATTERY_OPTIMIZATIONS

# الكود السري محفوظ في بيانات التطبيق؛ لا يُستعاد من نسخة سحابية
android.allow_backup = False
android.logcat_filters = *:S python:D

# إصدار p4a المستقر نفسه المجرّب عندك (Kivy 2.3.0 / Python 3.11 / NDK 25b)
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
