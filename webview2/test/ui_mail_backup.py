#!/usr/bin/env python3
"""بطاقة النسخة بالبريد في الإعدادات، واستعادة ملف .gz"""
import os, gzip, json
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ok = fail = 0
def check(n, c, x=''):
    global ok, fail
    if c: ok += 1; print('PASS', n)
    else: fail += 1; print('FAIL', n, x)
FAKE = """window.dalalaDesktop={licensed:true};
window.__m={on:false,user:'',to:'',host:'',port:'',hasPass:false,last:'',error:'',sending:false};window.__calls=[];
window.dalalaBackup={save:async(n)=>{__calls.push('save:'+n);return true},list:async()=>[],read:async()=>'',open:async()=>true,
 mailInfo:async()=>({...__m}),mailSet:async(o)=>{__calls.push(['set',o]);if(!o.user.includes('@'))return {fail:'البريد الإلكتروني غير صحيح.'};Object.assign(__m,{on:true,user:o.user,to:o.to||o.user,hasPass:true,last:'2026-01-01 10:00'});return {...__m}},
 mailNow:async()=>{__calls.push('now');return {...__m}},mailOff:async()=>{Object.assign(__m,{on:false,user:'',to:'',hasPass:false,last:''});return {...__m}}};"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1280, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto('file://' + ROOT + '/index.html', wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
    pg.evaluate("()=>App.login(Store.data.users[0])"); pg.wait_for_timeout(500); pg.evaluate('()=>Modal.closeAll()')
    pg.evaluate("()=>App.go('settings')"); pg.wait_for_timeout(500); pg.evaluate("()=>Cfg.tab('data')"); pg.wait_for_timeout(300)
    card = pg.locator('.mailbk')
    check('البطاقة ظاهرة', card.is_visible())
    check('غير مفعّلة وأزرار معطلة', 'غير مفعّلة' in card.inner_text() and pg.locator('[data-mnow]').is_disabled())
    pg.fill('[data-m=user]', 'shop@gmail.com'); pg.fill('[data-m=pass]', 'abcd efgh ijkl mnop'); pg.click('[data-mset]'); pg.wait_for_timeout(600)
    check('التفعيل يعرض آخر إرسال', 'آخر إرسال ناجح' in card.inner_text(), card.inner_text())
    check('كلمة المرور تُمسح من الخانة', pg.input_value('[data-m=pass]') == '')
    o = pg.evaluate("()=>__calls.find(c=>c[0]==='set')[1]")
    check('اسم المحل يُرسل', o['store'] == pg.evaluate('()=>DB.settings.name'), o)
    card.scroll_into_view_if_needed(); pg.screenshot(path='/tmp/mail_card.png')
    pg.click('[data-mnow]'); pg.wait_for_timeout(500)
    check('إرسال الآن يحفظ ثم يرسل', pg.evaluate("()=>__calls.includes('now') && __calls.some(c=>String(c).startsWith('save:auto-'))"))
    pg.evaluate("()=>{DB.settings.autoBackup=false;__calls.length=0;return Backup.auto()}")
    check('البريد المفعّل يُبقي النسخة اليومية', pg.evaluate("()=>__calls.length") == 1)
    pg.click('[data-moff]'); pg.wait_for_timeout(400)
    check('الإيقاف', 'غير مفعّلة' in card.inner_text())
    d = pg.evaluate("()=>{const x=JSON.parse(JSON.stringify(DB));x.settings.name='مطعم مستعاد';return JSON.stringify(x)}")
    pg.set_input_files('input[accept*=".gz"]', files=[{'name': 'Dalala-Backup-2026-01-01.json.gz', 'mimeType': 'application/gzip', 'buffer': gzip.compress(d.encode())}]); pg.wait_for_timeout(800)
    pg.click('[data-yes]'); pg.wait_for_timeout(2000)
    check('استعادة ملف .gz', pg.evaluate('()=>Store.data.settings.name') == 'مطعم مستعاد')
    check('بلا أخطاء JS', not errs, errs)
    b.close()
print(ok, 'pass', fail, 'fail')
