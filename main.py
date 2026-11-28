# -*- coding: utf-8 -*-
"""
Find My Phone  |  العثور على هاتفي  |  Retrouver mon téléphone

Installed on the phone that might get lost. Send an SMS containing the secret
code from any phone and it rings at full volume, even on silent.
To stop it send:  STOP <code>

Put an Arabic font (Sahel.ttf) next to main.py for Arabic letters.
"""
import hashlib
import json
import math
import os
import random
import sys
import time
import traceback

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty, StringProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

# keep the keyboard from covering the code field
Window.softinput_mode = 'below_target'

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

APP_VERSION = '1.3'

try:
    import licensing
except Exception:           # keep the app usable even if licensing breaks
    licensing = None


def is_pro():
    try:
        return bool(licensing and licensing.is_pro())
    except Exception:
        return False


def free_seconds():
    return getattr(licensing, 'FREE_DURATION', 60)

# ---------------------------------------------------------------- Arabic
try:
    import arabic_reshaper
    try:
        from bidi.algorithm import get_display
    except ImportError:
        from bidi import get_display

    def _shape(text):
        return '\n'.join(get_display(arabic_reshaper.reshape(line))
                         for line in str(text).split('\n'))
except Exception:
    def _shape(text):
        return str(text)

AR_FONT = 'Roboto'
for _name in ('Sahel.ttf', 'font.ttf'):
    _path = os.path.join(HERE, _name)
    if os.path.exists(_path):
        LabelBase.register(name='ArFont', fn_regular=_path, fn_bold=_path)
        AR_FONT = 'ArFont'
        break

# ---------------------------------------------------------------- languages
LANGS = [('en', 'English'), ('fr', 'Français'), ('ar', 'العربية')]

T = {
    'en': {
        'title': 'Find My Phone',
        'tagline': 'Ring your lost phone with a single SMS',
        'off_t': 'Protection is off', 'off_s': 'Turn it on so the phone answers your SMS',
        'on_t': 'Protection is on', 'on_s': 'Waiting for your activation SMS',
        'ring_t': 'Alarm is ringing', 'ring_s': 'Tap the button to silence it',
        'btn_on': 'Turn protection on', 'btn_off': 'Turn protection off',
        'btn_stop': 'Stop alarm',
        'code_t': 'Activation message',
        'code_d': 'Send this code by SMS from any phone\nto the number of this phone',
        'stop_hint': 'To stop the alarm send: STOP {code}',
        'dur_t': 'Alarm duration', 'dur_u': 'minutes : seconds',
        'ready_t': 'Protection readiness',
        'r_sms': 'Read SMS messages', 'r_bat': 'Ignore battery saver',
        'r_dnd': 'Do Not Disturb access', 'r_note': 'Do Not Disturb access is optional',
        'fix': 'Enable', 'ok': 'OK', 'ready': 'Ready',
        'test': 'Test the alarm',
        'how_t': 'How it works',
        'h1': 'Turn protection on and allow the permissions above.',
        'h2': 'If the phone is lost, send the code by SMS from any phone.',
        'h3': 'It rings at full volume. Send STOP + code to silence it.',
        'e_short': 'Code is too short\n(at least 4 characters)',
        'e_enable': 'Turn protection on first',
        'e_sms': 'Allow the SMS permission\nin the app settings',
        'e_service': 'Could not start the background service',
        'preview': 'Preview mode (Pydroid): the alarm works only while this app is open and SMS detection needs the installed APK.',
        'tab_home': 'Home',
        'tab_setup': 'Setup',
        'tab_pro': 'Pro',
        'tab_help': 'Help',
        'tag_free': 'Free version',
        'tag_pro': 'Pro version',
        'hide_btn': 'Hide and run in background',
        'hide_note': 'Hides the app. Protection keeps running in the background with a visible notification.',
        'lang_t': 'Language',
        'dur_locked': 'Free version: fixed at {t}. Activate Pro to change it.',
        'pro_only': 'This option is for the Pro version',
        'lock_t': 'App lock',
        'lock_d': 'Protect the app with a PIN so nobody can turn protection off.',
        'lock_set': 'Set PIN',
        'lock_change': 'Change PIN',
        'lock_remove': 'Remove PIN',
        'pin_enter': 'Enter PIN',
        'pin_new': 'Choose a 4-digit PIN',
        'pin_confirm': 'Repeat the PIN',
        'pin_wrong': 'Wrong PIN',
        'pin_nomatch': 'PINs do not match',
        'pin_wait': 'Too many attempts. Wait {s} s',
        'pin_cancel': 'Cancel',
        'pin_saved': 'PIN saved',
        'pin_removed': 'PIN removed',
        'pro_active': 'Your Pro license is active on this device',
        'pro_uid_t': 'Your device ID',
        'pro_uid_d': 'Send this ID to the seller to receive your key',
        'pro_copy': 'Copy',
        'pro_copied': 'Copied',
        'pro_wa': 'Request on WhatsApp',
        'pro_key_t': 'Activation key',
        'pro_paste': 'Paste',
        'pro_act': 'Activate',
        'pro_ok': 'Pro activated. Thank you!',
        'pro_bad': 'This key is not valid for this device',
        'pro_na': 'Activation is not available in this build',
        'pro_cmp_t': 'Free vs Pro',
        'pro_f1': 'Free: {n} alarms only, each lasting a fixed {t}',
        'pro_f2': 'Pro: unlimited alarms, any duration from 0:30 to 30:00',
        'keep_t': 'Keep it running',
        'k1': 'Press Hide to send the app to the background. The alarm service keeps running and shows a notification.',
        'k2': 'Allow ignoring battery saver. On Xiaomi, Huawei, Oppo and Samsung also allow auto-start and lock the app in the recent apps list.',
        'k3': 'Set a PIN so nobody can turn protection off. While protection is on, the back button only hides the app.',
        'k4': 'No app can block Force stop in system settings. If that happens, open the app again to restart protection.',
        'about_t': 'About',
        'about_d': 'Support and activation on WhatsApp',
        'alarms_left': 'Free alarms left: {n} of {m}',
        'alarms_out': 'Free alarms used up. Activate Pro to continue.',
        'dev_by': 'Developed by TechVault-DZ',
        'dev_site': 'Visit our website',
    },
    'fr': {
        'title': 'Retrouver mon téléphone',
        'tagline': 'Faites sonner votre téléphone perdu par SMS',
        'off_t': 'Protection désactivée', 'off_s': 'Activez-la pour que le téléphone réponde à votre SMS',
        'on_t': 'Protection activée', 'on_s': "En attente de votre SMS d'activation",
        'ring_t': "L'alarme sonne", 'ring_s': 'Appuyez sur le bouton pour la couper',
        'btn_on': 'Activer la protection', 'btn_off': 'Désactiver la protection',
        'btn_stop': "Arrêter l'alarme",
        'code_t': "Message d'activation",
        'code_d': "Envoyez ce code par SMS depuis n'importe\nquel téléphone au numéro de celui-ci",
        'stop_hint': "Pour arrêter l'alarme envoyez : STOP {code}",
        'dur_t': "Durée de l'alarme", 'dur_u': 'minutes : secondes',
        'ready_t': 'État de la protection',
        'r_sms': 'Lire les SMS', 'r_bat': "Ignorer l'économie de batterie",
        'r_dnd': 'Accès Ne pas déranger', 'r_note': "L'accès Ne pas déranger est facultatif",
        'fix': 'Activer', 'ok': 'OK', 'ready': 'Prêt',
        'test': "Tester l'alarme",
        'how_t': 'Comment ça marche',
        'h1': "Activez la protection et accordez les autorisations ci-dessus.",
        'h2': "Si le téléphone est perdu, envoyez le code par SMS depuis un autre téléphone.",
        'h3': "Il sonne au volume maximal. Envoyez STOP + code pour l'arrêter.",
        'e_short': 'Code trop court\n(4 caractères minimum)',
        'e_enable': "Activez d'abord la protection",
        'e_sms': "Autorisez l'accès aux SMS\ndans les paramètres de l'application",
        'e_service': 'Impossible de démarrer le service en arrière-plan',
        'preview': "Mode aperçu (Pydroid) : l'alarme ne fonctionne que si l'application est ouverte et la détection des SMS nécessite l'APK installé.",
        'tab_home': 'Accueil',
        'tab_setup': 'Réglages',
        'tab_pro': 'Pro',
        'tab_help': 'Aide',
        'tag_free': 'Version gratuite',
        'tag_pro': 'Version Pro',
        'hide_btn': 'Masquer et fonctionner en arrière-plan',
        'hide_note': "Masque l'application. La protection continue en arrière-plan avec une notification visible.",
        'lang_t': 'Langue',
        'dur_locked': 'Version gratuite : durée fixe de {t}. Activez Pro pour la modifier.',
        'pro_only': 'Cette option est réservée à la version Pro',
        'lock_t': "Verrouillage de l'application",
        'lock_d': "Protégez l'application par un code PIN pour que personne ne puisse désactiver la protection.",
        'lock_set': 'Définir un PIN',
        'lock_change': 'Changer le PIN',
        'lock_remove': 'Supprimer le PIN',
        'pin_enter': 'Saisissez le PIN',
        'pin_new': 'Choisissez un PIN à 4 chiffres',
        'pin_confirm': 'Répétez le PIN',
        'pin_wrong': 'PIN incorrect',
        'pin_nomatch': 'Les PIN ne correspondent pas',
        'pin_wait': 'Trop de tentatives. Patientez {s} s',
        'pin_cancel': 'Annuler',
        'pin_saved': 'PIN enregistré',
        'pin_removed': 'PIN supprimé',
        'pro_active': 'Votre licence Pro est active sur cet appareil',
        'pro_uid_t': "Identifiant de l'appareil",
        'pro_uid_d': 'Envoyez cet identifiant au vendeur pour recevoir votre clé',
        'pro_copy': 'Copier',
        'pro_copied': 'Copié',
        'pro_wa': 'Demander sur WhatsApp',
        'pro_key_t': "Clé d'activation",
        'pro_paste': 'Coller',
        'pro_act': 'Activer',
        'pro_ok': 'Pro activé. Merci !',
        'pro_bad': "Cette clé n'est pas valide pour cet appareil",
        'pro_na': "L'activation n'est pas disponible dans cette version",
        'pro_cmp_t': 'Gratuit ou Pro',
        'pro_f1': 'Gratuit : {n} alarmes seulement, chacune de {t} (fixe)',
        'pro_f2': 'Pro : alarmes illimitées, durée au choix de 0:30 à 30:00',
        'keep_t': 'Garder la protection active',
        'k1': "Appuyez sur Masquer pour envoyer l'application en arrière-plan. Le service d'alarme continue et affiche une notification.",
        'k2': "Autorisez l'ignorance de l'économie de batterie. Sur Xiaomi, Huawei, Oppo et Samsung, autorisez aussi le démarrage automatique et verrouillez l'application dans les applications récentes.",
        'k3': "Définissez un PIN pour que personne ne puisse désactiver la protection. Tant qu'elle est active, le bouton retour ne fait que masquer l'application.",
        'k4': "Aucune application ne peut bloquer Forcer l'arrêt dans les paramètres. Dans ce cas, rouvrez l'application pour relancer la protection.",
        'about_t': 'À propos',
        'about_d': 'Assistance et activation sur WhatsApp',
        'alarms_left': 'Alarmes gratuites restantes : {n} sur {m}',
        'alarms_out': 'Alarmes gratuites épuisées. Activez Pro pour continuer.',
        'dev_by': 'Développé par TechVault-DZ',
        'dev_site': 'Visiter notre site',
    },
    'ar': {
        'title': 'العثور على هاتفي',
        'tagline': 'أنذر هاتفك الضائع برسالة SMS واحدة',
        'off_t': 'الحماية متوقفة', 'off_s': 'فعّلها ليستجيب الهاتف لرسالتك',
        'on_t': 'الحماية مفعّلة', 'on_s': 'بانتظار رسالة التفعيل',
        'ring_t': 'الإنذار يعمل الآن', 'ring_s': 'اضغط الزر لإيقافه',
        'btn_on': 'تفعيل الحماية', 'btn_off': 'إيقاف الحماية',
        'btn_stop': 'إيقاف الإنذار',
        'code_t': 'رسالة التفعيل',
        'code_d': 'أرسل هذا الكود برسالة SMS\nمن أي هاتف إلى رقم هذا الهاتف',
        'stop_hint': 'للإيقاف أرسل: STOP {code}',
        'dur_t': 'مدة الإنذار', 'dur_u': 'دقائق : ثوانٍ',
        'ready_t': 'جاهزية الحماية',
        'r_sms': 'قراءة الرسائل', 'r_bat': 'تجاهل توفير البطارية',
        'r_dnd': 'صلاحية عدم الإزعاج', 'r_note': 'صلاحية عدم الإزعاج اختيارية',
        'fix': 'تفعيل', 'ok': 'حسنا', 'ready': 'جاهز',
        'test': 'تجربة الإنذار',
        'how_t': 'طريقة العمل',
        'h1': 'فعّل الحماية وامنح الصلاحيات أعلاه.',
        'h2': 'إذا ضاع الهاتف أرسل الكود برسالة SMS من أي هاتف.',
        'h3': 'سيصدر إنذارا بأعلى صوت. أرسل STOP + الكود لإيقافه.',
        'e_short': 'الكود قصير جدا\n(4 أحرف على الأقل)',
        'e_enable': 'فعّل الحماية أولا',
        'e_sms': 'فعّل صلاحية الرسائل SMS\nمن إعدادات التطبيق',
        'e_service': 'تعذّر تشغيل خدمة الخلفية',
        'preview': 'وضع المعاينة (Pydroid): يعمل الإنذار فقط والتطبيق مفتوح، ويحتاج اكتشاف الرسائل إلى تثبيت ملف APK.',
        'tab_home': 'الرئيسية',
        'tab_setup': 'الإعدادات',
        'tab_pro': 'التفعيل',
        'tab_help': 'المساعدة',
        'tag_free': 'النسخة المجانية',
        'tag_pro': 'نسخة Pro',
        'hide_btn': 'إخفاء والعمل في الخلفية',
        'hide_note': 'يُخفي التطبيق وتبقى الحماية تعمل في الخلفية مع إشعار ظاهر.',
        'lang_t': 'اللغة',
        'dur_locked': 'النسخة المجانية: المدة ثابتة {t}. فعّل Pro لتغييرها.',
        'pro_only': 'هذا الخيار متاح في نسخة Pro فقط',
        'lock_t': 'قفل التطبيق',
        'lock_d': 'احمِ التطبيق برمز PIN حتى لا يستطيع أحد إيقاف الحماية.',
        'lock_set': 'تعيين PIN',
        'lock_change': 'تغيير PIN',
        'lock_remove': 'إزالة PIN',
        'pin_enter': 'أدخل رمز PIN',
        'pin_new': 'اختر رمز PIN من 4 أرقام',
        'pin_confirm': 'أعد إدخال الرمز',
        'pin_wrong': 'رمز خاطئ',
        'pin_nomatch': 'الرمزان غير متطابقين',
        'pin_wait': 'محاولات كثيرة. انتظر {s} ثانية',
        'pin_cancel': 'إلغاء',
        'pin_saved': 'تم حفظ الرمز',
        'pin_removed': 'تمت إزالة الرمز',
        'pro_active': 'رخصة Pro مفعّلة على هذا الجهاز',
        'pro_uid_t': 'معرّف هذا الجهاز',
        'pro_uid_d': 'أرسل هذا المعرّف إلى البائع لتحصل على مفتاحك',
        'pro_copy': 'نسخ',
        'pro_copied': 'تم النسخ',
        'pro_wa': 'طلب عبر واتساب',
        'pro_key_t': 'مفتاح التفعيل',
        'pro_paste': 'لصق',
        'pro_act': 'تفعيل',
        'pro_ok': 'تم تفعيل Pro. شكرا لك!',
        'pro_bad': 'المفتاح غير صالح لهذا الجهاز',
        'pro_na': 'التفعيل غير متاح في هذا الإصدار',
        'pro_cmp_t': 'مجاني مقابل Pro',
        'pro_f1': 'المجانية: {n} إنذارات فقط، مدة كل منها ثابتة {t}',
        'pro_f2': 'Pro: إنذارات غير محدودة وبأي مدة من 0:30 إلى 30:00',
        'keep_t': 'إبقاء الحماية تعمل',
        'k1': 'اضغط إخفاء لإرسال التطبيق إلى الخلفية. تبقى خدمة الإنذار تعمل مع إشعار ظاهر.',
        'k2': 'اسمح بتجاهل توفير البطارية. وفي أجهزة Xiaomi وHuawei وOppo وSamsung فعّل أيضا التشغيل التلقائي وثبّت التطبيق في قائمة التطبيقات الأخيرة.',
        'k3': 'عيّن رمز PIN حتى لا يستطيع أحد إيقاف الحماية. أثناء تفعيل الحماية يكتفي زر الرجوع بإخفاء التطبيق.',
        'k4': 'لا يستطيع أي تطبيق منع «إيقاف إجباري» من إعدادات النظام. في هذه الحالة افتح التطبيق مجددا لإعادة تشغيل الحماية.',
        'about_t': 'حول التطبيق',
        'about_d': 'الدعم والتفعيل عبر واتساب',
        'alarms_left': 'الإنذارات المجانية المتبقية: {n} من {m}',
        'alarms_out': 'انتهت الإنذارات المجانية. فعّل Pro للمتابعة.',
        'dev_by': 'تطوير TechVault-DZ',
        'dev_site': 'زيارة موقعنا',
    },
}

# ---------------------------------------------------------------- colors
BG = (0.043, 0.055, 0.086, 1)
CARD = (0.082, 0.106, 0.157, 1)
BORDER = (0.14, 0.18, 0.26, 1)
ACCENT = (0.16, 0.50, 0.96, 1)
GREEN = (0.13, 0.70, 0.46, 1)
RED = (0.90, 0.27, 0.29, 1)
AMBER = (0.96, 0.70, 0.18, 1)
GRAY = (0.38, 0.43, 0.53, 1)
SLATE = (0.17, 0.22, 0.32, 1)
WHITE = (1, 1, 1, 1)
MUTED = (0.62, 0.68, 0.78, 1)

# ---------------------------------------------------------------- storage
DATA_DIR = os.environ.get('ANDROID_PRIVATE') or HERE
CFG_FILE = os.path.join(DATA_DIR, 'config.json')
F_STOP = os.path.join(DATA_DIR, 'stop.flag')   # app -> service: stop
F_TEST = os.path.join(DATA_DIR, 'test.flag')   # app -> service: test
F_RING = os.path.join(DATA_DIR, 'ring.flag')   # service -> app: alarm end time


def save_cfg(cfg):
    try:
        with open(CFG_FILE, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except Exception:
        pass


def device_lang():
    if platform == 'android':
        try:
            from jnius import autoclass
            code = autoclass('java.util.Locale').getDefault().getLanguage()
            if code in T:
                return code
        except Exception:
            pass
    return 'en'


def load_cfg():
    cfg = {'code': 'FIND%d' % random.randint(1000, 9999),
           'duration': 120, 'enabled': False, 'lang': device_lang()}
    try:
        with open(CFG_FILE, 'r', encoding='utf-8') as f:
            cfg.update(json.load(f))
    except Exception:
        save_cfg(cfg)
    if cfg.get('lang') not in T:
        cfg['lang'] = 'en'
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
RUNTIME = {'inproc': False}     # True when no packaged ServiceAlarm exists


def activity():
    """The current Activity: python-for-android or Pydroid (SDL)."""
    from jnius import autoclass, cast
    try:
        act = autoclass('org.kivy.android.PythonActivity').mActivity
        if act is not None:
            return act
    except Exception:
        pass
    ctx = autoclass('org.libsdl.app.SDLActivity').getContext()
    return cast('android.app.Activity', ctx)


def ask_permissions():
    if platform != 'android':
        return
    from jnius import autoclass
    act = activity()
    perms = list(SMS_PERMS)
    sdk = autoclass('android.os.Build$VERSION').SDK_INT
    if sdk >= 33:
        perms.append('android.permission.POST_NOTIFICATIONS')
    if sdk <= 29:   # needed for the license backup folder on old Android
        perms += ['android.permission.WRITE_EXTERNAL_STORAGE',
                  'android.permission.READ_EXTERNAL_STORAGE']
    missing = [p for p in perms if act.checkSelfPermission(p) != 0]
    if missing:
        act.requestPermissions(missing, 1)


def readiness():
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
    """Real foreground service inside the APK; otherwise (e.g. Pydroid, where
    <package>.ServiceAlarm does not exist) run the same loop in a thread."""
    if platform != 'android':
        return
    from jnius import autoclass
    act = activity()
    try:
        autoclass(act.getPackageName() + '.ServiceAlarm').start(act, '')
        RUNTIME['inproc'] = False
    except Exception:
        import service as svc
        svc.start_inprocess(act)
        RUNTIME['inproc'] = True


def stop_service():
    if platform != 'android':
        return
    if RUNTIME['inproc']:
        import service as svc
        svc.stop_inprocess()
        return
    from jnius import autoclass
    act = activity()
    try:
        autoclass(act.getPackageName() + '.ServiceAlarm').stop(act)
    except Exception:
        pass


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
    padding: dp(18)
    spacing: dp(12)
    size_hint_y: None
    height: self.minimum_height
    canvas.before:
        Color:
            rgba: 0.14, 0.18, 0.26, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(20)]
        Color:
            rgba: 0.082, 0.106, 0.157, 1
        RoundedRectangle:
            pos: self.x + dp(1), self.y + dp(1)
            size: self.width - dp(2), self.height - dp(2)
            radius: [dp(19)]

<Chip>:
    canvas.before:
        Color:
            rgba: 0.045, 0.06, 0.095, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(14)]

<Divider>:
    size_hint_y: None
    height: dp(1)
    canvas:
        Color:
            rgba: 0.14, 0.18, 0.26, 1
        Rectangle:
            pos: self.pos
            size: self.size

<RButton>:
    background_normal: ''
    background_down: ''
    background_color: 0, 0, 0, 0
    color: 1, 1, 1, 1
    size_hint_y: None
    height: dp(54)
    font_size: sp(16)
    text_size: self.width - dp(14), self.height
    halign: 'center'
    valign: 'middle'
    canvas.before:
        Color:
            rgba: self.btn_color if self.state == 'normal' else (self.btn_color[0] * .72, self.btn_color[1] * .72, self.btn_color[2] * .72, 1)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(15)]

<Dot>:
    size_hint: None, None
    size: dp(12), dp(12)
    canvas:
        Color:
            rgba: self.color
        Ellipse:
            pos: self.pos
            size: self.size

<NumBadge>:
    size_hint: None, None
    size: dp(30), dp(30)
    color: 1, 1, 1, 1
    bold: True
    canvas.before:
        Color:
            rgba: 0.16, 0.50, 0.96, 1
        Ellipse:
            pos: self.pos
            size: self.size

<StatusRing>:
    size_hint: None, None
    size: dp(132), dp(132)
    canvas:
        Color:
            rgba: self.ring_color[0], self.ring_color[1], self.ring_color[2], 0.10 * self.glow
        Ellipse:
            pos: self.pos
            size: self.size
        Color:
            rgba: self.ring_color[0], self.ring_color[1], self.ring_color[2], 0.16 * self.glow
        Ellipse:
            pos: self.center_x - dp(48), self.center_y - dp(48)
            size: dp(96), dp(96)
        Color:
            rgba: self.ring_color
        Line:
            circle: self.center_x, self.center_y, dp(46)
            width: dp(3)
        Ellipse:
            pos: self.center_x - dp(15), self.center_y - dp(15)
            size: dp(30), dp(30)
''')


class Card(BoxLayout):
    pass


class Chip(BoxLayout):
    pass


class Divider(Widget):
    pass


class Dot(Widget):
    color = ListProperty([0.5, 0.5, 0.5, 1])


class NumBadge(Label):
    pass


class StatusRing(Widget):
    ring_color = ListProperty(list(GRAY))
    glow = NumericProperty(1)


class RButton(Button):
    btn_color = ListProperty(list(ACCENT))


Builder.load_string('''
<TabBar>:
    orientation: 'horizontal'
    size_hint_y: None
    height: dp(64)
    canvas.before:
        Color:
            rgba: 0.06, 0.078, 0.12, 1
        Rectangle:
            pos: self.pos
            size: self.size
        Color:
            rgba: 0.14, 0.18, 0.26, 1
        Rectangle:
            pos: self.x, self.top - dp(1)
            size: self.width, dp(1)
''')


class TabBar(BoxLayout):
    pass


class TabIcon(Widget):
    kind = StringProperty('home')
    color = ListProperty(list(GRAY))

    def __init__(self, **kw):
        super(TabIcon, self).__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, color=self._draw,
                  kind=self._draw)

    def _draw(self, *args):
        self.canvas.clear()
        x, y = self.pos
        w, h = self.size
        lw = dp(1.7)
        with self.canvas:
            Color(*self.color)
            if self.kind == 'home':
                Line(points=[x + .08 * w, y + .52 * h, x + .5 * w,
                             y + .92 * h, x + .92 * w, y + .52 * h], width=lw)
                Line(rectangle=(x + .2 * w, y + .1 * h, .6 * w, .42 * h),
                     width=lw)
            elif self.kind == 'setup':
                for fy, fx in ((.8, .3), (.5, .7), (.2, .4)):
                    Line(points=[x + .08 * w, y + fy * h,
                                 x + .92 * w, y + fy * h], width=lw)
                    Ellipse(pos=(x + fx * w - dp(4), y + fy * h - dp(4)),
                            size=(dp(8), dp(8)))
            elif self.kind == 'pro':
                pts = []
                for i in range(10):
                    r = (.47 if i % 2 == 0 else .2) * min(w, h)
                    a = math.pi / 2 + i * math.pi / 5
                    pts += [x + w / 2 + r * math.cos(a),
                            y + h / 2 + r * math.sin(a)]
                Line(points=pts, close=True, width=lw)
            else:
                Line(circle=(x + w / 2, y + h / 2, .44 * min(w, h)),
                     width=lw)
                Line(points=[x + w / 2, y + .28 * h, x + w / 2, y + .5 * h],
                     width=lw)
                Ellipse(pos=(x + w / 2 - dp(1.8), y + .62 * h),
                        size=(dp(3.6), dp(3.6)))


class TabButton(ButtonBehavior, BoxLayout):
    def __init__(self, kind, caption, **kw):
        super(TabButton, self).__init__(orientation='vertical',
                                        padding=[0, dp(9), 0, dp(4)],
                                        spacing=dp(3), **kw)
        self.icon = TabIcon(kind=kind, size_hint=(None, None),
                            size=(dp(24), dp(24)),
                            pos_hint={'center_x': .5})
        self.cap = Label(text=caption, font_name=UI.font(),
                         font_size=sp(11), color=GRAY, size_hint_y=None,
                         height=dp(16))
        self.add_widget(self.icon)
        self.add_widget(self.cap)

    def set_active(self, on):
        c = ACCENT if on else GRAY
        self.icon.color = list(c)
        self.cap.color = c


# ---------------------------------------------------------------- extra android
def hide_app():
    """Send the app to the background; the service keeps running."""
    if platform == 'android':
        activity().moveTaskToBack(True)
    else:
        try:
            Window.minimize()
        except Exception:
            pass


def open_url(url):
    if platform == 'android':
        from jnius import autoclass
        Intent = autoclass('android.content.Intent')
        Uri = autoclass('android.net.Uri')
        activity().startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    else:
        import webbrowser
        webbrowser.open(url)


# ---------------------------------------------------------------- helpers
class UI(object):
    """Text helpers bound to the current language."""
    lang = 'en'

    @classmethod
    def rtl(cls):
        return cls.lang == 'ar'

    @classmethod
    def font(cls):
        return AR_FONT if cls.rtl() else 'Roboto'

    @classmethod
    def tr(cls, key, **kw):
        txt = T[cls.lang][key]
        if kw:
            txt = txt.format(**kw)
        return _shape(txt) if cls.rtl() else txt

    @classmethod
    def align(cls):
        return 'right' if cls.rtl() else 'left'


def lbl(text='', size=15, color=WHITE, halign=None, bold=False, raw=False):
    """Self-sizing wrapped label. `text` is a translation key unless raw."""
    shown = text if raw else UI.tr(text)
    w = Label(text=shown, font_name=UI.font(), font_size=sp(size),
              color=color, halign=halign or UI.align(), valign='middle',
              bold=bold, size_hint_y=None)
    w.bind(width=lambda inst, v: setattr(inst, 'text_size', (v, None)))
    w.bind(texture_size=lambda inst, s: setattr(inst, 'height',
                                                s[1] + dp(6)))
    return w


def set_key(widget, key, **kw):
    widget.text = UI.tr(key, **kw)


def rbtn(text, callback, color=ACCENT, raw=False, **kw):
    shown = text if raw else UI.tr(text)
    b = RButton(text=shown, font_name=kw.pop('font_name', UI.font()),
                btn_color=list(color), **kw)
    b.bind(on_release=lambda *_: callback())
    return b


def fmt_dur(sec):
    return '%d:%02d' % (sec // 60, sec % 60)


def last_line(tb):
    return tb.strip().split('\n')[-1][:150]


class CheckRow(BoxLayout):
    """Readiness row: status dot, name, and a fix button when needed."""

    def __init__(self, key, on_fix, optional=False, **kw):
        super(CheckRow, self).__init__(orientation='horizontal',
                                       size_hint_y=None, height=dp(48),
                                       spacing=dp(12), **kw)
        self.optional = optional
        self.fix = rbtn('fix', on_fix, ACCENT, size_hint=(None, None),
                        size=(dp(92), dp(38)), font_size=sp(13))
        self.label = lbl(key, 14)
        self.label.pos_hint = {'center_y': .5}
        self.state_l = lbl('ready', 12, GRAY, halign='center')
        self.dot = Dot(pos_hint={'center_y': .5})
        slot = AnchorLayout(size_hint=(None, 1), width=dp(92))
        slot.add_widget(self.state_l)
        slot.add_widget(self.fix)
        order = (slot, self.label, self.dot) if UI.rtl() \
            else (self.dot, self.label, slot)
        for w in order:
            self.add_widget(w)

    def set_state(self, ok):
        self.dot.color = list(GREEN if ok else (AMBER if self.optional
                                                else RED))
        self.fix.opacity = 0 if ok else 1
        self.fix.disabled = bool(ok)
        self.state_l.opacity = 1 if ok else 0


# ---------------------------------------------------------------- PIN
def _pin_hash(salt, pin):
    return hashlib.sha256((salt + pin).encode('utf-8')).hexdigest()


class PinDialog(ModalView):
    """Full-screen PIN pad. mode 'verify' -> on_ok(); mode 'set' -> on_ok(pin)."""

    def __init__(self, app, title_key, on_ok, mode='verify', cancelable=True,
                 **kw):
        super(PinDialog, self).__init__(size_hint=(1, 1), auto_dismiss=False,
                                        background='', background_color=BG,
                                        **kw)
        self.app, self.on_ok, self.mode = app, on_ok, mode
        self.buf, self.step, self.first = '', 0, None
        self.title_key = title_key
        root = BoxLayout(orientation='vertical', spacing=dp(14),
                         padding=[dp(30), dp(50), dp(30), dp(30)])
        self.title_l = lbl(title_key, 20, halign='center', bold=True)
        self.msg_l = lbl('', 13, RED, 'center', raw=True)
        self.msg_l.height = dp(24)
        self.dots = [Dot(size=(dp(18), dp(18))) for _ in range(4)]
        dots_row = BoxLayout(size_hint=(None, None), spacing=dp(18),
                             size=(dp(4 * 18 + 3 * 18), dp(18)),
                             pos_hint={'center_x': .5})
        for d in self.dots:
            dots_row.add_widget(d)
        grid = GridLayout(cols=3, spacing=dp(12), size_hint_y=None,
                          height=dp(4 * 64 + 3 * 12), row_force_default=True,
                          row_default_height=dp(64))
        for k in ('1', '2', '3', '4', '5', '6', '7', '8', '9', 'C', '0', '<'):
            if k == 'C':
                if cancelable:
                    grid.add_widget(rbtn('pin_cancel',
                                         lambda: self.dismiss(), SLATE,
                                         font_size=sp(13), height=dp(64)))
                else:
                    grid.add_widget(Widget())
            elif k == '<':
                grid.add_widget(rbtn('<', self._back, SLATE, raw=True,
                                     font_name='Roboto', font_size=sp(24),
                                     height=dp(64)))
            else:
                grid.add_widget(rbtn(k, lambda k=k: self._press(k), SLATE,
                                     raw=True, font_name='Roboto',
                                     font_size=sp(24), height=dp(64)))
        root.add_widget(self.title_l)
        root.add_widget(Widget(size_hint_y=None, height=dp(6)))
        root.add_widget(dots_row)
        root.add_widget(self.msg_l)
        root.add_widget(Widget())
        root.add_widget(grid)
        self.add_widget(root)
        self._dots()

    def _dots(self):
        for i, d in enumerate(self.dots):
            d.color = list(ACCENT if i < len(self.buf) else SLATE)

    def _say(self, key, **kw):
        self.msg_l.text = UI.tr(key, **kw)
        Clock.unschedule(self._clear_msg)
        Clock.schedule_once(self._clear_msg, 2.0)

    def _clear_msg(self, *a):
        self.msg_l.text = ''

    def _back(self):
        self.buf = self.buf[:-1]
        self._dots()

    def _press(self, d):
        if len(self.buf) >= 4:
            return
        self.buf += d
        self._dots()
        if len(self.buf) == 4:
            Clock.schedule_once(self._submit, .12)

    def _submit(self, dt):
        pin, self.buf = self.buf, ''
        self._dots()
        if self.mode == 'verify':
            ok, wait = self.app.check_pin(pin)
            if ok:
                self.dismiss()
                self.on_ok()
            elif wait:
                self._say('pin_wait', s=wait)
            else:
                self._say('pin_wrong')
        else:
            if self.step == 0:
                self.first, self.step = pin, 1
                set_key(self.title_l, 'pin_confirm')
            elif pin == self.first:
                self.dismiss()
                self.on_ok(pin)
            else:
                self.first, self.step = None, 0
                set_key(self.title_l, self.title_key)
                self._say('pin_nomatch')


# ---------------------------------------------------------------- app
TABS = ('home', 'setup', 'pro', 'help')


class FindPhoneApp(App):
    title = 'Find My Phone'
    _failed = False
    _ui_state = None

    def build(self):
        try:
            self.cfg = load_cfg()
            UI.lang = self.cfg['lang']
            Window.clearcolor = BG
            self.root_box = BoxLayout(orientation='vertical')
            self.body = BoxLayout()
            self.root_box.add_widget(self.body)
            self.tabbar = TabBar()
            self.root_box.add_widget(self.tabbar)
            self.cur_tab = 'home'
            self._n = 0
            self._sms_taps = 0
            self._pulse = None
            self._external = False       # leaving to a system screen
            self._lock_dlg = None
            self._fails = 0
            self._block_until = 0
            self._build_content()
            Window.bind(on_keyboard=self._on_key)
            Clock.schedule_interval(self._tick, 1)
            Clock.schedule_once(self._tick, 0)
            return self.root_box
        except Exception:
            self._failed = True
            return TextInput(
                text='STARTUP ERROR - send me this text:\n\n'
                     + traceback.format_exc(),
                readonly=True, font_size='12sp')

    # ------------------------------------------------ structure
    def _page(self):
        sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        box = BoxLayout(orientation='vertical', spacing=dp(16),
                        padding=[dp(16), dp(18), dp(16), dp(24)],
                        size_hint_y=None)
        box.bind(minimum_height=box.setter('height'))
        sv.add_widget(box)
        return sv, box

    def _build_content(self):
        if self._pulse is not None and getattr(self, 'ring', None):
            self._pulse.cancel(self.ring)
            self._pulse = None
        self._ui_state = None
        self._pro_state = is_pro()
        self.pages = {}
        for name, builder in (('home', self._tab_home),
                              ('setup', self._tab_setup),
                              ('pro', self._tab_pro),
                              ('help', self._tab_help)):
            sv, box = self._page()
            builder(box)
            self.pages[name] = sv
        # tab bar
        self.tabbar.clear_widgets()
        self.tab_btns = {}
        order = list(TABS)
        if UI.rtl():
            order.reverse()
        for name in order:
            b = TabButton(name, UI.tr('tab_' + name))
            b.bind(on_release=lambda _b, n=name: self.show_tab(n))
            self.tab_btns[name] = b
            self.tabbar.add_widget(b)
        self.show_tab(self.cur_tab)
        self._refresh_ready()

    def _rebuild(self):
        self._build_content()
        self._refresh()

    def show_tab(self, name):
        self.cur_tab = name
        self.body.clear_widgets()
        self.body.add_widget(self.pages[name])
        for n, b in self.tab_btns.items():
            b.set_active(n == name)

    # ------------------------------------------------ HOME
    def _tab_home(self, box):
        box.add_widget(lbl('title', 28, halign='center', bold=True))
        box.add_widget(lbl('tagline', 13, MUTED, 'center'))
        self.tag_l = lbl('', 12, AMBER, 'center', bold=True, raw=True)
        box.add_widget(self.tag_l)
        self._refresh_tag()

        hero = Card()
        ring_box = AnchorLayout(size_hint_y=None, height=dp(142))
        self.ring = StatusRing()
        ring_box.add_widget(self.ring)
        hero.add_widget(ring_box)
        self.title_l = lbl('', 22, halign='center', bold=True, raw=True)
        self.sub_l = lbl('', 13, MUTED, 'center', raw=True)
        hero.add_widget(self.title_l)
        hero.add_widget(self.sub_l)
        self.main_btn = rbtn('', self._on_main, GREEN, raw=True,
                             font_size=sp(18), height=dp(58))
        hero.add_widget(self.main_btn)
        self.preview_l = lbl('preview', 11, AMBER, 'center')
        self.preview_l.opacity = 0
        self.preview_l.height = 0
        hero.add_widget(self.preview_l)
        box.add_widget(hero)

        cc = Card()
        cc.add_widget(lbl('code_t', 17, bold=True))
        cc.add_widget(lbl('code_d', 13, MUTED))
        chip = Chip(size_hint_y=None, height=dp(70),
                    padding=[dp(10), dp(8)])
        self.code_in = TextInput(
            text=self.cfg['code'], multiline=False, write_tab=False,
            font_name='Roboto', font_size=sp(28), halign='center',
            background_color=(0, 0, 0, 0), foreground_color=WHITE,
            cursor_color=ACCENT, padding=[dp(6), dp(12), dp(6), dp(6)])
        self.code_in.bind(focus=self._on_code_focus,
                          on_text_validate=lambda *_: self._commit_code())
        chip.add_widget(self.code_in)
        cc.add_widget(chip)
        self.stop_l = lbl('', 13, MUTED, 'center', raw=True)
        cc.add_widget(self.stop_l)
        box.add_widget(cc)
        self._update_code_hint()

        hide = Card()
        hide.add_widget(rbtn('hide_btn', self._hide, ACCENT))
        hide.add_widget(lbl('hide_note', 12, MUTED, 'center'))
        box.add_widget(hide)

        box.add_widget(rbtn('test', self._test, SLATE))
        box.add_widget(lbl('TechVault-DZ', 11, GRAY, 'center', raw=True))

    # ------------------------------------------------ SETUP
    def _tab_setup(self, box):
        pro = is_pro()
        dc = Card()
        dc.add_widget(lbl('dur_t', 17, bold=True))
        drow = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(10))
        minus = rbtn('-', lambda: self._chg_dur(-30), SLATE, raw=True,
                     size_hint=(None, None), size=(dp(64), dp(52)),
                     font_size=sp(28), font_name='Roboto')
        plus = rbtn('+', lambda: self._chg_dur(30), SLATE, raw=True,
                    size_hint=(None, None), size=(dp(64), dp(52)),
                    font_size=sp(28), font_name='Roboto')
        for b in (minus, plus):
            b.opacity = 1 if pro else .4
        self.dur_l = Label(text='', font_name='Roboto', font_size=sp(34),
                           bold=True, color=WHITE)
        drow.add_widget(minus)
        drow.add_widget(self.dur_l)
        drow.add_widget(plus)
        dc.add_widget(drow)
        dc.add_widget(lbl('dur_u', 12, GRAY, 'center'))
        if not pro:
            dc.add_widget(lbl(UI.tr('dur_locked', t=fmt_dur(free_seconds())),
                              12, AMBER, 'center', raw=True))
        box.add_widget(dc)
        self._update_dur()

        rc = Card()
        rc.add_widget(lbl('ready_t', 17, bold=True))
        rc.add_widget(Divider())
        self.r_sms = CheckRow('r_sms', self._fix_sms)
        self.r_bat = CheckRow('r_bat', self._fix_bat)
        self.r_dnd = CheckRow('r_dnd', self._fix_dnd, optional=True)
        for r in (self.r_sms, self.r_bat, self.r_dnd):
            rc.add_widget(r)
        rc.add_widget(lbl('r_note', 12, MUTED))
        box.add_widget(rc)

        lc = Card()
        lc.add_widget(lbl('lock_t', 17, bold=True))
        lc.add_widget(lbl('lock_d', 13, MUTED))
        if self._has_pin():
            row = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
            row.add_widget(rbtn('lock_change', self._change_pin, SLATE,
                                font_size=sp(14)))
            row.add_widget(rbtn('lock_remove', self._remove_pin, RED,
                                font_size=sp(14)))
            lc.add_widget(row)
        else:
            lc.add_widget(rbtn('lock_set', self._set_pin, ACCENT))
        box.add_widget(lc)

        gc = Card()
        gc.add_widget(lbl('lang_t', 17, bold=True))
        gc.add_widget(self._lang_bar())
        box.add_widget(gc)

    def _lang_bar(self):
        bar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        for code, name in LANGS:
            on = code == UI.lang
            shown = _shape(name) if code == 'ar' else name
            b = RButton(text=shown,
                        font_name=AR_FONT if code == 'ar' else 'Roboto',
                        font_size=sp(14), height=dp(46),
                        btn_color=list(ACCENT if on else SLATE))
            b.bind(on_release=lambda _b, c=code: self._set_lang(c))
            bar.add_widget(b)
        return bar

    def _set_lang(self, code):
        if code == UI.lang:
            return
        UI.lang = code
        self.cfg['lang'] = code
        save_cfg(self.cfg)
        self._rebuild()

    # ------------------------------------------------ PRO
    def _tab_pro(self, box):
        pro = is_pro()
        sc = Card()
        sc.add_widget(lbl('tag_pro' if pro else 'tag_free', 20,
                          GREEN if pro else AMBER, 'center', bold=True))
        if not pro:
            txt, col = self._alarm_info()
            sc.add_widget(lbl(txt, 13, col, 'center', raw=True))
        if pro:
            sc.add_widget(lbl('pro_active', 13, MUTED, 'center'))
        box.add_widget(sc)

        uc = Card()
        uc.add_widget(lbl('pro_uid_t', 17, bold=True))
        uc.add_widget(lbl('pro_uid_d', 13, MUTED))
        try:
            self.dev_uid = licensing.get_uid()
        except Exception:
            self.dev_uid = '----'
        chip = Chip(size_hint_y=None, height=dp(64), padding=[dp(10), dp(8)])
        chip.add_widget(Label(text=self.dev_uid, font_name='Roboto',
                              font_size=sp(24), bold=True, color=WHITE))
        uc.add_widget(chip)
        row = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        row.add_widget(rbtn('pro_copy', self._copy_uid, SLATE,
                            font_size=sp(14), size_hint=(.38, None)))
        row.add_widget(rbtn('pro_wa', self._whatsapp, GREEN,
                            font_size=sp(14), size_hint=(.62, None)))
        uc.add_widget(row)
        box.add_widget(uc)

        if not pro:
            kc = Card()
            kc.add_widget(lbl('pro_key_t', 17, bold=True))
            self.key_in = TextInput(
                text='', multiline=True, font_name='Roboto',
                font_size=sp(14), size_hint_y=None, height=dp(96),
                background_color=(0.045, 0.06, 0.095, 1),
                foreground_color=WHITE, cursor_color=ACCENT,
                padding=[dp(10), dp(10), dp(10), dp(10)])
            kc.add_widget(self.key_in)
            row2 = BoxLayout(size_hint_y=None, height=dp(54),
                             spacing=dp(10))
            row2.add_widget(rbtn('pro_paste', self._paste_key, SLATE,
                                 font_size=sp(14)))
            row2.add_widget(rbtn('pro_act', self._activate, ACCENT,
                                 font_size=sp(14)))
            kc.add_widget(row2)
            box.add_widget(kc)

        cmp_ = Card()
        cmp_.add_widget(lbl('pro_cmp_t', 17, bold=True))
        cmp_.add_widget(Divider())
        cmp_.add_widget(lbl(UI.tr('pro_f1', n=getattr(licensing, 'FREE_ALARMS', 5), t=fmt_dur(free_seconds())),
                            13, MUTED, raw=True))
        cmp_.add_widget(lbl('pro_f2', 13, MUTED))
        box.add_widget(cmp_)

    def _copy_uid(self):
        try:
            Clipboard.copy(self.dev_uid)
            self.msg('pro_copied')
        except Exception:
            pass

    def _whatsapp(self):
        try:
            self._external = True
            open_url(licensing.whatsapp_url(self.dev_uid, APP_VERSION))
        except Exception:
            self._external = False
            self.msg(last_line(traceback.format_exc()), raw=True)

    def _site(self):
        try:
            self._external = True
            open_url('https://techvault-dz.github.io/TechVault-DZ/')
        except Exception:
            self._external = False
            self.msg(last_line(traceback.format_exc()), raw=True)

    def _paste_key(self):
        try:
            self.key_in.text = Clipboard.paste() or ''
        except Exception:
            pass

    def _activate(self):
        try:
            if licensing is None or not licensing.configured():
                self.msg('pro_na')
            elif licensing.activate(self.key_in.text):
                self.msg('pro_ok')
                self._rebuild()
            else:
                self.msg('pro_bad')
        except Exception:
            self.msg(last_line(traceback.format_exc()), raw=True)

    # ------------------------------------------------ HELP
    def _tab_help(self, box):
        hc = Card()
        hc.add_widget(lbl('how_t', 17, bold=True))
        hc.add_widget(Divider())
        for n, key in enumerate(('h1', 'h2', 'h3'), 1):
            hc.add_widget(self._step(n, key))
        box.add_widget(hc)

        kc = Card()
        kc.add_widget(lbl('keep_t', 17, bold=True))
        kc.add_widget(Divider())
        for n, key in enumerate(('k1', 'k2', 'k3', 'k4'), 1):
            kc.add_widget(self._step(n, key))
        box.add_widget(kc)

        ac = Card()
        ac.add_widget(lbl('about_t', 17, bold=True))
        ac.add_widget(lbl('dev_by', 16, WHITE, 'center', bold=True))
        ac.add_widget(rbtn('dev_site', self._site, SLATE, font_size=sp(14)))
        ac.add_widget(lbl('about_d', 13, MUTED))
        wa = getattr(licensing, 'WHATSAPP_DISPLAY', '')
        if wa:
            ac.add_widget(lbl(wa, 16, WHITE, 'center', raw=True))
        ac.add_widget(lbl('Find My Phone  v%s' % APP_VERSION, 11, GRAY,
                          'center', raw=True))
        box.add_widget(ac)

    def _step(self, n, key):
        row = BoxLayout(size_hint_y=None, spacing=dp(12))
        badge = NumBadge(text=str(n), font_name='Roboto')
        text = lbl(key, 13, MUTED)
        text.bind(height=lambda inst, h: setattr(row, 'height',
                                                 max(h, dp(30))))
        slot = AnchorLayout(size_hint=(None, 1), width=dp(30),
                            anchor_y='top')
        slot.add_widget(badge)
        if UI.rtl():
            row.add_widget(text)
            row.add_widget(slot)
        else:
            row.add_widget(slot)
            row.add_widget(text)
        return row

    # ------------------------------------------------ PIN logic
    def _has_pin(self):
        return bool(self.cfg.get('pin'))

    def check_pin(self, pin):
        now = time.time()
        if now < self._block_until:
            return False, int(self._block_until - now) + 1
        p = self.cfg.get('pin') or {}
        if p and _pin_hash(p.get('salt', ''), pin) == p.get('hash'):
            self._fails = 0
            return True, 0
        self._fails += 1
        if self._fails >= 5:
            self._fails = 0
            self._block_until = now + 30
            return False, 30
        return False, 0

    def gate(self, callback, title='pin_enter'):
        """Run callback now, or after the PIN when a lock is set."""
        if self._has_pin():
            PinDialog(self, title, callback).open()
        else:
            callback()

    def _store_pin(self, pin):
        salt = '%032x' % random.getrandbits(128)
        self.cfg['pin'] = {'salt': salt, 'hash': _pin_hash(salt, pin)}
        save_cfg(self.cfg)
        self._rebuild()
        self.msg('pin_saved')

    def _set_pin(self):
        PinDialog(self, 'pin_new', self._store_pin, mode='set').open()

    def _change_pin(self):
        self.gate(self._set_pin)

    def _remove_pin(self):
        def done():
            self.cfg.pop('pin', None)
            save_cfg(self.cfg)
            self._rebuild()
            self.msg('pin_removed')
        self.gate(done)

    def _lock_now(self):
        if not self._has_pin() or self._lock_dlg is not None:
            return
        dlg = PinDialog(self, 'pin_enter', lambda: None, cancelable=False)
        dlg.bind(on_dismiss=lambda *_: setattr(self, '_lock_dlg', None))
        self._lock_dlg = dlg
        dlg.open()

    # ------------------------------------------------ status
    def _tick(self, dt):
        try:
            self._n += 1
            if is_pro() != self._pro_state:
                self._rebuild()
            self._refresh()
            if self._n % 2 == 1:
                self._refresh_ready()
        except Exception:
            pass

    def _animate(self, on, fast=False):
        if self._pulse is not None:
            self._pulse.cancel(self.ring)
            self._pulse = None
        self.ring.glow = 1.0
        if on:
            hi = 2.6 if fast else 1.9
            d = 0.45 if fast else 1.3
            self._pulse = (Animation(glow=hi, d=d, t='in_out_sine')
                           + Animation(glow=1.0, d=d, t='in_out_sine'))
            self._pulse.repeat = True
            self._pulse.start(self.ring)

    def _alarm_info(self):
        """(text, color) for the free-alarms counter, or the Pro badge."""
        if is_pro():
            return UI.tr('tag_pro'), GREEN
        try:
            n = licensing.alarms_left()
            m = licensing.FREE_ALARMS
        except Exception:
            return UI.tr('tag_free'), AMBER
        if n <= 0:
            return UI.tr('alarms_out'), RED
        return UI.tr('alarms_left', n=n, m=m), AMBER

    def _refresh_tag(self):
        try:
            self.tag_l.text, self.tag_l.color = self._alarm_info()
        except Exception:
            pass

    def _refresh(self):
        self._refresh_tag()
        ringing = time.time() < ring_end()
        enabled = bool(self.cfg.get('enabled'))
        state = 'ring' if ringing else ('on' if enabled else 'off')
        if RUNTIME['inproc'] and enabled:
            self.preview_l.opacity = 1
            self.preview_l.height = self.preview_l.texture_size[1] + dp(6)
        else:
            self.preview_l.opacity = 0
            self.preview_l.height = 0
        if state == self._ui_state:
            return
        self._ui_state = state
        if state == 'ring':
            self.ring.ring_color = list(RED)
            set_key(self.title_l, 'ring_t')
            set_key(self.sub_l, 'ring_s')
            set_key(self.main_btn, 'btn_stop')
            self.main_btn.btn_color = list(RED)
            self._animate(True, fast=True)
        elif state == 'on':
            self.ring.ring_color = list(GREEN)
            set_key(self.title_l, 'on_t')
            set_key(self.sub_l, 'on_s')
            set_key(self.main_btn, 'btn_off')
            self.main_btn.btn_color = list(SLATE)
            self._animate(True)
        else:
            self.ring.ring_color = list(GRAY)
            set_key(self.title_l, 'off_t')
            set_key(self.sub_l, 'off_s')
            set_key(self.main_btn, 'btn_on')
            self.main_btn.btn_color = list(GREEN)
            self._animate(False)
        self.main_btn.font_name = UI.font()

    def _refresh_ready(self):
        st = readiness()
        self.r_sms.set_state(st['sms'])
        self.r_bat.set_state(st['bat'])
        self.r_dnd.set_state(st['dnd'])

    # ------------------------------------------------ buttons
    def _on_main(self):
        if time.time() < ring_end():
            self.gate(lambda: touch(F_STOP))
            return
        if self.cfg.get('enabled'):
            self.gate(lambda: self._set_enabled(False))
        else:
            self._set_enabled(True)

    def _set_enabled(self, value):
        if value and not self._commit_code():
            return
        self.cfg['enabled'] = bool(value)
        save_cfg(self.cfg)
        try:
            if value:
                self._external = True      # permission dialog
                ask_permissions()
                start_service()
            else:
                stop_service()
        except Exception:
            self.msg(UI.tr('e_service') + '\n' + last_line(
                traceback.format_exc()), raw=True)
        self._ui_state = None
        self._refresh()

    def _hide(self):
        if not self.cfg.get('enabled'):
            self.msg('e_enable')
            return
        self._external = False             # lock when coming back
        try:
            hide_app()
        except Exception:
            self.msg(last_line(traceback.format_exc()), raw=True)

    def _test(self):
        if not self.cfg.get('enabled'):
            self.msg('e_enable')
            return
        touch(F_TEST)

    def _fix_sms(self):
        self._sms_taps += 1
        self._external = True
        try:
            if self._sms_taps == 1:
                ask_permissions()
            else:
                self.msg('e_sms')
                open_settings('ACTION_APPLICATION_DETAILS_SETTINGS')
        except Exception:
            self._external = False
            self.msg(last_line(traceback.format_exc()), raw=True)

    def _fix_bat(self):
        self._external = True
        try:
            open_settings('ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS')
        except Exception:
            self._external = False
            self.msg(last_line(traceback.format_exc()), raw=True)

    def _fix_dnd(self):
        self._external = True
        try:
            open_settings('ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS')
        except Exception:
            self._external = False
            self.msg(last_line(traceback.format_exc()), raw=True)

    # ------------------------------------------------ code and duration
    def _on_code_focus(self, inst, focused):
        if not focused:
            self._commit_code()

    def _commit_code(self):
        code = self.code_in.text.strip()
        if len(code) < 4:
            self.msg('e_short')
            self.code_in.text = self.cfg['code']
            return False
        if code != self.cfg.get('code'):
            self.cfg['code'] = code
            save_cfg(self.cfg)
        self.code_in.text = code
        self._update_code_hint()
        return True

    def _update_code_hint(self):
        set_key(self.stop_l, 'stop_hint', code=self.cfg['code'])

    def _chg_dur(self, delta):
        if not is_pro():
            self.msg('pro_only')
            return
        dur = int(self.cfg.get('duration', 120)) + delta
        self.cfg['duration'] = max(30, min(1800, dur))
        save_cfg(self.cfg)
        self._update_dur()

    def _update_dur(self):
        sec = (int(self.cfg.get('duration', 120)) if is_pro()
               else free_seconds())
        self.dur_l.text = fmt_dur(sec)

    # ------------------------------------------------ popup
    def msg(self, text, raw=False):
        shown = text if raw else UI.tr(text)
        if raw and UI.rtl():
            shown = _shape(shown)
        box = BoxLayout(orientation='vertical', padding=dp(18),
                        spacing=dp(14))
        label = Label(text=shown, font_name=UI.font(), font_size=sp(15),
                      halign='center', valign='middle')
        label.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        box.add_widget(label)
        ok = rbtn('ok', lambda: pop.dismiss(), ACCENT, height=dp(48))
        box.add_widget(ok)
        pop = Popup(title='', content=box, size_hint=(0.88, None),
                    height=dp(250), separator_height=0, background='',
                    background_color=CARD, auto_dismiss=True)
        pop.open()

    # ------------------------------------------------ lifecycle
    def _on_key(self, win, key, *args):
        if key != 27:
            return False
        if self._lock_dlg is not None:
            try:
                hide_app()
            except Exception:
                pass
            return True
        if self.cur_tab != 'home':
            self.show_tab('home')
            return True
        if self.cfg.get('enabled'):
            try:
                hide_app()
            except Exception:
                return False
            return True
        return False

    def on_start(self):
        if not self._failed:
            Clock.schedule_once(self._late_init, 0.4)

    def _late_init(self, dt):
        self._lock_now()
        try:
            if self.cfg.get('enabled'):
                ask_permissions()
                start_service()
        except Exception:
            self.msg(UI.tr('e_service') + '\n' + last_line(
                traceback.format_exc()), raw=True)

    def on_pause(self):
        return True

    def on_resume(self):
        if self._external:
            self._external = False
            return
        self._lock_now()


if __name__ == '__main__':
    FindPhoneApp().run()
