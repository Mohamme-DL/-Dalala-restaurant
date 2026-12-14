#!/usr/bin/env python3
"""تكاملي حقيقي: هاتف الزبون → الخادم → نافذة الكاشير الفورية → تذكرة المطبخ → جهاز مطبخ ثانٍ (عميل بمستخدم «مطبخ») → «جاهز» → إشعار عند الكاشير."""
import os, sys, time, json, subprocess, tempfile, urllib.request
from playwright.sync_api import sync_playwright
PORT = int(os.environ.get('E2E_PORT', 47671)); KEY = 'E2E-KEY2'; BASE = f'http://127.0.0.1:{PORT}'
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
def init(mode, name):
    return "window.dalalaDesktop={licensed:true};window.dalalaNet={config:{mode:'%s',key:'%s',port:%d,url:'%s',name:'%s'},info:async()=>null,test:async()=>({ok:true})};" % (mode, KEY, PORT, BASE, name)
try:
    for _ in range(60):
        try: api('/api/ping', False); break
        except Exception: time.sleep(.3)
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        def dev(mode, name):
            c = b.new_context(viewport={'width': 1280, 'height': 800}); pg = c.new_page()
            pg.on('pageerror', lambda e: errs.append(name + ': ' + str(e))); pg.on('dialog', lambda d: d.accept())
            pg.add_init_script(init(mode, name))
            pg.route('**/*', lambda r: r.continue_() if (r.request.url.startswith('file:') or r.request.url.startswith(BASE)) else r.abort())
            pg.goto('file://' + ROOT + '/index.html', wait_until='domcontentloaded'); pg.wait_for_timeout(2500); return pg
        cp = dev('host', 'cashier')
        cp.evaluate("()=>{App.login(Store.data.users[0]);Modal.closeAll()}"); cp.wait_for_timeout(800)
        cp.evaluate("()=>{S().qrOn=true;S().qrPopup=true;S().readyAlert=true;DB.users.push({id:'ukit',name:'المطبخ',pin:'4321',role:'kitchen',active:true});Store.save()}"); cp.wait_for_timeout(1500)
        check('المستخدم «مطبخ» وصل الخادم', any(u.get('role') == 'kitchen' for u in api('/api/snapshot')['data']['users']))
        # جهاز المطبخ (عميل ثانٍ)
        kp = dev('client', 'kitchen-device'); kp.wait_for_timeout(1500)
        check('جهاز المطبخ يرى المستخدم «مطبخ» بعد المزامنة', kp.evaluate("()=>!!DB.users.find(u=>u.role==='kitchen')"))
        kp.evaluate("()=>{App.login(DB.users.find(u=>u.role==='kitchen'));Modal.closeAll()}"); kp.wait_for_timeout(800)
        check('جهاز المطبخ يفتح شاشة المطبخ فقط', kp.evaluate("()=>App.view")=='kitchen' and kp.evaluate("()=>[...document.querySelectorAll('#sidebar .nav-btn')].length")==1)
        # هاتف الزبون
        L = api('/api/qrlinks')['links'][0]; tok = L['token']
        ph = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); pp = ph.new_page()
        pp.goto(f"{BASE}/m/?t={tok}"); pp.wait_for_selector('[data-add]', timeout=8000); pp.wait_for_timeout(400)
        pp.locator('[data-add]').nth(0).click(); pp.locator('[data-add]').nth(1).click(); pp.wait_for_timeout(200)
        pp.locator('#openCart').click(); pp.wait_for_selector('#sheet.on .ln'); pp.locator('#send').click(); pp.wait_for_selector('#done.on', timeout=8000)
        # النافذة الفورية عند الكاشير (عبر المزامنة الحية)
        cp.wait_for_selector('[data-send]', timeout=12000)
        t = cp.inner_text('.modal-box')
        check('نافذة فورية عند الكاشير بطاولة وأصناف الزبون', ('طاولة ' + L['name']) in t and 'x' not in '' and len(cp.locator('.modal-box .num').all()) >= 2, t[:160])
        check('جهاز المطبخ لا تظهر عنده نافذة الطلب', kp.evaluate("()=>!QrOrder._pop"))
        cp.screenshot(path='/tmp/qrshots/e2e_popup.png')
        # طلب ثانٍ من نفس الجوال يجب أن ينتظر (متتابع)
        pp.goto(f"{BASE}/m/?t={tok}"); pp.wait_for_selector('[data-add]', timeout=8000); pp.wait_for_timeout(6500)
        pp.locator('[data-add]').nth(2).click(); pp.locator('#openCart').click(); pp.wait_for_selector('#sheet.on .ln'); pp.locator('#send').click(); pp.wait_for_selector('#done.on', timeout=8000)
        cp.wait_for_timeout(3000)
        ids = cp.evaluate("()=>QrOrder.pending().map(x=>x.id)")
        check('طلبان بانتظار الكاشير والنافذة للأول فقط', len(ids) == 2 and cp.evaluate("()=>QrOrder._popId") == ids[0], ids)
        cp.click('[data-send]'); cp.wait_for_timeout(2500)
        snap = api('/api/snapshot')['data']
        check('بعد «إرسال للمطبخ»: الطلب accepted على الخادم', any(x['id'] == ids[0] and x['status'] == 'accepted' for x in snap['qrOrders']))
        check('تذكرة المطبخ على الخادم', any(t['id'] == ids[0] and not t.get('done') for t in snap['tickets']))
        # الطلب الثاني يظهر بعد الأول
        cp.wait_for_selector('[data-send]', timeout=8000)
        check('ظهر الطلب الثاني بعد الانتهاء من الأول', cp.evaluate("()=>QrOrder._popId") == ids[1])
        cp.click('[data-rej]'); cp.wait_for_timeout(300); cp.click('[data-r]'); cp.click('[data-ok]'); cp.wait_for_timeout(2500)
        st = api(f'/m/api/status?t={tok}&id={ids[1]}', False)
        check('الزبون يرى الرفض بسببه على هاتفه', st['status'] == 'rejected' and st.get('reason'), st)
        # جهاز المطبخ يستقبل التذكرة تلقائياً ويضغط جاهز
        kp.wait_for_timeout(2500)
        check('التذكرة ظهرت في شاشة المطبخ تلقائياً', kp.evaluate(f"()=>!!DB.tickets.find(t=>t.id==='{ids[0]}')") and 'طاولة' in kp.inner_text('body'))
        kp.screenshot(path='/tmp/qrshots/e2e_kitchen_dev.png')
        kp.locator('button:has-text("جاهز")').first.click(); kp.wait_for_timeout(2500)
        check('«جاهز» وصل الخادم مع readyAt', any(t['id'] == ids[0] and t.get('done') and t.get('readyAt') for t in api('/api/snapshot')['data']['tickets']))
        cp.wait_for_timeout(2500)
        txt = cp.inner_text('#readyBox')
        check('إشعار «الطلب جاهز» ظهر عند الكاشير عبر المزامنة', 'الطلب جاهز' in txt and ('طاولة ' + L['name']) in txt, txt)
        cp.screenshot(path='/tmp/qrshots/e2e_ready.png')
        st = api(f'/m/api/status?t={tok}&id={ids[0]}', False); check('الزبون أيضاً يرى «جاهز»', st['ready'] is True, st)
        cp.click('[data-ack]'); cp.wait_for_timeout(2500)
        check('«تم الاستلام» وصل الخادم', any(t['id'] == ids[0] and t.get('ack') for t in api('/api/snapshot')['data']['tickets']))
        check('الإشعار اختفى عند الكاشير', cp.inner_text('#readyBox').strip() == '')
        check('بلا أخطاء JS في أي جهاز', not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
print(ok, 'pass,', fail, 'fail')
