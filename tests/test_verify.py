import sys, json, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'crawler'))
import verify, pipeline, run
from test_integration import serve, Shop, LD
from http.server import BaseHTTPRequestHandler
PAGE = lambda price: f'<h1>x</h1><p>قیمت: {price} تومان</p>'
class Shop2(Shop):  # product page shows a DIFFERENT price than JSON-LD for /p/stale
    def do_GET(s):
        if s.path.startswith('/stale'): return s.send(200, LD({'@type': 'Product', 'name': 'Samsung Galaxy A54', 'url': f'http://{s.headers["Host"]}/p/stale', 'offers': {'price': '9000000', 'priceCurrency': 'IRT'}}))
        if s.path == '/p/stale': return s.send(200, PAGE('۱۲,۰۰۰,۰۰۰'))
        if s.path == '/p/1': return s.send(200, PAGE('۷۰,۰۰۰,۰۰۰'))
        super().do_GET()
def test_checks_are_real_not_assumed():
    port = serve(Shop2).server_port; base = f'http://127.0.0.1:{port}'; cfg = dict(userAgent='t', delaySeconds=0); import requests; s = requests.Session()
    ok = verify.check_product(dict(name='a', searchUrl=base + '/search?q={q}'), cfg, dict(id='1', brand='اپل', model='iphone 16 pro max'), s)
    assert all(ok[k] for k in verify.CHECKS) and ok['amount_toman'] == 70000000
    bad = verify.check_product(dict(name='b', searchUrl=base + '/stale?q={q}'), cfg, dict(id='2', brand='', model='galaxy a54'), s)
    assert bad['found'] and not bad['price_matches_page'] and bad['error'] == 'price_not_visible_on_page'  # stale JSON-LD price is caught
def test_verified_needs_ten_products_and_70_percent():
    rec = lambda ok: {k: ok for k in verify.CHECKS}
    assert not verify.summarize([rec(True)] * 9)['verified']
    assert verify.summarize([rec(True)] * 7 + [rec(False)] * 3)['verified'] and not verify.summarize([rec(True)] * 6 + [rec(False)] * 4)['verified']
def test_unverified_candidates_are_not_active_and_registry_has_ten():
    import tempfile; pipeline.STATE = pathlib.Path(tempfile.mkdtemp()); cfg = run.load_cfg(); assert len(cfg['products']) >= 10 and not run.active_sources(cfg)
