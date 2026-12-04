#!/usr/bin/env python3
"""اختبار واجهات منيو الزبائن (QR) على الخادم الحقيقي DalalaCore تحت mono."""
import json, subprocess, time, urllib.request, urllib.error, tempfile, os, sys, hmac, hashlib, base64, shutil
PORT = 47651; KEY = 'TEST-KEY1'; BASE = f'http://127.0.0.1:{PORT}'
fail = 0; ok = 0
def check(name, cond, extra=''):
    global fail, ok
    if cond: ok += 1; print('PASS', name)
    else: fail += 1; print('FAIL', name, extra)
def http(method, path, body=None, key=False, raw=False):
    h = {'content-type': 'application/json'}
    if key: h['x-dalala-key'] = KEY
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: d = x.read(); return x.status, (d if raw else json.loads(d.decode() or 'null')), x.headers
    except urllib.error.HTTPError as e:
        d = e.read(); 
        try: return e.code, (d if raw else json.loads(d.decode())), e.headers
        except Exception: return e.code, d, e.headers
def tok(tid):  # نفس توقيع الخادم: HMAC-SHA256("qr|"+key) أول 5 بايت
    return tid + '.' + hmac.new(('qr|' + KEY).encode(), tid.encode(), hashlib.sha256).digest()[:5].hex()
PNG = base64.b64encode(bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cf00000301010018dd8db00000000049454e44ae426082')).decode()
tmp = tempfile.mkdtemp(); web = tempfile.mkdtemp(); open(os.path.join(web, 'index.html'), 'w').write('<html>QR-PAGE</html>')
srv = subprocess.Popen((os.environ.get('QR_CMD') or 'mono /tmp/rcore/QrRun.exe').split() + [str(PORT), KEY, tmp, web, '300', '30'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
try:
    for _ in range(50):
        try: http('GET', '/api/ping'); break
        except Exception: time.sleep(.2)
    data = {'settings': {'name': 'مطعم الاختبار', 'currency': 'د.ل', 'decimals': 2, 'qrOn': True, 'logo': 'data:image/png;base64,' + PNG},
        'tables': [{'id': 't1', 'name': '1', 'zone': 'الصالة'}, {'id': 't2', 'name': '2', 'zone': 'التراس'}],
        'categories': [{'id': 'c1', 'name': 'مشروبات', 'icon': 'fa-mug-hot'}, {'id': 'c2', 'name': 'وجبات', 'icon': 'fa-burger'}, {'id': 'c3', 'name': 'فارغة', 'icon': 'x'}],
        'products': [
            {'id': 'p1', 'name': 'شاي', 'price': 2.5, 'catId': 'c1', 'icon': 'fa-mug-hot', 'active': True, 'image': 'data:image/png;base64,' + PNG, 'desc': 'شاي أحمر'},
            {'id': 'p2', 'name': 'برغر', 'price': 18, 'catId': 'c2', 'active': True, 'trackStock': True, 'stock': 3},
            {'id': 'p3', 'name': 'مخفي', 'price': 5, 'catId': 'c2', 'active': True, 'qrHide': True, 'image': 'data:image/png;base64,' + PNG},
            {'id': 'p4', 'name': 'موقوف', 'price': 5, 'catId': 'c2', 'active': False},
            {'id': 'p5', 'name': 'نفد', 'price': 7, 'catId': 'c2', 'active': True, 'trackStock': True, 'stock': 0},
        ], 'open': [], 'orders': [], 'tickets': [], 'users': [{'id': 'u1', 'name': 'سري', 'pin': '1234'}]}
    s, r, _ = http('POST', '/api/init', {'data': data}, key=True); check('init data', s == 200, r)

    # ---- صفحة الزبون والتوقيع ----
    s, r, h = http('GET', '/m/', raw=True); check('menu page served without key', s == 200 and b'QR-PAGE' in r)
    s, r, h = http('GET', '/m', raw=True); check('/m redirects to /m/', s in (200, 302))
    s, r, _ = http('GET', '/m/api/menu?t=' + tok('t1')); check('menu ok', s == 200 and r['ok'] and r['enabled'] and r['table']['name'] == '1' and r['name'] == 'مطعم الاختبار', r)
    names = [i['name'] for i in r['items']]
    check('hidden/inactive products not listed', names == ['شاي', 'برغر', 'نفد'], names)
    check('empty category not listed', [c['id'] for c in r['cats']] == ['c1', 'c2'])
    check('sold out flagged', [i['avail'] for i in r['items']] == [True, True, False])
    check('image link only when image exists', r['items'][0].get('img', '').startswith('/m/img/p1') and 'img' not in r['items'][1])
    check('no secret fields leak', 'cost' not in json.dumps(r) and 'pin' not in json.dumps(r) and 'users' not in r)
    s, r, _ = http('GET', '/m/api/menu?t=t1.0000000000'); check('forged signature rejected', r.get('ok') is False and r.get('error') == 'table')
    s, r, _ = http('GET', '/m/api/menu?t=t3.' + tok('t3').split('.')[1]); check('unknown table rejected', r.get('ok') is False)
    s, r, _ = http('GET', '/m/api/menu'); check('missing token rejected', r.get('ok') is False)
    s, r, h = http('GET', '/m/img/p1', raw=True); check('product image served', s == 200 and r[:4] == b'\x89PNG' and h.get('Content-Type') == 'image/png')
    s, r, h = http('GET', '/m/img/p3', raw=True); check('hidden product image 404', s == 404)
    s, r, h = http('GET', '/m/img/_logo', raw=True); check('logo served', s == 200 and r[:4] == b'\x89PNG')
    s, r, _ = http('GET', '/m/..%2f..%2fshared-db.json', raw=True); check('path traversal blocked', s == 404)
    s, r, _ = http('GET', '/m/../x', raw=True); check('path traversal 2 blocked', s in (404, 400, 401))
    s, r, _ = http('GET', '/api/snapshot'); check('data API still needs key', s == 401)
    s, r, _ = http('GET', '/api/qrlinks'); check('qrlinks needs key', s == 401)
    s, r, _ = http('GET', '/api/qrlinks', key=True); check('qrlinks with key', s == 200 and len(r['links']) == 2 and r['links'][0]['token'] == tok('t1') and r['port'] == PORT, r)

    # ---- الطلب ----
    O = lambda items, t='t1', note='': http('POST', '/m/api/order', {'t': tok(t), 'items': items, 'note': note})
    s, r, _ = O([{'id': 'p1', 'qty': 2, 'price': 0.001, 'note': 'بدون سكر'}, {'id': 'p2', 'qty': 1}], note='بسرعة')
    check('order accepted', r.get('ok') is True and r['total'] == 23.0 and r['no'] == 1, r); oid = r.get('id')
    s, snap, _ = http('GET', '/api/snapshot', key=True); qo = snap['data']['qrOrders']
    check('order stored with server prices', len(qo) == 1 and qo[0]['items'][0]['price'] == 2.5 and qo[0]['status'] == 'new' and qo[0]['tableId'] == 't1' and qo[0]['items'][0]['note'] == 'بدون سكر', qo)
    time.sleep(.4)
    s, r, _ = O([{'id': 'p3', 'qty': 1}]); check('hidden product order rejected', r.get('ok') is False and r['error'] == 'gone', r); time.sleep(.4)
    s, r, _ = O([{'id': 'p4', 'qty': 1}]); check('inactive product order rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p2', 'qty': 4}]); check('stock limit enforced', r.get('ok') is False and r['error'] == 'stock', r); time.sleep(.4)
    s, r, _ = O([{'id': 'p5', 'qty': 1}]); check('sold-out rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': 0}]); check('zero qty rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': 999}]); check('huge qty rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': -3}]); check('negative qty rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([]); check('empty cart rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'nope', 'qty': 1}]); check('unknown product rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': 1}], t='t9'); check('unknown table order rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = http('POST', '/m/api/order', {'t': 't1.bad', 'items': [{'id': 'p1', 'qty': 1}]}); check('bad token order rejected', r.get('ok') is False); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': 1, 'note': '<script>alert(1)</script>x' * 30}], note='<b>x</b>'); check('markup stripped + length cut', r.get('ok') is True, r); time.sleep(.4)
    s, snap, _ = http('GET', '/api/snapshot', key=True); last = snap['data']['qrOrders'][-1]
    check('notes sanitized', '<' not in last['items'][0]['note'] and len(last['items'][0]['note']) <= 100 and '<' not in last['note'], last)
    s, r, _ = http('POST', '/m/api/order', None); check('empty body handled', s in (200, 400))
    # سرعة الإرسال
    s, r, _ = O([{'id': 'p1', 'qty': 1}]); s2, r2, _ = O([{'id': 'p1', 'qty': 1}]); check('rate gap enforced', r.get('ok') is True and r2.get('ok') is False and r2['error'] == 'rate', (r, r2))

    # ---- الحالة ----
    s, r, _ = http('GET', f'/m/api/status?t={tok("t1")}&id={oid}'); check('status new', r['status'] == 'new' and r['ready'] is False, r)
    s, r, _ = http('GET', f'/m/api/status?t={tok("t2")}&id={oid}'); check('status of other table hidden', r['status'] == 'gone', r)
    rec = dict(qo[0]); rec['status'] = 'accepted'
    http('POST', '/api/apply', {'ops': [{'col': 'qrOrders', 'put': [rec]}, {'col': 'tickets', 'put': [{'id': oid, 'done': False, 'items': []}]}]}, key=True)
    s, r, _ = http('GET', f'/m/api/status?t={tok("t1")}&id={oid}'); check('status accepted', r['status'] == 'accepted' and r['ready'] is False, r)
    http('POST', '/api/apply', {'ops': [{'col': 'tickets', 'put': [{'id': oid, 'done': True, 'items': []}]}]}, key=True)
    s, r, _ = http('GET', f'/m/api/status?t={tok("t1")}&id={oid}'); check('status ready after kitchen done', r['ready'] is True, r)
    rec['status'] = 'rejected'; rec['reason'] = 'نفدت الكمية'
    http('POST', '/api/apply', {'ops': [{'col': 'qrOrders', 'put': [rec]}]}, key=True)
    s, r, _ = http('GET', f'/m/api/status?t={tok("t1")}&id={oid}'); check('status rejected with reason', r['status'] == 'rejected' and r['reason'] == 'نفدت الكمية', r)

    # ---- نداء النادل ----
    C = lambda what, t='t2': http('POST', '/m/api/call', {'t': tok(t), 'what': what})
    s, r, _ = C('waiter'); check('waiter call ok', r.get('ok') is True and 'again' not in r, r); time.sleep(.4)
    s, r, _ = C('waiter'); check('duplicate call within 30s deduped', r.get('ok') is True and r.get('again') is True, r); time.sleep(.4)
    s, r, _ = C('bill'); check('bill request ok', r.get('ok') is True, r)
    s, snap, _ = http('GET', '/api/snapshot', key=True); calls = [x for x in snap['data']['qrOrders'] if x.get('kind') == 'call']
    check('calls stored', sorted(c['what'] for c in calls) == ['bill', 'waiter'] and all(c['tableId'] == 't2' for c in calls), calls)

    # ---- إيقاف الميزة ----
    http('POST', '/api/apply', {'ops': [{'obj': 'settings', 'patch': {'qrOn': False}}]}, key=True)
    s, r, _ = http('GET', '/m/api/menu?t=' + tok('t1')); check('disabled: browse-only (items listed, enabled false)', r['ok'] and r['enabled'] is False and len(r['items']) == 3, r); time.sleep(.4)
    s, r, _ = O([{'id': 'p1', 'qty': 1}]); check('disabled: order refused', r.get('ok') is False and r['error'] == 'off', r)
    s, r, _ = C('waiter'); check('disabled: call refused', r.get('ok') is False)
finally:
    srv.kill(); shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(web, ignore_errors=True)
print(f'TOTAL pass={ok} fail={fail}'); sys.exit(1 if fail else 0)
