# -*- coding: utf-8 -*-
"""
نظام تفعيل النسخة Pro (يعمل دون إنترنت).

1) التطبيق يعرض UID خاصا بالجهاز ويرسله للبائع عبر WhatsApp.
2) البائع يشغّل tools/license_tool.py فيُنتج مفتاحا موقّعا (Ed25519) لهذا UID.
3) المستخدم يلصق المفتاح فيُفتح Pro. المفتاح لا يعمل على جهاز آخر.

يُستخدم هذا الملف في التطبيق (main.py) وفي الخدمة (service.py).
"""
import base64
import hashlib
import json
import os
import re
import uuid
from urllib.parse import quote

import edsig

# يملؤه تلقائيا الأمر:  python tools/license_tool.py init
PUBLIC_KEY_HEX = 'PUT_PUBLIC_KEY_HERE'

WHATSAPP_NUMBER = '213553762791'
WHATSAPP_DISPLAY = '+213 553 76 27 91'
FREE_DURATION = 60          # مدة الإنذار الثابتة في النسخة المجانية (ثانية)
FREE_ALARMS = 5             # عدد الإنذارات المسموحة في النسخة المجانية

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('ANDROID_PRIVATE') or HERE
LICENSE_FILE = os.path.join(DATA_DIR, 'license.json')
DEVICE_FILE = os.path.join(DATA_DIR, 'device.id')
ALARMS_FILE = os.path.join(DATA_DIR, 'alarms.json')

_B32 = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ234567')
_KEY_CHARS = 103            # 64 بايت بصيغة base32 بلا حشو
_cache = {'sig': None, 'val': False}


# ---------------------------------------------------------------- device id
def _android_context():
    from jnius import autoclass
    try:
        act = autoclass('org.kivy.android.PythonActivity').mActivity
        if act is not None:
            return act
    except Exception:
        pass
    return autoclass('org.kivy.android.PythonService').mService


def _raw_device_id():
    """ANDROID_ID إن وُجد، وإلا معرّف عشوائي يُحفظ محليا."""
    try:
        from jnius import autoclass
        ctx = _android_context()
        Secure = autoclass('android.provider.Settings$Secure')
        aid = Secure.getString(ctx.getContentResolver(), 'android_id')
        if aid and aid != '9774d56d682e549c':
            return str(aid)
    except Exception:
        pass
    try:
        with open(DEVICE_FILE, 'r') as f:
            val = f.read().strip()
            if val:
                return val
    except Exception:
        pass
    val = uuid.uuid4().hex
    try:
        with open(DEVICE_FILE, 'w') as f:
            f.write(val)
    except Exception:
        pass
    return val


def get_uid():
    """UID قصير للجهاز بالشكل A1B2-C3D4-E5F6"""
    h = hashlib.sha256(('FMP1|' + _raw_device_id()).encode()).hexdigest()
    h = h[:12].upper()
    return '-'.join(h[i:i + 4] for i in range(0, 12, 4))


def normalize_uid(text):
    t = re.sub(r'[^0-9A-Fa-f]', '', text or '').upper()
    return t if len(t) == 12 else None


def message_for(uid):
    return b'FMP1|PRO|' + normalize_uid(uid).encode()


# ---------------------------------------------------------------- keys
def format_key(sig):
    s = base64.b32encode(sig).decode().rstrip('=')
    return 'FMP1-' + '-'.join(s[i:i + 5] for i in range(0, len(s), 5))


def parse_key(text):
    """يستخرج التوقيع (64 بايت) من نص ملصوق، حتى لو تخلله مسافات/أسطر."""
    t = (text or '').upper()
    i = t.find('FMP1')
    if i >= 0:
        t = t[i + 4:]
    s = ''.join(c for c in t if c in _B32)
    if len(s) < _KEY_CHARS:
        return None
    s = s[:_KEY_CHARS]
    try:
        sig = base64.b32decode(s + '=' * (-len(s) % 8))
    except Exception:
        return None
    return sig if len(sig) == 64 else None


def configured():
    try:
        return len(bytes.fromhex(PUBLIC_KEY_HEX)) == 32
    except Exception:
        return False


def verify_key(key_text, uid=None):
    if not configured():
        return False
    sig = parse_key(key_text)
    uid = normalize_uid(uid or get_uid())
    if sig is None or uid is None:
        return False
    return edsig.verify(bytes.fromhex(PUBLIC_KEY_HEX), message_for(uid), sig)


# ---------------------------------------------------------------- storage
def activate(key_text):
    """يتحقق من المفتاح لهذا الجهاز ثم يحفظه. يعيد True عند النجاح."""
    if not verify_key(key_text):
        return False
    sig = parse_key(key_text)
    try:
        with open(LICENSE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'key': format_key(sig)}, f)
    except Exception:
        return False
    _cache['sig'] = None
    return True


def is_pro():
    """هل النسخة Pro مفعّلة على هذا الجهاز؟ (النتيجة مخزّنة حتى يتغير الملف)"""
    try:
        st = os.stat(LICENSE_FILE)
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        _cache['sig'] = None
        _cache['val'] = False
        return False
    if _cache['sig'] == sig:
        return _cache['val']
    ok = False
    try:
        with open(LICENSE_FILE, 'r', encoding='utf-8') as f:
            ok = verify_key(json.load(f).get('key', ''))
    except Exception:
        ok = False
    _cache['sig'] = sig
    _cache['val'] = ok
    return ok


# ---------------------------------------------------------------- whatsapp
def whatsapp_url(uid, version=''):
    text = 'طلب تفعيل Find My Phone Pro\nUID: %s' % uid
    if version:
        text += '\nالإصدار: %s' % version
    return 'https://wa.me/%s?text=%s' % (WHATSAPP_NUMBER, quote(text))


# ---------------------------------------------------------------- free alarms
def _alarm_sig(n):
    return hashlib.sha256(
        ('FMP1A|%s|%d' % (_raw_device_id(), n)).encode()).hexdigest()[:16]


def alarms_used():
    """عدد الإنذارات المستهلكة. ملف معدَّل يدويا يُعدّ استهلاكا كاملا."""
    try:
        with open(ALARMS_FILE, 'r') as f:
            d = json.load(f)
        n = int(d.get('used', 0))
        if n and d.get('sig') != _alarm_sig(n):
            return FREE_ALARMS
        return max(0, n)
    except Exception:
        return 0


def alarms_left():
    return max(0, FREE_ALARMS - alarms_used())


def register_alarm():
    n = alarms_used() + 1
    try:
        with open(ALARMS_FILE, 'w') as f:
            json.dump({'used': n, 'sig': _alarm_sig(n)}, f)
    except Exception:
        pass
