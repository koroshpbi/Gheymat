import { useEffect, useState } from 'react';
import type { Price, Product, ReviewSummary, Status, Validity } from './types';
// Portability: swap `source` for an API/Postgres-backed implementation when moving to a VPS.
export interface DataSource { products(): Promise<Product[]>; prices(): Promise<Price[]>; status(): Promise<Status | null>; reviews(): Promise<Record<string, ReviewSummary[]>>; }
const get = async <T,>(f: string, d: T): Promise<T> => { try { const r = await fetch(`./data/${f}`); return r.ok ? await r.json() : d; } catch { return d; } };
export const staticSource: DataSource = { products: () => get('products.json', []), prices: () => get('prices.json', []), status: () => get('status.json', null), reviews: () => get('reviews.json', {}) };
export let source: DataSource = staticSource;
export const setSource = (s: DataSource) => { source = s; };
const KINDS = ['store', 'seller_claimed', 'user_paid'], VALS = ['verified', 'likely', 'review', 'expired'];
export function isValidPrice(p: any): p is Price { // mandatory fields: amount, currency, source, date, validity
  return !!p && typeof p.amount === 'number' && p.amount > 0 && (p.currency === 'IRT' || p.currency === 'IRR') && !!p.source && !!p.productId
    && !isNaN(Date.parse(p.checkedAt)) && VALS.includes(p.validity) && KINDS.includes(p.kind);
}
export const toToman = (p: Price) => (p.currency === 'IRR' ? p.amount / 10 : p.amount);
export const STALE_HOURS = 72;
export const effective = (p: Price): Validity => (Date.now() - Date.parse(p.checkedAt) > STALE_HOURS * 36e5 ? 'expired' : p.validity);
export const fmt = (n: number) => Math.round(n).toLocaleString('fa-IR');
export const fmtDate = (s: string | null) => (s ? new Date(s).toLocaleString('fa-IR') : '—');
export interface Data { products: Product[]; prices: Price[]; status: Status | null; reviews: Record<string, ReviewSummary[]>; dropped: number; loading: boolean; }
export function useData(): Data {
  const [d, set] = useState<Data>({ products: [], prices: [], status: null, reviews: {}, dropped: 0, loading: true });
  useEffect(() => { (async () => {
    const [products, raw, status, reviews] = await Promise.all([source.products(), source.prices(), source.status(), source.reviews()]);
    const prices = raw.filter(isValidPrice);
    set({ products, prices, status, reviews, dropped: raw.length - prices.length, loading: false });
  })(); }, []);
  return d;
}
/** Stats use only fresh, non-expired STORE prices; user/seller prices are never merged in. */
export function stats(prices: Price[]) {
  const v = prices.filter(p => p.kind === 'store' && effective(p) !== 'expired' && effective(p) !== 'review').map(toToman);
  if (!v.length) return null;
  return { min: Math.min(...v), max: Math.max(...v), avg: v.reduce((a, b) => a + b, 0) / v.length, n: v.length };
}
