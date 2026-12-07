import { useState } from 'react';
import { CATEGORIES } from '../lib/categories';
import { Data, fmt, fmtDate, toToman } from '../lib/data';
export default function Home({ data }: { data: Data }) {
  const [q, setQ] = useState('');
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  const voice = () => { const r = new SR(); r.lang = 'fa-IR'; r.onresult = (e: any) => { const t = e.results[0][0].transcript; setQ(t); location.hash = '/search?q=' + encodeURIComponent(t); }; r.start(); };
  const latest = [...data.prices].sort((a, b) => Date.parse(b.checkedAt) - Date.parse(a.checkedAt)).slice(0, 5);
  return (<>
    <header className="hero"><div className="logo">قیمتو <small>GHEYMATO</small></div><h1>قبل از خرید، قیمت واقعی رو پیدا کن!</h1>
      <form onSubmit={e => { e.preventDefault(); location.hash = '/search?q=' + encodeURIComponent(q); }} className="sbox">
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="مثلاً: آیفون ۱۶ پرو مکس" aria-label="جست‌وجو" />
        {SR && <button type="button" onClick={voice} title="جست‌وجوی صوتی">🎤</button>}<button type="submit" className="pri">بگرد</button></form></header>
    <h2>دسته‌بندی‌ها</h2>
    <div className="cats">{CATEGORIES.map(c => <a key={c.id} className="card cat" href={'#/search?cat=' + c.id}><b>{c.icon}</b>{c.name}</a>)}</div>
    <h2>جدیدترین قیمت‌های ثبت‌شده</h2>
    {data.loading ? <p className="muted">در حال بارگذاری…</p> : latest.length === 0
      ? <div className="card empty">هنوز قیمتی ثبت نشده. موتور جمع‌آوری قیمت در مرحله دوم ساخته می‌شود؛ تا آن زمان هیچ قیمت نمایشی نشان داده نمی‌شود.</div>
      : latest.map((p, i) => <a key={i} className="card row" href={'#/p/' + encodeURIComponent(p.productId)}><span>{data.products.find(x => x.id === p.productId)?.name ?? p.productId}</span><b>{fmt(toToman(p))} تومان</b><small>{p.source} · {fmtDate(p.checkedAt)}</small></a>)}
  </>);
}
