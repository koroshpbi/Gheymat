import type { Product } from './types';
const FA = '۰۱۲۳۴۵۶۷۸۹', AR = '٠١٢٣٤٥٦٧٨٩';
// Persian/English brand & term aliases -> canonical latin token
const ALIAS: Record<string, string> = { آیفون: 'iphone', ایفون: 'iphone', اپل: 'apple', سامسونگ: 'samsung', شیائومی: 'xiaomi', شیایومی: 'xiaomi', هواوی: 'huawei', گوشی: 'phone', موبایل: 'phone', لپتاپ: 'laptop', لپ‌تاپ: 'laptop', تلویزیون: 'tv', پرو: 'pro', مکس: 'max', الترا: 'ultra', پلاس: 'plus', طلا: 'gold', سکه: 'coin', دلار: 'usd' };
export function normalize(s: string): string {
  return s.replace(/[\u064B-\u065F\u0670\u200C\u200D\u0640]/g, ' ').replace(/ي/g, 'ی').replace(/ك/g, 'ک').replace(/ة/g, 'ه')
    .replace(/[۰-۹]/g, d => String(FA.indexOf(d))).replace(/[٠-٩]/g, d => String(AR.indexOf(d)))
    .toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}
export function tokens(s: string): string[] {
  return normalize(s).split(' ').filter(Boolean).map(t => ALIAS[t] ?? t);
}
export function score(query: string, p: Product): number {
  const q = tokens(query); if (!q.length) return 0;
  const hay = new Set(tokens([p.name, p.nameEn, p.brand, p.model, p.category, ...(p.aliases ?? [])].filter(Boolean).join(' ')));
  let hit = 0; for (const t of q) { if (hay.has(t)) hit++; else if (t.length > 2 && [...hay].some(h => h.startsWith(t))) hit += 0.5; }
  return hit / q.length;
}
export function search(query: string, ps: Product[]) {
  return ps.map(p => ({ p, s: score(query, p) })).filter(x => x.s >= 0.5).sort((a, b) => b.s - a.s);
}
