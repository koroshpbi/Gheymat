"""python crawler/diagnose.py "iphone 13"   (Termux/no browser: GHEYMATO_NO_RENDER=1 python crawler/diagnose.py "iphone 13")
One polite probe per candidate source: can robots.txt be read? does it allow the search path? what does the search page answer? Reports facts only."""
import sys, re, pathlib, requests; from urllib.parse import quote, urlparse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import core, run
CH = re.compile(r'captcha|just a moment|cf-challenge|access denied|verify you are human', re.I)
q = sys.argv[1] if len(sys.argv) > 1 else 'iphone 13'; cfg = run.load_cfg(); ua = cfg['userAgent']
for src in cfg['sources']:
    s = requests.Session(); url = src['searchUrl'].format(q=quote(q)); u = urlparse(url); print(f"\n== {src['name']}  {url}")
    try: r = s.get(f'{u.scheme}://{u.netloc}/robots.txt', timeout=20, headers={'User-Agent': ua}); print(f' robots.txt: HTTP {r.status_code}, {len(r.text)} bytes')
    except Exception as e: print(f' robots.txt: FAILED {type(e).__name__}: {str(e)[:150]}'); continue
    if not core.allowed(url, ua, s): print(f" search path: NOT allowed ({core.ROBOTS_WHY.get(u.netloc)}) -> not fetched"); continue
    try:
        r = s.get(url, timeout=30, headers={'User-Agent': ua, 'Accept-Language': 'fa-IR,fa;q=0.9'}); h = r.text
        print(f" search page: HTTP {r.status_code}, {len(h)} bytes, challenge-page: {bool(CH.search(h))}, ld+json blocks: {h.count('application/ld+json')}, JSON-LD products: {len(core.extract_offers(h, url))}")
    except Exception as e: print(f' search page: FAILED {type(e).__name__}: {str(e)[:150]}')
