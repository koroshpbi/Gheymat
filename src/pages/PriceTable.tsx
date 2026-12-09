import type { Price } from '../lib/types';
import { effective, fmt, fmtDate, toToman } from '../lib/data';
const KIND = { store: 'قیمت فروشگاهی (استخراج‌شده)', seller_claimed: 'قیمت اعلامی فروشنده', user_paid: 'قیمت خرید واقعی مردم (گزارش مردمی)' } as const;
const VAL = { verified: 'تأییدشده', likely: 'معتبر ولی تأییدنشده', review: 'نیازمند بررسی', expired: 'منقضی یا نامعتبر' } as const;
export default function PriceTable({ prices }: { prices: Price[] }) {
  if (!prices.length) return <div className="card empty">برای این کالا هنوز قیمتی ثبت نشده است.</div>;
  return <>{(Object.keys(KIND) as (keyof typeof KIND)[]).map(k => { const rows = prices.filter(p => p.kind === k); if (!rows.length) return null;
    return (<section key={k}><h3>{KIND[k]}</h3>{rows.sort((a, b) => (effective(a) === 'verified' || effective(a) === 'likely' ? 0 : 1) - (effective(b) === 'verified' || effective(b) === 'likely' ? 0 : 1) || toToman(a) - toToman(b)).map((p, i) => { const v = effective(p);
      return (<div key={i} className={'card row v-' + v}><b>{fmt(toToman(p))} تومان</b><span>{p.sourceUrl ? <a href={p.sourceUrl} target="_blank" rel="noopener noreferrer">{p.source}</a> : p.source}{p.city ? ' · ' + p.city : ''}</span>
        {p.title && <small>{p.title}</small>}
        <small>{VAL[v]} · {fmtDate(p.checkedAt)} · موجودی: {p.stock === 'in' ? 'موجود' : p.stock === 'out' ? 'ناموجود' : 'نامشخص'}</small></div>); })}</section>); })}</>;
}
