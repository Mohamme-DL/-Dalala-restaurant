#!/usr/bin/env python3
"""اختبار واجهة الكاشير لطلبات QR (متصفح حقيقي، بلا خادم): الجرس، القبول، التذكرة، الرفض، النداء، الإعدادات، الصنف."""
import os, sys, time
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ok = fail = 0
def check(n, c, x=''):
    global ok, fail
    if c: ok += 1; print('PASS', n)
    else: fail += 1; print('FAIL', n, x)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1280, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.add_init_script('window.dalalaDesktop={licensed:true}')
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto('file://' + ROOT + '/index.html', wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
    # تسجيل الدخول بالـ PIN إن ظهرت الشاشة
    try:
        pg.evaluate("()=>{const u=Store.data.users[0]; App.login(u)}")
    except Exception as e: print('login-eval', e)
    pg.wait_for_timeout(500)
    pg.evaluate('()=>Modal.closeAll()'); print('user', pg.evaluate("()=>App.user&&App.user.name"))
    check('الوحدات محمّلة', pg.evaluate("()=>typeof QrOrder==='object'&&typeof qrcode==='function'&&Array.isArray(DB.qrOrders)"))
    tid = pg.evaluate("()=>DB.tables[0].id"); prod = pg.evaluate("()=>DB.products.filter(x=>x.kitchen!==false)[0]")
    mk = f"""()=>{{DB.qrOrders.push({{id:'qT1',kind:'order',tableId:'{tid}',tableName:'1',zone:'',items:[{{pid:'{prod['id']}',name:'{prod['name']}',price:{prod['price']},qty:2,note:'بدون سكر',kitchen:true}}],note:'عجلة',total:{prod['price']*2},at:Date.now(),status:'new',qno:1}});QrOrder.tick();}}"""
    pg.evaluate("()=>{S().qrOn=true;QrOrder.seen=new Set()}")
    pg.evaluate(mk); pg.wait_for_timeout(300)
    check('الجرس يظهر بعدد 1', pg.evaluate("()=>!document.querySelector('#qrBell').classList.contains('hidden')&&document.querySelector('#qrBellN').textContent==='1'"))
    pg.click('#qrBell'); pg.wait_for_timeout(300)
    check('نافذة الطلبات تعرض الصنف والملاحظة', 'بدون سكر' in pg.inner_text('[data-ql]') and 'طاولة 1' in pg.inner_text('[data-ql]'))
    pg.screenshot(path='/tmp/qrshots/cashier_modal.png')
    pg.evaluate("()=>QrOrder.accept('qT1')"); pg.wait_for_timeout(200)
    r = pg.evaluate(f"()=>{{const o=DB.open.find(x=>x.tableId==='{tid}'&&x.type==='dine');const q=DB.qrOrders[0];const t=DB.tickets.find(x=>x.id==='qT1');return {{q:q.status,items:o&&o.items.map(i=>[i.qty,i.sent,i.note]),t:!!t,tsrc:t&&t.src,tl:t&&t.items.length,dn:o&&o.dailyNo}}}}")
    check('القبول: حالة accepted', r['q'] == 'accepted', r)
    check('طلب الطاولة المفتوح أُنشئ بالكمية والملاحظة وsent', r['items'] == [[2, 2, 'بدون سكر']], r)
    check('تذكرة المطبخ أُنشئت', r['t'] and r['tsrc'] == 'qr' and r['tl'] == 1, r)
    # طلب ثانٍ بنفس الصنف يُدمج
    pg.evaluate(mk.replace('qT1', 'qT2').replace('qno:1', 'qno:2')); pg.evaluate("()=>QrOrder.accept('qT2')")
    r = pg.evaluate(f"()=>DB.open.filter(x=>x.tableId==='{tid}').map(o=>o.items.map(i=>i.qty))")
    check('الطلب الثاني يُدمج في نفس الطلب (4)', r == [[4]], r)
    # قبول مرتين لا يكرر
    pg.evaluate("()=>QrOrder.accept('qT2')")
    check('قبول مكرر لا يغيّر', pg.evaluate(f"()=>DB.open.find(x=>x.tableId==='{tid}').items[0].qty") == 4)
    # رفض
    pg.evaluate(mk.replace('qT1', 'qT3')); pg.evaluate("()=>QrOrder.tick()"); pg.evaluate("()=>QrOrder.reject('qT3')"); pg.wait_for_timeout(200)
    pg.click('[data-r]'); pg.click('[data-ok]'); pg.wait_for_timeout(200)
    q = pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='qT3')")
    check('الرفض بسبب', q['status'] == 'rejected' and q['reason'] == 'نفدت الكمية', q)
    # نداء
    pg.evaluate(f"()=>{{DB.qrOrders.push({{id:'qC1',kind:'call',what:'bill',tableId:'{tid}',tableName:'1',at:Date.now(),status:'new'}});QrOrder.tick()}}")
    check('النداء يُحسب في الجرس', pg.inner_text('#qrBellN') == '1')
    pg.evaluate("()=>QrOrder.accept('qC1')"); check('النداء ينتهي done', pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='qC1').status") == 'done')
    # قبول تلقائي (لا يعمل خارج host)
    pg.evaluate("()=>{S().qrAuto=true}"); pg.evaluate(mk.replace('qT1', 'qT4')); pg.evaluate("()=>QrOrder.tick()")
    check('qrAuto بلا host لا يقبل', pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='qT4').status") == 'new')
    pg.evaluate("()=>{S().qrAuto=false}")
    # طاولة غير موجودة
    pg.evaluate(mk.replace('qT1', 'qT5').replace(tid, 'zzz')); pg.evaluate("()=>QrOrder.accept('qT5')")
    check('طاولة غير موجودة → رفض', pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='qT5').status") == 'rejected')
    pg.keyboard.press('Escape')
    # لوحة الإعدادات
    pg.evaluate("()=>{App.go('settings');}"); pg.wait_for_timeout(400); pg.evaluate("()=>Cfg.tab('qr')"); pg.wait_for_timeout(300)
    check('لوحة QR تظهر مع تنبيه عدم وجود host', 'الجهاز الرئيسي' in pg.inner_text('[data-setpane=qr]'))
    pg.screenshot(path='/tmp/qrshots/cashier_settings.png')
    # QR SVG وطباعة البطاقات (مع روابط وهمية)
    svg = pg.evaluate("()=>QrOrder.svg('http://192.168.1.10:47630/m/?t=abc.123')")
    check('SVG QR صالح', svg.startswith('<svg') and 'M' in svg and len(svg) > 800)
    pg.evaluate("()=>{window.__p=null;Printer.print=(h,o)=>{window.__p=h};QrOrder._links={port:47630,hosts:['192.168.1.10'],links:DB.tables.slice(0,7).map(t=>({id:t.id,name:t.name,zone:t.zone,token:t.id+'.aaaaaaaaaa'}))};QrOrder.print()}")
    h = pg.evaluate("()=>window.__p"); check('طباعة 7 طاولات = صفحتان و7 بطاقات', h.count('class="qg"') == 2 and h.count('class="qc"') == 7, (h.count('class="qg"'), h.count('class="qc"')))
    pg.evaluate("()=>{window.__p=null;Printer.print=(h,o)=>{window.__p=h;window.__o=o};QrOrder.fill=()=>{};document.body.insertAdjacentHTML('beforeend','<select id=qrLbl><option value=40x30>x</option></select>');QrOrder.printLabels()}")
    h = pg.evaluate("()=>window.__p"); check('ملصقات 40×30: 7 ملصقات و@page بمقاسها', h.count('<div class="ql" style="width:40mm;height:30mm">') == 7 and '@page{size:40mm 30mm' in h and pg.evaluate("()=>window.__o.dialogOnly"), h[:300] if h else h)
    # محرر الصنف
    pg.evaluate("()=>{App.go('products')}"); pg.wait_for_timeout(300)
    pid = prod['id']; pg.evaluate(f"()=>Prod.edit('{pid}')"); pg.wait_for_timeout(200)
    pg.fill('[data-desc]', 'وصف تجريبي'); pg.evaluate("()=>{document.querySelector('[data-qrhide]').checked=true}")
    pg.evaluate("()=>{const b=[...document.querySelectorAll('.modal-box button')].find(x=>/حفظ/.test(x.textContent)&&!/إلغاء/.test(x.textContent));b&&b.click()}"); pg.wait_for_timeout(300)
    pr = pg.evaluate(f"()=>{{const p=DB.products.find(x=>x.id==='{pid}');return [p.desc,p.qrHide]}}")
    check('وصف الصنف وإخفاؤه يُحفظان', pr == ['وصف تجريبي', True], pr)
    check('لا أخطاء JS', not errs, errs)
    b.close()
print(f'{ok} pass, {fail} fail'); sys.exit(1 if fail else 0)
