export type Validity = 'verified' | 'likely' | 'review' | 'expired';
export type PriceKind = 'store' | 'seller_claimed' | 'user_paid';
export interface Product { id: string; name: string; nameEn?: string; brand: string; model: string; category: string; specs?: Record<string, string>; image?: string; aliases?: string[]; }
export interface Price { title?: string; productId: string; amount: number; currency: 'IRT' | 'IRR'; source: string; sourceUrl?: string; checkedAt: string; validity: Validity; kind: PriceKind; city?: string; stock?: 'in' | 'out' | 'unknown'; }
export interface SourceStatus { name: string; state: 'ok' | 'error' | 'disabled'; lastRun: string | null; prices: number; error?: string; reasons?: Record<string, number>; }
export interface Status { engine: 'not_started' | 'running' | 'idle' | 'error'; updatedAt: string | null; sources: SourceStatus[]; errors: string[]; }
export interface ReviewSummary { productId: string; source: string; url: string; count: number; sentiment: { pos: number; neg: number; neu: number }; aspects: { aspect: string; pos: number; neg: number }[]; samples: { text: string; sentiment: string; rating?: number | string | null; date?: string | null }[]; }
