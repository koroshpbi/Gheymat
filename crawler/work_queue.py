"""Action-side worker for the search queue (Supabase). Env: SUPABASE_URL, SUPABASE_SERVICE_KEY (GitHub secrets; never in frontend).
Every request ends as done | failed(error code); nothing stays pending/running forever (reaper)."""
import os, sys, hashlib, pathlib, requests
from datetime import datetime, timedelta, timezone
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import core, run, discovery
now = lambda d=0: (datetime.now(timezone.utc) - timedelta(minutes=d)).isoformat()
def slug(norm): return 'q-' + hashlib.sha1(norm.encode()).hexdigest()[:10]
def headers(key):  # new-style keys (sb_secret_…/sb_publishable_…) are not JWTs: send them in `apikey` only; legacy JWT keys also as Bearer
    h = {'apikey': key, 'Content-Type': 'application/json'}
    if not key.startswith('sb_'): h['Authorization'] = 'Bearer ' + key
    return h
class Api:
    def __init__(s, url, key): s.u = url.rstrip('/') + '/rest/v1/search_requests'; s.h = headers(key)
    def _patch(s, params, body): requests.patch(s.u, params=params, json=body, headers=s.h, timeout=30).raise_for_status()
    def pending(s, n): r = requests.get(s.u, params={'status': 'eq.pending', 'order': 'created_at', 'limit': n}, headers=s.h, timeout=30); r.raise_for_status(); return r.json()
    def claim(s, n):  # atomic: only rows still 'pending' flip to 'running'; two workers can never take the same request
        ids = [r['id'] for r in s.pending(n)]
        if not ids: return []
        r = requests.patch(s.u, params={'id': 'in.(%s)' % ','.join(ids), 'status': 'eq.pending'}, json={'status': 'running', 'started_at': now()}, headers={**s.h, 'Prefer': 'return=representation'}, timeout=30); r.raise_for_status(); return r.json()
    def mark(s, ids, status, error=None):
        body = {'status': status, 'error': error}
        if status == 'running': body['started_at'] = now()
        if status in ('done', 'failed'): body['done_at'] = now()
        s._patch({'id': 'in.(%s)' % ','.join(ids)}, body)
    def reap(s):  # never leave a request waiting forever
        s._patch({'status': 'eq.running', 'started_at': 'lt.' + now(30)}, {'status': 'failed', 'error': 'timeout', 'done_at': now()})
        s._patch({'status': 'eq.pending', 'created_at': 'lt.' + now(1440)}, {'status': 'failed', 'error': 'expired', 'done_at': now()})
PRIORITY = ('challenge_page', 'robots_blocked', 'robots_unreachable', 'http_403', 'http_429', 'circuit_open', 'network')
def outcome(kinds):
    """Result of ONE product across all sources -> (status, error). CAPTCHA/blocks are reported precisely, never as 'no results'."""
    kinds = [k for k in kinds if k]
    if 'ok' in kinds: return 'done', None
    if 'no_match' in kinds: return 'done', 'no_results'
    worst = next((k for k in PRIORITY if k in kinds), kinds[0] if kinds else 'no_data')
    return 'failed', f"all_sources_failed:{worst}"
def process(api, crawl=run.crawl, write=run.merge_write, limit=5, cfg=None):
    api.reap(); reqs = api.claim(limit)
    if not reqs: print('queue empty'); return 0
    ids = [r['id'] for r in reqs]; cfg = cfg or run.load_cfg()
    if not run.active_sources(cfg) and not discovery.enabled(): api.mark(ids, 'failed', 'no_sources_enabled'); return 0  # no verified source and no web-search key
    products, pid_of = {}, {}
    for r in reqs:
        n = ' '.join(core.tokens(r['query']))
        if not n: api.mark([r['id']], 'failed', 'invalid_query'); continue
        pid_of[r['id']] = slug(n); products.setdefault(slug(n), dict(id=slug(n), name=r['query'], brand='', model=r['query'], category=''))
    try:
        prices, status, rv = crawl(cfg, list(products.values())); found = {p['productId'] for p in prices}
        write([p for pid, p in products.items() if pid in found], prices, status, rv)  # only products with real prices get registered
    except Exception as e: api.mark(list(pid_of), 'failed', f'crawler_error: {type(e).__name__}'[:200]); raise
    res = {pid: outcome([s.get('byProduct', {}).get(pid) for s in status] + (['ok'] if pid in found else [])) for pid in products}
    for rid, pid in pid_of.items(): api.mark([rid], *res[pid])  # each request gets ITS OWN product's result
    print(f'{len(products)} queries processed'); return len(products)
if __name__ == '__main__': process(Api(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SERVICE_KEY']))
