// تشغيل: شغّل smtpd.py أولاً ثم node mail_node.js
const fs = require('fs'), os = require('os'), path = require('path'), zlib = require('zlib');
const mb = require('../../desktop/mailbk');
let ok = 0, bad = 0; const chk = (n, c, x) => { if (c) { ok++; console.log('PASS', n); } else { bad++; console.log('FAIL', n, x || ''); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mb-')); fs.mkdirSync(path.join(dir, 'backups'));
  const json = JSON.stringify({ settings: { name: 'مطعم' }, products: Array.from({ length: 20000 }, (_, i) => ({ i, r: Math.random() })) });
  const file = path.join(dir, 'backups', 'auto-2026-01-01.json'); fs.writeFileSync(file, json);
  const m = mb.create(dir, null);
  const wait = async () => { for (let i = 0; i < 300 && m.info().sending; i++) await sleep(100); return m.info(); };
  chk('غير مفعّل', !m.info().on);
  chk('بريد خاطئ يُرفض', m.set({ user: 'abc', pass: 'x' }).fail);
  chk('خادم غير معروف يُطلب', m.set({ user: 'a@shop.ly', pass: 'good' }).fail);
  for (const port of ['5870', '2525']) {
    const cfg = { user: 'u@x.com', pass: 'go od', to: 'owner@x.com', host: '127.0.0.1', port, store: 'مطعم دلالة' };
    if (port === '5870') { // STARTTLS بشهادة اختبار
      m.set({ ...cfg, port: '2525' }); await wait();
      const f = path.join(dir, 'mail-backup.json'); const c = JSON.parse(fs.readFileSync(f)); fs.writeFileSync(f, JSON.stringify({ ...c, host: 'localhost', port, anyCert: true })); fs.rmSync('/tmp/last.eml', { force: true }); m.now();
    } else { fs.rmSync('/tmp/last.eml', { force: true }); m.set(cfg); }
    const i = await wait();
    chk(port + ': أُرسل بلا خطأ', i.last && !i.error, i.error);
    const eml = fs.readFileSync('/tmp/last.eml', 'utf8');
    const att = eml.split('Content-Disposition: attachment')[1].split('\r\n\r\n')[1].split('\r\n--')[0];
    chk(port + ': المرفق يطابق الأصل بعد فك الضغط', zlib.gunzipSync(Buffer.from(att, 'base64')).toString() === json);
  }
  fs.rmSync('/tmp/last.eml', { force: true }); m.daily(file); await wait(); chk('مرة واحدة في اليوم', !fs.existsSync('/tmp/last.eml'));
  chk('كلمة المرور ليست نصاً صريحاً', !fs.readFileSync(path.join(dir, 'mail-backup.json'), 'utf8').includes('"good"'));
  m.set({ user: 'u@x.com', pass: 'wrong', host: '127.0.0.1', port: '2525' }); let i = await wait(); chk('كلمة مرور خاطئة: رسالة', /تسجيل الدخول/.test(i.error) && !i.last, i.error);
  m.set({ user: 'u@x.com', pass: 'good', host: '127.0.0.1', port: '1' }); i = await wait(); chk('لا يوجد اتصال: رسالة دون تعطل', i.error && !i.last, i.error);
  chk('الإيقاف', !m.off().on);
  console.log(ok, 'pass', bad, 'fail'); process.exit(bad ? 1 : 0);
})();
