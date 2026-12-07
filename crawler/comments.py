"""Reads customer comments from a product page (JSON-LD Review, embedded/XHR JSON, DOM) and summarizes them: counts, rule-based Persian sentiment, per-aspect pros/cons, short attributed samples."""
import json, re
from bs4 import BeautifulSoup
import core
TEXT_K, RATE_K, DATE_K = ('body', 'text', 'comment', 'content', 'reviewBody', 'description'), ('rating', 'rate', 'ratingValue', 'score'), ('date', 'created_at', 'datePublished')
POS = set(core.tokens('عالی خوب عالیه خوبه راضی رضایت باکیفیت سریع ارزشش میارزه پیشنهاد دوستش بهترین قشنگ مناسب'))
NEG = set(core.tokens('بد ضعیف افتضاح بیکیفیت گران خراب مشکل پشیمان نخرید تاخیر کثیف شکسته معیوب بدترین ناراضی'))
NOT = set(core.tokens('نیست نه نمیشه نداره نمی نبود'))
ASPECTS = {'کیفیت': 'کیفیت', 'باتری': 'باتری', 'دوربین': 'دوربین', 'قیمت': 'قیمت', 'ارسال': 'ارسال', 'بسته': 'بسته‌بندی', 'صفحه': 'صفحه‌نمایش', 'سرعت': 'سرعت', 'گارانتی': 'گارانتی', 'صدا': 'صدا'}
def sentiment(text):
    t = core.tokens(text); s = 0
    for i, w in enumerate(t):
        v = 1 if w in POS else -1 if w in NEG else 0
        if v and any(x in NOT for x in t[max(0, i - 2):i + 3]): v = -v
        s += v
    return 'pos' if s > 0 else 'neg' if s < 0 else 'neu'
def _walk(o, out):
    if isinstance(o, dict):
        txt = next((o[k] for k in TEXT_K if isinstance(o.get(k), str) and 12 <= len(o[k]) <= 2000), None)
        if txt and any(k in o for k in RATE_K + DATE_K + ('author', 'user', 'likes', 'title')): out.append(dict(text=txt, rating=next((o[k] for k in RATE_K if k in o and not isinstance(o[k], (dict, list))), None), date=next((o[k] for k in DATE_K if k in o), None)))
        for v in o.values(): _walk(v, out)
    elif isinstance(o, list):
        for v in o: _walk(v, out)
def extract_reviews(html, xhr=None):
    out, soup = [], BeautifulSoup(html, 'html.parser')
    for t in soup.find_all('script'):
        if t.get('type') == 'application/ld+json' or t.get('type') == 'application/json' or t.get('id') == '__NEXT_DATA__':
            try: d = json.loads(t.string or '')
            except Exception: continue
            if t.get('type') == 'application/ld+json':  # schema.org Review: reviewBody is unambiguous
                for n in core._walk(d):
                    for r in ([n] if n.get('@type') == 'Review' else n.get('review') or []):
                        if isinstance(r, dict) and r.get('reviewBody'): out.append(dict(text=r['reviewBody'], rating=(r.get('reviewRating') or {}).get('ratingValue'), date=r.get('datePublished')))
            else: _walk(d, out)
    for b in xhr or []: _walk(b, out)
    if not out:  # DOM fallback: leaf elements whose class says comment/review
        pat = re.compile('comment|review', re.I)
        for el in soup.find_all(class_=pat):
            if not el.find(class_=pat):
                t = el.get_text(' ', strip=True)
                if 15 <= len(t) <= 1500: out.append(dict(text=t, rating=None, date=None))
    seen, res = set(), []
    for r in out:
        k = ' '.join(r['text'].split())[:80]
        if k not in seen: seen.add(k); r['text'] = ' '.join(r['text'].split()); res.append(r)
    return res
def summarize(product_id, source, url, reviews, max_samples=3):
    cnt, asp = {'pos': 0, 'neg': 0, 'neu': 0}, {}
    for r in reviews:
        s = r['sentiment'] = sentiment(r['text']); cnt[s] += 1; tk = set(core.tokens(r['text']))
        for k, label in ASPECTS.items():
            if any(t.startswith(k) for t in tk) and s != 'neu': asp.setdefault(label, {'pos': 0, 'neg': 0})[s] += 1
    samples = [dict(text=r['text'][:220], sentiment=r['sentiment'], rating=r['rating'], date=r['date']) for r in reviews[:max_samples]]
    return dict(productId=product_id, source=source, url=url, count=len(reviews), sentiment=cnt, aspects=[dict(aspect=a, **v) for a, v in sorted(asp.items(), key=lambda x: -(x[1]['pos'] + x[1]['neg']))[:6]], samples=samples)
