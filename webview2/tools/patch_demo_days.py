#!/usr/bin/env python3
"""يغيّر مدة النسخة التجريبية داخل DalalaLicense.dll الجاهز (مصدر فئة Trial غير محفوظ في المستودع).
   الاستعمال: patch_demo_days.py IN.dll OUT.dll [DAYS=7] [FROM=14]
   يعدّل موضعين فقط، ويرفض العمل إن لم يجد كل موضع مرة واحدة بالضبط:
     1) ldc.i4.s FROM + stsfld  (DaysLeft عند أول تشغيل)
     2) ldc.i4 FROM*86400000    (حدّ الانتهاء بالميلي ثانية)
     (ثابت Days في بيانات الوصف لا يُستعمل وقت التشغيل لأن المترجم يضمّن قيمته)"""
import sys, struct
src, dst = sys.argv[1], sys.argv[2]; to = int(sys.argv[3]) if len(sys.argv) > 3 else 7; fr = int(sys.argv[4]) if len(sys.argv) > 4 else 14
b = bytearray(open(src, 'rb').read())
def find_all(p):
    out, i = [], b.find(p)
    while i != -1: out.append(i); i = b.find(p, i + 1)
    return out
pats = [(bytes([0x1F, fr, 0x80]), bytes([0x1F, to, 0x80]), 'DaysLeft'), (b'\x20' + struct.pack('<i', fr * 86400000), b'\x20' + struct.pack('<i', to * 86400000), 'expiry-ms')]
if all(len(find_all(new)) == 1 and not find_all(old) for old, new, _ in pats):
    open(dst, 'wb').write(b); print(f'already {to} days, nothing to patch'); sys.exit(0)
for old, new, name in pats:
    hits = find_all(old)
    if len(hits) != 1: sys.exit(f'ERROR: pattern {name} found {len(hits)} times (expected 1) — DLL layout changed, aborting')
    b[hits[0]:hits[0] + len(old)] = new
open(dst, 'wb').write(b); print(f'patched {src} -> {dst}: {fr}d -> {to}d')
