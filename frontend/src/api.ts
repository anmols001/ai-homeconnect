import { translate } from './i18n'

export type User = {
  id: number; name: string; email: string; role: 'tenant' | 'owner'
  is_admin: number; verified: number; verify_note: string | null
}

export type Rules = { bachelors_ok?: boolean; veg_only?: boolean; pets_ok?: boolean; gate_closes?: string | null }

/** GET when body is omitted, POST JSON otherwise (or pass a method). Throws an Error with a readable message. */
export async function api<T>(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
  const r = await fetch('/api' + path, body === undefined ? { method }
    : { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    const d = data.detail
    throw new Error(translate(typeof d === 'string' ? d
      : Array.isArray(d) && d[0] ? `${d[0].loc?.at(-1) ?? 'Form'}: ${d[0].msg}` : 'Something went wrong. Please try again.'))
  }
  return data as T
}

/** House rules as short phrases, e.g. ['No bachelors', 'Veg only', 'Gate closes 22:30']. */
export function ruleChips(r: Rules = {}): string[] {
  const out: string[] = []
  if (r.bachelors_ok === false) out.push(translate('No bachelors'))
  else if (r.bachelors_ok) out.push(translate('Bachelors welcome'))
  if (r.veg_only) out.push(translate('Veg only'))
  if (r.pets_ok === false) out.push(translate('No pets'))
  else if (r.pets_ok) out.push(translate('Pets OK'))
  if (r.gate_closes) out.push(translate('Gate closes {time}', { time: r.gate_closes }))
  return out
}

/** ₹ amounts the way people say them: ₹24,000 · ₹12 L · ₹1.25 Cr */
export const rupees = (n: number) =>
  n >= 1e7 ? `₹${(n / 1e7).toFixed(2)}${translate(' Cr')}` : n >= 1e5 ? `₹${(n / 1e5).toFixed(n >= 1e6 ? 0 : 1)}${translate(' L')}` : `₹${Math.round(n).toLocaleString('en-IN')}`

/** An amenity key such as `metro_nearby`, as shown to people. */
export const amenityName = (a: string) => translate(a.replace('_', ' ').replace('metro nearby', 'near metro'))
