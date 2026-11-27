# -*- coding: utf-8 -*-
"""
Find My Phone  -  العثور على هاتفي

يُثبَّت التطبيق على الهاتف الذي قد يضيع. عند فقده أرسل من أي هاتف رسالة SMS
تحتوي الكود السري إلى رقمه فيصدر إنذارا بأعلى صوت حتى لو كان صامتا.
لإيقاف الإنذار أرسل: STOP ثم الكود.

ضع ملف خط عربي (مثل Sahel.ttf) بجانب main.py لتظهر الحروف العربية.
"""
import json
import os
import random
import time
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

# لا تُغطّي لوحة المفاتيح حقل الكود
Window.softinput_mode = 'below_target'

# ---------------------------------------------------------------- Arabic
try:
    import arabic_reshaper
    try:
        from bidi.algorithm import get_display
    except ImportError:
        from bidi import get_display

    def ar(text):
        # كل سطر على حدة حتى يبقى ترتيب الأسطر صحيحا
        return '\n'.join(get_display(arabic_reshaper.reshape(line))
                         for line in str(text).split('\n'))
except Exception:
    def ar(text):
        return str(text)

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_NAME = 'Roboto'
for _name in ('Sahel.ttf', 'font.ttf'):
    _path = os.path.join(HERE, _name)
    if os.path.exists(_path):
        LabelBase.register(name='ArFont', fn_regular=_path)
        FONT_NAME = 'ArFont'
        break

# ---------------------------------------------------------------- colors
BG = (0.043, 0.055, 0.086, 1)
ACCENT = (0.16, 0.50, 0.96, 1)
GREEN = (0.13, 0.66, 0.43, 1)
RED = (0.88, 0.26, 0.28, 1)
AMBER = (0.96, 0.70, 0.18, 1)
GRAY = (0.38, 0.43, 0.53, 1)
SLATE = (0.20, 0.25, 0.35, 1)
WHITE = (1, 1, 1, 1)
MUTED = (0.62, 0.68, 0.78, 1)

# ---------------------------------------------------------------- storage
# نفس المجلد يراه التطبيق والخدمة
DATA_DIR = os.environ.get('ANDROID_PRIVATE') or HERE
CFG_FILE = os.path.join(DATA_DIR, 'config.json')
F_STOP = os.path.join(DATA_DIR, 'stop.flag')   # التطبيق -> الخدمة: أوقف
F_TEST = os.path.join(DATA_DIR, 'test.flag')   # التطبيق -> الخدمة: جرّب
F_RING = os.path.join(DATA_DIR, 'ring.flag')   # الخدمة -> التطبيق: وقت انتهاء الإنذار


def save_cfg(cfg):
    try:
        with open(CFG_FILE, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except Exception:
        pass


def load_cfg():
    cfg = {'code': 'FIND%d' % random.randint(1000, 9999),
           'duration': 120, 'enabled': False}
    try:
        with open(CFG_FILE, 'r', encoding='utf-8') as f:
            cfg.update(json.load(f))
    except Exception:
        save_cfg(cfg)
    return cfg


def touch(path):
    try:
        with open(path, 'w') as f:
            f.write(str(time.time()))
    except Exception:
        pass


def ring_end():
    try:
        with open(F_RING) as f:
            return float(f.read().strip() or 0)
    except Exception:
        return 0.0


# ---------------------------------------------------------------- android
SMS_PERMS = ['android.permission.RECEIVE_SMS', 'android.permission.READ_SMS']


def activity():
    from jnius import autoclass
    return autoclass('org.kivy.android.PythonActivity').mActivity


def ask_permissions():
    """طلب مباشر عبر Activity.requestPermissions (بدون android.permissions)."""
    if platform != 'android':
        return
    from jnius import autoclass
    act = activity()
    perms = list(SMS_PERMS)
    if autoclass('android.os.Build$VERSION').SDK_INT >= 33:
        perms.append('android.permission.POST_NOTIFICATIONS')
    missing = [p for p in perms if act.checkSelfPermission(p) != 0]
    if missing:
        act.requestPermissions(missing, 1)


def readiness():
    """حالة الصلاحيات الثلاث: sms / bat / dnd"""
    out = {'sms': True, 'bat': True, 'dnd': True}
    if platform != 'android':
        return out
    from jnius import autoclass, cast
    try:
        act = activity()
        Context = autoclass('android.content.Context')
    except Exception:
        return {'sms': False, 'bat': False, 'dnd': False}
    try:
        out['sms'] = all(act.checkSelfPermission(p) == 0 for p in SMS_PERMS)
    except Exception:
        out['sms'] = False
    try:
        pm = cast('android.os.PowerManager',
                  act.getSystemService(Context.POWER_SERVICE))
        out['bat'] = bool(pm.isIgnoringBatteryOptimizations(
            act.getPackageName()))
    except Exception:
        out['bat'] = False
    try:
        nm = cast('android.app.NotificationManager',
                  act.getSystemService(Context.NOTIFICATION_SERVICE))
        out['dnd'] = bool(nm.isNotificationPolicyAccessGranted())
    except Exception:
        out['dnd'] = False
    return out


def start_service():
    if platform != 'android':
        return
    from jnius import autoclass
    act = activity()
    autoclass(act.getPackageName() + '.ServiceAlarm').start(act, '')


def stop_service():
    if platform != 'android':
        return
    from jnius import autoclass
    act = activity()
    autoclass(act.getPackageName() + '.ServiceAlarm').stop(act)


def open_settings(action_name):
    if platform != 'android':
        return
    from jnius import autoclass
    Intent = autoclass('android.content.Intent')
    Settings = autoclass('android.provider.Settings')
    Uri = autoclass('android.net.Uri')
    act = activity()
    intent = Intent(getattr(Settings, action_name))
    if action_name in ('ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS',
                       'ACTION_APPLICATION_DETAILS_SETTINGS'):
        intent.setData(Uri.parse('package:' + act.getPackageName()))
    act.startActivity(intent)


# ---------------------------------------------------------------- styling
Builder.load_string('''
#:import dp kivy.metrics.dp
#:import sp kivy.metrics.sp

<Card>:
    orientation: 'vertical'
    padding: dp(16)
    spacing: dp(10)
    size_hint_y: None
    height: self.minimum_height
    canvas.before:
        Color:
            rgba: 0.098, 0.125, 0.18, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(18)]

<Chip>:
    canvas.before:
        Color:
            rgba: 0.05, 0.07, 0.11, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12)]

<RButton>:
    background_normal: ''
    background_down: ''
    background_color: 0, 0, 0, 0
    color: 1, 1, 1, 1
    size_hint_y: None
    height: dp(54)
    font_size: sp(16)
    canvas.before:
        Color:
            rgba: self.btn_color if self.state == 'normal' else (self.btn_color[0] * .75, self.btn_color[1] * .75, self.btn_color[2] * .75, 1)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(14)]

<Dot>:
    size_hint: None, None
    size: dp(14), dp(14)
    canvas:
        Color:
            rgba: self.color
        Ellipse:
            pos: self.pos
            size: self.size

<StatusRing>:
    size_hint: None, None
    size: dp(120), dp(120)
    canvas:
        Color:
            rgba: self.ring_color[0], self.ring_color[1], self.ring_color[2], 0.16 * self.glow
        Ellipse:
            pos: self.pos
            size: self.size
        Color:
            rgba: self.ring_color
        Line:
            circle: self.center_x, self.center_y, self.width / 2 - dp(3)
            width: dp(3)
        Ellipse:
            pos: self.center_x - dp(24), self.center_y - dp(24)
            size: dp(48), dp(48)
''')


class Card(BoxLayout):
    pass


class Chip(BoxLayout):
    pass


class Dot(Widget):
    color = ListProperty([0.5, 0.5, 0.5, 1])


class StatusRing(Widget):
    ring_color = ListProperty(list(GRAY))
    glow = NumericProperty(1)


class RButton(Button):
    btn_color = ListProperty(list(ACCENT))


def lbl(text='', size=15, color=WHITE, halign='right', bold=False):
    w = Label(text=ar(text), font_name=FONT_NAME, font_size=sp(size),
              color=color, halign=halign, valign='middle', bold=bold,
              size_hint_y=None)
    w.bind(width=lambda inst, v: setattr(inst, 'text_size', (v, None)))
    w.bind(texture_size=lambda inst, s: setattr(inst, 'height',
                                                s[1] + dp(6)))
    return w


def set_text(widget, text):
    widget.text = ar(text)


def rbtn(text, callback, color=ACCENT, **kw):
    b = RButton(text=ar(text), font_name=kw.pop('font_name', FONT_NAME),
                btn_color=list(color), **kw)
    b.bind(on_release=lambda *_: callback())
    return b


class CheckRow(BoxLayout):
    """سطر جاهزية: زر إصلاح (يسار) - نص - نقطة حالة (يمين)."""

    def __init__(self, title, on_fix, optional=False, **kw):
        super(CheckRow, self).__init__(orientation='horizontal',
                                       size_hint_y=None, height=dp(48),
                                       spacing=dp(10), **kw)
        self.optional = optional
        self.fix = rbtn('تفعيل', on_fix, ACCENT, size_hint=(None, None),
                        size=(dp(80), dp(38)), font_size=sp(13),
                        pos_hint={'center_y': .5})
        self.label = lbl(title, 14)
        self.label.pos_hint = {'center_y': .5}
        self.dot = Dot(pos_hint={'center_y': .5})
        self.add_widget(self.fix)
        self.add_widget(self.label)
        self.add_widget(self.dot)

    def set_state(self, ok):
        self.dot.color = list(GREEN if ok else (AMBER if self.optional
                                                else RED))
        self.fix.opacity = 0 if ok else 1
        self.fix.disabled = bool(ok)


def fmt_dur(sec):
    if sec % 60 == 0:
        return '%d دقيقة' % (sec // 60)
    return '%d ثانية' % sec


# ---------------------------------------------------------------- app
class FindPhoneApp(App):
    title = 'Find My Phone'
    _failed = False
    _ui_state = None

    def build(self):
        try:
            return self._build()
        except Exception:
            return self._error_view(traceback.format_exc())

    def _error_view(self, tb):
        self._failed = True
        return TextInput(text='STARTUP ERROR - send me this text:\n\n' + tb,
                         readonly=True, font_size='12sp')

    def _build(self):
        Window.clearcolor = BG
        self.cfg = load_cfg()
        self._sms_taps = 0
        self._n = 0

        sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        box = BoxLayout(orientation='vertical', spacing=dp(14),
                        padding=[dp(14), dp(14), dp(14), dp(26)],
                        size_hint_y=None)
        box.bind(minimum_height=box.setter('height'))
        sv.add_widget(box)

        box.add_widget(lbl('العثور على هاتفي', 26, halign='center', bold=True))
        box.add_widget(lbl('أنذر هاتفك الضائع برسالة SMS من أي هاتف', 13,
                           MUTED, 'center'))

        # ----- بطاقة الحالة
        hero = Card()
        ring_box = AnchorLayout(size_hint_y=None, height=dp(130))
        self.ring = StatusRing()
        ring_box.add_widget(self.ring)
        hero.add_widget(ring_box)
        self.title_l = lbl('', 22, halign='center', bold=True)
        self.sub_l = lbl('', 13, MUTED, 'center')
        hero.add_widget(self.title_l)
        hero.add_widget(self.sub_l)
        self.main_btn = rbtn('', self._on_main, GREEN, font_size=sp(18))
        hero.add_widget(self.main_btn)
        box.add_widget(hero)

        # ----- بطاقة الكود
        cc = Card()
        cc.add_widget(lbl('رسالة التفعيل', 17, bold=True))
        cc.add_widget(lbl('أرسل هذا الكود برسالة SMS\n'
                          'من أي هاتف إلى رقم هذا الهاتف', 13, MUTED))
        chip = Chip(size_hint_y=None, height=dp(64),
                    padding=[dp(10), dp(8)])
        self.code_in = TextInput(
            text=self.cfg['code'], multiline=False, write_tab=False,
            font_size=sp(26), halign='center', background_color=(0, 0, 0, 0),
            foreground_color=WHITE, cursor_color=ACCENT,
            padding=[dp(6), dp(10), dp(6), dp(6)])
        self.code_in.bind(focus=self._on_code_focus,
                          on_text_validate=lambda *_: self._commit_code())
        chip.add_widget(self.code_in)
        cc.add_widget(chip)
        self.stop_l = lbl('', 13, MUTED, 'center')
        cc.add_widget(self.stop_l)
        box.add_widget(cc)
        self._update_code_hint()

        # ----- بطاقة المدة
        dc = Card()
        dc.add_widget(lbl('مدة الإنذار', 17, bold=True))
        drow = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        minus = rbtn('-', lambda: self._chg_dur(-30), SLATE,
                     size_hint=(None, None), size=(dp(64), dp(48)),
                     font_size=sp(26), font_name='Roboto')
        plus = rbtn('+', lambda: self._chg_dur(30), SLATE,
                    size_hint=(None, None), size=(dp(64), dp(48)),
                    font_size=sp(26), font_name='Roboto')
        self.dur_l = lbl('', 18, halign='center')
        self.dur_l.pos_hint = {'center_y': .5}
        drow.add_widget(minus)
        drow.add_widget(self.dur_l)
        drow.add_widget(plus)
        dc.add_widget(drow)
        box.add_widget(dc)
        self._update_dur()

        # ----- بطاقة الجاهزية
        rc = Card()
        rc.add_widget(lbl('جاهزية الحماية', 17, bold=True))
        self.r_sms = CheckRow('قراءة الرسائل', self._fix_sms)
        self.r_bat = CheckRow('تجاهل توفير البطارية', self._fix_bat)
        self.r_dnd = CheckRow('وضع عدم الإزعاج', self._fix_dnd,
                              optional=True)
        for r in (self.r_sms, self.r_bat, self.r_dnd):
            rc.add_widget(r)
        rc.add_widget(lbl('وضع عدم الإزعاج اختياري', 12, MUTED))
        box.add_widget(rc)

        box.add_widget(rbtn('تجربة الإنذار', self._test, SLATE))
        box.add_widget(lbl('Find My Phone  v1.0', 11, GRAY, 'center'))

        Clock.schedule_interval(self._tick, 1)
        Clock.schedule_once(self._tick, 0)
        return sv

    # ----- حالة الواجهة
    def _tick(self, dt):
        try:
            self._n += 1
            self._refresh()
            if self._n % 2 == 1:
                self._refresh_ready()
        except Exception:
            pass

    def _refresh(self):
        ringing = time.time() < ring_end()
        enabled = bool(self.cfg.get('enabled'))
        if ringing:
            self.ring.glow = 2.2 if int(time.time()) % 2 else 1.0
        state = 'ring' if ringing else ('on' if enabled else 'off')
        if state == self._ui_state:
            return
        self._ui_state = state
        self.ring.glow = 1.0
        if state == 'ring':
            self.ring.ring_color = list(RED)
            set_text(self.title_l, 'الإنذار يعمل الآن')
            set_text(self.sub_l, 'اضغط الزر لإيقافه')
            set_text(self.main_btn, 'إيقاف الإنذار')
            self.main_btn.btn_color = list(RED)
        elif state == 'on':
            self.ring.ring_color = list(GREEN)
            set_text(self.title_l, 'الحماية مفعّلة')
            set_text(self.sub_l, 'بانتظار رسالة التفعيل')
            set_text(self.main_btn, 'إيقاف الحماية')
            self.main_btn.btn_color = list(SLATE)
        else:
            self.ring.ring_color = list(GRAY)
            set_text(self.title_l, 'الحماية متوقفة')
            set_text(self.sub_l, 'فعّلها ليستجيب الهاتف للرسالة')
            set_text(self.main_btn, 'تفعيل الحماية')
            self.main_btn.btn_color = list(GREEN)

    def _refresh_ready(self):
        st = readiness()
        self.r_sms.set_state(st['sms'])
        self.r_bat.set_state(st['bat'])
        self.r_dnd.set_state(st['dnd'])

    # ----- الأزرار
    def _on_main(self):
        if time.time() < ring_end():
            touch(F_STOP)
            return
        self._set_enabled(not self.cfg.get('enabled'))

    def _set_enabled(self, value):
        if value and not self._commit_code():
            return
        self.cfg['enabled'] = bool(value)
        save_cfg(self.cfg)
        try:
            if value:
                ask_permissions()
                start_service()
            else:
                stop_service()
        except Exception:
            self.msg('تعذّر تشغيل الخدمة\n' + traceback.format_exc()[-220:])
        self._ui_state = None
        self._refresh()

    def _test(self):
        if not self.cfg.get('enabled'):
            self.msg('فعّل الحماية أولا')
            return
        touch(F_TEST)

    def _fix_sms(self):
        self._sms_taps += 1
        try:
            if self._sms_taps == 1:
                ask_permissions()
            else:
                self.msg('فعّل صلاحية الرسائل SMS\nمن إعدادات التطبيق')
                open_settings('ACTION_APPLICATION_DETAILS_SETTINGS')
        except Exception:
            self.msg(traceback.format_exc()[-250:])

    def _fix_bat(self):
        try:
            open_settings('ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS')
        except Exception:
            self.msg(traceback.format_exc()[-250:])

    def _fix_dnd(self):
        try:
            open_settings('ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS')
        except Exception:
            self.msg(traceback.format_exc()[-250:])

    # ----- الكود والمدة
    def _on_code_focus(self, inst, focused):
        if not focused:
            self._commit_code()

    def _commit_code(self):
        code = self.code_in.text.strip()
        if len(code) < 4:
            self.msg('الكود قصير جدا\n(4 أحرف على الأقل)')
            self.code_in.text = self.cfg['code']
            return False
        if code != self.cfg.get('code'):
            self.cfg['code'] = code
            save_cfg(self.cfg)
        self.code_in.text = code
        self._update_code_hint()
        return True

    def _update_code_hint(self):
        set_text(self.stop_l, 'للإيقاف أرسل: STOP %s' % self.cfg['code'])

    def _chg_dur(self, delta):
        dur = int(self.cfg.get('duration', 120)) + delta
        self.cfg['duration'] = max(30, min(1800, dur))
        save_cfg(self.cfg)
        self._update_dur()

    def _update_dur(self):
        set_text(self.dur_l, fmt_dur(int(self.cfg.get('duration', 120))))

    # ----- نافذة رسالة
    def msg(self, text):
        box = BoxLayout(orientation='vertical', padding=dp(14),
                        spacing=dp(12))
        box.add_widget(Label(text=ar(text), font_name=FONT_NAME,
                             font_size=sp(15), halign='center'))
        ok = rbtn('حسنا', lambda: pop.dismiss(), ACCENT, height=dp(46))
        box.add_widget(ok)
        pop = Popup(title='', content=box, size_hint=(0.88, 0.34),
                    separator_height=0, background='',
                    background_color=(0.098, 0.125, 0.18, 1))
        pop.open()

    # ----- دورة حياة التطبيق
    def on_start(self):
        if not self._failed:
            Clock.schedule_once(self._late_init, 1)

    def _late_init(self, dt):
        try:
            ask_permissions()
            if self.cfg.get('enabled'):
                start_service()
        except Exception:
            self.msg('Startup warning:\n' + traceback.format_exc()[-250:])

    def on_pause(self):
        return True


if __name__ == '__main__':
    FindPhoneApp().run()
