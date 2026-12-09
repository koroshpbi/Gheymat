"""python crawler/run.py -> crawl configured products. Results are MERGED into public/data (other products are kept)."""
import json, pathlib, sys, requests
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import core, pipeline, discovery
ROOT = pathlib.Path(__file__).resolve().parent.parent; OUT = ROOT / 'public' / 'data'
def load_cfg():
    d = pathlib.Path(__file__).parent; cfg = json.loads((d / 'sources.json').read_text(encoding='utf-8'))
    if not cfg.get('products'): cfg['products'] = json.loads((d / 'products.json').read_text(encoding='utf-8'))  # product registry
    return cfg
def active_sources(cfg): return [s for s in cfg['sources'] if pipeline.is_active(s)]
def crawl(cfg, products):
    pipeline.REVIEWS.clear(); s = requests.Session(); prices, status = [], []
    with ThreadPoolExecutor(max_workers=4) as ex:  # sources in parallel; each source sequential + polite
        for ps, st in ex.map(lambda src: pipeline.process_source(dict(src, enabled=pipeline.is_active(src)), cfg, products, s), cfg['sources']): prices += ps; status.append(st)
    if discovery.enabled():  # Google-like discovery for each product, any store that shows up
        for p in products:
            try: dp, by = discovery.discover(p, cfg, s)
            except Exception as e: status.append(dict(name='web-search', state='error', lastRun=None, prices=0, reasons={type(e).__name__: 1}, byProduct={p['id']: 'network'}, error=f'search failed: {type(e).__name__}')); continue
            prices += dp
            for d, kinds in by.items():
                bad = [k for k in kinds if k != 'ok']; status.append(dict(name=f'web:{d}', state='ok' if 'ok' in kinds else 'error', lastRun=None, prices=sum(x['source'] == d for x in dp), reasons={k: bad.count(k) for k in set(bad)}, byProduct={p['id']: 'ok' if 'ok' in kinds else bad[0]}))
    prices = core.flag_outliers(prices)
    for p in prices: p.pop('_rating', None); p.pop('_reviews', None)
    rv = {}
    for x in pipeline.REVIEWS: rv.setdefault(x['productId'], []).append(x)
    return prices, status, rv
def _read(name, default):
    f = OUT / name; return json.loads(f.read_text(encoding='utf-8')) if f.exists() else default
def merge_write(products, prices, status, reviews, out=None):
    global OUT; OUT = out or OUT; OUT.mkdir(parents=True, exist_ok=True); ids = {p['id'] for p in products}
    fresh = {(x['productId'], x['source']) for x in prices}  # only (product, source) pairs that succeeded now are replaced
    keep = lambda lst: [x for x in lst if x.get('productId', x.get('id')) not in ids]
    keep_old = [x for x in _read('prices.json', []) if x['productId'] not in ids or (x['productId'], x['source']) not in fresh]
    w = lambda n, d: (OUT / n).write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    w('prices.json', keep_old + prices); w('products.json', keep(_read('products.json', [])) + products)
    rv = _read('reviews.json', {}); [rv.__setitem__(k, v) for k, v in reviews.items()]; w('reviews.json', rv)  # reviews of failed products stay
    errors = [f"{x['name']}: {x['error']}" for x in status if x.get('error')]
    w('status.json', dict(discovery='on' if discovery.enabled() else 'off: TINYFISH_API_KEY missing or empty', engine='not_started' if not any(x['state'] != 'disabled' for x in status) else 'error' if errors else 'idle', updatedAt=datetime.now(timezone.utc).isoformat(), sources=status, errors=errors))
    return errors
def main():
    cfg = load_cfg(); prices, status, rv = crawl(cfg, cfg['products']); errs = merge_write(cfg['products'], prices, status, rv)
    print(f'discovery: {"ON" if discovery.enabled() else "OFF (TINYFISH_API_KEY missing or empty)"}; {len(prices)} prices, {len(errs)} source errors')
if __name__ == '__main__': main()
