#!/usr/bin/env python3
"""اختبار تكاملي كامل: خادم حقيقي (QR_CMD) + شاشة الكاشير بوضع «جهاز رئيسي» + هاتف الزبون في متصفح ثانٍ."""
import os, sys, time, json, subprocess, tempfile, urllib.request
from playwright.sync_api import sync_playwright
PORT = int(os.environ.get('E2E_PORT', 47661)); KEY = 'E2E-KEY1'; BASE = f'http://127.0.0.1:{PORT}'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ok = fail = 0
def check(n, c, x=''):
    global ok, fail
    if c: ok += 1; print('PASS', n)
    else: fail += 1; print('FAIL', n, x)
def api(path, key=True):
    return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'x-dalala-key': KEY} if key else {}), timeout=10).read())
tmp = tempfile.mkdtemp()
srv = subprocess.Popen((os.environ.get('QR_CMD') or 'mono /tmp/rcore/QrRun.exe').split() + [str(PORT), KEY, tmp, os.path.join(ROOT, 'qr'), '100', '50'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
try:
    for _ in range(60):
        try: api('/api/ping', False); break
        except Exception: time.sleep(.3)
    with sync_playwright() as p:
        b = p.chromium.launch()
        cash = b.new_context(viewport={'width': 1280, 'height': 800}); cp = cash.new_page(); errs = []
        cp.on('pageerror', lambda e: errs.append(str(e)))
        cp.add_init_script("window.dalalaDesktop={licensed:true};window.dalalaNet={config:{mode:'host',key:'%s',port:%d,url:'%s',name:'T'},info:async()=>null,test:async()=>({ok:true})};" % (KEY, PORT, BASE))
        cp.route('**/*', lambda r: r.continue_() if (r.request.url.startswith('file:') or r.request.url.startswith(BASE)) else r.abort())
        cp.goto('file://' + ROOT + '/index.html', wait_until='domcontentloaded'); cp.wait_for_timeout(2500)
        cp.evaluate("()=>{ const u=Store.data.users[0]; App.login(u); Modal.closeAll(); }"); cp.wait_for_timeout(800)
        check('الكاشير متصل بالخادم (host)', cp.evaluate("()=>NETSTATE.on&&NETSTATE.online"), cp.evaluate("()=>JSON.stringify(NETSTATE)"))
        check('بيانات الكاشير وصلت الخادم (طاولات)', len(api('/api/snapshot')['data'].get('tables', [])) > 0)
        links = api('/api/qrlinks'); check('qrlinks: روابط + عناوين', links['ok'] and len(links['links']) > 0 and 'hosts' in links, links.get('error'))
        L = links['links'][0]; tok = L['token']
        # تفعيل QR وتحديد وصف/إخفاء من الكاشير
        urllib.request.urlopen(urllib.request.Request(BASE + '/api/apply', data=json.dumps({'ops': [{'obj': 'settings', 'unset': ['qrOn']}]}).encode(), headers={'x-dalala-key': KEY, 'content-type': 'application/json'}), timeout=10).read()
        snap0 = api('/api/snapshot')['data']['settings']
        m0 = api('/m/api/menu?t=' + tok, False)
        check('qrOn لم يصل الخادم بعد ← المنيو مفعّل افتراضياً (هذا ما حدث في جهازك)', 'qrOn' not in snap0 and m0['enabled'] is True, (snap0.get('qrOn'), m0.get('enabled')))
        cp.evaluate("()=>{S().qrOn=true;Store.save()}"); cp.wait_for_timeout(600)
        prods = cp.evaluate("()=>DB.products.map(p=>({id:p.id,name:p.name,price:p.price,kitchen:p.kitchen}))")
        hid = prods[-1]['id']; cp.evaluate(f"()=>{{const p=DB.products.find(x=>x.id==='{hid}');p.qrHide=true;p.desc='وصف من الكاشير';Store.save()}}"); cp.wait_for_timeout(600)
        m = api('/m/api/menu?t=' + tok, False)
        check('المنيو للزبون يعكس إعدادات الكاشير (مفعّل، إخفاء الصنف)', m['enabled'] and all(i['id'] != hid for i in m['items']) and len(m['items']) == len(prods) - 1, (m['enabled'], len(m['items']), len(prods)))
        # شاشة الإعدادات في الكاشير تقرأ الروابط من الخادم (طلب عبر الأصل المختلف: يحتاج CORS) وتعرض الرمز
        cp.evaluate("()=>{App.go('settings');}"); cp.wait_for_timeout(500); cp.evaluate("()=>Cfg.tab('qr')"); cp.wait_for_timeout(2500)
        check('الإعدادات: روابط الطاولات تُقرأ من الخادم (CORS)', cp.evaluate("()=>!!document.querySelector('#qrTbl')&&!!document.querySelector('#qrPrev svg')"), cp.inner_text('#qrLinks')[:120])
        check('الإعدادات: الرابط يحمل رمز الطاولة', '/m/?t=' in cp.inner_text('#qrUrl'))
        cp.screenshot(path='/tmp/qrshots/e2e_settings_links.png')
        # هاتف الزبون
        ph = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); pp = ph.new_page(); perr = []
        pp.on('pageerror', lambda e: perr.append(str(e)))
        pp.goto(f"{BASE}/m/?t={tok}"); pp.wait_for_selector('[data-add]', timeout=8000); pp.wait_for_timeout(500)
        check('صفحة الزبون تعرض أزرار إضافة', pp.locator('[data-add]').count() > 0)
        pp.locator('[data-add]').first.click(); pp.wait_for_timeout(300)
        pp.locator('#openCart').click(); pp.wait_for_selector('#sheet.on .ln'); pp.wait_for_timeout(300)
        pp.locator('#send').click(); pp.wait_for_selector('#done.on', timeout=8000); pp.wait_for_timeout(800)
        pend = [x for x in api('/api/snapshot')['data'].get('qrOrders', []) if x['status'] == 'new']
        check('الطلب وصل الخادم بحالة new', len(pend) == 1 and pend[0]['tableId'] == L['id'], pend)
        qid = pend[0]['id'] if pend else ''
        # الكاشير يستقبل عبر المزامنة
        cp.wait_for_timeout(2500)
        check('الجرس عند الكاشير يظهر 1 (عبر المزامنة الحية)', cp.evaluate("()=>document.querySelector('#qrBellN').textContent==='1'"), cp.evaluate("()=>[QrOrder.pending().length,document.querySelector('#qrBellN').textContent]"))
        cp.evaluate("()=>QrOrder.open()"); cp.wait_for_timeout(300)
        check('نافذة الكاشير تعرض الطلب', 'قبول' in cp.inner_text('[data-ql]'))
        cp.screenshot(path='/tmp/qrshots/e2e_cashier.png')
        cp.evaluate(f"()=>QrOrder.accept('{qid}')"); cp.wait_for_timeout(2500)
        snap = api('/api/snapshot')['data']
        o = [x for x in snap.get('open', []) if x.get('tableId') == L['id']]
        check('طلب الطاولة المفتوح وصل الخادم بالصنف', len(o) == 1 and o[0]['items'][0]['qty'] >= 1, o)
        check('تذكرة المطبخ وصلت الخادم', any(t['id'] == qid and t.get('src') == 'qr' for t in snap.get('tickets', [])))
        check('حالة الطلب accepted على الخادم', any(x['id'] == qid and x['status'] == 'accepted' for x in snap['qrOrders']))
        st = api(f'/m/api/status?t={tok}&id={qid}', False); check('الزبون يرى «قُبل»', st['status'] == 'accepted' and not st['ready'], st)
        # المطبخ يُنهي التذكرة
        cp.evaluate(f"()=>{{const t=DB.tickets.find(x=>x.id==='{qid}');t.done=true;Store.save()}}"); cp.wait_for_timeout(2000)
        st = api(f'/m/api/status?t={tok}&id={qid}', False); check('الزبون يرى «جاهز» بعد إنهاء المطبخ', st['ready'] is True, st)
        pp.wait_for_timeout(5000); pp.screenshot(path='/tmp/qrshots/e2e_phone.png')
        check('واجهة الزبون تعرض الحالة (قُبل/جاهز)', pp.evaluate("()=>/جاهز|قُبل|يُحضَّر/.test(document.body.innerText)"))
        # رفض طلب ثانٍ
        pp.wait_for_timeout(500)
        import urllib.parse
        def post(path, body):
            return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={'content-type': 'application/json'}), timeout=10).read())
        r = post('/m/api/order', {'t': tok, 'items': [{'id': prods[0]['id'], 'qty': 1, 'price': 0.001}]}); check('طلب ثانٍ (والسعر المزيّف يُهمَل)', r['ok'] and r['total'] == prods[0]['price'], r)
        cp.wait_for_timeout(2500); cp.evaluate(f"()=>{{const q=DB.qrOrders.find(x=>x.id==='{r['id']}');q.status='rejected';q.reason='نفدت الكمية';Store.save()}}"); cp.wait_for_timeout(1500)
        st = api(f"/m/api/status?t={tok}&id={r['id']}", False); check('الرفض يصل الزبون مع السبب', st['status'] == 'rejected' and st['reason'] == 'نفدت الكمية', st)
        # نداء
        r = post('/m/api/call', {'t': tok, 'what': 'bill'}); cp.wait_for_timeout(2500)
        check('نداء طلب الحساب يظهر عند الكاشير', cp.evaluate("()=>QrOrder.pending().some(x=>x.kind==='call'&&x.what==='bill')"))
        check('لا أخطاء JS (كاشير/زبون)', not errs and not perr, (errs, perr))
        b.close()
finally:
    srv.terminate()
print(f'{ok} pass, {fail} fail'); sys.exit(1 if fail else 0)
