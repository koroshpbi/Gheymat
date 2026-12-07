"""python crawler/diagnose.py "iphone 16 pro max" -> for each enabled source, WHY it works or not (robots / HTTP code / network / challenge page / no match)."""
import sys, pathlib, requests; sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run, pipeline
q = sys.argv[1] if len(sys.argv) > 1 else 'iphone 16 pro max'; cfg = run.load_cfg(); s = requests.Session()
for src in cfg['sources']:
    if not src.get('enabled'): print(f"{src['name']}: disabled"); continue
    got, strat, kind, url = pipeline.one(src, cfg, dict(id='diag', brand='', model=q), s, pipeline.fetch_page, None)
    print(f"{src['name']}: {'OK via ' + strat + ' (' + str(len(got)) + ' prices)' if not kind else 'FAIL ' + kind}  {url}")
