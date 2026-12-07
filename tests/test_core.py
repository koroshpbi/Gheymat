import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'crawler'))
import core
HTML = '''<script type="application/ld+json">{"@type":"Product","name":"گوشی اپل آیفون ۱۶ پرو مکس","url":"https://s.ir/a",
"offers":{"@type":"Offer","price":"۹۵,۰۰۰,۰۰۰","priceCurrency":"IRR","availability":"https://schema.org/InStock"},"aggregateRating":{"ratingValue":"4.5","reviewCount":"12"}}</script>
<script type="application/ld+json">{"@graph":[{"@type":"Product","name":"Apple iPhone 16 Pro","offers":{"price":"60000000","priceCurrency":"IRT"}}]}</script>'''
P = dict(id='iphone-16-pro-max', brand='اپل', model='iphone 16 pro max')
def test_extract():
    o = core.extract_offers(HTML.replace('۹۵,۰۰۰,۰۰۰', '95000000'), 'u'); assert len(o) == 2 and o[0]['currency'] == 'IRR' and o[0]['stock'] == 'in' and o[0]['reviews'] == '12'
def test_variant_not_confused():
    assert core.matches(P, 'گوشی آیفون 16 پرو مکس اپل') and not core.matches(P, 'Apple iPhone 16 Pro')
def test_unknown_currency_skipped():
    assert core.to_prices(P, 's', [dict(title='اپل iphone 16 pro max', amount=5, currency=None, url='u', stock='in', rating=None, reviews=None)]) == []
def test_outlier_and_dupes():
    mk = lambda a, u: dict(productId='x', source='s', sourceUrl=u, amount=a, currency='IRT', validity='likely')
    r = core.flag_outliers([mk(100, 'a'), mk(100, 'a'), mk(105, 'b'), mk(95, 'c'), mk(900, 'd')])
    assert len(r) == 4 and [p['validity'] for p in r if p['amount'] == 900] == ['review']
