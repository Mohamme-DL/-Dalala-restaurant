#!/usr/bin/env python3
"""نافذة طلب الزبون الفورية (متتابعة) + خيارات طابعات المطبخ وتعلّم قسم كل صنف + مستخدم المطبخ + إشعار «الطلب جاهز»."""
import os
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
    pg.evaluate("()=>{window.__prints=[];window.dalalaPrint={print:function(h,o){window.__prints.push({h:h,dev:o&&o.deviceName});return Promise.resolve({ok:true})},printers:function(){return Promise.resolve(['P1','P2'])}}}")
    pg.evaluate("()=>App.login(Store.data.users[0])"); pg.wait_for_timeout(500); pg.evaluate('()=>Modal.closeAll()')
    tid = pg.evaluate("()=>DB.tables[0].id"); tid2 = pg.evaluate("()=>DB.tables[1].id")
    P = pg.evaluate("()=>DB.products.filter(x=>x.kitchen!==false).slice(0,3)")
    def order(i, tbl, name, items, at):
        its = ','.join("{pid:'%s',name:'%s',price:%s,qty:%d,note:'',kitchen:true}" % (P[k]['id'], P[k]['name'], P[k]['price'], q) for k, q in items)
        return "()=>{DB.qrOrders.push({id:'%s',kind:'order',tableId:'%s',tableName:'%s',zone:'',items:[%s],note:'',total:10,at:%d,status:'new'})}" % (i, tbl, name, its, at)
    pg.evaluate("()=>{S().qrOn=true;S().kitchenPrint=true}")
    # ---- 1) الخيار مغلق: لا نافذة تلقائية
    pg.evaluate("()=>{S().qrPopup=false;QrOrder.seen=new Set()}")
    pg.evaluate(order('a1', tid, '1', [(0, 2), (1, 1)], 1000)); pg.wait_for_timeout(1900)
    check('الخيار مغلق: لا نافذة', pg.evaluate("()=>!QrOrder._pop")); 
    # ---- 2) تفعيل الخيار: تظهر النافذة بالأصناف
    pg.evaluate("()=>{S().qrPopup=true}"); pg.wait_for_timeout(1900)
    t = pg.inner_text('.modal-box') if pg.locator('.modal-box').count() else ''
    check('النافذة تظهر باسم الطاولة والأصناف', 'طاولة 1' in t and P[0]['name'] in t and P[1]['name'] in t, t[:200])
    check('زرا إرسال للمطبخ ورفض', pg.locator('[data-send]').count() == 1 and pg.locator('[data-rej]').count() == 1)
    # ---- 3) تتابع: طلب ثانٍ من طاولة أخرى لا يظهر حتى ينتهي الأول
    pg.evaluate(order('a2', tid2, '2', [(2, 1)], 2000)); pg.wait_for_timeout(1900)
    check('الأول ما زال ظاهراً والثاني ينتظر', pg.evaluate("()=>QrOrder._popId")=='a1' and 'طاولة 1' in pg.inner_text('.modal-box') and 'بانتظارك 2' in pg.inner_text('.modal-box'))
    pg.screenshot(path='/tmp/qrpop1.png')
    # ---- 4) طابعتان للمطبخ: إرسال للمطبخ يعرض خيارات الطابعات مع تعلّم القسم
    pg.evaluate("()=>{const s=S();s.kitchenPrinter='P1';s.kitchenLabel1='المشويات';s.kitchenPrinter2='P2';s.kitchenLabel2='المشروبات'}")
    pg.click('[data-send]'); pg.wait_for_timeout(700)
    check('بعد الإرسال تظهر خيارات الطابعات', pg.locator('.kp').count() == 2, pg.locator('.kp').count())
    check('لا تظهر نافذة الطلب الثاني قبل إنهاء الطباعة', pg.evaluate("()=>!QrOrder._pop")); pg.wait_for_timeout(1800)
    check('ولا بعد تأخر المؤقت (ما زالت نافذة الطابعات مفتوحة)', pg.evaluate("()=>!QrOrder._pop&&QrOrder._pickOpen"))
    pg.screenshot(path='/tmp/qrpop2.png')
    # اختيار: الصنف 0 → الطابعة 1 ، الصنف 1 → الطابعة 2
    pg.locator('[data-ci="0"][data-ck="1"]').click(); pg.locator('[data-ci="1"][data-ck="2"]').click(); pg.click('[data-go]'); pg.wait_for_timeout(600)
    memo = pg.evaluate("()=>S().prnMemo")
    check('تعلّمت المنظومة قسم كل صنف', memo.get(P[0]['id']) == 1 and memo.get(P[1]['id']) == 2, memo)
    check('طُبعت تذكرتان (واحدة لكل طابعة)', pg.evaluate("()=>window.__prints.length") == 2, pg.evaluate("()=>window.__prints.length"))
    q = pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='a1').status"); check('الطلب الأول قُبل', q == 'accepted', q)
    check('تذكرة في شاشة المطبخ', pg.evaluate("()=>!!DB.tickets.find(t=>t.id==='a1'&&!t.done)"))
    # ---- 5) بعد الانتهاء يظهر الطلب الثاني
    pg.wait_for_timeout(1900)
    check('ظهر الطلب الثاني بعد الأول', pg.evaluate("()=>QrOrder._popId")=='a2' and 'طاولة 2' in pg.inner_text('.modal-box'))
    # ---- 6) رفض الطلب الثاني
    pg.click('[data-rej]'); pg.wait_for_timeout(300); pg.click('[data-r]'); pg.click('[data-ok]'); pg.wait_for_timeout(300)
    q = pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='a2')"); check('الرفض بسبب', q['status'] == 'rejected' and q['reason'], q)
    # ---- 7) طلب ثالث بصنف متعلَّم: يأتي موزّعاً مسبقاً
    pg.evaluate(order('a3', tid, '1', [(0, 1), (1, 3)], 3000)); pg.wait_for_timeout(1900)
    check('الوسم بالقسم المحفوظ ظاهر في النافذة', 'المشويات' in pg.inner_text('.modal-box') and 'المشروبات' in pg.inner_text('.modal-box'))
    pg.evaluate("()=>{window.__prints=[]}"); pg.click('[data-send]'); pg.wait_for_timeout(700)
    pre = pg.evaluate("()=>[...document.querySelectorAll('.kc')].map(b=>b.style.background?1:0)")
    check('الأصناف موزّعة مسبقاً حسب الذاكرة (صنف→طابعة1، صنف→طابعة2)', pre == [1, 0, 0, 1], pre)
    pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    check('طباعة بضغطة واحدة على الأقسام المحفوظة', pg.evaluate("()=>window.__prints.length") == 2)
    # ---- 8) إغلاق النافذة بدون قرار: يبقى بالجرس ولا تعود تلقائياً
    pg.evaluate(order('a4', tid2, '2', [(2, 1)], 4000)); pg.wait_for_timeout(1900)
    pg.locator('.modal-box [data-close]').first.click(); pg.wait_for_timeout(2000)
    check('أُغلقت بدون قرار: الطلب new ولا تعود', pg.evaluate("()=>DB.qrOrders.find(x=>x.id==='a4').status")=='new' and pg.evaluate("()=>!QrOrder._pop"))
    pg.evaluate("()=>{QrOrder.accept('a4')}")
    # ---- 9) طابعة واحدة: يُطبع مباشرة بلا خيارات
    pg.evaluate("()=>{const s=S();s.kitchenPrinter2='';window.__prints=[]}")
    pg.evaluate(order('a5', tid, '1', [(0, 1)], 5000)); pg.wait_for_timeout(1900); pg.click('[data-send]'); pg.wait_for_timeout(700)
    check('طابعة واحدة: بلا نافذة خيارات وطُبعت', pg.locator('.kp').count() == 0 and pg.evaluate("()=>window.__prints.length") >= 1 and pg.evaluate("()=>!QrOrder._pickOpen"))
    # ---- 10) إشعار «الطلب جاهز»
    pg.evaluate("()=>{S().readyAlert=true}"); pg.wait_for_timeout(1700)
    pg.evaluate("()=>{const t=DB.tickets.find(x=>x.id==='a1');Kitchen.done(t.id)}"); pg.wait_for_timeout(1900)
    txt = pg.inner_text('#readyBox') if pg.locator('#readyBox').count() else ''
    check('إشعار جاهز بالطاولة', 'الطلب جاهز' in txt, txt)
    pg.screenshot(path='/tmp/qrready.png')
    pg.click('[data-ack]'); pg.wait_for_timeout(300)
    check('تم الاستلام يخفي الإشعار', pg.inner_text('#readyBox').strip() == '' and pg.evaluate("()=>DB.tickets.find(x=>x.id==='a1').ack===true"))
    pg.evaluate("()=>{S().readyAlert=false;const t=DB.tickets.find(x=>x.id==='a4');Kitchen.done(t.id)}"); pg.wait_for_timeout(1800)
    check('إيقاف الإشعار: لا يظهر', pg.inner_text('#readyBox').strip() == '')
    # ---- 11) مستخدم المطبخ
    pg.evaluate("()=>{DB.users.push({id:'uk',name:'مطبخ',pin:'5555',role:'kitchen',active:true});Store.save();App.lock&&0}")
    pg.evaluate("()=>{App.user=null;document.querySelector('#app').classList.add('hidden');document.querySelector('#loginScreen').classList.remove('hidden')}")
    pg.evaluate("()=>App.login(DB.users.find(u=>u.id==='uk'))"); pg.wait_for_timeout(700)
    check('مستخدم المطبخ يفتح شاشة المطبخ', pg.evaluate("()=>App.view")=='kitchen')
    navs = pg.evaluate("()=>[...document.querySelectorAll('#sidebar .nav-btn')].map(b=>b.textContent.trim())")
    check('القائمة: المطبخ فقط بلا وردية', navs == ['المطبخ'], navs)
    check('أزرار البيع في الشريط العلوي مخفية', pg.evaluate("()=>document.querySelector('#hdrActions').classList.contains('hidden')"))
    pg.evaluate("()=>App.go('pos')"); pg.wait_for_timeout(200); check('لا يستطيع فتح البيع', pg.evaluate("()=>App.view")=='kitchen')
    check('لا نافذة طلبات الزبائن عنده', pg.evaluate("()=>!QrOrder._pop"))
    check('لا نافذة وردية', pg.locator('.modal-box').count() == 0)
    # طلب جديد يصل للمطبخ → يُحدَّث تلقائياً مع صوت
    pg.evaluate("()=>{DB.tickets.unshift({id:'k9',orderId:'x',label:'طاولة 9',type:'dine',items:[{name:'شاورما',qty:2,note:''}],note:'',at:Date.now(),done:false,src:'qr'})}"); pg.wait_for_timeout(1900)
    check('الطلب الجديد يظهر تلقائياً في شاشة المطبخ', 'طاولة 9' in pg.inner_text('#viewRoot') if pg.locator('#viewRoot').count() else 'طاولة 9' in pg.inner_text('body'))
    pg.screenshot(path='/tmp/qrkitchen.png')
    pg.click('button:has-text("جاهز")'); pg.wait_for_timeout(300)
    check('زر جاهز يسجل readyAt', pg.evaluate("()=>{const t=DB.tickets.find(x=>x.id==='k9');return t.done&&t.readyAt>0&&t.ack===false}"))
    check('المطبخ لا يرى إشعار الجاهز', pg.inner_text('#readyBox').strip() == '')
    # يعود المدير: يرى إشعار الجاهز
    pg.evaluate("()=>{S().readyAlert=true;App.user=null;App.login(DB.users[0])}"); pg.wait_for_timeout(1900)
    check('النادل/الكاشير يرى إشعار طاولة 9 جاهز', 'طاولة 9' in pg.inner_text('#readyBox'))
    check('بلا أخطاء JS', not errs, errs)
    if errs: print(errs[:3])
    b.close()
print(ok, 'pass', fail, 'fail')
