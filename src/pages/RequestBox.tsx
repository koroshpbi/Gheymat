import { useEffect, useState } from 'react';
import { queueEnabled, status, submit } from '../lib/queue';
import { tokens } from '../lib/normalize';
const REASON: Record<string, string> = {
  all_sources_failed: 'هیچ فروشگاهی در دسترس نبود',
  no_sources_enabled: 'هنوز هیچ منبعی برای جست‌وجو فعال نشده است.', timeout: 'پردازش بیش از حد طول کشید و متوقف شد.', expired: 'درخواست منقضی شد؛ دوباره ثبت کن.', no_results: 'منابع بررسی شدند ولی قیمت معتبری برای این کالا پیدا نشد.' };
const ERR: Record<string, string> = { rate_limited: 'تعداد درخواست‌ها زیاد بود؛ کمی بعد دوباره تلاش کن.', busy: 'سیستم شلوغ است؛ کمی بعد دوباره تلاش کن.', invalid_query: 'عبارت جست‌وجو معتبر نیست.' };
export default function RequestBox({ query }: { query: string }) {
  const [id, setId] = useState(''), [st, setSt] = useState('idle'), [err, setErr] = useState<string | null>(null), [msg, setMsg] = useState('');
  useEffect(() => {
    if (!id) return;
    let stop = false;
    const tick = async () => { const s = await status(id); if (stop) return; setSt(s.status); setErr(s.error ?? null); return s.status === 'done' || s.status === 'failed'; };
    tick(); const t = setInterval(async () => { if (await tick()) clearInterval(t); }, 15000);
    return () => { stop = true; clearInterval(t); };
  }, [id]);
  if (!queueEnabled) return <p className="muted">صف جست‌وجوی کالاهای جدید هنوز تنظیم نشده (Supabase).</p>;
  const go = async () => { setSt('sending'); try { const r = await submit(query, tokens(query).join(' ')); setId(r.id); setSt(r.status); } catch (e) { setMsg(ERR[(e as Error).message] ?? 'ثبت درخواست انجام نشد.'); setSt('error'); } };
  const text: Record<string, string> = { sending: 'در حال ثبت…', pending: 'در صف جست‌وجو است؛ معمولاً چند دقیقه طول می‌کشد.', running: 'در حال بررسی فروشگاه‌ها…', unknown: 'در حال بررسی وضعیت…', done: (err ? REASON[err] ?? '' : 'بررسی تمام شد؛ نتیجه چند دقیقه بعد از انتشار در جست‌وجو ظاهر می‌شود، صفحه را دوباره باز کن.'), failed: (REASON[(err ?? '').split(':')[0]] ?? 'بررسی ناموفق بود.') + ((err ?? '').includes(':') ? ` (${(err ?? '').split(':')[1]})` : ''), error: msg };
  return <div className="card empty">{st === 'idle' ? <button className="pri" onClick={go}>جست‌وجوی «{query}» در فروشگاه‌ها</button> : <p>{text[st] ?? ''}</p>}</div>;
}
