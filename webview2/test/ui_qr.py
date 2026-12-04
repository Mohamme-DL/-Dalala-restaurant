#!/usr/bin/env python3
"""اختبار صفحة الزبائن (qr/index.html) في متصفح حقيقي مقابل خادم DalalaCore الحقيقي، مع لقطات شاشة."""
import json, subprocess, time, urllib.request, tempfile, os, sys, hmac, hashlib, shutil, base64
from playwright.sync_api import sync_playwright
PORT = 47652; KEY = 'TEST-KEY2'; BASE = f'http://127.0.0.1:{PORT}'; ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/qrshots'; os.makedirs(OUT, exist_ok=True)
fail = ok = 0
def check(n, c, x=''):
    global fail, ok
    if c: ok += 1; print('PASS', n)
    else: fail += 1; print('FAIL', n, x)
def post(path, body, key=True):
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={'content-type': 'application/json', **({'x-dalala-key': KEY} if key else {})}, method='POST')
    return json.loads(urllib.request.urlopen(r, timeout=10).read())
def get(path):
    return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'x-dalala-key': KEY}), timeout=10).read())
tok = lambda t: t + '.' + hmac.new(('qr|' + KEY).encode(), t.encode(), hashlib.sha256).digest()[:5].hex()
# صورة حقيقية صغيرة ملوّنة
from PIL import Image; import io
im = Image.new('RGB', (240, 240), (200, 120, 60)); b = io.BytesIO(); im.save(b, 'JPEG'); IMG = 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
tmp = tempfile.mkdtemp()
srv = subprocess.Popen((os.environ.get('QR_CMD') or 'mono /tmp/rcore/QrRun.exe').split() + [str(PORT), KEY, tmp, os.path.join(ROOT, 'qr'), '200', '50'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
try:
    for _ in range(50):
        try: urllib.request.urlopen(BASE + '/api/ping', timeout=1); break
        except Exception: time.sleep(.2)
    cats = [('c1', 'مشروبات ساخنة', 'fa-mug-hot'), ('c2', 'مشروبات باردة', 'fa-glass-water'), ('c3', 'سندويتشات', 'fa-burger'), ('c4', 'بيتزا', 'fa-pizza-slice'), ('c5', 'وجبات', 'fa-bowl-rice'), ('c6', 'حلويات', 'fa-cake-candles')]
    names = {'c1': [('شاي أحمر', 2, 'شاي منعنع أو سادة'), ('قهوة تركية', 3, 'محضّرة على الجمر'), ('كابتشينو', 5, 'إسبريسو مع حليب مبخّر'), ('نسكافيه', 4, '')],
             'c2': [('عصير برتقال طازج', 6, 'برتقال طبيعي 100٪'), ('موهيتو', 7, 'نعناع وليمون وصودا'), ('مياه معدنية', 1, '')],
             'c3': [('برغر لحم', 18, 'لحم بقري مشوي مع جبنة وخضار'), ('شاورما دجاج', 12, 'خبز صاج وثوم وبطاطس'), ('كلوب ساندويتش', 14, 'دجاج مشوي وجبن وخس')],
             'c4': [('بيتزا مارجريتا', 20, 'جبنة موتزاريلا وصلصة طماطم'), ('بيتزا تن', 25, 'تونة وزيتون وذرة')],
             'c5': [('كسكسي بالخضار', 18, 'كسكسي ليبي مع لحم وخضار'), ('مبكبكة', 16, 'معكرونة بالصلصة الحارة')], 'c6': [('تشيز كيك', 10, 'فراولة أو شوكولاتة'), ('كريب شوكولاتة', 12, '')]}
    prods = []; n = 0
    for cid, items in names.items():
        for nm, pr, ds in items:
            n += 1; prods.append({'id': f'p{n}', 'name': nm, 'price': pr, 'catId': cid, 'active': True, 'desc': ds, 'icon': 'fa-utensils', **({'image': IMG} if n in (1, 5, 8) else {}), **({'trackStock': True, 'stock': 0} if nm == 'مبكبكة' else {})})
    data = {'settings': {'name': 'مطعم وكافيه دلالة', 'currency': 'د.ل', 'decimals': 2, 'qrOn': True, 'qrWelcome': 'أهلاً بكم 👋 اختاروا من القائمة وسنوصل طلبكم إلى الطاولة'},
            'tables': [{'id': 't5', 'name': '5', 'zone': 'الصالة'}], 'categories': [{'id': c, 'name': nm, 'icon': ic} for c, nm, ic in cats], 'products': prods, 'open': [], 'orders': [], 'tickets': []}
    post('/api/init', {'data': data})
    URL = f'{BASE}/m/?t={tok("t5")}'
    with sync_playwright() as p:
        br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ar'); pg = ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.goto(URL); pg.wait_for_selector('.item'); pg.wait_for_timeout(500)
        pg.screenshot(path=f'{OUT}/1_menu.png')
        check('header shows name + table', 'مطعم وكافيه دلالة' in pg.inner_text('.hero') and 'طاولة 5' in pg.inner_text('.hero'))
        check('6 categories chips', pg.locator('.chip').count() == 6)
        check('16 items', pg.locator('.item').count() == 16, pg.locator('.item').count())
        check('image loaded for p1', pg.evaluate("()=>{const i=document.querySelector('.item img');return !!i&&i.complete&&i.naturalWidth>0}"))
        check('sold-out item has badge and no add button', pg.locator('.item.out .badge').count() == 1 and pg.locator('.item.out .add').count() == 0)
        check('bar hidden on empty cart', not pg.locator('#bar.on').count())
        # إضافة سريعة
        pg.locator('[data-add="p1"]').click(); pg.locator('[data-inc="p1"]').click(); pg.wait_for_timeout(300)
        check('quick add: stepper shows 2', pg.locator('.item[data-p="p1"] .step b').inner_text().strip() == '2')
        check('cart bar visible with count 2 and total 4.00', pg.locator('#bar.on .cnt').inner_text() == '2' and '4.00' in pg.locator('#bar .tot').inner_text(), pg.locator('#bar').inner_text())
        pg.screenshot(path=f'{OUT}/2_added.png')
        # فتح ورقة الصنف
        pg.locator('.item[data-p="p6"] h3').click(); pg.wait_for_selector('#sheet.on'); pg.wait_for_timeout(400)
        pg.locator('.big [data-d="1"]').click(); pg.locator('.qn button', has_text='بدون ثلج').click()
        check('item sheet note chip fills input', pg.locator('#nt').input_value() == 'بدون ثلج')
        check('item sheet total = 2 × 7', '14.00' in pg.locator('#ok').inner_text(), pg.locator('#ok').inner_text())
        pg.screenshot(path=f'{OUT}/3_item.png'); pg.locator('#ok').click(); pg.wait_for_timeout(400)
        check('cart count 4 after sheet add', pg.locator('#bar .cnt').inner_text() == '4')
        # السلة
        pg.locator('#openCart').click(); pg.wait_for_selector('#sheet.on .ln'); pg.wait_for_timeout(400)
        check('cart has 2 lines', pg.locator('#sheet .ln').count() == 2)
        check('cart total 18.00', '18.00' in pg.locator('#sum').inner_text(), pg.locator('#sum').inner_text())
        pg.locator('#sheet [data-ed]').first.click(); pg.locator('#sheet .ln input').fill('سكر خفيف'); pg.locator('#sheet .ln input').press('Enter'); pg.wait_for_timeout(200)
        check('inline note saved', 'سكر خفيف' in pg.locator('#sheet').inner_text())
        pg.screenshot(path=f'{OUT}/4_cart.png')
        pg.locator('#sheet [data-m]').nth(1).click(); pg.locator('#sheet [data-p]').nth(1).click(); pg.wait_for_timeout(200)
        pg.locator('#on').fill('قدّموا المشروبات أولاً'); pg.locator('#send').click(); pg.wait_for_selector('#done.on'); pg.wait_for_timeout(500)
        check('order sent: confirmation shows #1', '#1' in pg.inner_text('#done') and 'تم إرسال طلبك' in pg.inner_text('#done'), pg.inner_text('#done')[:120])
        pg.screenshot(path=f'{OUT}/5_sent.png')
        snap = get('/api/snapshot')['data']; qo = [o for o in snap['qrOrders'] if o['kind'] == 'order']
        check('server got the order with note and table', len(qo) == 1 and qo[0]['tableId'] == 't5' and qo[0]['note'] == 'قدّموا المشروبات أولاً' and qo[0]['items'][0]['note'] == 'سكر خفيف', qo)
        check('cart emptied after send', pg.evaluate("()=>JSON.parse(localStorage.getItem('dlala_qr_cart_t5')||'[]').length") == 0)
        # قبول → يظهر «قُبل»
        rec = dict(qo[0]); rec['status'] = 'accepted'; post('/api/apply', {'ops': [{'col': 'qrOrders', 'put': [rec]}, {'col': 'tickets', 'put': [{'id': rec['id'], 'done': False, 'items': []}]}]})
        pg.wait_for_function("()=>document.querySelector('#done').innerText.includes('جارٍ تحضير')", timeout=9000)
        check('status page updates to accepted', True); pg.screenshot(path=f'{OUT}/6_accepted.png')
        post('/api/apply', {'ops': [{'col': 'tickets', 'put': [{'id': rec['id'], 'done': True, 'items': []}]}]})
        pg.wait_for_function("()=>document.querySelector('#done').innerText.includes('جاهز!')", timeout=9000)
        check('status page updates to ready', True); pg.screenshot(path=f'{OUT}/7_ready.png')
        pg.locator('#more').click(); pg.wait_for_timeout(300)
        check('back to menu, finished order cleared', not pg.locator('#myo').count() and not pg.locator('#done.on').count())
        # بحث
        pg.fill('#q', 'برغر'); pg.wait_for_timeout(500)
        check('search filters to 1 item', pg.locator('.item').count() == 1 and 'برغر' in pg.locator('.item h3').inner_text())
        pg.screenshot(path=f'{OUT}/8_search.png'); pg.fill('#q', 'zzzz'); pg.wait_for_timeout(400)
        check('search empty state', pg.locator('.empty').count() == 1); pg.fill('#q', ''); pg.wait_for_timeout(400)
        # نداء النادل
        pg.locator('#callW').click(); pg.wait_for_timeout(600)
        calls = [o for o in get('/api/snapshot')['data']['qrOrders'] if o['kind'] == 'call']
        check('waiter call reaches server', len(calls) == 1 and calls[0]['what'] == 'waiter' and calls[0]['tableId'] == 't5')
        # التنقل بين الأقسام
        pg.locator('.chip', has_text='بيتزا').click(); pg.wait_for_timeout(900)
        check('chip click scrolls and highlights', 'on' in (pg.locator('.chip', has_text='بيتزا').get_attribute('class') or ''))
        pg.screenshot(path=f'{OUT}/9_pizza.png')
        # ثبات السلة عند إعادة التحميل
        pg.locator('[data-add="p2"]').first.click(); pg.reload(); pg.wait_for_selector('.item')
        check('cart survives reload', pg.locator('#bar.on .cnt').inner_text() == '1')
        # رمز تالف
        pg2 = ctx.new_page(); pg2.goto(f'{BASE}/m/?t=t5.0000000000'); pg2.wait_for_selector('.center'); check('bad token page', 'غير صالح' in pg2.inner_text('.center'))
        pg2.screenshot(path=f'{OUT}/10_bad.png')
        # الطلب موقوف
        post('/api/apply', {'ops': [{'obj': 'settings', 'patch': {'qrOn': False}}]}); pg.reload(); pg.wait_for_selector('.item')
        check('disabled: browse-only banner, no add buttons', pg.locator('.note').count() == 1 and pg.locator('.add').count() == 0 and not pg.locator('#bar.on').count())
        pg.screenshot(path=f'{OUT}/11_disabled.png')
        # سطح مكتب/تابلت
        pg3 = br.new_page(viewport={'width': 1100, 'height': 800}); post('/api/apply', {'ops': [{'obj': 'settings', 'patch': {'qrOn': True}}]}); pg3.goto(URL); pg3.wait_for_selector('.item'); pg3.screenshot(path=f'{OUT}/12_desktop.png')
        check('no JS errors', not errs, errs[:3])
        br.close()
finally:
    srv.kill(); shutil.rmtree(tmp, ignore_errors=True)
print(f'TOTAL pass={ok} fail={fail}'); sys.exit(1 if fail else 0)
