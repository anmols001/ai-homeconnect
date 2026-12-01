export type User = { id: number; name: string; email: string; role: 'tenant' | 'owner' }

/** GET when body is omitted, POST JSON otherwise. Throws an Error with a readable message. */
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch('/api' + path, body === undefined ? {}
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    const d = data.detail
    throw new Error(typeof d === 'string' ? d
      : Array.isArray(d) && d[0] ? `${d[0].loc?.at(-1) ?? 'Form'}: ${d[0].msg}` : 'Something went wrong. Please try again.')
  }
  return data as T
}
