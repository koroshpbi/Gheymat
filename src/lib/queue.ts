const URL = import.meta.env.VITE_SUPABASE_URL as string | undefined, KEY = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined; // anon key is public by design; the table itself is not readable/writable with it
export const queueEnabled = !!(URL && KEY);
// new-style publishable keys (sb_publishable_…) are not JWTs: send them in `apikey` only; legacy JWT anon keys also as Bearer
const h: Record<string, string> = { apikey: KEY ?? '', 'Content-Type': 'application/json' };
if (KEY && !KEY.startsWith('sb_')) h.Authorization = `Bearer ${KEY}`;
export interface Req { id: string; status: string; duplicate?: boolean; }
const rpc = async (fn: string, body: object) => {
  const r = await fetch(`${URL}/rest/v1/rpc/${fn}`, { method: 'POST', headers: h, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(String((j as { message?: string }).message ?? 'HTTP ' + r.status));
  return j;
};
/** Duplicates are resolved server-side: the returned id is always an existing request. */
export const submit = (query: string, norm: string): Promise<Req> => rpc('submit_request', { q: query, n: norm });
export async function status(id: string): Promise<{ status: string; error?: string | null }> {
  try { return await rpc('request_status', { rid: id }); } catch { return { status: 'unknown' }; }
}
