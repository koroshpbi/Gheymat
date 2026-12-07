import { Data, fmtDate } from '../lib/data';
import { queueEnabled } from '../lib/queue';
export default function Admin({ data }: { data: Data }) {
  const s = data.status, ST = { not_started: 'شروع نشده', running: 'در حال اجرا', idle: 'آماده', error: 'خطا' } as const;
  return (<><h1>پنل مدیریت (ساختار اولیه)</h1>
    <div className="card empty">احراز هویت مدیر در مرحله ۶ اضافه می‌شود. این صفحه فقط فایل عمومی وضعیت را می‌خوانَد و هیچ داده‌ی خصوصی یا عملیات مدیریتی ندارد.</div>
    <div className="stats"><div className="card"><small>وضعیت موتور</small><b>{s ? ST[s.engine] : '—'}</b></div><div className="card"><small>محصولات</small><b>{data.products.length.toLocaleString('fa-IR')}</b></div><div className="card"><small>قیمت‌های معتبر</small><b>{data.prices.length.toLocaleString('fa-IR')}</b></div></div>
    <p className="muted">آخرین به‌روزرسانی: {fmtDate(s?.updatedAt ?? null)} · رکوردهای ردشده (فیلد اجباری ناقص): {data.dropped.toLocaleString('fa-IR')}</p>
    <p className="muted">صف جست‌وجوی کالاهای جدید (Supabase): {queueEnabled ? 'تنظیم شده' : 'تنظیم نشده؛ کاربران نمی‌توانند کالای جدید درخواست کنند'}</p>
    <h3>منابع</h3>{!s || s.sources.length === 0 ? <div className="card empty">منبعی متصل نیست.</div> : s.sources.map(x => <div key={x.name} className="card row"><b>{x.name}</b><span>{x.state} · {x.prices.toLocaleString('fa-IR')} قیمت{x.reasons && Object.keys(x.reasons).length > 0 ? ' · ' + Object.entries(x.reasons).map(([k, n]) => `${k}×${n}`).join('، ') : ''}</span><small>{fmtDate(x.lastRun)} {x.error ?? ''}</small></div>)}
    <h3>خطاها</h3>{!s || s.errors.length === 0 ? <div className="card empty">خطایی ثبت نشده.</div> : s.errors.map((e, i) => <div key={i} className="card">{e}</div>)}</>);
}
