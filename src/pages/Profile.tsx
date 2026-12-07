import { useState } from 'react';
export default function Profile() {
  const [theme, setTheme] = useState(localStorage.getItem('gh-theme') ?? 'auto');
  const [city, setCity] = useState(localStorage.getItem('gh-city') ?? '');
  const apply = (t: string) => { setTheme(t); t === 'auto' ? (localStorage.removeItem('gh-theme'), delete document.documentElement.dataset.theme) : (localStorage.setItem('gh-theme', t), document.documentElement.dataset.theme = t); };
  return (<><h1>پروفایل</h1>
    <div className="card"><h3>نمایش</h3><div className="seg">{[['auto', 'خودکار'], ['light', 'روشن'], ['dark', 'تیره']].map(([v, l]) => <button key={v} className={theme === v ? 'pri' : ''} onClick={() => apply(v)}>{l}</button>)}</div></div>
    <div className="card"><h3>شهر شما</h3><input value={city} onChange={e => { setCity(e.target.value); localStorage.setItem('gh-city', e.target.value); }} placeholder="مثلاً ساوه" /><p className="muted">روی همین دستگاه ذخیره می‌شود.</p></div>
    <div className="card empty">ثبت‌نام، گزارش مردمی، امتیاز و هشدار قیمت در مراحل ۴ و ۵ و با Supabase ساخته می‌شود؛ تا آن زمان حساب کاربری وجود ندارد.</div>
    <p><a href="#/admin">وضعیت موتور (مدیریت)</a></p></>);
}
