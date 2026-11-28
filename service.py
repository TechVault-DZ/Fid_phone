# -*- coding: utf-8 -*-
"""
خدمة الخلفية (Foreground Service)

اكتشاف الرسالة بطريقتين:
 1) فحص صندوق الوارد كل ثانيتين (لا يحتاج أي Java Proxy، وهي الطريقة المضمونة).
 2) BroadcastReceiver سريع كمسار إضافي إن عملت على الجهاز (اختياري).

رسالة تحتوي الكود -> إنذار بأعلى صوت (قناة ALARM) + اهتزاز.
رسالة تبدأ بـ STOP وتحتوي الكود -> إيقاف الإنذار.
"""
import json
import os
import threading
import time

from jnius import autoclass, cast

try:
    from android.broadcast import BroadcastReceiver
except Exception:
    BroadcastReceiver = None

# نفس المجلد الذي يستخدمه main.py (مهم عند التشغيل داخل Pydroid)
DIR = (os.environ.get('ANDROID_PRIVATE')
       or os.path.dirname(os.path.abspath(__file__)))
CFG_FILE = os.path.join(DIR, 'config.json')
STATE_FILE = os.path.join(DIR, 'state.json')
F_STOP = os.path.join(DIR, 'stop.flag')
F_TEST = os.path.join(DIR, 'test.flag')
F_RING = os.path.join(DIR, 'ring.flag')
SMS_ACTION = 'android.provider.Telephony.SMS_RECEIVED'
MAX_AGE_MS = 120 * 1000      # تجاهل الرسائل الأقدم من دقيقتين
POLL_EVERY = 2.0             # ثوانٍ

try:
    PythonService = autoclass('org.kivy.android.PythonService')
except Exception:          # Pydroid / بيئة بلا PythonService
    PythonService = None
ctx = None                 # يُحدَّد في run()
Context = autoclass('android.content.Context')
Uri = autoclass('android.net.Uri')
AudioManager = autoclass('android.media.AudioManager')
AudioAttributes = autoclass('android.media.AudioAttributes')
AttrBuilder = autoclass('android.media.AudioAttributes$Builder')
MediaPlayer = autoclass('android.media.MediaPlayer')
RingtoneManager = autoclass('android.media.RingtoneManager')
PowerManager = autoclass('android.os.PowerManager')
NotificationManager = autoclass('android.app.NotificationManager')
SMS_URI = Uri.parse('content://sms/inbox')
try:
    SmsIntents = autoclass('android.provider.Telephony$Sms$Intents')
except Exception:
    SmsIntents = None
try:
    VibrationEffect = autoclass('android.os.VibrationEffect')
except Exception:
    VibrationEffect = None

EVENTS = []
_last_err = [None]


def log(*args):
    print('[FindMyPhone]', *args)


def log_once(tag, err):
    key = '%s:%s' % (tag, err)
    if _last_err[0] != key:
        _last_err[0] = key
        log(tag, err)


def load_cfg():
    try:
        with open(CFG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def load_state():
    try:
        with open(STATE_FILE, 'r') as f:
            return {'last_id': json.load(f).get('last_id')}
    except Exception:
        return {'last_id': None}


def save_state(state):
    try:
        with open(STATE_FILE, 'w') as f:
            json.dump(state, f)
    except Exception:
        pass


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def system(name, java_class):
    return cast(java_class, ctx.getSystemService(name))


def classify(body):
    """'start' / 'stop' / None حسب نص الرسالة."""
    code = (load_cfg().get('code') or '').strip().lower()
    text = (body or '').strip().lower()
    if len(code) < 4 or code not in text:
        return None
    return 'stop' if text.startswith('stop') else 'start'


def alarm_duration():
    """النسخة المجانية: مدة ثابتة. Pro: المدة التي اختارها المستخدم."""
    try:
        import licensing
        if not licensing.is_pro():
            return licensing.FREE_DURATION
    except Exception:
        return 60
    return max(30, min(1800, int(load_cfg().get('duration', 120))))


def allow_new_alarm():
    """النسخة المجانية: عدد محدود من الإنذارات. Pro: بلا حد."""
    try:
        import licensing
        if licensing.is_pro():
            return True
        if licensing.alarms_left() <= 0:
            log('free alarms used up; activate Pro')
            return False
        licensing.register_alarm()
        return True
    except Exception as e:
        log('allow_new_alarm', e)
        return True


# ---------------------------------------------------------------- alarm
class Alarm(object):
    def __init__(self):
        self.player = None
        self.vib = None
        self.wl = None
        self.end = 0
        self.old_vol = None
        self.old_filter = None

    @property
    def active(self):
        return self.player is not None

    def start(self):
        dur = alarm_duration()
        self.end = time.time() + dur
        try:
            with open(F_RING, 'w') as f:
                f.write(str(self.end))
        except Exception:
            pass
        if self.active:
            return  # فقط مدّد المدة

        # 1) أعلى صوت لقناة الإنذار (لا تتأثر بوضع الصامت)
        try:
            am = system(Context.AUDIO_SERVICE, 'android.media.AudioManager')
            self.old_vol = am.getStreamVolume(AudioManager.STREAM_ALARM)
            am.setStreamVolume(
                AudioManager.STREAM_ALARM,
                am.getStreamMaxVolume(AudioManager.STREAM_ALARM), 0)
        except Exception as e:
            log('volume', e)

        # 2) تجاوز عدم الإزعاج إن مُنح الإذن
        try:
            nm = system(Context.NOTIFICATION_SERVICE,
                        'android.app.NotificationManager')
            if nm.isNotificationPolicyAccessGranted():
                self.old_filter = nm.getCurrentInterruptionFilter()
                nm.setInterruptionFilter(
                    NotificationManager.INTERRUPTION_FILTER_ALL)
        except Exception as e:
            log('dnd', e)

        # 3) إبقاء المعالج مستيقظا
        try:
            pm = system(Context.POWER_SERVICE, 'android.os.PowerManager')
            self.wl = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,
                                     'findphone:alarm')
            self.wl.acquire(dur * 1000 + 5000)
        except Exception as e:
            log('wakelock', e)

        # 4) الصوت
        try:
            uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            if uri is None:
                uri = RingtoneManager.getDefaultUri(
                    RingtoneManager.TYPE_RINGTONE)
            attrs = (AttrBuilder()
                     .setUsage(AudioAttributes.USAGE_ALARM)
                     .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                     .build())
            p = MediaPlayer()
            p.setAudioAttributes(attrs)
            p.setDataSource(ctx, uri)
            p.setLooping(True)
            p.prepare()
            p.start()
            self.player = p
        except Exception as e:
            log('player', e)

        # 5) الاهتزاز
        try:
            self.vib = system(Context.VIBRATOR_SERVICE, 'android.os.Vibrator')
            if VibrationEffect is not None:
                self.vib.vibrate(
                    VibrationEffect.createWaveform([0, 700, 400], 0))
        except Exception as e:
            log('vibrate', e)

    def stop(self):
        if self.player is not None:
            for fn in (self.player.stop, self.player.release):
                try:
                    fn()
                except Exception:
                    pass
            self.player = None
        try:
            if self.vib is not None:
                self.vib.cancel()
        except Exception:
            pass
        try:
            if self.wl is not None and self.wl.isHeld():
                self.wl.release()
        except Exception:
            pass
        try:
            if self.old_vol is not None:
                am = system(Context.AUDIO_SERVICE,
                            'android.media.AudioManager')
                am.setStreamVolume(AudioManager.STREAM_ALARM, self.old_vol, 0)
        except Exception:
            pass
        try:
            if self.old_filter is not None:
                nm = system(Context.NOTIFICATION_SERVICE,
                            'android.app.NotificationManager')
                nm.setInterruptionFilter(self.old_filter)
        except Exception:
            pass
        self.vib = self.wl = self.old_vol = self.old_filter = None
        self.end = 0
        remove(F_RING)


# ---------------------------------------------------------------- detection
def poll_sms(state):
    """يفحص الرسائل الجديدة في صندوق الوارد. بدون أي Proxy."""
    cr = ctx.getContentResolver()
    cur = None
    try:
        if state['last_id'] is None:
            cur = cr.query(SMS_URI, ['_id'], None, None, '_id DESC LIMIT 1')
            state['last_id'] = (cur.getLong(0)
                                if cur is not None and cur.moveToFirst()
                                else 0)
            save_state(state)
            return
        cur = cr.query(SMS_URI, ['_id', 'body', 'date'], '_id > ?',
                       [str(state['last_id'])], '_id ASC')
        if cur is None:
            return
        now_ms = time.time() * 1000
        changed = False
        while cur.moveToNext():
            msg_id = cur.getLong(0)
            body = cur.getString(1) or ''
            date = cur.getLong(2)
            if msg_id > state['last_id']:
                state['last_id'] = msg_id
                changed = True
            if now_ms - date <= MAX_AGE_MS:
                ev = classify(body)
                if ev:
                    EVENTS.append(ev)
        if changed:
            save_state(state)
    except Exception as e:
        log_once('poll_sms', e)
    finally:
        try:
            if cur is not None:
                cur.close()
        except Exception:
            pass


def on_sms(context, intent):
    """مسار BroadcastReceiver (اختياري). فقط سجّل الحدث."""
    try:
        msgs = SmsIntents.getMessagesFromIntent(intent)
        if not msgs:
            return
        body = ''.join((m.getMessageBody() or '') for m in msgs)
        ev = classify(body)
        if ev:
            EVENTS.append(ev)
    except Exception as e:
        log('on_sms', e)


def run(context=None, stop_event=None):
    """حلقة الخدمة.
    - داخل APK (Foreground Service): تُستدعى بدون معاملات.
    - داخل Pydroid أو أي تشغيل مباشر: يمرّر التطبيق Activity و stop_event.
    """
    global ctx
    if context is not None:
        ctx = context
    elif PythonService is not None:
        ctx = PythonService.mService
    if ctx is None:
        raise RuntimeError('no Android context available')

    # أعاد النظام تشغيل الخدمة بعد أن أوقف المستخدم الحماية: لا تعمل
    if not load_cfg().get('enabled'):
        log('protection is off, stopping service')
        try:
            ctx.stopSelf()
        except Exception:
            pass
        return

    for f in (F_STOP, F_TEST, F_RING):
        remove(f)
    alarm = Alarm()
    state = load_state()

    receiver = None
    if BroadcastReceiver is not None and SmsIntents is not None:
        try:
            receiver = BroadcastReceiver(on_sms, actions=[SMS_ACTION])
            receiver.start()
            log('receiver started')
        except Exception as e:
            receiver = None
            log('receiver unavailable, using polling only:', e)

    log('service started')
    last_poll = 0.0
    while not (stop_event is not None and stop_event.is_set()):
        time.sleep(0.5)
        try:
            now = time.time()
            if now - last_poll >= POLL_EVERY:
                last_poll = now
                poll_sms(state)
            while EVENTS:
                ev = EVENTS.pop(0)
                if ev == 'start':
                    if alarm.active or allow_new_alarm():
                        alarm.start()
                else:
                    alarm.stop()
            if os.path.exists(F_TEST):
                remove(F_TEST)
                alarm.start()
            if os.path.exists(F_STOP):
                remove(F_STOP)
                alarm.stop()
            if alarm.active and time.time() > alarm.end:
                alarm.stop()
        except Exception as e:
            log('loop', e)

    # خروج نظيف (وضع Pydroid)
    alarm.stop()
    try:
        if receiver is not None:
            receiver.stop()
    except Exception:
        pass
    log('service stopped')


# ---- تشغيل داخل نفس العملية (عند عدم وجود ServiceAlarm كما في Pydroid)
_inproc = {'thread': None, 'stop': None}


def start_inprocess(context):
    t = _inproc['thread']
    if t is not None and t.is_alive():
        return
    ev = threading.Event()
    th = threading.Thread(target=run, args=(context, ev), daemon=True)
    _inproc['stop'], _inproc['thread'] = ev, th
    th.start()


def stop_inprocess():
    if _inproc['stop'] is not None:
        _inproc['stop'].set()
    _inproc['thread'] = None


# داخل APK تُشغّل p4a هذا الملف كخدمة وتضبط PYTHON_SERVICE_ARGUMENT.
# عند الاستيراد من main.py (Pydroid) لا يبدأ شيء تلقائيا.
if (os.environ.get('PYTHON_SERVICE_ARGUMENT') is not None
        or __name__ == '__main__'):
    run()
