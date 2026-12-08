"""Resilient per-source pipeline: multi-strategy extraction chain, last-good cache, retries, circuit breaker, drift + health reporting.
Per-source override: crawler/connectors/<name>.py may define extract(html, url, xhr) -> offers (auto-discovered, no core change)."""
import json, re, time, pathlib, importlib
from datetime import datetime, timezone
from urllib.parse import quote
from bs4 import BeautifulSoup
import core, comments
REVIEWS = []  # summaries collected by process_source; written by run.py
STATE = pathlib.Path(__file__).resolve().parent.parent / 'state'
core_toman = lambda o: o['amount'] / 10 if o['currency'] == 'IRR' else o['amount']
NAME_K, PRICE_K = ('title_fa', 'name', 'title', 'fa_title'), ('selling_price', 'final_price', 'sale_price', 'min_price', 'price', 'amount')
D = {c: str(i) for i, c in enumerate(core.FA)} | {c: str(i) for i, c in enumerate(core.AR)}
def num(v):
    if isinstance(v, dict):
        for k in PRICE_K:
            if k in v and (r := num(v[k])): return r
        return None
    try: return float(''.join(D.get(c, c) for c in str(v)).replace(',', '').replace('٬', '')) if not isinstance(v, bool) else None
    except Exception: return None
def mk(title, amount, cur, url, stock='unknown'): return dict(title=title, amount=amount, currency=cur, url=url, stock=stock, rating=None, reviews=None)

def walk(o, url, cur, out):
    if isinstance(o, dict):
        name = next((o[k] for k in NAME_K if isinstance(o.get(k), str)), None); pr = next((num(o[k]) for k in PRICE_K if k in o and num(o[k])), None)
        if name and pr and pr > 0: out.append(mk(name, pr, cur, url))
        for v in o.values(): walk(v, url, cur, out)
    elif isinstance(o, list):
        for v in o: walk(v, url, cur, out)
    return out
def s_jsonld(html, url, xhr, cur): return core.extract_offers(html, url)
def s_embedded(html, url, xhr, cur):
    out = []
    for t in BeautifulSoup(html, 'html.parser').find_all('script'):
        txt = (t.string or '').strip()
        if t.get('type') == 'application/json' or t.get('id') == '__NEXT_DATA__': src = txt
        elif (m := re.search(r'__(?:INITIAL|PRELOADED)_STATE__\s*=\s*(\{.*\})\s*;?\s*$', txt, re.S)): src = m.group(1)
        else: continue
        try: walk(json.loads(src), url, cur, out)
        except Exception: pass
    return out
def s_meta(html, url, xhr, cur):
    s = BeautifulSoup(html, 'html.parser'); g = lambda *n: next((m['content'] for x in n for m in s.find_all('meta', attrs={'property': x}) if m.get('content')), None)
    p, t = num(g('product:price:amount', 'og:price:amount')), g('og:title')
    c = (g('product:price:currency', 'og:price:currency') or cur or '').upper(); c = 'IRT' if c in ('IRT', 'TOMAN') else 'IRR' if c in ('IRR', 'RIAL') else cur
    return [mk(t, p, c, url)] if p and t else []
def s_xhr(html, url, xhr, cur):
    out = []
    for body in xhr or []: walk(body, url, cur, out)
    return out
def visible_prices(html):  # [(toman, unit)] for every '<number> تومان|ریال' in the page's visible text
    out = []
    for m in PRICE_RE.finditer(BeautifulSoup(html, 'html.parser').get_text(' ', strip=True)):
        n = num(m.group(1))
        if n: out.append((n / 10 if m.group(2) == 'ریال' else n, m.group(2)))
    return out
PRICE_RE = re.compile(r'([0-9۰-۹٠-٩][0-9۰-۹٠-٩,٬]{3,})\s*(تومان|ریال)')
def s_dom(html, url, xhr, cur):  # last resort, product pages only: first price-with-unit next to the h1
    s = BeautifulSoup(html, 'html.parser'); h = s.find('h1'); m = PRICE_RE.search(s.get_text(' ', strip=True))
    return [mk(h.get_text(' ', strip=True), num(m.group(1)), 'IRT' if m.group(2) == 'تومان' else 'IRR', url)] if h and m else []
STRATEGIES = [('jsonld', s_jsonld), ('embedded', s_embedded), ('meta', s_meta), ('xhr', s_xhr), ('dom', s_dom)]

def fetch_page(url, cfg, session, render):
    """-> (html, [json bodies captured from the page's own network calls]). Honors robots.txt + per-host delay."""
    if not render or os.environ.get('GHEYMATO_NO_RENDER'): return core.fetch_html(url, cfg, session, False), []  # NO_RENDER: for devices without a browser (e.g. Termux)
    core.require_robots(url, cfg['userAgent'], session)
    core.polite_wait(url, cfg['delaySeconds']); from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(user_agent=cfg['userAgent'], locale='fa-IR'); bodies = []
        def on(r):
            try:
                if 'json' in (r.headers.get('content-type') or ''): bodies.append(r.json())
            except Exception: pass
        pg.on('response', on); pg.goto(url, wait_until='networkidle', timeout=45000); html = pg.content(); b.close(); return html, bodies

import threading, os
_LOCK = threading.Lock()
def verified_names():
    try: return {k for k, v in json.loads((STATE / 'verified.json').read_text()).items() if v}
    except Exception: return set()
def is_active(src):  # ONE rule: `enabled` is only a manual kill-switch (default on); activation itself comes from a passed verification
    return src.get('enabled', True) is not False and src['name'] in verified_names()
def _st():
    f = STATE / 'health.json'
    try: return json.loads(f.read_text())
    except Exception: return {}  # missing or corrupt -> start clean, never crash the crawl
def _save(d):  # atomic write: readers never see a half-written file
    STATE.mkdir(parents=True, exist_ok=True); tmp = STATE / f'health.{os.getpid()}.{threading.get_ident()}.tmp'
    tmp.write_text(json.dumps(d, ensure_ascii=False)); os.replace(tmp, STATE / 'health.json')
def _get(name):
    with _LOCK: return _st().setdefault(name, dict(fails=0, openUntil=0, strategy=None))
def _put(name, h):  # sources run in parallel: update ONLY this source's key under a lock (no lost updates)
    with _LOCK: d = _st(); d[name] = h; _save(d)
def extract(src, product, html, url, xhr, prefer=None):
    """Try strategies (preferred first); first one yielding offers that MATCH the product wins. -> (prices, strategy, tried)"""
    try: custom = importlib.import_module(f"connectors.{src['name']}").extract
    except ImportError: custom = None
    order = ([('custom', lambda h, u, x, c: custom(h, u, x))] if custom else []) + sorted(STRATEGIES, key=lambda s: s[0] != prefer)
    for name, fn in order:
        try:
            offers = [dict(o, currency=o['currency'] or src.get('currency')) for o in fn(html, url, xhr, src.get('currency'))]
            ps = core.to_prices(product, src['name'], offers)
            if ps: return ps, name
        except Exception: continue
    return [], None

CHALLENGE = re.compile(r'captcha|just a moment|cf-challenge|access denied|verify you are human', re.I)
LAST_DETAIL = {}  # (source, product) -> short error text, for reports
def kind_of(e):
    import requests
    if isinstance(e, requests.HTTPError): return f"http_{e.response.status_code}" if e.response is not None else 'http_error'
    return 'network'
def one(src, cfg, p, session, fetch, prefer):
    """One product on one source, fully isolated: -> (prices, strategy, failure_kind|None, url). Never raises."""
    url = src['searchUrl'].format(q=quote(f"{p['brand']} {p['model']}".strip()))
    for attempt in range(2):
        try: html, xhr = fetch(url, cfg, session, src.get('render', False))
        except PermissionError as e:  # reported, never retried or bypassed; 'unreachable' = robots.txt itself could not be read
            LAST_DETAIL[(src['name'], p['id'])] = str(e); return [], None, ('robots_unreachable' if 'unreachable' in str(e) else 'robots_blocked'), url
        except Exception as e:
            if attempt: LAST_DETAIL[(src['name'], p['id'])] = f'{type(e).__name__}: {e}'[:200]; return [], None, kind_of(e), url
            continue
        try: got, strat = extract(src, p, html, url, xhr, prefer)
        except Exception: got, strat = [], None
        if got: return got, strat, None, url
        return [], None, ('challenge_page' if CHALLENGE.search(html or '') else 'no_match'), url
def process_source(src, cfg, products, session, fetch=fetch_page, now=time.time):
    st = dict(name=src['name'], state='disabled', lastRun=None, prices=0, strategy=None, drift=False, successRate=None, circuit='closed', reasons={}, byProduct={})
    h = _get(src['name'])
    if not src.get('enabled'): return [], st
    if h['openUntil'] > now(): st.update(state='error', circuit='open', reasons={'circuit_open': 1}, byProduct={p['id']: 'circuit_open' for p in products}, error='circuit open (cooldown after repeated failures)'); return [], st
    prev, prices, ok, reasons = h['strategy'], [], 0, {}; st.update(state='ok', lastRun=datetime.now(timezone.utc).isoformat())
    for p in products:
        got, strat, kind, url = one(src, cfg, p, session, fetch, h['strategy']); st['byProduct'][p['id']] = kind or 'ok'
        if kind: reasons[kind] = reasons.get(kind, 0) + 1; continue
        ok += 1; prices += got; st['drift'] |= bool(prev and strat != prev); h['strategy'] = st['strategy'] = strat
        pu = next((x['sourceUrl'] for x in got if x.get('sourceUrl') and x['sourceUrl'] != url), None)
        if pu and src.get('reviews', True):  # second hop: product page -> comments; failure never affects prices
            try:
                ph, px = fetch(pu, cfg, session, src.get('render', False)); vis = visible_prices(ph)
                for x in got:  # confirm against the seller's own product page: match -> 'verified', visible prices but no match -> 'review'
                    if x.get('sourceUrl') == pu and vis: x['validity'] = 'verified' if any(abs(t - core_toman(x)) < 1 for t, _ in vis) else 'review'
                rv = comments.extract_reviews(ph, px)
                if rv: REVIEWS.append(comments.summarize(p['id'], src['name'], pu, rv))
            except Exception: pass
    st.update(prices=len(prices), successRate=round(ok / max(1, len(products)), 2), reasons=reasons, state='ok' if ok else 'error')
    h['fails'] = 0 if (ok or 'no_match' in reasons) else h['fails'] + 1  # page reachable but product absent is not a failure
    if h['fails'] >= 3: h['openUntil'] = now() + 6 * 3600
    if reasons: st['error'] = ', '.join(f'{k}×{n}' for k, n in reasons.items())
    _put(src['name'], h); return prices, st
