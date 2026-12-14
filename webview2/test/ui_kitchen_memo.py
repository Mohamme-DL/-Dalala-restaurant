#!/usr/bin/env python3
"""شاشة البيع ← «حفظ/مطبخ»: تتعلّم المنظومة طابعة كل صنف وتوزّع تلقائياً في المرات التالية."""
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
    pg.evaluate("()=>{window.__prints=[];window.dalalaPrint={print:function(h,o){window.__prints.push({dev:o&&o.deviceName,h:h});return Promise.resolve({ok:true})},printers:function(){return Promise.resolve(['P1','P2'])}}}")
    pg.evaluate("()=>App.login(Store.data.users[0])"); pg.wait_for_timeout(500); pg.evaluate('()=>Modal.closeAll()')
    pg.evaluate("()=>{const s=S();s.requireShift=false;s.kitchenPrint=true;s.kitchenAsk=true;s.kitchenPrinter='P1';s.kitchenLabel1='المشويات';s.kitchenPrinter2='P2';s.kitchenLabel2='المشروبات';s.prnMemo={};delete s.kitchenAuto}")
    P = pg.evaluate("()=>DB.products.filter(x=>x.kitchen!==false).slice(0,3).map(p=>({id:p.id,name:p.name,price:p.price}))")
    tid = pg.evaluate("()=>DB.tables[0].id"); tid2 = pg.evaluate("()=>DB.tables[1].id")
    def hold(tbl, idxs):
        its = ','.join("{pid:'%s',name:'%s',price:%s,cost:0,qty:1,sent:0,note:'',kitchen:true}" % (P[i]['id'], P[i]['name'], P[i]['price']) for i in idxs)
        pg.evaluate("()=>{POS.cur=POS.blank('dine');POS.cur.tableId='%s';POS.cur.items.push(%s);POS.hold(true)}" % (tbl, its)); pg.wait_for_timeout(700)
    # 1) أول مرة: الأصناف مجهولة ← تظهر النافذة
    hold(tid, [0, 1])
    check('أول مرة: تظهر نافذة اختيار الطابعة', pg.locator('.kp').count() == 2, pg.locator('.kp').count())
    pg.locator('[data-ci="0"][data-ck="1"]').click(); pg.locator('[data-ci="1"][data-ck="2"]').click(); pg.click('[data-go]'); pg.wait_for_timeout(500)
    memo = pg.evaluate("()=>S().prnMemo")
    check('تعلّمت: صنف→طابعة1 وصنف→طابعة2', memo.get(P[0]['id']) == 1 and memo.get(P[1]['id']) == 2, memo)
    check('طُبعتا على الجهازين المختارين', sorted(x['dev'] for x in pg.evaluate("()=>window.__prints")) == ['P1', 'P2'], pg.evaluate("()=>window.__prints.map(x=>x.dev)"))
    # 2) نفس الأصناف على طاولة أخرى ← بلا نافذة وتوزيع تلقائي صحيح
    pg.evaluate("()=>{window.__prints=[]}"); hold(tid2, [1, 0])
    check('ثاني مرة: لا نافذة', pg.locator('.kp').count() == 0 and pg.locator('.modal-box').count() == 0)
    pr = pg.evaluate("()=>window.__prints.map(x=>({d:x.dev,h:x.h}))")
    check('طُبعت تذكرتان تلقائياً', sorted(x['d'] for x in pr) == ['P1', 'P2'], [x['d'] for x in pr])
    d1 = [x for x in pr if x['d'] == 'P1'][0]['h'] if pr else ''; d2 = [x for x in pr if x['d'] == 'P2'][0]['h'] if len(pr) > 1 else ''
    check('كل طابعة طبعت صنفها فقط', P[0]['name'] in d1 and P[1]['name'] not in d1 and P[1]['name'] in d2 and P[0]['name'] not in d2)
    # 3) صنف جديد مجهول مع صنفين معروفين ← نافذة مُعبّأة مسبقاً بالمعروف
    pg.evaluate("()=>{window.__prints=[]}"); hold(tid, [0, 1, 2])
    check('صنف جديد: تظهر النافذة', pg.locator('.kp').count() == 2)
    pre = pg.evaluate("()=>[...document.querySelectorAll('.kc')].map(b=>b.style.background?1:0)")
    check('المعروفان معبّآن مسبقاً والمجهول فارغ', pre == [1, 0, 0, 1, 0, 0], pre)
    pg.locator('[data-ci="2"][data-ck="2"]').click(); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    check('تعلّمت الصنف الجديد', pg.evaluate("()=>S().prnMemo")[P[2]['id']] == 2)
    # 4) إيقاف الطباعة التلقائية ← النافذة دائماً (مُعبّأة)
    pg.evaluate("()=>{S().kitchenAuto=false;window.__prints=[]}"); hold(tid2, [0, 1])
    check('الطباعة التلقائية موقوفة: النافذة تظهر مُعبّأة', pg.locator('.kp').count() == 2 and pg.evaluate("()=>[...document.querySelectorAll('.kc')].map(b=>b.style.background?1:0)") == [1, 0, 0, 1])
    pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    # 5) توزيع يدوي من شريط شاشة البيع يبقى كما هو ويتعلّم
    pg.evaluate("()=>{S().kitchenAuto=true;window.__prints=[];S().prnMemo={};}")
    pg.evaluate("()=>{POS.cur=POS.blank('dine');POS.cur.tableId='%s';POS.cur.items.push({pid:'%s',name:'x',price:1,cost:0,qty:1,sent:0,note:'',kitchen:true,prn:2});POS.hold(true)}" % (tid, P[0]['id'])); pg.wait_for_timeout(600)
    check('التوزيع اليدوي (prn) يطبع على طابعته دون نافذة', pg.locator('.kp').count() == 0 and [x['dev'] for x in pg.evaluate("()=>window.__prints")] == ['P2'], pg.evaluate("()=>window.__prints.map(x=>x.dev)"))
    # 5ب) بلا سؤال: معروف + مجهول ← المعروف لطابعته والمجهول للكل
    pg.evaluate("()=>{const s=S();s.kitchenAsk=false;s.kitchenAuto=true;s.prnMemo={'%s':1};window.__prints=[]}" % P[0]['id'])
    pg.evaluate("()=>Printer.kitchen({id:'t1',label:'ط',items:[{pid:'%s',name:'AAA',qty:1},{pid:'%s',name:'BBB',qty:1}],at:Date.now()})" % (P[0]['id'], P[1]['id'])); pg.wait_for_timeout(500)
    pr = pg.evaluate("()=>window.__prints.map(x=>({d:x.dev,a:x.h.includes('AAA'),b:x.h.includes('BBB')}))")
    check('معروف→P1 فقط، المجهول→الطابعتين', sorted((x['d'],x['a'],x['b']) for x in pr) == [('P1',True,True),('P2',False,True)], pr)
    # 5ج) تذكرة نادل الجوال (all:true) تتبع الذاكرة بلا نافذة
    pg.evaluate("()=>{S().prnMemo={'%s':2,'%s':1};window.__prints=[]}" % (P[0]['id'], P[1]['id']))
    pg.evaluate("()=>Printer.kitchen({id:'t2',label:'ط',items:[{pid:'%s',name:'AAA',qty:1},{pid:'%s',name:'BBB',qty:1}],at:Date.now()},{all:true})" % (P[0]['id'], P[1]['id'])); pg.wait_for_timeout(500)
    pr = pg.evaluate("()=>window.__prints.map(x=>({d:x.dev,a:x.h.includes('AAA'),b:x.h.includes('BBB')}))")
    check('تذكرة النادل: AAA→P2 وBBB→P1', sorted((x['d'],x['a'],x['b']) for x in pr) == [('P1',False,True),('P2',True,False)] and pg.locator('.kp').count()==0, pr)
    # 6) الإعدادات: المفتاح والعداد
    pg.evaluate("()=>{Modal.closeAll();App.go('settings');Cfg.tab('print')}"); pg.wait_for_timeout(300)
    check('إعدادات الطباعة تعرض خيار الطباعة التلقائية وعدّاد الأقسام', 'الطباعة التلقائية حسب أقسام الأصناف' in pg.inner_text('[data-setpane="print"]') and 'مسح الذاكرة' in pg.inner_text('[data-setpane="print"]'))
    check('بلا أخطاء JS', not errs, errs)
    if errs: print(errs[:3])
    b.close()
print(ok, 'pass', fail, 'fail')
