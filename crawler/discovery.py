"""Web discovery = what a person does with Google: search -> open each top result -> read the price.
search API -> result URLs (max 2 per domain) -> robots-checked fetch (static first, browser if needed) -> generic extraction
-> strict model match -> price confirmed against the page's visible price ('verified') or flagged ('review'). No per-store connector needed."""
import os, sys, pathlib
from urllib.parse import urlparse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pipeline
API = os.environ.get('TINYFISH_SEARCH_URL', 'https://api.search.tinyfish.ai')  # free tier per its pricing page; check its terms before storing results
MAX_PER_DOMAIN, MAX_URLS = 2, 12
def enabled(): return bool(os.environ.get('TINYFISH_API_KEY'))
dom = lambda u: urlparse(u).netloc.lower().removeprefix('www.')
def search(query, session, base=None, key=None):
    r = session.get(base or API, params={'query': query}, headers={'X-API-Key': key or os.environ['TINYFISH_API_KEY']}, timeout=30); r.raise_for_status()
    return [dict(title=x.get('title') or '', url=x['url'], snippet=x.get('snippet') or '') for x in (r.json().get('results') or []) if str(x.get('url', '')).startswith('http')]
def pick(results, per_domain=MAX_PER_DOMAIN, limit=MAX_URLS):
    n, out = {}, []
    for r in results:
        d = dom(r['url'])
        if n.get(d, 0) >= per_domain: continue
        n[d] = n.get(d, 0) + 1; out.append(r)
        if len(out) >= limit: break
    return out
CLASSIFIEDS = ('divar.ir', 'sheypoor.com')  # private-seller ads, not shop prices -> kind 'seller_claimed', never in store averages
USED = ('استوک', 'کارکرده', 'دست دوم', 'دستدوم', 'used', 'refurbished')
def confirm(got, html, d):
    vis = pipeline.visible_prices(html)
    for x in got:
        x['source'] = d
        if d.endswith(CLASSIFIEDS): x['kind'] = 'seller_claimed'
        x['validity'] = 'verified' if vis and any(abs(t - pipeline.core_toman(x)) < 1 for t, _ in vis) else 'review'  # unconfirmed => excluded from averages
        if any(w in (x.get('title') or '').lower() for w in USED): x['validity'] = 'review'  # used/refurbished is a different product condition
    return got
def read_url(item, product, cfg, session, fetch=pipeline.fetch_page):
    """-> (prices, failure_kind|None). Reports robots blocks / CAPTCHA pages; never bypasses them."""
    url, d, kind = item['url'], dom(item['url']), None
    for render in (False, True):
        try: html, xhr = fetch(url, cfg, session, render)
        except PermissionError as e: return [], ('robots_unreachable' if 'unreachable' in str(e) else 'robots_blocked')
        except Exception as e:
            if render: break  # browser unavailable/failed: keep the static-stage verdict
            return [], pipeline.kind_of(e)
        got, _ = pipeline.extract(dict(name=d), product, html, url, xhr, None)
        if got: return confirm(got, html, d), None
        kind = 'challenge_page' if pipeline.CHALLENGE.search(html or '') else 'no_match'
        if os.environ.get('GHEYMATO_NO_RENDER'): break
    return [], kind or 'no_match'
def discover(product, cfg, session, search_fn=search, fetch=pipeline.fetch_page):
    """-> (prices, {domain: [kinds]}). One product; a failing page never affects the others."""
    prices, by = [], {}
    for it in pick(search_fn(f"{product.get('name') or product['model']} قیمت خرید", session)):
        got, kind = read_url(it, product, cfg, session, fetch); by.setdefault(dom(it['url']), []).append(kind or 'ok'); prices += got
    return prices, by
