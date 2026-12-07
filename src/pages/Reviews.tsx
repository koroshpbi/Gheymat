import type { ReviewSummary } from '../lib/types';
const L = { pos: 'مثبت', neg: 'منفی', neu: 'خنثی' } as const;
export default function Reviews({ list }: { list: ReviewSummary[] }) {
  if (!list.length) return <><h3>نظرات مردم</h3><div className="card empty">برای این کالا هنوز نظری خوانده نشده است.</div></>;
  return (<><h3>نظرات مردم</h3>{list.map(r => (
    <div key={r.source} className="card"><b>{r.source}</b> · {r.count.toLocaleString('fa-IR')} نظر ·{' '}
      {(['pos', 'neg', 'neu'] as const).map(k => <span key={k}>{L[k]}: {r.sentiment[k].toLocaleString('fa-IR')} </span>)}
      {r.aspects.length > 0 && <p className="muted">{r.aspects.map(a => `${a.aspect} (👍${a.pos} 👎${a.neg})`).join(' · ')}</p>}
      {r.samples.map((s, i) => <p key={i} className="spec">«{s.text}»</p>)}
      <small>تحلیل خودکار بر پایه واژگان؛ دقت محدود. <a href={r.url} target="_blank" rel="noopener noreferrer">همه نظرات در منبع</a></small></div>))}</>);
}
