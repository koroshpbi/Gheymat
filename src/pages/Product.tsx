import { Data, stats, fmt, fmtDate } from '../lib/data';
import PriceTable from './PriceTable';
import Reviews from './Reviews';
export default function Product({ data, id }: { data: Data; id: string }) {
  const p = data.products.find(x => x.id === id);
  if (data.loading) return <p className="muted">در حال بارگذاری…</p>;
  if (!p) return <div className="card empty">محصول پیدا نشد. <a href="#/search">بازگشت به جست‌وجو</a></div>;
  const prices = data.prices.filter(x => x.productId === id), s = stats(prices);
  const last = prices.map(x => x.checkedAt).sort().pop() ?? null;
  return (<>
    <div className="card pinfo">{p.image && <img src={p.image} alt={p.name} loading="lazy" />}<div><h1>{p.name}</h1><p className="muted">{p.brand} · {p.model}</p></div></div>
    <div className="stats"><div className="card"><small>ارزان‌ترین معتبر</small><b>{s ? fmt(s.min) : '—'}</b></div><div className="card"><small>گران‌ترین معتبر</small><b>{s ? fmt(s.max) : '—'}</b></div><div className="card"><small>میانگین</small><b>{s ? fmt(s.avg) : '—'}</b></div></div>
    <p className="muted">آخرین بررسی: {fmtDate(last)}. قیمت‌های قدیمی‌تر از ۷۲ ساعت در محاسبات نمی‌آیند. نمودار تغییرات در مرحله ۵ اضافه می‌شود (نیاز به تاریخچه‌ی واقعی).</p>
    {p.specs && <div className="card"><h3>مشخصات فنی</h3>{Object.entries(p.specs).map(([k, v]) => <p key={k} className="spec"><span>{k}</span><b>{v}</b></p>)}</div>}
    <PriceTable prices={prices} />
    <Reviews list={data.reviews[id] ?? []} />
  </>);
}
