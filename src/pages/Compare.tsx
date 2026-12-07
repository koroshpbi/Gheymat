import { Data, stats, fmt } from '../lib/data';
export default function Compare({ data }: { data: Data }) {
  const rows = data.products.map(p => ({ p, s: stats(data.prices.filter(x => x.productId === p.id)) })).filter(x => x.s && x.s.n >= 2);
  return (<><h1>مقایسه قیمت</h1>
    {data.loading ? <p className="muted">در حال بارگذاری…</p> : rows.length === 0
      ? <div className="card empty">کالایی با حداقل دو قیمت فروشگاهی معتبر وجود ندارد. مقایسه فقط روی قیمت‌های واقعی و تازه انجام می‌شود.</div>
      : rows.map(({ p, s }) => <a key={p.id} className="card row" href={'#/p/' + encodeURIComponent(p.id)}><span>{p.name}</span><b>{fmt(s!.min)} تا {fmt(s!.max)} تومان</b><small>اختلاف: {fmt(s!.max - s!.min)} تومان · {s!.n} فروشگاه</small></a>)}</>);
}
