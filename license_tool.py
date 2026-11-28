# -*- coding: utf-8 -*-
"""
أداة البائع - إصدار مفاتيح تفعيل Find My Phone Pro  (لا تُضمَّن في APK)

  python license_tool.py init          مرة واحدة: ينشئ المفتاح الخاص ويكتب المفتاح العام في licensing.py
  python license_tool.py issue UID     يطبع مفتاح التفعيل لهذا الجهاز
  python license_tool.py               وضع تفاعلي: الصق UID فيظهر المفتاح
  python license_tool.py check UID KEY يتحقق من مفتاح

المفتاح الخاص يُحفظ خارج المشروع:  ~/.findmyphone_private.key
احتفظ بنسخة احتياطية منه ولا ترفعه إلى GitHub أبدا. إن ضاع لن تستطيع إصدار مفاتيح جديدة.
"""
import datetime
import io
import os
import re
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE if os.path.exists(os.path.join(HERE, 'licensing.py')) else os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import edsig        # noqa: E402
import licensing    # noqa: E402

KEY_FILE = os.environ.get('FMP_PRIVATE_KEY',
                          os.path.expanduser('~/.findmyphone_private.key'))
LOG_FILE = os.path.expanduser('~/.findmyphone_issued.csv')
LIC_PY = os.path.join(ROOT, 'licensing.py')


def load_seed():
    with open(KEY_FILE, 'r') as f:
        return bytes.fromhex(f.read().strip())


def cmd_init(force=False):
    if os.path.exists(KEY_FILE) and not force:
        print('المفتاح الخاص موجود مسبقا:', KEY_FILE)
        print('لن أستبدله (استبداله يُبطل كل المفاتيح الصادرة). استخدم --force إن أردت ذلك.')
        seed = load_seed()
    else:
        seed = os.urandom(32)
        with open(KEY_FILE, 'w') as f:
            f.write(seed.hex())
        try:
            os.chmod(KEY_FILE, stat.S_IRUSR | stat.S_IWUSR)
        except Exception:
            pass
        print('تم إنشاء المفتاح الخاص:', KEY_FILE)
    pub = edsig.public_key(seed).hex()
    src = io.open(LIC_PY, encoding='utf-8').read()
    new, n = re.subn(r"PUBLIC_KEY_HEX = '[^']*'", "PUBLIC_KEY_HEX = '%s'" % pub, src)
    if n != 1:
        print('تعذّر العثور على PUBLIC_KEY_HEX في', LIC_PY)
        return 1
    io.open(LIC_PY, 'w', encoding='utf-8').write(new)
    print('تم كتابة المفتاح العام في licensing.py')
    print('المفتاح العام:', pub)
    print('\nمهم: انسخ', KEY_FILE, 'إلى مكان آمن (نسخة احتياطية) ثم أعد بناء التطبيق.')
    return 0


def issue(uid_text):
    uid = licensing.normalize_uid(uid_text)
    if uid is None:
        print('UID غير صالح. المتوقع 12 خانة سداسية عشرية مثل A1B2-C3D4-E5F6')
        return None
    sig = edsig.sign(load_seed(), licensing.message_for(uid))
    key = licensing.format_key(sig)
    try:
        with open(LOG_FILE, 'a') as f:
            f.write('%s,%s\n' % (datetime.date.today().isoformat(),
                                 '-'.join(uid[i:i + 4] for i in range(0, 12, 4))))
    except Exception:
        pass
    return key


def main(argv):
    if not argv:
        print('الصق UID الجهاز (سطر فارغ للخروج):')
        while True:
            try:
                line = input('UID> ').strip()
            except EOFError:
                break
            if not line:
                break
            key = issue(line)
            if key:
                print('\n' + key + '\n')
        return 0
    cmd = argv[0].lower()
    if cmd == 'init':
        return cmd_init('--force' in argv)
    if cmd == 'issue' and len(argv) >= 2:
        key = issue(' '.join(argv[1:]))
        if key:
            print(key)
            return 0
        return 1
    if cmd == 'check' and len(argv) >= 3:
        ok = licensing.verify_key(' '.join(argv[2:]), argv[1])
        print('صالح' if ok else 'غير صالح')
        return 0 if ok else 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
