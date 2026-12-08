"""python crawler/verify.py [source ...]  -- the mandatory REAL per-store test over the product registry (>=10 products).
Per product: found in search? product page opened? price extracted? price equals a price visible on the page (unit-aware)? link valid? currency right?
Writes reports/verification.json (failures included) and state/verified.json. A source becomes active only if >=70% of >=10 products pass ALL checks."""
import sys, json, pathlib, requests
from datetime import datetime, timezone
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import core, pipeline, run
from bs4 import BeautifulSoup
THRESHOLD, MIN_PRODUCTS, CHECKS = 0.7, 10, ('found', 'page_opened', 'price_extracted', 'price_matches_page', 'link_valid', 'currency_ok')
visible_prices = pipeline.visible_prices
def check_product(src, cfg, p, session, fetch=pipeline.fetch_page):
    r = dict(product=p['id'], strategy=None, error=None, url=None, amount_toman=None, **{k: False for k in CHECKS})
    got, strat, kind, _ = pipeline.one(src, cfg, p, session, fetch, None)
    if kind: r['error'] = kind; r['detail'] = pipeline.LAST_DETAIL.get((src['name'], p['id'])); return r
    o = got[0]; r.update(found=True, strategy=strat, url=o.get('sourceUrl'), price_extracted=o['amount'] > 0, amount_toman=core_toman(o))
    try: html, _ = fetch(o['sourceUrl'], cfg, session, src.get('render', False)); r['page_opened'] = True
    except Exception as e: r['error'] = pipeline.kind_of(e) if not isinstance(e, PermissionError) else 'robots_blocked'; return r
    r['link_valid'] = str(o['sourceUrl']).startswith('http')
    unit = 'تومان' if o['currency'] == 'IRT' else 'ریال'
    for toman, u in visible_prices(html):
        if abs(toman - r['amount_toman']) < 1: r['price_matches_page'] = True; r['currency_ok'] = (u == unit); break
    if not r['price_matches_page']: r['error'] = 'price_not_visible_on_page'
    return r
core_toman = pipeline.core_toman
def summarize(records):
    n = len(records); ok = sum(all(r[k] for k in CHECKS) for r in records)
    return dict(tested=n, passed=ok, successRate=round(ok / n, 2) if n else 0, perCheck={k: sum(r[k] for r in records) for k in CHECKS}, verified=n >= MIN_PRODUCTS and ok / n >= THRESHOLD, records=records)
def main(names=None, fetch=pipeline.fetch_page):
    cfg = run.load_cfg(); s = requests.Session(); rep = {}
    for src in cfg['sources']:
        if names and src['name'] not in names: continue
        rep[src['name']] = summarize([check_product(src, cfg, p, s, fetch) for p in cfg['products']])
        x = rep[src['name']]; print(f"{src['name']}: {x['passed']}/{x['tested']} passed all checks -> {'VERIFIED' if x['verified'] else 'NOT verified'}; per-check {x['perCheck']}")
    root = pathlib.Path(__file__).resolve().parent.parent; (root / 'reports').mkdir(exist_ok=True); (root / 'state').mkdir(exist_ok=True)
    (root / 'reports' / 'verification.json').write_text(json.dumps(dict(generatedAt=datetime.now(timezone.utc).isoformat(), sources=rep), ensure_ascii=False, indent=1), encoding='utf-8')
    old = pipeline.verified_names(); done = {k: v['verified'] for k, v in rep.items()}
    (root / 'state' / 'verified.json').write_text(json.dumps({**{k: True for k in old}, **done}), encoding='utf-8'); return rep
if __name__ == '__main__': main(sys.argv[1:] or None)
