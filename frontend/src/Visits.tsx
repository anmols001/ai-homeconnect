import { useCallback, useEffect, useState } from 'react'
import { api, type User } from './api'

type Visit = {
  id: number; title: string; locality: string; city: string; slot: string; note: string
  status: 'requested' | 'accepted' | 'declined' | 'cancelled'; other_name: string; other_email: string | null; past: boolean
}

const pad = (n: number) => String(n).padStart(2, '0')
const TIMES = Array.from({ length: 24 }, (_, i) => `${pad(8 + (i >> 1))}:${i % 2 ? '30' : '00'}`) // 08:00 to 19:30, as the server expects
const when = (slot: string) => new Date(slot).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

/** The next 14 days starting tomorrow, so there is always notice for the owner. */
function nextDays() {
  return Array.from({ length: 14 }, (_, i) => {
    const d = new Date(); d.setDate(d.getDate() + i + 1)
    return { value: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`, label: d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' }) }
  })
}

/** "Book a visit" on a search result: pick a day and time, optionally leave a note for the owner. */
export function BookVisit({ listingId }: { listingId: number }) {
  const [days] = useState(nextDays)
  const [day, setDay] = useState(days[0].value)
  const [time, setTime] = useState('10:00')
  const [note, setNote] = useState('')
  const [state, setState] = useState<'idle' | 'busy' | 'sent'>('idle')
  const [error, setError] = useState('')

  async function send() {
    setState('busy'); setError('')
    try { await api(`/listings/${listingId}/visit`, { slot: `${day}T${time}`, note }); setState('sent') }
    catch (e) { setError((e as Error).message); setState('idle') }
  }

  if (state === 'sent') return <p className="faint small-text">Asked the owner. See it under “My stays”.</p>
  return (
    <details className="report book">
      <summary className="mono">Book a visit</summary>
      <div>
        <select aria-label="Day" value={day} onChange={(e) => setDay(e.target.value)}>{days.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}</select>
        <select aria-label="Time" value={time} onChange={(e) => setTime(e.target.value)}>{TIMES.map((t) => <option key={t}>{t}</option>)}</select>
        <input aria-label="Note for the owner" placeholder="Note (optional)" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
        <button type="button" className="ghost mono" disabled={state === 'busy'} onClick={send}>{state === 'busy' ? 'Sending…' : 'Ask to visit'}</button>
        {error && <p role="alert" className="error small-text">{error}</p>}
      </div>
    </details>
  )
}

const LABEL = { requested: 'Waiting for the owner', accepted: 'Confirmed', declined: 'Declined', cancelled: 'Cancelled' }

/** Visits on the account page. Tenants see what they asked for; owners see requests and can accept or decline. */
export function VisitList({ user }: { user: User }) {
  const [visits, setVisits] = useState<Visit[]>()
  const [error, setError] = useState('')
  const load = useCallback(() => { api<Visit[]>('/visits').then(setVisits, (e: Error) => setError(e.message)) }, [])
  useEffect(load, [load])

  async function act(path: string, body?: object) {
    setError('')
    try { await api(path, body ?? {}); load() } catch (e) { setError((e as Error).message) }
  }

  const owner = user.role === 'owner'
  const waiting = visits?.filter((v) => v.status === 'requested' && !v.past).length ?? 0
  return (
    <section aria-labelledby="visits-title">
      <p className="mono">Visits{owner && waiting > 0 ? ` · ${waiting} waiting for you` : ''}</p>
      <h2 className="section-title" id="visits-title">{owner ? 'Tenants who want to see your homes' : 'Homes you asked to visit'}</h2>
      {error && <p role="alert" className="error">{error}</p>}
      {visits?.length === 0 && <p className="lede">{owner ? 'Visit requests from tenants show up here.' : 'Press “Book a visit” on a home in the search results.'}</p>}
      <ul className="homes">
        {visits?.map((v) => {
          const open = !v.past && (v.status === 'requested' || v.status === 'accepted')
          return (
            <li key={v.id} className="home stay">
              <div>
                <p className="mono faint">{v.past && v.status === 'requested' ? 'Time passed' : v.status === 'requested' && owner ? 'Waiting for you' : LABEL[v.status]} · {when(v.slot)}</p>
                <h3 className="title">{v.locality}<span>, {v.city}</span></h3>
                <p className="price">{owner ? 'Tenant' : 'Owner'} <span>· {v.other_name}{v.other_email && <> · <a href={`mailto:${v.other_email}`}>{v.other_email}</a></>}</span></p>
                {v.note && <p className="faint small-text">“{v.note}”</p>}
                {open && (
                  <div className="stay-actions">
                    {owner && v.status === 'requested' && <button className="btn" onClick={() => act(`/visits/${v.id}/respond`, { accept: true })}>Accept</button>}
                    {owner && v.status === 'requested' && <button className="link" onClick={() => act(`/visits/${v.id}/respond`, { accept: false })}>Decline</button>}
                    <button className="link" onClick={() => act(`/visits/${v.id}/cancel`)}>Cancel</button>
                  </div>
                )}
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
