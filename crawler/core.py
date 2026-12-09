"""Gheymato crawler core: polite fetch (robots.txt + per-host delay), JSON-LD price extraction, validation, outlier flagging."""
import json, re, time, statistics, urllib.robotparser as rp
from datetime import datetime, timezone
from urllib.parse import urlparse
from bs4 import BeautifulSoup

FA, AR = '۰۱۲۳۴۵۶۷۸۹', '٠١٢٣٤٥٦٧٨٩'
ALIAS = {'آیفون': 'iphone', 'ایفون': 'iphone', 'سامسونگ': 'samsung', 'شیائومی': 'xiaomi', 'پرو': 'pro', 'مکس': 'max', 'اپل': 'apple'}
def tokens(s):
    s = re.sub('[\u064B-\u065F\u0670\u200C\u200D\u0640]', ' ', s or '').replace('ي', 'ی').replace('ك', 'ک')
    s = ''.join(str(FA.index(c)) if c in FA else str(AR.index(c)) if c in AR else c for c in s).lower()
    return [ALIAS.get(t, t) for t in re.split(r'[^\w]+', s) if t]

NOT_CASH = {'اقساطی', 'قسطی', 'قسط', 'اجاره', 'رهن'}  # installment / rent listings are not a purchase price
VARIANT, STOP = {'max', 'plus', 'ultra', 'mini', 'lite', 'pro', 'se', 'fe'}, {'phone', 'قیمت', 'خرید', 'گوشی', 'موبایل'}
def matches(product, title):
    """Every model token must be in the title (brand optional: shops often omit it); variant words must agree exactly."""
    need = [t for t in tokens(product['model']) if t not in STOP]; have = set(tokens(title))
    return bool(need) and not (NOT_CASH & have) and all(t in have for t in need) and (VARIANT & have) == (VARIANT & set(need))

_robots, _last, ROBOTS_WHY = {}, {}, {}
def allowed(url, ua, session):
    """robots.txt check. ROBOTS_WHY[host] says WHY: 'ok' | 'unreachable: HTTP 403' | 'unreachable: <ExcName>'. Unreachable => treated as disallowed (conservative)."""
    u = urlparse(url); host = u.netloc
    if host not in _robots:
        p = rp.RobotFileParser()
        try:
            r = session.get(f'{u.scheme}://{host}/robots.txt', timeout=15, headers={'User-Agent': ua})
            if r.status_code == 200: p.parse(r.text.splitlines()); ROBOTS_WHY[host] = 'ok'
            elif r.status_code == 404: p.parse(['User-agent: *', 'Disallow:']); ROBOTS_WHY[host] = 'ok'
            else: p.parse(['User-agent: *', 'Disallow: /']); ROBOTS_WHY[host] = f'unreachable: HTTP {r.status_code}'
        except Exception as e: p.parse(['User-agent: *', 'Disallow: /']); ROBOTS_WHY[host] = f'unreachable: {type(e).__name__}'
        _robots[host] = p
    return _robots[host].can_fetch(ua, url)
def require_robots(url, ua, session):
    if not allowed(url, ua, session):
        why = ROBOTS_WHY.get(urlparse(url).netloc, 'ok')
        raise PermissionError('robots.txt ' + why if why.startswith('unreachable') else 'blocked by robots.txt')

def polite_wait(url, delay):
    host = urlparse(url).netloc; w = _last.get(host, 0) + delay - time.time()
    if w > 0: time.sleep(w)
    _last[host] = time.time()

def fetch_html(url, cfg, session, render=False):
    ua = cfg['userAgent']
    require_robots(url, ua, session)
    polite_wait(url, cfg['delaySeconds'])
    if render:
        from playwright.sync_api import sync_playwright  # lazy import
        with sync_playwright() as pw:
            b = pw.chromium.launch(); pg = b.new_page(user_agent=ua, locale='fa-IR')
            pg.goto(url, wait_until='networkidle', timeout=45000); html = pg.content(); b.close(); return html
    r = session.get(url, timeout=30, headers={'User-Agent': ua, 'Accept-Language': 'fa-IR,fa;q=0.9'}); r.raise_for_status(); return r.text

def _walk(o):
    if isinstance(o, list):
        for x in o: yield from _walk(x)
    elif isinstance(o, dict):
        yield o
        for k in ('@graph', 'itemListElement', 'item'): 
            if k in o: yield from _walk(o[k])

def extract_offers(html, page_url):
    """Returns [{title, amount, currency, url, stock, rating, reviews}] from schema.org JSON-LD. No site-specific selectors."""
    out = []
    for tag in BeautifulSoup(html, 'html.parser').find_all('script', type='application/ld+json'):
        try: data = json.loads(tag.string or '')
        except Exception: continue
        for n in _walk(data):
            t = n.get('@type'); t = t if isinstance(t, list) else [t]
            if 'Product' not in t or not n.get('name'): continue
            offers = n.get('offers') or {}
            for o in (offers if isinstance(offers, list) else [offers]):
                price = o.get('price') or o.get('lowPrice')
                try: amount = float(str(price).replace(',', ''))
                except Exception: continue
                cur = str(o.get('priceCurrency', '')).upper(); cur = 'IRT' if cur in ('IRT', 'TOMAN', 'TMN') else 'IRR' if cur in ('IRR', 'RIAL') else None
                stock = 'in' if 'InStock' in str(o.get('availability')) else 'out' if 'OutOfStock' in str(o.get('availability')) else 'unknown'
                rt = n.get('aggregateRating') or {}
                out.append(dict(title=n['name'], amount=amount, currency=cur, url=o.get('url') or n.get('url') or page_url, stock=stock,
                                rating=rt.get('ratingValue'), reviews=rt.get('reviewCount') or rt.get('ratingCount')))
    return out

def to_prices(product, source, offers, city=None):
    now = datetime.now(timezone.utc).isoformat(); res = []
    for o in offers:
        if not o['currency'] or o['amount'] <= 0 or not matches(product, o['title']): continue  # no guessing currency
        res.append(dict(productId=product['id'], amount=o['amount'], currency=o['currency'], source=source, sourceUrl=o['url'], checkedAt=now, title=o['title'],
                        validity='likely', kind='store', city=city, stock=o['stock'], _rating=o['rating'], _reviews=o['reviews']))
    return res

def flag_outliers(prices):
    """Mark prices far from the median (per product) as 'review'; drop exact duplicates (same source+url+amount)."""
    seen, uniq = set(), []
    for p in prices:
        k = (p['productId'], p['source'], p['sourceUrl'], p['amount'])
        if k not in seen: seen.add(k); uniq.append(p)
    by = {}
    for p in uniq: by.setdefault(p['productId'], []).append(p)
    for ps in by.values():
        if len(ps) < 3: continue
        med = statistics.median(p['amount'] / (10 if p['currency'] == 'IRR' else 1) for p in ps)
        for p in ps:
            v = p['amount'] / (10 if p['currency'] == 'IRR' else 1)
            if v < med * 0.5 or v > med * 2: p['validity'] = 'review'
    return uniq
