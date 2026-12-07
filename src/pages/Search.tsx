import { useState } from 'react';
import { CATEGORIES } from '../lib/categories';
import { Data, stats, fmt } from '../lib/data';
import { search } from '../lib/normalize';
import RequestBox from './RequestBox';
export default function Search({ data, q, cat }: { data: Data; q: string; cat: string }) {
  const [text, setText] = useState(q);
  const pool = cat ? data.products.filter(p => p.category === cat) : data.products;
  const res = text.trim() ? search(text, pool).map(x => x.p) : pool;
  return (<>
    <form className="sbox" onSubmit={e => { e.preventDefault(); location.hash = '/search?q=' + encodeURIComponent(text) + (cat ? '&cat=' + cat : ''); }}>
      <input autoFocus value={text} onChange={e => setText(e.target.value)} placeholder="نام کالا، برند یا مدل (فارسی یا انگلیسی)" /><button className="pri">بگرد</button></form>
    {cat && <p className="chip">{CATEGORIES.find(c => c.id === cat)?.name} <a href="#/search">✕</a></p>}
    {data.loading ? <p className="muted">در حال بارگذاری…</p> : data.products.length === 0
      ? <><div className="card empty">پایگاه محصولات هنوز خالی است. جست‌وجو روی داده‌ی محلی اجرا می‌شود و به باز بودن هیچ سایتی وابسته نیست.</div>{text.trim() && <RequestBox query={text.trim()} />}</>
      : res.length === 0 ? <><div className="card empty">نتیجه‌ای پیدا نشد. داده کافی برای این عبارت وجود ندارد.</div>{text.trim() && <RequestBox query={text.trim()} />}</>
      : res.map(p => { const s = stats(data.prices.filter(x => x.productId === p.id)); return (
        <a key={p.id} className="card row" href={'#/p/' + encodeURIComponent(p.id)}><span>{p.name}</span><b>{s ? 'از ' + fmt(s.min) + ' تومان' : 'قیمت معتبر ندارد'}</b><small>{p.brand} · {p.model}</small></a>); })}
  </>);
}
