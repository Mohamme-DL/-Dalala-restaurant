#!/usr/bin/env python3
"""صفحة الديون: تعديل اسم/هاتف/مدينة/عنوان الزبون يُطبَّق على فواتيره وتحصيلاته ولا يغيّر الأرصدة."""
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
    pg.evaluate("()=>App.login(Store.data.users[0])"); pg.wait_for_timeout(500); pg.evaluate('()=>Modal.closeAll()')
    pg.evaluate("""()=>{const now=Date.now();
      const mk=(id,c,cr)=>({id,status:'paid',date:now,items:[],customer:c,pay:{cash:0,card:0,credit:cr},total:cr});
      DB.orders.push(mk('o1',{name:'علي',phone:'0911111111',address:'شارع 1'},100),mk('o2',{name:'علي',phone:'0911111111',address:''},50),mk('o3',{name:'سالم',phone:'0922222222',address:''},30));
      DB.debtPays=[{id:'p1',name:'علي',phone:'0911111111',amount:40,date:now,method:'cash'}]}""")
    pg.evaluate("()=>App.go('debts')"); pg.wait_for_timeout(400)
    check('زر تعديل ظاهر لكل زبون', pg.locator('button:has-text("تعديل")').count() >= 2)
    bal = lambda k: pg.evaluate("k=>{const a=Debt.account(k);return a?a.balance:null}", k)
    check('رصيد علي قبل التعديل 110', bal('p:0911111111') == 110)
    pg.evaluate("()=>Debt.edit('p:0911111111')"); pg.wait_for_timeout(300)
    pg.fill('[data-nm]', 'علي محمد'); pg.fill('[data-ph]', '0933333333'); pg.fill('[data-ct]', 'طرابلس'); pg.fill('[data-ad]', 'حي الأندلس')
    pg.click('[data-ok]'); pg.wait_for_timeout(400)
    check('الحساب القديم اختفى', bal('p:0911111111') is None)
    check('الرصيد انتقل كاملاً للهاتف الجديد (110)', bal('p:0933333333') == 110, bal('p:0933333333'))
    a = pg.evaluate("()=>Debt.account('p:0933333333')")
    check('الاسم والمدينة والعنوان محدّثة', a['name'] == 'علي محمد' and a['city'] == 'طرابلس' and a['address'] == 'حي الأندلس', a)
    check('فواتيره وتحصيله كلها حدّثت', pg.evaluate("()=>DB.orders.filter(o=>o.customer.phone==='0933333333').length")==2 and pg.evaluate("()=>DB.debtPays[0].phone")=='0933333333')
    check('زبون آخر لم يتأثر (سالم 30)', bal('p:0922222222') == 30)
    txt = pg.inner_text('#view') if pg.locator('#view').count() else pg.inner_text('body')
    check('الجدول يعرض المدينة', 'طرابلس' in txt)
    # دمج مع حساب موجود
    pg.evaluate("()=>Debt.edit('p:0922222222')"); pg.wait_for_timeout(300)
    pg.fill('[data-ph]', '0933333333'); pg.click('[data-ok]'); pg.wait_for_timeout(400)
    check('ظهر تأكيد الدمج', pg.locator('.modal-box, [data-ok]').count() > 0)
    pg.click('[data-yes]'); pg.wait_for_timeout(400)
    check('بعد الدمج الرصيد 140 وحساب واحد', bal('p:0933333333') == 140 and pg.evaluate("()=>Debt.accounts().length") == 1, bal('p:0933333333'))
    # نافذة الطلب فيها المدينة
    pg.evaluate("()=>{App.go('pos');}"); pg.wait_for_timeout(300)
    pg.evaluate("()=>{POS.cur=POS.blank('delivery');POS.editCustomer()}"); pg.wait_for_timeout(300)
    check('نافذة بيانات الزبون في البيع فيها حقل المدينة', pg.locator('[data-ct]').count() == 1)
    pg.fill('[data-nm]', 'خالد'); pg.fill('[data-ct]', 'مصراتة'); pg.click('[data-ok]'); pg.wait_for_timeout(200)
    check('المدينة حُفظت في الطلب', pg.evaluate("()=>POS.cur.customer.city") == 'مصراتة')
    check('بلا أخطاء JS', not errs, errs)
    b.close()
print(ok, 'pass', fail, 'fail')
