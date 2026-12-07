import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'crawler'))
import comments as c
LD = '<script type="application/ld+json">{"@type":"Product","name":"x","review":[{"@type":"Review","reviewBody":"کیفیت عالی بود و ارسال سریع، راضی هستم","reviewRating":{"ratingValue":5}},{"@type":"Review","reviewBody":"باتری ضعیف است و پشیمان شدم از خرید","reviewRating":{"ratingValue":1}}]}</script>'
def test_jsonld_and_sentiment():
    r = c.extract_reviews(LD); assert len(r) == 2; s = c.summarize('p', 's', 'u', r)
    assert s['sentiment'] == {'pos': 1, 'neg': 1, 'neu': 0} and any(a['aspect'] == 'باتری' and a['neg'] == 1 for a in s['aspects'])
def test_negation(): assert c.sentiment('کیفیتش خوب نیست') == 'neg' and c.sentiment('خیلی خوبه') == 'pos'
def test_xhr_and_dom_and_dedupe():
    x = [{'data': {'comments': [{'body': 'ارسال خیلی دیر بود و ضعیف', 'rate': 2, 'created_at': '1405'}, {'body': 'ارسال خیلی دیر بود و ضعیف', 'rate': 2}]}}]
    assert len(c.extract_reviews('<html/>', x)) == 1
    assert len(c.extract_reviews('<div class="comment-item">این گوشی واقعا عالی است و راضیم</div><div class="comment-item">کوتاه</div>')) == 1
