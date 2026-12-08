/* منظومة دلالة للمطاعم — طلب الزبائن بمسح QR من الطاولة.
   - الزبون يفتح منيو الهاتف (صفحة /m/ من الجهاز الرئيسي) ويرسل طلبه، فيصل هنا في مجموعة qrOrders بحالة «new».
   - الكاشير يقبل الطلب: يُضاف إلى طلب الطاولة المفتوح (أو يُنشأ طلب جديد) وتُطبع تذكرة المطبخ؛ أو يرفضه بسبب يظهر للزبون.
   - هذا الملف لا يعمل بلا الجهاز الرئيسي: خادم الشبكة هو الذي يقدّم الصفحة ويستقبل الطلبات. */
'use strict';
const QrOrder = {
  seen: null, _modal: null, busy: new Set(), _links: null,
  list() { return Array.isArray(DB.qrOrders) ? DB.qrOrders : (DB.qrOrders = []); },
  pending() { return this.list().filter(x => x.status === 'new').sort((a, b) => (a.at || 0) - (b.at || 0)); },
  isHost() { return !!(typeof NETCFG !== 'undefined' && NETCFG.mode === 'host'); },
  canServe() { return typeof NETCFG !== 'undefined' && (NETCFG.mode === 'host' || NETCFG.mode === 'client'); },

  /* ---------- لوحة الإعدادات ---------- */
  panel() {
    const s = S(), served = this.canServe();
    const sw = (label, hint, checked, onch) => `<label class="flex items-center justify-between gap-3 py-2.5 border-b border-slate-800"><span><span class="text-sm">${label}</span>${hint ? `<span class="block text-[11px] text-slate-500">${hint}</span>` : ''}</span><label class="switch"><input type="checkbox" ${checked ? 'checked' : ''} onchange="${onch}"><span></span></label></label>`;
    setTimeout(() => this.fill(), 0);
    return `<div class="card p-5 mb-4"><h3 class="font-bold mb-2"><i class="fa-solid fa-qrcode text-emerald-400"></i> طلب الزبائن من الهاتف (QR)</h3>
      <p class="text-xs text-slate-400 leading-relaxed mb-3">لكل طاولة رمز QR مطبوع. يمسحه الزبون بكاميرا هاتفه فيفتح منيو بالصور والأسعار وأقسام مرتبة، يختار أصنافه ويرسل الطلب برقم طاولته إلى الكاشير. يعمل داخل شبكة الواي فاي للمطعم ولا يحتاج تطبيقاً ولا إنترنت.</p>
      ${served ? '' : `<div class="bg-amber-500/10 border border-amber-500/30 text-amber-200 rounded-xl p-3 text-xs leading-relaxed mb-3"><b>تحتاج تشغيل «الجهاز الرئيسي» أولاً:</b> هاتف الزبون يتصل بهذا الجهاز عبر الواي فاي، فيجب أن يعمل كخادم. اذهب إلى <b>الإعدادات ← التشغيل على عدة أجهزة ← جهاز رئيسي (خادم)</b> ثم «حفظ وإعادة التشغيل»، وبعدها ارجع إلى هنا.
        <div class="mt-2"><button class="btn-ghost text-xs" onclick="Cfg.tab('');setTimeout(()=>{const n=document.getElementById('netCard');n&&n.scrollIntoView({behavior:'smooth'})},80)"><i class="fa-solid fa-network-wired"></i> فتح إعداد الجهاز الرئيسي</button></div></div>`}
      ${sw('تفعيل الطلب من هواتف الزبائن', 'عند الإيقاف يبقى المنيو للتصفح فقط', s.qrOn, "Cfg.v('qrOn',this.checked)")}
      ${sw('نداء النادل وطلب الحساب', 'زرّان في صفحة الزبون يرسلان تنبيهاً إلى الكاشير', !s.qrNoCalls, "Cfg.v('qrNoCalls',!this.checked)")}
      ${sw('قبول الطلبات تلقائياً وإرسالها للمطبخ', 'بدون انتظار الكاشير (يعمل من الجهاز الرئيسي). الأفضل إبقاؤه مغلقاً لتفادي الطلبات الوهمية', s.qrAuto, "Cfg.v('qrAuto',this.checked)")}
      <div class="grid sm:grid-cols-2 gap-3 mt-3">
        <div><label class="lbl">رسالة ترحيب أعلى المنيو (اختياري)</label><input class="inp" maxlength="200" value="${esc(s.qrWelcome || '')}" placeholder="أهلاً بكم 👋" onchange="Cfg.v('qrWelcome',this.value)"></div>
        <div><label class="lbl">عنوان مخصص للرابط (اختياري)</label><input class="inp num" dir="ltr" value="${esc(s.qrBase || '')}" placeholder="http://192.168.1.10:47630" onchange="Cfg.v('qrBase',this.value.trim().replace(/\\/+$/,''));QrOrder.fill()"></div></div>
    </div>
    <div class="card p-5 mb-4" id="qrLinks"><div class="text-sm text-slate-400"><i class="fa-solid fa-spinner fa-spin"></i> جارٍ قراءة روابط الطاولات…</div></div>
    <div class="card p-4 text-[11px] text-slate-400 leading-relaxed"><b class="text-slate-300">نصائح:</b> (1) ثبّت عنوان IP لهذا الجهاز من إعدادات الراوتر (حجز عنوان) وإلا تتغير الروابط إذا تغيّر العنوان. (2) إن لم يفتح الرابط على الهاتف: اسمح للمنفذ في جدار الحماية واختر «الشبكات الخاصة». (3) لإخفاء صنف من منيو الزبائن أو كتابة وصف له: <b>تعديل الصنف</b>. (4) الأصناف التي نفد مخزونها (إن فعّلت تتبّع المخزون) تظهر «نفد» ولا تُطلب.</div>`;
  },
  async fill() {
    const box = $('#qrLinks'); if (!box) return;
    if (!this.canServe() || typeof NetReq !== 'function') { box.innerHTML = '<div class="text-sm text-slate-500">روابط الطاولات والطباعة تظهر هنا بعد تشغيل الجهاز الرئيسي.</div>'; return; }
    let r; try { r = await NetReq('/api/qrlinks', { timeout: 6000 }); } catch (e) { box.innerHTML = `<div class="text-sm text-rose-300">تعذّر قراءة الروابط من الجهاز الرئيسي: ${esc(e.message)}</div>`; return; }
    this._links = r; const hosts = r.hosts || [];
    if (!r.links.length) { box.innerHTML = '<div class="text-sm text-amber-300">لا توجد طاولات. أضف طاولات من «الطاولات والمخزون» أولاً.</div>'; return; }
    box.innerHTML = `<h3 class="font-bold mb-3"><i class="fa-solid fa-link text-sky-400"></i> رموز الطاولات</h3>
      <div class="flex flex-wrap items-end gap-3 mb-3">
        ${S().qrBase ? '' : `<div><label class="lbl">عنوان هذا الجهاز في الشبكة</label><select class="inp w-auto num" dir="ltr" id="qrHost" onchange="QrOrder.preview()">${hosts.length ? hosts.map(h => `<option>${esc(h)}</option>`).join('') : '<option value="">لم يُعثر على شبكة</option>'}</select></div>`}
        <div><label class="lbl">طاولة للمعاينة</label><select class="inp w-auto" id="qrTbl" onchange="QrOrder.preview()">${r.links.map(l => `<option value="${esc(l.id)}">${esc(l.name)}${l.zone ? ' — ' + esc(l.zone) : ''}</option>`).join('')}</select></div>
        <button class="btn-primary" onclick="QrOrder.print()"><i class="fa-solid fa-print"></i> طباعة بطاقات A4 (${r.links.length})</button>
        <div><label class="lbl">مقاس ملصق الباركود</label><select class="inp w-auto" id="qrLbl"><option value="40x30">40 × 30 مم</option><option value="50x30" selected>50 × 30 مم</option><option value="50x50">50 × 50 مم</option><option value="60x40">60 × 40 مم</option><option value="30x20">30 × 20 مم (صغير)</option></select></div>
        <button class="btn-ghost border border-emerald-500/50 text-emerald-300" onclick="QrOrder.printLabels()"><i class="fa-solid fa-tag"></i> طباعة ملصقات صغيرة (طابعة باركود)</button></div>
      <div class="flex flex-wrap items-center gap-4"><div id="qrPrev" class="bg-white rounded-xl p-2 w-44 h-44 shrink-0"></div>
        <div class="min-w-0 flex-1 text-xs text-slate-400 leading-relaxed">جرّب الآن: وجّه كاميرا هاتفك (متصل بنفس الواي فاي) إلى الرمز على الشاشة.<div class="mt-2 break-all num text-slate-300" dir="ltr" id="qrUrl"></div>
        <div class="mt-2"><button class="btn-ghost text-xs" onclick="QrOrder.copy()"><i class="fa-solid fa-copy"></i> نسخ الرابط</button></div></div></div>`;
    this.preview();
  },
  url(l) {
    const s = S(), sel = $('#qrHost'); const host = (sel && sel.value) || ((this._links && this._links.hosts[0]) || '127.0.0.1');
    const base = s.qrBase || `http://${host}:${(this._links && this._links.port) || 47630}`;
    return base + '/m/?t=' + encodeURIComponent(l.token);
  },
  svg(text) {
    const q = qrcode(0, 'M'); q.addData(text, 'Byte'); q.make(); const n = q.getModuleCount(); let d = '';
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += `M${c} ${r}h1v1h-1z`;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 ${n + 4} ${n + 4}" shape-rendering="crispEdges" style="width:100%;height:100%;display:block"><rect x="-2" y="-2" width="${n + 4}" height="${n + 4}" fill="#fff"/><path d="${d}" fill="#000"/></svg>`;
  },
  cur() { const sel = $('#qrTbl'); return this._links && this._links.links.find(l => l.id === (sel && sel.value)) || (this._links && this._links.links[0]); },
  preview() { const l = this.cur(), p = $('#qrPrev'); if (!l || !p) return; const u = this.url(l); p.innerHTML = this.svg(u); const e = $('#qrUrl'); if (e) e.textContent = u; },
  copy() { const l = this.cur(); if (!l) return; const u = this.url(l); try { navigator.clipboard.writeText(u).then(() => toast('تم نسخ الرابط', 'success')); } catch (e) { toast(u, 'info'); } },
  print() {
    if (!this._links) return; const s = S(), links = this._links.links.slice();
    const card = l => `<div class="qc"><div class="qn">${s.logo ? `<img src="${s.logo}" style="height:11mm;vertical-align:middle;margin-inline-end:2mm">` : ''}${esc(s.name || '')}</div>
      <div class="qr">${this.svg(this.url(l))}</div><div class="qh">امسح الرمز لعرض المنيو وإرسال طلبك</div><div class="qt">طاولة ${esc(l.name)}</div>${l.zone ? `<div class="qz">${esc(l.zone)}</div>` : ''}</div>`;
    const pages = []; for (let i = 0; i < links.length; i += 6) pages.push(links.slice(i, i + 6));
    const css = `<style>.qg{display:grid;grid-template-columns:1fr 1fr;gap:6mm;page-break-after:always}.qg:last-child{page-break-after:auto}
      .qc{border:1.5px dashed #777;border-radius:4mm;padding:4mm 3mm;text-align:center;height:86mm;display:flex;flex-direction:column;align-items:center;justify-content:space-between;overflow:hidden}
      .qn{font-weight:800;font-size:15px}.qr{width:50mm;height:50mm}.qh{font-size:11px;color:#333}.qt{font-weight:900;font-size:24px;line-height:1}.qz{font-size:11px;color:#555;margin-top:-2px}</style>`;
    Printer.print(css + pages.map(p => `<div class="qg">${p.map(card).join('')}</div>`).join(''), { paper: 210 });
  },

  /* ملصق صغير لكل طاولة (طابعة ملصقات/باركود): كل ملصق صفحة بمقاسه. اختر طابعة الباركود في نافذة الطباعة وقياس الورق نفسه */
  printLabels() {
    if (!this._links) return; const sel = ($('#qrLbl') || {}).value || '50x30', [w, h] = sel.split('x').map(Number), wide = w > h * 1.15;
    const qs = Math.min(h - 2, wide ? h - 2 : w - 2) - (wide ? 0 : 7);   // حجم الرمز بالمم
    const lab = l => `<div class="ql" style="width:${w}mm;height:${h}mm">${wide ? `<div class="qlq" style="width:${qs}mm;height:${qs}mm">${this.svg(this.url(l))}</div><div class="qlt"><div class="qlh">امسح للطلب</div><div class="qln" style="font-size:${Math.max(14, h * .55)}px">${esc(l.name)}</div></div>`
      : `<div class="qlq" style="width:${qs}mm;height:${qs}mm">${this.svg(this.url(l))}</div><div class="qln" style="font-size:${Math.max(11, h * .22)}px">طاولة ${esc(l.name)}</div>`}</div>`;
    const css = `<style>@page{size:${w}mm ${h}mm;margin:0}html,body{margin:0;padding:0}.page{padding:0!important;margin:0!important;width:auto!important}
      .ql{box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:1.5mm;padding:1mm;page-break-after:always;overflow:hidden;${wide ? '' : 'flex-direction:column;'}font-family:inherit;color:#000}
      .ql:last-child{page-break-after:auto}.qlq{flex:none}.qlt{text-align:center;line-height:1.1}.qlh{font-size:9px}.qln{font-weight:900;text-align:center;line-height:1}</style>`;
    Printer.print(css + this._links.links.map(lab).join(''), { paper: 210, dialogOnly: true });
    toast('اختر طابعة الباركود في نافذة الطباعة، واجعل مقاس الورق ' + w + '×' + h + ' مم وبلا هوامش', 'info');
  },

  /* ---------- الجرس والقائمة ---------- */
  tick() {
    if (typeof DB === 'undefined' || !DB || !App.user) return;
    const p = this.pending(), n = p.length, bell = $('#qrBell'), badge = $('#qrBellN');
    if (bell) { bell.classList.toggle('hidden', !(S().qrOn || n)); bell.classList.toggle('qr-ring', n > 0); }
    if (badge) { badge.textContent = n; badge.classList.toggle('hidden', !n); }
    if (this.seen === null) { this.seen = new Set(p.map(x => x.id)); if (n) toast(`يوجد ${n} طلب/نداء من الزبائن بانتظارك`, 'info'); }
    else {
      const fresh = p.filter(x => !this.seen.has(x.id)); fresh.forEach(x => this.seen.add(x.id));
      if (fresh.length) { try { beep(1180, .12); setTimeout(() => beep(1480, .14), 160); } catch (e) { /* silent */ } fresh.forEach(x => toast(x.kind === 'call' ? `🔔 طاولة ${x.tableName}: ${x.what === 'bill' ? 'تطلب الحساب' : 'تنادي النادل'}` : `🛎 طلب جديد من طاولة ${x.tableName} (${x.items.reduce((a, i) => a + i.qty, 0)} قطعة)`, 'info')); }
    }
    if (S().qrAuto && this.isHost()) p.filter(x => x.kind !== 'call' && !this.busy.has(x.id)).forEach(x => { this.busy.add(x.id); try { this.accept(x.id, true); } catch (e) { console.error(e); } });
    if (this._modal && document.body.contains(this._modal)) this.paint(); else this._modal = null;
  },
  open() {
    if (this._modal && document.body.contains(this._modal)) return;
    this._modal = Modal.open('<div data-ql></div>', { title: 'طلبات الزبائن', icon: 'fa-qrcode', size: 'max-w-2xl', onClose: () => { this._modal = null; } });
    this.paint();
  },
  paint() {
    const box = this._modal && $('[data-ql]', this._modal); if (!box) return;
    const p = this.pending(), done = this.list().filter(x => x.status !== 'new').sort((a, b) => (b.at || 0) - (a.at || 0)).slice(0, 8);
    const ago = t => { const m = Math.max(0, Math.round((Date.now() - t) / 60000)); return m < 1 ? 'الآن' : 'قبل ' + m + ' د'; };
    const row = x => x.kind === 'call'
      ? `<div class="card p-3 flex items-center gap-3 border-amber-500/40"><span class="text-2xl">${x.what === 'bill' ? '🧾' : '🛎'}</span><div class="flex-1"><b>طاولة ${esc(x.tableName)}</b> ${x.what === 'bill' ? 'تطلب الحساب' : 'تنادي النادل'}<div class="text-[11px] text-slate-400">${ago(x.at)}</div></div><button class="btn-success py-1.5 px-4" onclick="QrOrder.accept('${x.id}')"><i class="fa-solid fa-check"></i> تم</button></div>`
      : `<div class="card p-3 border-emerald-500/40"><div class="flex items-center justify-between gap-2 mb-2"><div><b class="text-base">طاولة ${esc(x.tableName)}</b>${x.zone ? ` <span class="text-xs text-slate-400">${esc(x.zone)}</span>` : ''} <span class="text-[11px] text-slate-500">· طلب #${x.qno || ''} · ${ago(x.at)}</span></div><b class="num text-emerald-400">${money(x.total)}</b></div>
        <div class="text-sm space-y-0.5 mb-2">${x.items.map(i => `<div><b class="num">${i.qty}×</b> ${esc(i.name)}${i.note ? ` <span class="text-amber-300 text-xs">» ${esc(i.note)}</span>` : ''}</div>`).join('')}</div>
        ${x.note ? `<div class="text-xs text-amber-300 mb-2">ملاحظة: ${esc(x.note)}</div>` : ''}
        <div class="flex gap-2"><button class="btn-success flex-1 py-2" onclick="QrOrder.accept('${x.id}')"><i class="fa-solid fa-check"></i> قبول وإرسال للمطبخ</button><button class="btn-ghost py-2 text-rose-300" onclick="QrOrder.reject('${x.id}')"><i class="fa-solid fa-xmark"></i> رفض</button></div></div>`;
    const st = { accepted: ['قُبل', 'text-emerald-400'], rejected: ['رُفض', 'text-rose-400'], done: ['تم', 'text-slate-400'] };
    box.innerHTML = (p.length ? `<div class="space-y-3">${p.map(row).join('')}</div>${p.filter(x => x.kind !== 'call').length > 1 ? `<div class="mt-3"><button class="btn-primary w-full" onclick="QrOrder.acceptAll()"><i class="fa-solid fa-check-double"></i> قبول كل الطلبات (${p.filter(x => x.kind !== 'call').length})</button></div>` : ''}`
      : '<div class="text-center text-slate-500 py-8"><i class="fa-solid fa-qrcode text-4xl mb-3 block opacity-50"></i>لا توجد طلبات بانتظارك</div>')
      + (done.length ? `<div class="mt-5 text-xs text-slate-500 mb-1.5">آخر المعالجة</div>${done.map(x => { const s = st[x.status] || ['', '']; return `<div class="flex justify-between text-xs py-1 border-b border-slate-800"><span>${x.kind === 'call' ? (x.what === 'bill' ? '🧾 حساب' : '🛎 نداء') : '#' + (x.qno || '')} — طاولة ${esc(x.tableName)}${x.reason ? ` <span class="text-slate-500">(${esc(x.reason)})</span>` : ''}</span><span class="${s[1]}">${s[0]} · ${ago(x.at)}</span></div>`; }).join('')}` : '');
  },

  /* ---------- القبول والرفض ---------- */
  accept(id, auto) {
    const q = this.list().find(x => x.id === id); if (!q || q.status !== 'new') return false;
    const by = (App.user && App.user.name) || (auto ? 'تلقائي' : '');
    if (q.kind === 'call') { q.status = 'done'; q.by = by; q.doneAt = Date.now(); Store.save(); this.tick(); return true; }
    if (!DB.tables.some(t => t.id === q.tableId)) { q.status = 'rejected'; q.reason = 'الطاولة غير موجودة'; Store.save(); this.tick(); return false; }
    const lines = q.items.map(l => ({ l, p: DB.products.find(x => x.id === l.pid) }));
    const addTo = o => {
      const t = [];
      for (const { l, p } of lines) {
        const note = l.note || '';
        const ex = o.items.find(i => i.pid === l.pid && (i.note || '') === note && i.price === l.price && (i.sent || 0) >= i.qty);
        if (ex) { ex.qty += l.qty; ex.sent = ex.qty; } else o.items.push({ pid: l.pid, name: l.name, price: l.price, cost: p ? unitCost(p) : 0, qty: l.qty, note, sent: l.qty, kitchen: l.kitchen !== false });
        if (l.kitchen !== false) t.push({ name: l.name, qty: l.qty, note });
      }
      return t;
    };
    let o = DB.open.find(x => x.tableId === q.tableId && x.type === 'dine');
    if (!o) { o = { id: uid(), type: 'dine', tableId: q.tableId, items: [], discount: { type: 'pct', value: 0 }, customer: { name: '', phone: '', address: '' }, deliveryFee: S().deliveryFee || 0, note: '', createdAt: Date.now(), dailyNo: nextDailyNo(), userName: by }; DB.open.push(o); }
    const tItems = addTo(o);
    // الكاشير يحرّر هذه الطاولة الآن في شاشة البيع: نضيف الأصناف إلى نسخته أيضاً حتى لا تُمحى عند حفظه
    try { if (typeof POS !== 'undefined' && POS.cur && POS.cur.id === o.id) { addTo(POS.cur); if (App.view === 'pos' || App.view === 'tables') setTimeout(() => { try { POS.render(); } catch (e) { /* ignore */ } }, 0); } } catch (e) { /* ignore */ }
    if (tItems.length) {
      const t = { id: q.id, orderId: o.id, label: orderLabel(o), type: 'dine', dailyNo: o.dailyNo, items: tItems, note: q.note || '', at: Date.now(), done: false, user: by, src: 'qr' };
      DB.tickets.unshift(t); if (DB.tickets.length > 500) DB.tickets.length = 500;
      if (S().kitchenPrint !== false && Printer.kitchenList().length) { try { Printer.kitchen(t); } catch (e) { /* toast shown by printer */ } }
    } else q.noKitchen = true;
    q.status = 'accepted'; q.by = by; q.acceptedAt = Date.now(); Store.save();
    if (!auto) toast(`قُبل طلب طاولة ${q.tableName} وأُرسل للمطبخ`, 'success');
    this.tick(); return true;
  },
  acceptAll() { this.pending().filter(x => x.kind !== 'call').forEach(x => this.accept(x.id, true)); toast('قُبلت كل الطلبات', 'success'); },
  reject(id) {
    const q = this.list().find(x => x.id === id); if (!q || q.status !== 'new') return;
    const reasons = ['نفدت الكمية', 'المطبخ مشغول حالياً', 'أرسل طلبك للنادل من فضلك', 'الصنف غير متاح'];
    const w = Modal.open(`<p class="text-sm text-slate-300 mb-3">سبب الرفض (يظهر للزبون على هاتفه):</p><div class="flex flex-wrap gap-2 mb-3">${reasons.map(r => `<button class="btn-ghost text-xs" data-r="${esc(r)}">${esc(r)}</button>`).join('')}</div>
      <input class="inp" data-reason maxlength="120" placeholder="أو اكتب سبباً…"><div class="flex gap-2 justify-end mt-5"><button class="btn-ghost" data-close>إلغاء</button><button class="btn-danger" data-ok>رفض الطلب</button></div>`, { title: 'رفض طلب طاولة ' + q.tableName, icon: 'fa-xmark', size: 'max-w-md' });
    $$('[data-r]', w).forEach(b => b.onclick = () => { $('[data-reason]', w).value = b.dataset.r; });
    $('[data-ok]', w).onclick = () => { q.status = 'rejected'; q.reason = $('[data-reason]', w).value.trim() || 'تعذّر قبول الطلب'; q.by = (App.user && App.user.name) || ''; Store.save(); Modal.close(w); this.tick(); toast('تم رفض الطلب', 'info'); };
  }
};
setInterval(() => { try { QrOrder.tick(); } catch (e) { /* ignore */ } }, 1500);
