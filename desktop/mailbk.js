// Daily copy of the backup by email (gzip attachment) — same behaviour as the Windows 10/11 edition.
const fs = require('fs');
const path = require('path');
const net = require('net');
const tls = require('tls');
const zlib = require('zlib');

const MAX = 18 * 1024 * 1024;
const b64 = s => Buffer.from(String(s), 'utf8').toString('base64');
const hdr = s => /^[\x20-\x7e]*$/.test(s) ? s : '=?UTF-8?B?' + b64(s) + '?=';
const wrap = s => s.replace(/.{76}/g, '$&\r\n') + '\r\n';
const today = () => { const d = new Date(), p = n => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };

async function send(c) { // c: host, port, user, pass, to, fromName, subject, body, name, data, anyCert
  let sock, buf = '', waiter = null, dead = null;
  const feed = () => {
    if (!waiter) return;
    const m = buf.match(/^(\d{3}) [^\n]*\n/m);
    if (m) { const all = buf.slice(0, m.index + m[0].length); buf = buf.slice(all.length); const w = waiter; waiter = null; w.ok(all); } else if (dead) { const w = waiter; waiter = null; w.no(dead); }
  };
  const fail = e => { dead = e; feed(); };
  const attach = s => { sock = s; s.setTimeout(180000, () => { fail(new Error('انتهت مهلة الاتصال بخادم البريد.')); s.destroy(); }); s.on('data', d => { buf += d; feed(); }); s.on('error', fail); s.on('close', () => fail(new Error('أغلق خادم البريد الاتصال.'))); };
  const read = code => new Promise((ok, no) => { waiter = { ok, no }; feed(); }).then(t => { if (code && !new RegExp('(^|\\n)' + code + ' ').test(t)) throw new Error('ردّ خادم البريد: ' + t.trim()); return t; });
  const cmd = (line, code) => { sock.write(line + '\r\n'); return read(code); };
  const secure = plain => new Promise((ok, no) => {
    const s = tls.connect({ socket: plain, host: c.host, port: c.port, servername: net.isIP(c.host) ? undefined : c.host, rejectUnauthorized: !c.anyCert }, () => ok(s));
    s.once('error', no);
  });
  const port = Number(c.port) || 587;
  try {
    const plain = net.connect({ host: c.host, port });
    await new Promise((ok, no) => { const t = setTimeout(() => { plain.destroy(); no(new Error(`انتهت مهلة الاتصال بخادم البريد (${c.host}:${port}).`)); }, 30000); plain.once('connect', () => { clearTimeout(t); ok(); }); plain.once('error', e => { clearTimeout(t); no(e); }); });
    const security = port === 465 ? 'ssl' : (port === 25 || c.host === '127.0.0.1' ? 'none' : 'starttls');
    attach(security === 'ssl' ? await secure(plain) : plain);
    await read(220);
    await cmd('EHLO dalala-restaurant', 250);
    if (security === 'starttls') {
      await cmd('STARTTLS', 220);
      sock.removeAllListeners('data'); sock.removeAllListeners('close'); sock.setTimeout(0);
      attach(await secure(sock));
      await cmd('EHLO dalala-restaurant', 250);
    }
    await cmd('AUTH LOGIN', 334);
    await cmd(b64(c.user), 334);
    await cmd(b64(c.pass), 235).catch(e => { throw new Error('فشل تسجيل الدخول إلى البريد (كلمة مرور تطبيق Gmail = 16 حرفاً). ' + e.message); });
    await cmd(`MAIL FROM:<${c.user}>`, 250);
    await cmd(`RCPT TO:<${c.to}>`, 250);
    await cmd('DATA', 354);
    const bd = 'dalala-' + Date.now().toString(36);
    sock.write([`From: ${c.fromName ? hdr(c.fromName) + ' ' : ''}<${c.user}>`, `To: ${c.to}`, `Subject: ${hdr(c.subject)}`, `Date: ${new Date().toUTCString().replace('GMT', '+0000')}`, 'MIME-Version: 1.0',
      `Content-Type: multipart/mixed; boundary="${bd}"`, '', `--${bd}`, 'Content-Type: text/plain; charset=utf-8', 'Content-Transfer-Encoding: base64', '', wrap(b64(c.body)) + `--${bd}`,
      `Content-Type: application/gzip; name="${c.name}"`, `Content-Disposition: attachment; filename="${c.name}"`, 'Content-Transfer-Encoding: base64', '', wrap(c.data.toString('base64')) + `--${bd}--`, '', '.', ''].join('\r\n'));
    await read(250);
    await cmd('QUIT', 0).catch(() => {});
  } finally { if (sock) sock.destroy(); }
}

// dir: userData, safe: electron safeStorage (Windows DPAPI)
function create(dir, safe) {
  const cfgFile = path.join(dir, 'mail-backup.json'), stFile = path.join(dir, 'mail-backup-state.json');
  let busy = false;
  const readJson = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { return {}; } };
  const state = o => fs.writeFileSync(stFile, JSON.stringify({ ...readJson(stFile), ...o }));
  const seal = s => safe && safe.isEncryptionAvailable() ? 'dp:' + safe.encryptString(s).toString('base64') : 'b64:' + b64(s);
  const open = s => { try { return s.startsWith('dp:') ? safe.decryptString(Buffer.from(s.slice(3), 'base64')) : Buffer.from(s.slice(4), 'base64').toString('utf8'); } catch (e) { return ''; } };
  const latest = () => { try { const d = path.join(dir, 'backups'); return fs.readdirSync(d).filter(x => /^auto-.*\.json$/.test(x)).map(x => path.join(d, x)).sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)[0] || ''; } catch (e) { return ''; } };
  const info = () => { const c = readJson(cfgFile), s = readJson(stFile); return { user: c.user || '', to: c.to || '', host: c.host || '', port: c.port || '', hasPass: !!c.pass, on: !!c.to, last: s.last || '', error: s.error || '', sending: busy }; };

  function start(file) { // sends in the background; returns the promise for the tests
    const c = readJson(cfgFile); if (!c.to || busy) return Promise.resolve();
    const pass = open(c.pass || ''); if (!pass) { state({ error: 'تعذرت قراءة كلمة المرور المحفوظة، أعد إدخالها.' }); return Promise.resolve(); }
    busy = true; const day = today();
    return (async () => {
      const data = zlib.gzipSync(fs.readFileSync(file));
      if (data.length > MAX) throw new Error('حجم النسخة أكبر من حد مرفقات البريد.');
      await send({ host: c.host, port: c.port, user: c.user, pass, to: c.to, anyCert: c.anyCert, fromName: c.store || '', subject: `نسخة احتياطية ${day} — ${c.store || ''}`, name: `Dalala-Backup-${day}.json.gz`, data,
        body: 'نسخة احتياطية من منظومة دلالة للمطاعم والمقاهي.\r\n\r\nللاستعادة: نزّل المرفق ثم من المنظومة: الإعدادات ← البيانات ← استعادة نسخة، واختر الملف كما هو.\r\nلا ترسل هذا الملف لأحد فهو يحوي بيانات محلك.' });
      state({ last: day + ' ' + new Date().toTimeString().slice(0, 5), error: '' });
    })().catch(e => state({ error: String(e && e.message || e) })).finally(() => { busy = false; });
  }
  const now = () => { const f = latest(); if (!f) return { fail: 'لا توجد نسخة بعد، أعد المحاولة بعد لحظات.' }; state({ error: '' }); start(f); return info(); };
  return {
    info, start, now,
    daily(file) { if (!String(readJson(stFile).last || '').startsWith(today())) start(file); },
    set(a) {
      a = a || {}; const c = readJson(cfgFile); const user = String(a.user || '').trim(), to = String(a.to || '').trim() || user; const rx = /^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$/;
      if (!rx.test(user) || !rx.test(to)) return { fail: 'البريد الإلكتروني غير صحيح.' };
      const typed = String(a.pass || '').replace(/\s/g, ''); const pass = typed ? seal(typed) : (c.user === user ? c.pass : '');
      if (!pass) return { fail: 'أدخل كلمة مرور التطبيق.' };
      let host = String(a.host || '').trim(); const domain = user.split('@')[1].toLowerCase();
      if (!host) { if (/^(gmail|googlemail)\.com$/.test(domain)) host = 'smtp.gmail.com'; else if (/^(outlook|hotmail|live)\./.test(domain)) host = 'smtp-mail.outlook.com'; else if (/^yahoo\./.test(domain)) host = 'smtp.mail.yahoo.com'; else return { fail: 'اكتب خادم البريد (SMTP) لهذا النوع من العناوين.' }; }
      fs.writeFileSync(cfgFile, JSON.stringify({ user, pass, to, host, port: String(a.port || '').trim() || '587', store: String(a.store || '') }));
      fs.rmSync(stFile, { force: true }); return now();
    },
    off() { fs.rmSync(cfgFile, { force: true }); fs.rmSync(stFile, { force: true }); return info(); },
  };
}
module.exports = { create, send };
