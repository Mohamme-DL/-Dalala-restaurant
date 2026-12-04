'use strict';
/* طلب الزبائن بمسح QR (نسخة Node لإصدار Windows 7) — مطابق لمنطق webview2/host/NetServer.cs
   - الصفحة العامة تحت /m/ بلا مفتاح الربط، والرمز الموقّع لكل طاولة هو الذي يحدد الطاولة
   - الأسعار تُحسب هنا من قاعدة البيانات، وما يرسله الهاتف من أسعار يُهمل
   - الطلب يُحفظ في qrOrders بحالة new وينتظر قبول الكاشير */
const crypto = require('crypto'), fs = require('fs'), path = require('path'), os = require('os');
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.ico': 'image/x-icon' };
const num = v => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const str = v => (v === null || v === undefined || typeof v === 'object') ? '' : String(v);
const clean = (s, max) => { let r = ''; for (const ch of str(s)) { if (ch === '\n' || ch === '\r' || ch === '\t') r += ' '; else if (ch.charCodeAt(0) >= 32 && ch.charCodeAt(0) !== 127 && ch !== '<' && ch !== '>') r += ch; } r = r.trim(); return r.length > max ? r.slice(0, max) : r; };
const dayKey = t => { const d = new Date(t); return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`; };
const r3 = n => Math.round(n * 1000) / 1000;

function createQr({ getData, apply, key, port, qrRoot = '', opts = {} }) {
  const o = { gapMs: 6000, maxPerIp: 8, maxPendingTable: 5, ...opts };
  const ipHits = new Map(), callAt = new Map();
  const sig = tid => crypto.createHmac('sha256', 'qr|' + key).update(tid).digest('hex').slice(0, 10);
  const token = tid => tid + '.' + sig(tid);
  const D = () => getData() || null;
  const qrOn = () => { const d = D(); return !!(d && d.settings && d.settings.qrOn !== false); };   // مفعّل افتراضياً: المفتاح قد لا يصل الخادم ما لم يغيّره الكاشير
  function tableOf(tok) {
    const d = D(); tok = str(tok); if (!d || !tok || tok.length > 80) return null;
    const dot = tok.lastIndexOf('.'); if (dot <= 0) return null;
    const tid = tok.slice(0, dot), s = tok.slice(dot + 1), want = sig(tid);
    if (s.length !== want.length || !crypto.timingSafeEqual(Buffer.from(s), Buffer.from(want))) return null;
    return (Array.isArray(d.tables) ? d.tables : []).find(t => t && str(t.id) === tid) || null;
  }
  function rate(ip) {
    const now = Date.now(); let l = ipHits.get(ip); if (!l) ipHits.set(ip, l = []);
    while (l.length && now - l[0] > 10 * 60000) l.shift();
    if (l.length && now - l[l.length - 1] < o.gapMs) return 'انتظر لحظات قبل إرسال طلب آخر';
    if (l.length >= o.maxPerIp) return 'عدد الطلبات كبير خلال وقت قصير، ناد النادل من فضلك';
    l.push(now);
    if (ipHits.size > 2000) for (const [k, v] of ipHits) if (!v.length || now - v[v.length - 1] > 3600000) ipHits.delete(k);
    return '';
  }
  const visible = p => !!p && p.active !== false && !p.qrHide && str(p.name).length > 0;
  const avail = p => !(p.trackStock && num(p.stock) <= 0);
  const newId = () => 'q' + crypto.randomBytes(7).toString('hex');
  const send = (res, code, obj) => { const b = code === 204 ? '' : JSON.stringify(obj); res.writeHead(code, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'access-control-allow-origin': '*', 'access-control-allow-headers': 'content-type' }); res.end(b); };
  const text = (res, code, t, extra) => { res.writeHead(code, { 'content-type': 'text/plain; charset=utf-8', ...(extra || {}) }); res.end(t); };
  const readBody = (req, cb) => { let b = '', big = false; req.setEncoding('utf8'); req.on('data', c => { b += c; if (b.length > 64 * 1024) { big = true; req.destroy(); } }); req.on('end', () => { if (big) return cb(null); try { const m = JSON.parse(b || '{}'); cb(m && typeof m === 'object' && !Array.isArray(m) ? m : null); } catch (e) { cb(null); } }); };
  const ipOf = req => String(req.socket.remoteAddress || '').replace(/^::ffff:/, '');

  function menu(url, res) {
    const d = D(); if (!d) return send(res, 200, { ok: false, error: 'empty' });
    const t = tableOf(url.searchParams.get('t')); if (!t) return send(res, 200, { ok: false, error: 'table' });
    const st = d.settings || {}, items = [], used = new Set();
    for (const p of Array.isArray(d.products) ? d.products : []) {
      if (!visible(p)) continue; const img = str(p.image);
      const it = { id: str(p.id), name: str(p.name), price: r3(num(p.price)), cat: str(p.catId), icon: str(p.icon), desc: clean(p.desc, 240), avail: avail(p) };
      if (img.startsWith('data:')) it.img = '/m/img/' + encodeURIComponent(str(p.id)) + '?v=' + img.length;
      items.push(it); used.add(str(p.catId));
    }
    const cats = (Array.isArray(d.categories) ? d.categories : []).filter(c => c && used.has(str(c.id))).map(c => ({ id: str(c.id), name: str(c.name), icon: str(c.icon) }));
    send(res, 200, { ok: true, enabled: qrOn(), name: str(st.name), currency: str(st.currency), decimals: st.decimals == null ? 2 : Math.trunc(num(st.decimals)), welcome: clean(st.qrWelcome, 240),
      hasLogo: str(st.logo).startsWith('data:'), table: { id: str(t.id), name: str(t.name), zone: str(t.zone) }, calls: !st.qrNoCalls, cats, items });
  }
  function image(url, res) {
    const d = D() || {}; const id = decodeURIComponent(url.pathname.slice('/m/img/'.length)); let raw = '';
    if (id === '_logo') raw = str((d.settings || {}).logo);
    else { const p = (Array.isArray(d.products) ? d.products : []).find(x => x && str(x.id) === id && visible(x)); raw = p ? str(p.image) : ''; }
    const m = /^data:(image\/(?:png|jpeg|jpg|webp|gif|svg\+xml));base64,([A-Za-z0-9+/=\s]+)$/.exec(raw);
    if (!m) return text(res, 404, 'no image');
    res.writeHead(200, { 'content-type': m[1], 'cache-control': 'public, max-age=86400' }); res.end(Buffer.from(m[2].replace(/\s/g, ''), 'base64'));
  }
  function order(req, res) {
    readBody(req, msg => {
      if (!msg) return send(res, 400, { ok: false, error: 'json', msg: 'طلب غير صالح' });
      const d = D(); const t = d && tableOf(msg.t);
      if (!t) return send(res, 200, { ok: false, error: 'table', msg: 'رمز الطاولة غير صالح، امسح الرمز من جديد' });
      if (!qrOn()) return send(res, 200, { ok: false, error: 'off', msg: 'الطلب من الهاتف غير مفعّل حالياً، ناد النادل من فضلك' });
      const list = msg.items; if (!Array.isArray(list) || !list.length || list.length > 40) return send(res, 200, { ok: false, error: 'items', msg: 'سلّتك فارغة' });
      const byId = new Map((Array.isArray(d.products) ? d.products : []).filter(Boolean).map(p => [str(p.id), p]));
      const lines = [], qtyOf = new Map(); let total = 0;
      for (const l of list) {
        if (!l || typeof l !== 'object') continue; const pid = str(l.id), p = byId.get(pid);
        if (!p || !visible(p)) return send(res, 200, { ok: false, error: 'gone', msg: 'أحد الأصناف لم يعد متوفراً، حدّث القائمة' });
        const q = Math.floor(num(l.qty)); if (q < 1 || q > 50) return send(res, 200, { ok: false, error: 'qty', msg: 'كمية غير صالحة' });
        qtyOf.set(pid, (qtyOf.get(pid) || 0) + q);
        if (p.trackStock && num(p.stock) < qtyOf.get(pid)) return send(res, 200, { ok: false, error: 'stock', msg: '«' + str(p.name) + '» غير متوفر بهذه الكمية' });
        const price = r3(num(p.price)); total += price * q;
        lines.push({ pid, name: str(p.name), price, qty: q, note: clean(l.note, 100), kitchen: p.kitchen !== false });
      }
      if (!lines.length) return send(res, 200, { ok: false, error: 'items', msg: 'سلّتك فارغة' });
      const tid = str(t.id), qo = Array.isArray(d.qrOrders) ? d.qrOrders : [];
      const pending = qo.filter(x => x && x.status === 'new').length, pendTbl = qo.filter(x => x && x.status === 'new' && str(x.tableId) === tid && x.kind !== 'call').length;
      if (pendTbl >= o.maxPendingTable || pending >= 150) return send(res, 200, { ok: false, error: 'busy', msg: 'لديك طلبات بانتظار الموافقة، ناد النادل من فضلك' });
      const why = rate(ipOf(req)); if (why) return send(res, 200, { ok: false, error: 'rate', msg: why });
      const now = Date.now(), day = dayKey(now); let no = 0;
      for (const x of qo) if (x && x.kind !== 'call' && dayKey(num(x.at)) === day) no = Math.max(no, Math.trunc(num(x.qno)));
      const rec = { id: newId(), kind: 'order', tableId: tid, tableName: str(t.name), zone: str(t.zone), items: lines, note: clean(msg.note, 200), total: r3(total), at: now, status: 'new', qno: no + 1, ip: ipOf(req) };
      const ops = [{ col: 'qrOrders', put: [rec] }];
      const old = qo.filter(x => x && x.status !== 'new' && now - num(x.at) > 3 * 86400000).map(x => str(x.id));
      if (old.length) ops.push({ col: 'qrOrders', del: old });
      apply(ops, 'qr'); send(res, 200, { ok: true, id: rec.id, no: no + 1, total: rec.total });
    });
  }
  function call(req, res) {
    readBody(req, msg => {
      if (!msg) return send(res, 400, { ok: false, error: 'json' });
      const d = D(); const t = d && tableOf(msg.t);
      if (!t) return send(res, 200, { ok: false, error: 'table', msg: 'رمز الطاولة غير صالح' });
      if (!qrOn() || (d.settings || {}).qrNoCalls) return send(res, 200, { ok: false, error: 'off', msg: 'الخدمة غير مفعّلة' });
      const what = str(msg.what) === 'bill' ? 'bill' : 'waiter', tid = str(t.id), now = Date.now(), k = tid + '|' + what;
      if (callAt.has(k) && now - callAt.get(k) < 30000) return send(res, 200, { ok: true, again: true });
      callAt.set(k, now);
      const why = rate(ipOf(req) + '#c'); if (why) return send(res, 200, { ok: false, error: 'rate', msg: why });
      const rec = { id: newId(), kind: 'call', what, tableId: tid, tableName: str(t.name), at: now, status: 'new' };
      apply([{ col: 'qrOrders', put: [rec] }], 'qr'); send(res, 200, { ok: true, id: rec.id });
    });
  }
  function status(url, res) {
    const d = D(); const t = d && tableOf(url.searchParams.get('t')); if (!t) return send(res, 200, { ok: false, error: 'table' });
    const id = url.searchParams.get('id') || '';
    const rec = (Array.isArray(d.qrOrders) ? d.qrOrders : []).find(x => x && str(x.id) === id && str(x.tableId) === str(t.id));
    if (!rec) return send(res, 200, { ok: true, status: 'gone' });
    let ready = false;
    if (rec.status === 'accepted') { const tk = (Array.isArray(d.tickets) ? d.tickets : []).find(x => x && str(x.id) === id); ready = !!(tk && tk.done); }
    send(res, 200, { ok: true, status: str(rec.status), ready, reason: clean(rec.reason, 160), no: rec.qno });
  }
  function statics(req, res, p) {
    try {
      if (!qrRoot || !fs.existsSync(qrRoot)) return text(res, 404, 'menu page not installed');
      const full = path.resolve(qrRoot); let rel = decodeURIComponent(p.slice(3)); if (!rel) rel = 'index.html';
      const f = path.resolve(full, rel);
      if (!f.toLowerCase().startsWith((full + path.sep).toLowerCase()) || !fs.existsSync(f) || !fs.statSync(f).isFile()) return text(res, 404, 'not found');
      res.writeHead(200, { 'content-type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-cache' });
      res.end(req.method === 'HEAD' ? undefined : fs.readFileSync(f));
    } catch (e) { text(res, 404, 'not found'); }
  }
  /** روابط كل الطاولات (تحتاج مفتاح الربط) لشاشة الإعدادات */
  function links() {
    const hosts = [];
    try { for (const list of Object.values(os.networkInterfaces())) for (const a of list || []) if ((a.family === 'IPv4' || a.family === 4) && !a.internal && !a.address.startsWith('169.254.')) hosts.push(a.address); } catch (e) { /* none */ }
    const rank = h => h.startsWith('192.168.') ? 0 : h.startsWith('10.') ? 1 : h.startsWith('172.') ? 2 : 3;
    hosts.sort((a, b) => rank(a) - rank(b));
    const d = D();
    return { ok: true, port, hosts, links: (d && Array.isArray(d.tables) ? d.tables : []).filter(Boolean).map(t => ({ id: str(t.id), name: str(t.name), zone: str(t.zone), token: token(str(t.id)) })), enabled: !!d && qrOn() };
  }
  /** يعالج طلبات /m و /m/* ؛ يرجع true إن عالجها */
  function handle(req, res, url) {
    const p = url.pathname;
    if (p !== '/m' && !p.startsWith('/m/')) return false;
    try {
      if (p === '/m') { const t = url.searchParams.get('t'); text(res, 302, '', { location: '/m/' + (t ? '?t=' + encodeURIComponent(t) : '') }); return true; }
      if (req.method === 'OPTIONS') { send(res, 204); return true; }
      if (p === '/m/api/menu' && req.method === 'GET') menu(url, res);
      else if (p === '/m/api/order' && req.method === 'POST') order(req, res);
      else if (p === '/m/api/call' && req.method === 'POST') call(req, res);
      else if (p === '/m/api/status' && req.method === 'GET') status(url, res);
      else if (p.startsWith('/m/img/') && req.method === 'GET') image(url, res);
      else if (req.method === 'GET' || req.method === 'HEAD') statics(req, res, p);
      else send(res, 404, { ok: false, error: 'not found' });
    } catch (e) { send(res, 500, { ok: false, error: 'server' }); }
    return true;
  }
  return { handle, links, token };
}
module.exports = { createQr };
