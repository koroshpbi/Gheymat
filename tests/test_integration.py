"""End-to-end (offline): real HTTP servers stand in for a shop and for Supabase REST; real crawler, real robots.txt handling, real worker, real JSON output."""
import sys, json, threading, pathlib, tempfile, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta, timezone
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'crawler'))
import work_queue as q, run, pipeline
MODE = {'shop': 'ok'}
LD = lambda body: f'<script type="application/ld+json">{json.dumps(body, ensure_ascii=False)}</script>'
class Shop(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def send(s, code, body, ct='text/html; charset=utf-8'): s.send_response(code); s.send_header('Content-Type', ct); s.end_headers(); s.wfile.write(body.encode())
    def do_GET(s):
        p = urlparse(s.path).path
        if p == '/robots.txt': return s.send(200, 'User-agent: *\nDisallow: /private', 'text/plain')
        if p == '/forbidden': return s.send(403, 'no')
        if p == '/search':
            if MODE['shop'] == 'down': return s.send(500, 'err')
            return s.send(200, LD({'@type': 'Product', 'name': 'Apple iPhone 16 Pro Max 256GB', 'url': f'http://{s.headers["Host"]}/p/1', 'offers': {'price': '70000000', 'priceCurrency': 'IRT', 'availability': 'InStock'}}))
        if p == '/p/1': return s.send(200, LD({'@type': 'Product', 'name': 'x', 'review': [{'@type': 'Review', 'reviewBody': 'کیفیت عالی بود و ارسال سریع راضی هستم'}, {'@type': 'Review', 'reviewBody': 'باتری ضعیف است و پشیمان شدم'}]}))
        s.send(404, 'nf')
ROWS = []
LOCK = threading.Lock()
def match(row, params):
    for k, v in params.items():
        if k in ('order', 'limit'): continue
        op, val = v[0].split('.', 1)
        if op == 'eq' and str(row.get(k)) != val: return False
        if op == 'lt' and not (row.get(k) and row[k] < val): return False
        if op == 'in' and row['id'] not in val.strip('()').split(','): return False
    return True
class Supa(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def reply(s, o): s.send_response(200); s.send_header('Content-Type', 'application/json'); s.end_headers(); s.wfile.write(json.dumps(o).encode())
    def do_GET(s): pr = parse_qs(urlparse(s.path).query); s.reply([r for r in ROWS if match(r, pr)][:int(pr.get('limit', [99])[0])])
    def do_PATCH(s):
        pr = parse_qs(urlparse(s.path).query); body = json.loads(s.rfile.read(int(s.headers['Content-Length'])))
        with LOCK:  # PostgREST updates are atomic per statement; mimic that
            hit = [r for r in ROWS if match(r, pr)]
            for r in hit: r.update(body)
        s.reply(hit if 'representation' in (s.headers.get('Prefer') or '') else [])
def serve(h): sv = ThreadingHTTPServer(('127.0.0.1', 0), h); threading.Thread(target=sv.serve_forever, daemon=True).start(); return sv
def test_end_to_end():
    shop, supa = serve(Shop), serve(Supa); base = f'http://127.0.0.1:{shop.server_port}'
    pipeline.STATE = pathlib.Path(tempfile.mkdtemp()); out = pathlib.Path(tempfile.mkdtemp()); pipeline._save({}); pipeline.STATE.joinpath('verified.json').write_text(json.dumps({'shop': True, 'blocked': True, 'forbidden': True}))
    cfg = dict(userAgent='GheymatoTest/0.1', delaySeconds=0, sources=[dict(name=n, enabled=True, searchUrl=f'{base}{path}?q={{q}}') for n, path in [('shop', '/search'), ('blocked', '/private/search'), ('forbidden', '/forbidden')]])
    ago = lambda m: (datetime.now(timezone.utc) - timedelta(minutes=m)).isoformat()
    ROWS[:] = [dict(id='r1', query='iphone 16 pro max', status='pending', created_at=ago(1)), dict(id='stuck', query='zzz', status='running', started_at=ago(120), created_at=ago(130)), dict(id='old', query='yyy', status='pending', created_at=ago(3000))]
    api = q.Api(f'http://127.0.0.1:{supa.server_port}', 'k'); w = lambda *a: run.merge_write(*a, out=out)
    assert q.process(api, cfg=cfg, write=w) == 1
    st = {r['id']: (r['status'], r.get('error')) for r in ROWS}
    assert st == {'r1': ('done', None), 'stuck': ('failed', 'timeout'), 'old': ('failed', 'expired')}, st  # nothing left waiting
    prices = json.loads((out / 'prices.json').read_text()); assert len(prices) == 1 and prices[0]['amount'] == 70000000 and prices[0]['currency'] == 'IRT' and prices[0]['source'] == 'shop'
    rv = json.loads((out / 'reviews.json').read_text()); assert list(rv.values())[0][0]['count'] == 2
    reasons = {s['name']: s['reasons'] for s in json.loads((out / 'status.json').read_text())['sources']}
    assert reasons == {'shop': {}, 'blocked': {'robots_blocked': 1}, 'forbidden': {'http_403': 1}}, reasons
    # shop goes down: new request fails, previous valid price must survive
    MODE['shop'] = 'down'; pipeline._save({}); ROWS.append(dict(id='r2', query='iphone 16 pro max', status='pending', created_at=ago(1)))
    q.process(api, cfg=cfg, write=w); assert [r['status'] for r in ROWS if r['id'] == 'r2'] == ['failed']
    assert json.loads((out / 'prices.json').read_text())[0]['amount'] == 70000000
    MODE['shop'] = 'ok'  # do not leak state into other tests

def test_concurrent_workers_never_process_the_same_request():
    supa = serve(Supa); api = q.Api(f'http://127.0.0.1:{supa.server_port}', 'k'); seen, lock = [], threading.Lock()
    pipeline.STATE = pathlib.Path(tempfile.mkdtemp()); pipeline.STATE.joinpath('verified.json').write_text(json.dumps({'a': True}))
    ROWS[:] = [dict(id=f'q{i}', query=f'item{i} x{i}', status='pending', created_at=(datetime.now(timezone.utc) - timedelta(seconds=60 - i)).isoformat()) for i in range(12)]
    def crawl(cfg, ps):
        with lock: seen.extend(p['id'] for p in ps)
        return [], [{'name': 'a', 'byProduct': {p['id']: 'no_match' for p in ps}}], {}
    ts = [threading.Thread(target=lambda: [q.process(api, cfg={'sources': [{'name': 'a'}]}, crawl=crawl, write=lambda *a: None, limit=3) for _ in range(4)]) for _ in range(3)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(seen) == 12 and len(set(seen)) == 12 and all(r['status'] == 'done' for r in ROWS)  # no duplicates, nothing left pending
