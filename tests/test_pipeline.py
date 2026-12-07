import sys, json, pathlib, tempfile; R = pathlib.Path(__file__).parent.parent; sys.path.insert(0, str(R / 'crawler'))
import core, pipeline
pipeline.STATE = pathlib.Path(tempfile.mkdtemp())
P = dict(id='p1', brand='اپل', model='iphone 16 pro max'); SRC = dict(name='t', enabled=True, searchUrl='http://x/{q}', currency='IRT'); CFG = {}
T = 'گوشی اپل iphone 16 pro max'
PAGES = dict(
 jsonld=f'<script type="application/ld+json">{{"@type":"Product","name":"{T}","offers":{{"price":"5","priceCurrency":"IRT"}}}}</script>',
 embedded=f'<script id="__NEXT_DATA__" type="application/json">{{"a":{{"products":[{{"title_fa":"{T}","price":{{"selling_price":"۹۰۰,۰۰۰"}}}}]}}}}</script>',
 meta=f'<meta property="og:title" content="{T}"><meta property="product:price:amount" content="777"><meta property="product:price:currency" content="IRR">',
 dom=f'<h1>{T}</h1><p>قیمت: ۱۲,۳۴۵,۰۰۰ تومان</p>')
def run(html, xhr=None, fetch=None):
    return pipeline.process_source(SRC, CFG, [P], None, fetch or (lambda *a: (html, xhr or [])))
def test_each_strategy():
    for name, html in PAGES.items():
        ps, st = run(html); assert ps and st['strategy'] == name, name
    assert run(PAGES['embedded'])[0][0]['amount'] == 900000
def test_xhr():
    ps, st = run('<html></html>', [{'data': {'name': T, 'price': 42}}]); assert st['strategy'] == 'xhr' and ps[0]['amount'] == 42
def test_fallthrough_when_first_strategy_wrong_product():
    html = PAGES['jsonld'].replace(T, 'Samsung Galaxy S') + PAGES['dom']; ps, st = run(html); assert st['strategy'] == 'dom' and st['drift'] is True
    ps, st = run(PAGES['dom']); assert st['drift'] is False
def boom(*a): raise RuntimeError('down')
def test_circuit_opens_only_on_real_failures():
    pipeline._save({}); ps, st = run(None, fetch=boom); assert st['state'] == 'error' and st['reasons'] == {'network': 1}
    for _ in range(3): run(None, fetch=boom)
    assert run(PAGES['meta'])[1]['circuit'] == 'open'
    pipeline._save({})
    for _ in range(5): ps, st = run('<html>nothing</html>')  # reachable but product absent -> not a failure
    assert st['reasons'] == {'no_match': 1} and st['circuit'] == 'closed'
def test_challenge_page_reported_not_bypassed():
    assert run('<title>Just a moment...</title>')[1]['reasons'] == {'challenge_page': 1}
def test_one_product_failure_isolated():
    P2 = dict(id='p2', brand='سامسونگ', model='galaxy s24')
    def fetch(url, *a):
        if 'galaxy' in url or '%DA%AF%D9%84%DA%A9%D8%B3' in url or 'S24' in url.upper(): raise RuntimeError('down')
        return PAGES['meta'], []
    pipeline._save({}); ps, st = pipeline.process_source(SRC, CFG, [P2, P], None, fetch)
    assert [x['productId'] for x in ps] == ['p1'] and st['reasons'] == {'network': 1} and st['state'] == 'ok'
def test_robots_block_not_retried():
    n = []
    def blocked(*a): n.append(1); raise PermissionError('blocked by robots.txt')
    pipeline._save({}); run(None, fetch=blocked); assert len(n) == 1
def test_drift_flag():
    pipeline._save({}); run(PAGES['jsonld'])
    ps, st = run(PAGES['dom']); assert st['strategy'] == 'dom' and st['drift'] is True
    ps, st = run(PAGES['dom']); assert st['drift'] is False

def test_parallel_sources_do_not_corrupt_health():
    from concurrent.futures import ThreadPoolExecutor
    pipeline._save({}); srcs = [dict(name=f's{i}', enabled=True, searchUrl='http://x/{q}', currency='IRT') for i in range(8)]
    with ThreadPoolExecutor(8) as ex: list(ex.map(lambda s: [pipeline.process_source(s, CFG, [P], None, lambda *a: (PAGES['meta'], [])) for _ in range(5)], srcs))
    assert set(pipeline._st()) == {f's{i}' for i in range(8)}

def _two_page(visible):
    base = '<script type="application/ld+json">{"@type":"Product","name":"%s","url":"http://x/p/1","offers":{"price":"5000000","priceCurrency":"IRT"}}</script>' % T
    return lambda url, *a: ((base, []) if '/p/1' not in url else (f'<h1>x</h1><p>{visible}</p>', []))
def test_runtime_price_confirmed_or_flagged_against_seller_page():
    pipeline._save({}); ps, _ = pipeline.process_source(SRC, CFG, [P], None, _two_page('قیمت ۵,۰۰۰,۰۰۰ تومان')); assert ps[0]['validity'] == 'verified'
    ps, _ = pipeline.process_source(SRC, CFG, [P], None, _two_page('قیمت ۶,۵۰۰,۰۰۰ تومان')); assert ps[0]['validity'] == 'review'  # mismatch -> flagged, excluded from averages
    ps, _ = pipeline.process_source(SRC, CFG, [P], None, _two_page('بدون قیمت قابل خواندن')); assert ps[0]['validity'] == 'likely'  # nothing to compare -> stays unconfirmed
def test_rial_vs_toman_not_confused():
    pipeline._save({}); f = lambda url, *a: (('<script type="application/ld+json">{"@type":"Product","name":"%s","url":"http://x/p/1","offers":{"price":"50000000","priceCurrency":"IRR"}}</script>' % T, []) if '/p/1' not in url else ('<p>۵,۰۰۰,۰۰۰ تومان</p>', []))
    ps, _ = pipeline.process_source(SRC, CFG, [P], None, f); assert ps[0]['validity'] == 'verified'  # 50,000,000 rial == 5,000,000 toman
