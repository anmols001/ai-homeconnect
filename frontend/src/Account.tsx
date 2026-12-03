import { Fragment, useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, type User } from './api'
import OwnerHomes from './OwnerHomes'
import { VisitList } from './Visits'

function Verification({ user }: { user: User }) {
  const [sent, setSent] = useState(!!user.verify_note)
  const [error, setError] = useState('')
  if (user.verified) return <div className="field sub"><span className="mono">Verification</span><p className="verified">✓ Verified owner</p></div>
  if (sent) return <div className="field sub"><span className="mono">Verification</span><p className="faint small-text">Proof sent. An admin will check it and add your ✓ badge.</p></div>
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    try { await api('/owner/verification', Object.fromEntries(new FormData(e.currentTarget))); setSent(true) } catch (err) { setError((err as Error).message) }
  }
  return (
    <form onSubmit={submit}>
      <label className="field"><span className="mono">Get verified · tenants trust a ✓</span>
        <input name="proof" required minLength={10} maxLength={300} placeholder="Electricity bill consumer no. or property tax ID" /></label>
      {error && <p role="alert" className="field form-error">{error}</p>}
      <button className="panel-go"><span>Send for checking</span><span aria-hidden="true">→</span></button>
    </form>
  )
}

type Role = 'tenant' | 'owner'
type Answers = Record<string, number | boolean | string>
type Review = { answers: Answers; comment: string; created: number }
type HomeRecord = { count: number; scores: Record<string, number>; comments: string[] }
type Stay = {
  id: number; listing_id: number | null; home: string; start_date: string; end_date: string | null; status: 'pending' | 'active' | 'ended'
  i_am: Role; other: { id: number; name: string; role: Role }; other_record: HomeRecord
  my_review: Review | null; their_review: Review | null; their_review_in: boolean; reveal_on: string | null
}
type Question = { key: string; text: string; short: string; kind: 'rating' | 'yesno' | 'deposit' }

// keyed by who WRITES the review; must match TenantReview / OwnerReview in backend/accounts.py
const QUESTIONS: Record<Role, Question[]> = {
  tenant: [
    { key: 'repairs', text: 'Were repairs fixed on time?', short: 'Repairs fixed on time', kind: 'rating' },
    { key: 'as_listed', text: 'Did the home match what was promised?', short: 'Home as promised', kind: 'rating' },
    { key: 'deposit', text: 'Did you get your deposit back?', short: 'Full deposit returned', kind: 'deposit' },
    { key: 'surprise_charges', text: 'Were there any surprise charges?', short: 'Surprise charges', kind: 'yesno' },
  ],
  owner: [
    { key: 'rent_on_time', text: 'Was rent paid on time?', short: 'Rent paid on time', kind: 'rating' },
    { key: 'care', text: 'Did they look after the home?', short: 'Looked after the home', kind: 'rating' },
    { key: 'neighbours', text: 'Were they good with neighbours?', short: 'Good with neighbours', kind: 'rating' },
    { key: 'proper_notice', text: 'Did they give proper notice before leaving?', short: 'Gave proper notice', kind: 'yesno' },
  ],
}
const writtenBy = (aboutRole: Role): Role => (aboutRole === 'owner' ? 'tenant' : 'owner')

const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
const niceDate = (d: string) => new Date(d + 'T00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const score = (q: Question, v: number) => (q.kind === 'rating' ? `${v.toFixed(1)} / 5` : `${Math.round(v * 100)}% of stays`)
const answer = (q: Question, v: Answers[string]) =>
  q.kind === 'rating' ? `${v} / 5` : q.kind === 'deposit' ? ({ full: 'Yes, in full', partly: 'Only part of it', no: 'No' } as Record<string, string>)[v as string] : v ? 'Yes' : 'No'
const options = (q: Question): [string, Answers[string]][] =>
  q.kind === 'rating' ? [1, 2, 3, 4, 5].map((n) => [String(n), n])
    : q.kind === 'deposit' ? [['Yes, in full', 'full'], ['Only part', 'partly'], ['No', 'no']]
      : [['Yes', true], ['No', false]]

function RecordView({ rec, role }: { rec: HomeRecord; role: Role }) {
  if (!rec.count) return <p className="faint small-text">No reviews yet. Reviews show up after a stay ends and both sides have written theirs.</p>
  return (
    <>
      <dl className="facts">
        {QUESTIONS[writtenBy(role)].map((q) => rec.scores[q.key] !== undefined && (
          <Fragment key={q.key}><dt>{q.short}</dt><dd>{score(q, rec.scores[q.key])}</dd></Fragment>
        ))}
      </dl>
      <p className="mono faint">From {rec.count} {rec.count === 1 ? 'stay' : 'stays'}</p>
      {rec.comments.map((c, i) => <blockquote key={i}>“{c}”</blockquote>)}
    </>
  )
}

function ReviewView({ r, writer }: { r: Review; writer: Role }) {
  return (
    <>
      <dl className="facts">
        {QUESTIONS[writer].map((q) => <Fragment key={q.key}><dt>{q.short}</dt><dd>{answer(q, r.answers[q.key])}</dd></Fragment>)}
      </dl>
      {r.comment && <blockquote>“{r.comment}”</blockquote>}
    </>
  )
}

const MONSOON: [string, string][] = [['No', 'none'], ['Sometimes', 'sometimes'], ['Badly', 'badly'], ['Did not live through one', 'na']]
const ONE_TO_FIVE: [string, number][] = [1, 2, 3, 4, 5].map((n) => [String(n), n])

function Pills({ name, options: opts, value, onChange }: { name: string; options: [string, string | number][]; value: unknown; onChange: (v: string | number) => void }) {
  return (
    <div className="pills">
      {opts.map(([label, v]) => (
        <label key={label}><input type="radio" name={name} checked={value === v} onChange={() => onChange(v)} /><span>{label}</span></label>
      ))}
    </div>
  )
}

function ReviewForm({ stay, onSubmit }: { stay: Stay; onSubmit: (body: object) => void }) {
  const qs = QUESTIONS[stay.i_am]
  const needsLiving = stay.i_am === 'tenant' && stay.listing_id !== null // notes about a home on the platform help the next tenant
  const [a, setA] = useState<Answers>({})
  const [lv, setLv] = useState<Record<string, string | number>>({})
  const [comment, setComment] = useState('')
  const [err, setErr] = useState('')

  function submit(e: FormEvent) {
    e.preventDefault()
    if (qs.some((q) => a[q.key] === undefined)) return setErr('Please answer every question.')
    if (needsLiving && ['water_hours', 'power_cuts', 'monsoon', 'signal', 'quiet'].some((k) => lv[k] === undefined || lv[k] === '')) {
      return setErr('Please fill in the notes about the home.')
    }
    onSubmit({
      ...a, comment,
      ...(needsLiving ? { living: { water_hours: Number(lv.water_hours), power_cuts: Number(lv.power_cuts), monsoon: lv.monsoon, signal: lv.signal, quiet: lv.quiet } } : {}),
    })
  }

  return (
    <form className="review-form" onSubmit={submit}>
      <p className="notice">Write your review to close this stay. {stay.other.name} will not see it until they have written theirs.</p>
      {qs.map((q) => (
        <fieldset key={q.key} className="q">
          <legend>{q.text}{q.kind === 'rating' && <span className="faint"> 1 = poor, 5 = great</span>}</legend>
          <Pills name={`${stay.id}-${q.key}`} options={options(q) as [string, string | number][]} value={a[q.key]} onChange={(v) => setA({ ...a, [q.key]: v })} />
        </fieldset>
      ))}
      {needsLiving && (
        <div className="living-form">
          <p className="mono">About the home · this helps the next tenant</p>
          <label className="q">Hours of running water a day
            <input type="number" min={0} max={24} value={lv.water_hours ?? ''} onChange={(e) => setLv({ ...lv, water_hours: e.target.value })} /></label>
          <label className="q">Power cuts in a typical month
            <input type="number" min={0} max={60} value={lv.power_cuts ?? ''} onChange={(e) => setLv({ ...lv, power_cuts: e.target.value })} /></label>
          <fieldset className="q"><legend>Did the lane flood in the monsoon?</legend>
            <Pills name={`${stay.id}-monsoon`} options={MONSOON} value={lv.monsoon} onChange={(v) => setLv({ ...lv, monsoon: v })} /></fieldset>
          <fieldset className="q"><legend>Phone network inside the home <span className="faint">1 = none, 5 = great</span></legend>
            <Pills name={`${stay.id}-signal`} options={ONE_TO_FIVE} value={lv.signal} onChange={(v) => setLv({ ...lv, signal: v })} /></fieldset>
          <fieldset className="q"><legend>How quiet was it? <span className="faint">1 = noisy, 5 = very quiet</span></legend>
            <Pills name={`${stay.id}-quiet`} options={ONE_TO_FIVE} value={lv.quiet} onChange={(v) => setLv({ ...lv, quiet: v })} /></fieldset>
        </div>
      )}
      <label className="q">Anything else? (optional)
        <textarea maxLength={500} rows={3} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      {err && <p role="alert" className="error">{err}</p>}
      <button className="btn">Submit review</button>
    </form>
  )
}

function StayCard({ s, act }: { s: Stay; act: (path: string, body?: object) => Promise<boolean> }) {
  const status = s.status === 'pending' ? 'Waiting for confirmation'
    : s.status === 'active' ? (s.i_am === 'tenant' ? 'Living here now' : 'Rented out now')
      : !s.my_review ? 'Your review needed' : s.their_review ? 'Closed' : 'Waiting for their review'
  return (
    <li className="home stay">
      <div>
        <p className="mono faint">{status} · {niceDate(s.start_date)} – {s.end_date ? niceDate(s.end_date) : 'now'}</p>
        <h3 className="title">{s.home}</h3>
        <p className="price">{s.i_am === 'owner' ? 'Tenant' : 'Owner'} <span>· {s.other.name}</span></p>
        <details className="breakdown">
          <summary className="mono">{s.other.name.split(' ')[0]}’s record →</summary>
          <div className="record-box"><RecordView rec={s.other_record} role={s.other.role} /></div>
        </details>

        {s.status === 'pending' && s.i_am === 'tenant' && (
          <div className="stay-actions">
            <p>{s.other.name} says you rent this home. Is that right?</p>
            <button className="btn" onClick={() => act(`/tenancies/${s.id}/confirm`)}>Yes, that’s me</button>
            <button className="link" onClick={() => act(`/tenancies/${s.id}/decline`)}>No, not me</button>
          </div>
        )}
        {s.status === 'pending' && s.i_am === 'owner' && (
          <div className="stay-actions">
            <p className="notice">Waiting for {s.other.name} to confirm they rent this home.</p>
            <button className="link" onClick={() => act(`/tenancies/${s.id}/cancel`)}>Cancel this stay (added by mistake)</button>
          </div>
        )}
        {s.status === 'active' && (
          <form className="stay-actions" onSubmit={(e) => { e.preventDefault(); act(`/tenancies/${s.id}/end`, { end_date: new FormData(e.currentTarget).get('end_date') }) }}>
            <label>Moved out on <input type="date" name="end_date" required defaultValue={today()} min={s.start_date} max={today()} /></label>
            <button className="btn">Mark as moved out</button>
          </form>
        )}
        {s.status === 'ended' && !s.my_review && <ReviewForm stay={s} onSubmit={(b) => act(`/tenancies/${s.id}/review`, b)} />}
        {s.my_review && !s.their_review && (
          <p className="notice">Your review is in. You will both see each other’s reviews when {s.other.name} writes theirs
            {s.reveal_on ? `, or on ${niceDate(s.reveal_on)} at the latest` : ''}.</p>
        )}
        {s.their_review && (
          <div className="reviews">
            <div><p className="mono">What {s.other.name} said about you</p><ReviewView r={s.their_review} writer={s.other.role} /></div>
            {s.my_review && <div><p className="mono">What you said</p><ReviewView r={s.my_review} writer={s.i_am} /></div>}
          </div>
        )}
      </div>
    </li>
  )
}

function AddStay({ onAdd }: { onAdd: (body: object) => Promise<boolean> }) {
  const [mine, setMine] = useState<{ id: number; title: string; city: string }[]>([])
  const [lid, setLid] = useState('')
  const loadMine = useCallback(() => { api<typeof mine>('/listings/mine').then(setMine).catch(() => undefined) }, [])
  useEffect(loadMine, [loadMine])

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const fd = new FormData(form)
    const body: Record<string, unknown> = { tenant_email: fd.get('tenant_email'), start_date: fd.get('start_date'), home: fd.get('home') }
    if (lid) body.listing_id = Number(lid)
    if (await onAdd(body)) { form.reset(); setLid('') }
  }
  return (
    <form onSubmit={submit}>
      <div className="field sub"><span className="mono">Add a tenant</span>
        <p className="faint small-text">They need a tenant account. They confirm the stay from their side.</p></div>
      <label className="field"><span className="mono">Tenant’s email</span><input name="tenant_email" type="email" required /></label>
      <label className="field sel"><span className="mono">Which home</span>
        <select value={lid} onFocus={loadMine} onChange={(e) => setLid(e.target.value)}>
          <option value="">Not listed here · I’ll type the address</option>
          {mine.map((l) => <option key={l.id} value={l.id}>{l.title}, {l.city}</option>)}
        </select></label>
      <label className="field"><span className="mono">Home address{lid ? ' (optional)' : ''}</span>
        <input name="home" required={!lid} maxLength={200} placeholder="Flat 4B, Sector 62, Noida" /></label>
      <label className="field"><span className="mono">Moved in on</span><input name="start_date" type="date" required max={today()} /></label>
      <button className="panel-go"><span>Add tenant</span><span aria-hidden="true">→</span></button>
    </form>
  )
}

function Settings({ user, onUser }: { user: User; onUser: (u: User) => void }) {
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const done = (m: string) => { setMsg(m); setErr('') }

  async function rename(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    try { onUser(await api<User>('/auth/profile', { name: new FormData(e.currentTarget).get('name') })); done('Name saved.') } catch (x) { setMsg(''); setErr((x as Error).message) }
  }
  async function changePassword(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const fd = new FormData(form)
    try { await api('/auth/password', { current: fd.get('current'), new: fd.get('new') }); form.reset(); done('Password changed. Other devices were logged out.') }
    catch (x) { setMsg(''); setErr((x as Error).message) }
  }
  return (
    <details className="field more settings">
      <summary className="mono">Account settings</summary>
      <form className="prefs" onSubmit={rename}>
        <label>Your name<input name="name" required minLength={2} maxLength={60} defaultValue={user.name} autoComplete="name" /></label>
        <button className="mono">Save name</button>
      </form>
      <form className="prefs" onSubmit={changePassword}>
        <label>Current password<input name="current" type="password" required autoComplete="current-password" /></label>
        <label>New password (8 or more characters)<input name="new" type="password" required minLength={8} autoComplete="new-password" /></label>
        <button className="mono">Change password</button>
      </form>
      {msg && <p role="status" className="small-text">{msg}</p>}
      {err && <p role="alert" className="form-error small-text">{err}</p>}
    </details>
  )
}

export default function Account({ user, onLogout, onUser }: { user: User; onLogout: () => void; onUser: (u: User) => void }) {
  const [stays, setStays] = useState<Stay[]>()
  const [rec, setRec] = useState<HomeRecord>()
  const [error, setError] = useState('')

  const load = useCallback(() => {
    Promise.all([api<Stay[]>('/tenancies'), api<HomeRecord>(`/users/${user.id}/record`)])
      .then(([s, r]) => { setStays(s); setRec(r) }, (e: Error) => setError(e.message))
  }, [user.id])
  useEffect(load, [load])

  async function act(path: string, body: object = {}) {
    setError('')
    try { await api(path, body); load(); return true } catch (e) { setError((e as Error).message); return false }
  }

  async function logout() {
    await api('/auth/logout', {}).catch(() => undefined)
    onLogout()
    location.hash = '#/'
  }

  return (
    <main className="wrap account">
      <aside className="panel">
        <div className="panel-head">
          <p className="mono">{user.role === 'owner' ? 'Owner account' : 'Tenant account'}</p>
          <h1>Hello, {user.name.split(' ')[0]}</h1>
          <button type="button" className="logout mono" onClick={logout}>Log out</button>
        </div>
        <div className="field sub">
          <span className="mono">Your record</span>
          {rec ? <RecordView rec={rec} role={user.role} /> : <p className="faint small-text">Loading…</p>}
        </div>
        {user.role === 'owner' && <Verification user={user} />}
        {user.role === 'owner' && <AddStay onAdd={(b) => act('/tenancies', b)} />}
        <Settings user={user} onUser={onUser} />
      </aside>

      <div className="results-col">
        {user.role === 'owner' && <OwnerHomes />}
        <VisitList user={user} />
        {error && <p role="alert" className="error">{error}</p>}
        <p className="mono">Your stays</p>
        <h2 className="section-title">{user.role === 'owner' ? 'Homes you rent out' : 'Homes you have rented'}</h2>
        {stays?.length === 0 && (
          <p className="lede">{user.role === 'owner'
            ? 'Add a tenant using the panel. They confirm the stay from their account, and after they move out you review each other.'
            : 'Nothing here yet. When your owner adds you, the stay shows up here for you to confirm.'}</p>
        )}
        <ul className="homes">{stays?.map((s) => <StayCard key={s.id} s={s} act={act} />)}</ul>
      </div>
    </main>
  )
}
