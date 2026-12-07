import sys, json, pathlib, tempfile, threading; sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'crawler'))
import work_queue as q, run, core, pipeline
pipeline.STATE = pathlib.Path(tempfile.mkdtemp()); pipeline._save({})
activate = lambda *n: (pipeline.STATE / 'verified.json').write_text(json.dumps({x: True for x in n}))
CFG = {'sources': [{'name': 'a'}]}; pid = lambda t: q.slug(' '.join(core.tokens(t)))
class FakeApi:
    def __init__(s, reqs): s.reqs, s.log = reqs, []
    def reap(s): pass
    def claim(s, n): return s.reqs[:n]
    def mark(s, ids, st, error=None): s.log.append((tuple(ids), st, error))
def fake(by, prices=()): return lambda c, ps: (list(prices), [{'name': 'a', 'byProduct': by}], {})
def test_dedupes_and_registers_only_found_products():
    activate('a'); api = FakeApi([{'id': 'a', 'query': 'آیفون ۱۶'}, {'id': 'b', 'query': 'ايفون 16'}, {'id': 'c', 'query': 'گوشی x'}]); got = {}
    n = q.process(api, cfg=CFG, crawl=fake({pid('آیفون ۱۶'): 'ok', pid('گوشی x'): 'no_match'}, [dict(productId=pid('آیفون ۱۶'), source='a')]), write=lambda ps, *a: got.update(ids=[p['id'] for p in ps]))
    assert n == 2 and got['ids'] == [pid('آیفون ۱۶')]  # the unknown, price-less query is NOT registered as a product
    assert {l[0][0]: l[1:] for l in api.log} == {'a': ('done', None), 'b': ('done', None), 'c': ('done', 'no_results')}
def test_each_request_gets_its_own_result():  # one batch, three different outcomes
    activate('a'); api = FakeApi([{'id': 'r1', 'query': 'aaa bbb'}, {'id': 'r2', 'query': 'ccc ddd'}, {'id': 'r3', 'query': 'eee fff'}])
    q.process(api, cfg=CFG, crawl=fake({pid('aaa bbb'): 'ok', pid('ccc ddd'): 'challenge_page', pid('eee fff'): 'robots_blocked'}, [dict(productId=pid('aaa bbb'), source='a')]), write=lambda *a: None)
    assert {l[0][0]: l[1:] for l in api.log} == {'r1': ('done', None), 'r2': ('failed', 'all_sources_failed:challenge_page'), 'r3': ('failed', 'all_sources_failed:robots_blocked')}
def test_captcha_is_never_reported_as_no_results():
    assert q.outcome(['challenge_page']) == ('failed', 'all_sources_failed:challenge_page') and q.outcome(['challenge_page', 'no_match'])[1] == 'no_results'
def test_no_active_source_fails_fast():
    activate(); api = FakeApi([{'id': 'a', 'query': 'abc def'}]); q.process(api, cfg=CFG); assert api.log == [(('a',), 'failed', 'no_sources_enabled')]
def test_manual_kill_switch_overrides_verification():
    activate('a'); assert pipeline.is_active({'name': 'a'}) and not pipeline.is_active({'name': 'a', 'enabled': False}) and not pipeline.is_active({'name': 'never_verified'})
def test_crawler_crash_marks_failed():
    activate('a'); api = FakeApi([{'id': 'a', 'query': 'abc def'}])
    def boom(*a): raise RuntimeError('x')
    try: q.process(api, cfg=CFG, crawl=boom, write=None)
    except RuntimeError: pass
    assert api.log[-1][1] == 'failed'
def test_failed_search_keeps_previous_prices():
    d = pathlib.Path(tempfile.mkdtemp()); old = dict(productId='n', source='s1', amount=5, currency='IRT', checkedAt='2026-12-01T00:00:00+00:00')
    (d / 'prices.json').write_text(json.dumps([old, dict(productId='other', source='s1', amount=1)]))
    run.merge_write([{'id': 'n'}], [dict(productId='n', source='s2', amount=7)], [], {}, out=d)
    assert {(p['productId'], p['source']): p['amount'] for p in json.loads((d / 'prices.json').read_text())} == {('n', 's1'): 5, ('n', 's2'): 7, ('other', 's1'): 1}
    run.merge_write([{'id': 'n'}], [dict(productId='n', source='s1', amount=9)], [], {}, out=d)
    assert {(p['productId'], p['source']): p['amount'] for p in json.loads((d / 'prices.json').read_text())}[('n', 's1')] == 9
