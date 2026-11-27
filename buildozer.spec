[app]
title = Find My Phone
package.name = findphone
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,kv,ttf,json
version = 1.1

# python-bidi 0.4.2 نقية (بدون Rust) فتُبنى مع p4a
requirements = python3,kivy,pyjnius,android,arabic-reshaper,python-bidi==0.4.2,six

orientation = portrait
fullscreen = 0

# الخدمة الخلفية (ServiceAlarm): Foreground + تعيد تشغيل نفسها إن أُغلقت
services = Alarm:service.py:foreground:sticky

android.permissions = RECEIVE_SMS,READ_SMS,FOREGROUND_SERVICE,WAKE_LOCK,VIBRATE,POST_NOTIFICATIONS,MODIFY_AUDIO_SETTINGS,ACCESS_NOTIFICATION_POLICY,REQUEST_IGNORE_BATTERY_OPTIMIZATIONS

# API 33 لتجنب شرط foregroundServiceType في أندرويد 14
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
