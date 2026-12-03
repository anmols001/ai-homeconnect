import { lazy, Suspense, useEffect, useMemo, useState, type CSSProperties, type FormEvent } from 'react'
import { BookVisit } from './Visits'
import { api, ruleChips, rupees, type Rules, type User } from './api'

const HomeMap = lazy(() => import('./HomeMap')) // map code loads only when someone opens the map

type Listing = {
  id: number; title: string; locality: string; city: string; price: number; area: number; bhk: number; furnishing: string
  amenities: string[]; lat: number; lng: number; rules: Rules; sample: boolean; owner_verified: boolean
}
type Costs = { deposit?: number; deposit_months?: number; move_in?: number; down_payment?: number; emi?: number; income_needed?: number; value_in_5y?: number; rate?: number; years?: number }
type PriceCheck = { typical: number; diff_pct: number; n: number; n_sample: number }
type Living = { count: number; water_hours: number; power_cuts: number; signal: number; quiet: number; monsoon: { none: number; sometimes: number; badly: number } }
type Result = { listing: Listing; score: number; taste_boost: number; commute_min: number; breakdown: Record<string, number>; strengths: string[]; tradeoffs: string[]; costs: Costs; price_check: PriceCheck | null; living: Living | null }
type Tip = { field: 'budget' | 'commute' | 'amenity' | 'bhk' | 'furnishing'; value: number | string | null; gain: number }
type Meta = { note: string; cities: string[]; hubs: Record<string, Record<string, [number, number]>>; amenities: string[]; personas: Record<string, Record<string, number>> }
type Parsed = Partial<{ mode: string; city: string; bhk: number; budget: number; max_commute: number; people: number; persona: string; furnishing: string; amenities: string[]; household: Record<string, boolean> }>

const KEYS = ['budget', 'commute', 'schools', 'safety', 'transit', 'green', 'lifestyle', 'growth', 'amenities', 'space']
const PERSONA_NAMES: Record<string, string> = { young_professional: 'Working professional', family: 'Family', investor: 'Investor', remote_worker: 'Work from home' }
const FURNISHING: Record<string, string> = { unfurnished: 'Unfurnished', semi: 'Semi-furnished', full: 'Fully furnished' }
const HOUSEHOLD: [string, string][] = [['bachelor', 'Bachelor(s)'], ['non_veg', 'Eat non-veg'], ['pets', 'Have pets']]
const REPORT_REASONS: [string, string][] = [['broker', 'This is a broker'], ['fake', 'Fake or wrong details'], ['already_rented', 'Already rented']]
const amenityName = (a: string) => a.replace('_', ' ').replace('metro nearby', 'near metro')
const inr = (p: number, mode: string) => (mode === 'rent' ? `${rupees(p)} a month` : rupees(p))
const css = (vars: Record<string, number>) => vars as CSSProperties

function loadSaved(): number[] {
  try { return JSON.parse(localStorage.getItem('saved') || '[]') } catch { return [] }
}

/** Price against the other homes in the same locality, per sq ft. Within 10% counts as about typical. */
function PriceCheckView({ c, locality }: { c: PriceCheck; locality: string }) {
  const off = Math.abs(c.diff_pct) > 10
  const text = off ? `${Math.abs(c.diff_pct)}% ${c.diff_pct > 0 ? 'above' : 'below'} the typical ${rupees(c.typical)} for this size in ${locality}`
    : `About the typical ${rupees(c.typical)} for this size in ${locality}`
  return <p className={off && c.diff_pct > 0 ? 'why bad' : 'why'}>{text} <span className="faint">· from {c.n} {c.n_sample === c.n ? 'sample homes' : c.n_sample ? 'homes, some sample' : 'homes'}</span></p>
}

function CostsView({ c, mode, city }: { c: Costs; mode: string; city: string }) {
  return mode === 'rent' ? (
    <dl className="facts">
      <dt>Deposit</dt><dd>{rupees(c.deposit!)} <span className="faint">({c.deposit_months} months, usual in {city})</span></dd>
      <dt>Cash needed to move in</dt><dd>{rupees(c.move_in!)} <span className="faint">(deposit + first month)</span></dd>
    </dl>
  ) : (
    <dl className="facts">
      <dt>Down payment (20%)</dt><dd>{rupees(c.down_payment!)}</dd>
      <dt>Home loan EMI</dt><dd>{rupees(c.emi!)} a month <span className="faint">({c.rate}%, {c.years} years)</span></dd>
      <dt>Take-home pay needed</dt><dd>about {rupees(c.income_needed!)} a month <span className="faint">(EMI under 40%)</span></dd>
      <dt>Value in 5 years</dt><dd>about {rupees(c.value_in_5y!)} <span className="faint">(at the area’s growth rate)</span></dd>
    </dl>
  )
}

function LivingView({ l }: { l: Living }) {
  const m = l.monsoon, rated = m.none + m.sometimes + m.badly
  const monsoon = !rated ? null : m.badly ? `Waterlogging reported by ${m.badly} of ${rated}` : m.sometimes ? `Sometimes waterlogged (${m.sometimes} of ${rated})` : 'No waterlogging'
  return (
    <div className="living">
      <p className="mono">Living there · from {l.count} past tenant{l.count === 1 ? '' : 's'}</p>
      <dl className="facts">
        <dt>Water</dt><dd>about {l.water_hours} hours a day</dd>
        <dt>Power cuts</dt><dd>about {l.power_cuts} a month</dd>
        {monsoon && <><dt>Monsoon</dt><dd>{monsoon}</dd></>}
        <dt>Phone signal</dt><dd>{l.signal} / 5</dd>
        <dt>Quiet</dt><dd>{l.quiet} / 5</dd>
      </dl>
    </div>
  )
}

function tipText(t: Tip, mode: string) {
  switch (t.field) {
    case 'budget': return `Raise your budget to ${inr(Number(t.value), mode)}`
    case 'commute': return `Allow ${t.value} minutes to work`
    case 'amenity': return `Drop “${amenityName(String(t.value))}” from your must-haves`
    case 'bhk': return 'Look at any home size'
    default: return 'Accept any furnishing'
  }
}

export default function Search({ user }: { user: User | null | undefined }) {
  const [meta, setMeta] = useState<Meta>()
  const [f, setF] = useState({ mode: 'rent', city: 'Noida', hub: '', budget: 30000, commute: 40, people: 2, bhk: '', persona: 'young_professional', furnishing: '' })
  const [household, setHousehold] = useState<Record<string, boolean>>({})
  const [amenities, setAmenities] = useState<string[]>([])
  const [weights, setWeights] = useState<Record<string, number>>({})
  const [q, setQ] = useState('')
  const [note, setNote] = useState('')
  const [results, setResults] = useState<Result[]>([])
  const [searched, setSearched] = useState(false)
  const [saved, setSaved] = useState<number[]>(loadSaved)
  const [compare, setCompare] = useState<number[]>([])
  const [reported, setReported] = useState<number[]>([])
  const [tips, setTips] = useState<Tip[]>([])
  const [view, setView] = useState<'list' | 'map'>('list')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api<Meta>('/meta').then((m) => { setMeta(m); setWeights(m.personas.young_professional) })
      .catch(() => setError('Cannot reach the server. Is the backend running on port 8000?'))
  }, [])
  // logged in: saves live in the account; logged out: in this browser only
  useEffect(() => { if (user) api<number[]>('/saves').then(setSaved).catch(() => undefined) }, [user])
  useEffect(() => { if (!user) try { localStorage.setItem('saved', JSON.stringify(saved)) } catch { /* private mode */ } }, [saved, user])

  const hubs = meta?.hubs[f.city] ?? {}
  const hub = f.hub in hubs ? f.hub : Object.keys(hubs)[0]
  const [pinned, setPinned] = useState<[number, number] | null>(null) // office picked by clicking the map; beats the list
  const work = pinned ?? hubs[hub]
  const set = (k: string, v: string | number) => { if (k === 'city' || k === 'hub') setPinned(null); setF({ ...f, [k]: v }) }

  async function fill() {
    if (!q.trim()) return
    try {
      const p = await api<Parsed>('/nlp/parse', { q })
      if (!Object.keys(p).length) return setNote('Could not pick anything out. Try “2 BHK in Noida under 25k near metro”.')
      const mode = p.mode ?? f.mode
      setF({
        ...f, mode, city: p.city ?? f.city, hub: p.city && p.city !== f.city ? '' : f.hub, bhk: p.bhk ? String(p.bhk) : f.bhk,
        budget: p.budget ? (mode === 'buy' ? Math.round(p.budget / 1e5) : p.budget) : mode !== f.mode ? (mode === 'buy' ? 150 : 30000) : f.budget,
        commute: p.max_commute ?? f.commute, people: p.people ?? f.people, persona: p.persona ?? f.persona, furnishing: p.furnishing ?? f.furnishing,
      })
      if (p.persona && meta) setWeights(meta.personas[p.persona])
      if (p.amenities) setAmenities(p.amenities)
      if (p.household) setHousehold({ ...household, ...p.household })
      setNote('Filled in the form from your words. Check it, then press Show homes.')
    } catch (err) { setNote((err as Error).message) }
  }

  function pickOffice(p: [number, number]) { setPinned(p); search(undefined, { f, amenities, work: p }) }

  async function search(e?: FormEvent, over?: { f: typeof f; amenities: string[]; work?: [number, number] }) {
    e?.preventDefault()
    if (!meta) return
    const form = over?.f ?? f, am = over?.amenities ?? amenities
    setLoading(true); setError('')
    const body = {
      mode: form.mode, city: form.city, work: over?.work ?? work, people: form.people, max_commute: form.commute,
      max_budget: form.mode === 'buy' ? form.budget * 1e5 : form.budget, // buy budget is typed in lakh, rent in ₹ a month
      bhk: form.bhk ? [Number(form.bhk)] : [], furnishing: form.furnishing ? [form.furnishing] : [],
      amenities: am, strict_amenities: am.length > 0, household, weights, saved_ids: saved,
    }
    try {
      const [res, advice] = await Promise.all([api<Result[]>('/recommend', body), api<Tip[]>('/recommend/tips', body).catch(() => [] as Tip[])])
      setResults(res); setTips(advice); setCompare([]); setSearched(true)
    } catch (err) { setError((err as Error).message) } finally { setLoading(false) }
  }

  function applyTip(t: Tip) {
    const nf = { ...f }
    let na = amenities
    if (t.field === 'budget') nf.budget = f.mode === 'buy' ? Math.round(Number(t.value) / 1e5) : Number(t.value)
    else if (t.field === 'commute') nf.commute = Number(t.value)
    else if (t.field === 'amenity') na = amenities.filter((a) => a !== t.value)
    else if (t.field === 'bhk') nf.bhk = ''
    else nf.furnishing = ''
    setF(nf); setAmenities(na)
    search(undefined, { f: nf, amenities: na })
  }

  const toggle = (list: number[], id: number, max = Infinity) =>
    list.includes(id) ? list.filter((x) => x !== id) : list.length < max ? [...list, id] : list

  async function toggleSave(id: number) {
    const on = saved.includes(id)
    setSaved((s) => toggle(s, id))
    if (user) api(`/saves/${id}`, undefined, on ? 'DELETE' : 'POST').catch(() => setSaved((s) => toggle(s, id)))
  }

  async function report(id: number, reason: string) {
    try { await api(`/listings/${id}/report`, { reason }); setReported((r) => [...r, id]) } catch (err) { setError((err as Error).message) }
  }

  const compared = results.filter((r) => compare.includes(r.listing.id))
  const pins = useMemo(() => results.map((r) => ({
    id: r.listing.id, lat: r.listing.lat, lng: r.listing.lng, score: r.score,
    label: `${r.listing.bhk} BHK in ${r.listing.locality} · ${inr(r.listing.price, f.mode)} · fits you ${Math.round(r.score)}`,
  })), [results]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <main className="wrap search">
      <form onSubmit={search} className="panel">
        <div className="panel-head">
          <p className="mono">Find a home</p>
          <h1>Where would you like to live?</h1>
        </div>
        <div className="field describe">
          <label className="mono" htmlFor="describe">Describe it in your words (optional)</label>
          <div className="describe-row">
            <input id="describe" value={q} maxLength={300} placeholder="2 BHK in Noida under 25k near metro"
              onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); fill() } }} />
            <button type="button" className="mono" onClick={fill}>Fill in</button>
          </div>
          {note && <p className="faint small-text" role="status">{note}</p>}
        </div>
        <label className="field sel"><span className="mono">Looking to</span>
          <select value={f.mode} onChange={(e) => setF({ ...f, mode: e.target.value, budget: e.target.value === 'buy' ? 150 : 30000 })}>
            <option value="rent">Rent</option><option value="buy">Buy</option>
          </select></label>
        <label className="field sel"><span className="mono">City</span>
          <select value={f.city} onChange={(e) => set('city', e.target.value)}>
            {meta?.cities.map((c) => <option key={c}>{c}</option>)}
          </select></label>
        <label className="field sel"><span className="mono">Office near</span>
          <select value={pinned ? '__pin' : hub} onChange={(e) => set('hub', e.target.value)}>
            {pinned && <option value="__pin">📍 Pinned on map</option>}
            {Object.keys(hubs).map((h) => <option key={h}>{h}</option>)}
          </select></label>
        <label className="field"><span className="mono">Budget ({f.mode === 'buy' ? '₹ lakh' : '₹ a month'})</span>
          <input type="number" min={1} required value={f.budget} onChange={(e) => set('budget', Number(e.target.value))} /></label>
        <div className="pair">
          <label className="field"><span className="mono">People</span>
            <input type="number" min={1} max={12} required value={f.people} onChange={(e) => set('people', Number(e.target.value))} /></label>
          <label className="field"><span className="mono">Max commute (min)</span>
            <input type="number" min={5} max={180} required value={f.commute} onChange={(e) => set('commute', Number(e.target.value))} /></label>
        </div>
        {f.mode === 'rent' && (
          <fieldset className="field">
            <legend className="mono">Who’s moving in · we hide homes whose rules say no</legend>
            <div className="pills">
              {HOUSEHOLD.map(([k, label]) => (
                <label key={k}><input type="checkbox" checked={!!household[k]} onChange={(e) => setHousehold({ ...household, [k]: e.target.checked })} /><span>{label}</span></label>
              ))}
            </div>
          </fieldset>
        )}

        <details className="field more">
          <summary className="mono">More preferences</summary>
          <div className="prefs">
            <label>Home size
              <select value={f.bhk} onChange={(e) => set('bhk', e.target.value)}>
                <option value="">Any</option>{[1, 2, 3, 4].map((b) => <option key={b} value={b}>{b} BHK</option>)}
              </select></label>
            <label>Furnishing
              <select value={f.furnishing} onChange={(e) => set('furnishing', e.target.value)}>
                <option value="">Any</option>{Object.entries(FURNISHING).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
              </select></label>
            <label>Who is moving
              <select value={f.persona} onChange={(e) => { set('persona', e.target.value); if (meta) setWeights(meta.personas[e.target.value]) }}>
                {meta && Object.keys(meta.personas).map((p) => <option key={p} value={p}>{PERSONA_NAMES[p] ?? p}</option>)}
              </select></label>
            <fieldset className="q">
              <legend>Must-haves <span className="faint">· homes without these are hidden</span></legend>
              <div className="pills">
                {meta?.amenities.map((a) => (
                  <label key={a}><input type="checkbox" checked={amenities.includes(a)}
                    onChange={() => setAmenities(amenities.includes(a) ? amenities.filter((x) => x !== a) : [...amenities, a])} /><span>{amenityName(a)}</span></label>
                ))}
              </div>
            </fieldset>
            {KEYS.map((k) => (
              <label key={k}><span className="slider-label">{k} <b>{weights[k] ?? 0}/5</b></span>
                <input type="range" min={0} max={5} value={weights[k] ?? 0} onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })} />
              </label>
            ))}
          </div>
        </details>
        <button className="panel-go" disabled={!meta || loading}>
          <span>{loading ? 'Looking…' : 'Show homes'}</span><span aria-hidden="true">→</span>
        </button>
      </form>

      <div className="results-col">
        {error && <p role="alert" className="error">{error}</p>}
        {!searched && !error && (
          <div className="intro">
            <p className="mono reveal">Step 1 of 1</p>
            <p className="intro-title reveal" style={css({ '--d': 1 })}>Tell us where you work. <em>We’ll do the walking.</em></p>
            <p className="lede reveal" style={css({ '--d': 2 })}>Fill in the panel, or describe what you want in your own words. Every home comes with the reasons it fits you, the money you’ll need, and the house rules.</p>
          </div>
        )}

        {compared.length >= 2 && (
          <section id="compare" className="compare" aria-label="Compare homes">
            <p className="mono">Compare</p>
            <h2 className="section-title">Side by side</h2>
            <div className="scroll"><table>
              <thead><tr><th></th>{compared.map((r) => <th key={r.listing.id}>{r.listing.locality}</th>)}</tr></thead>
              <tbody>
                <tr><th>Price</th>{compared.map((r) => <td key={r.listing.id}>{inr(r.listing.price, f.mode)}</td>)}</tr>
                <tr><th>Size</th>{compared.map((r) => <td key={r.listing.id}>{r.listing.bhk} BHK · {r.listing.area} sq ft</td>)}</tr>
                <tr><th>To work</th>{compared.map((r) => <td key={r.listing.id}>{r.commute_min} min</td>)}</tr>
                <tr><th>{f.mode === 'rent' ? 'Move-in cash' : 'EMI'}</th>{compared.map((r) => <td key={r.listing.id}>{rupees((f.mode === 'rent' ? r.costs.move_in : r.costs.emi)!)}</td>)}</tr>
                <tr><th>Fits you</th>{compared.map((r) => <td key={r.listing.id}><b>{Math.round(r.score)}</b> / 100</td>)}</tr>
                {KEYS.map((k) => <tr key={k}><th>{k}</th>{compared.map((r) => <td key={r.listing.id}>{r.breakdown[k]}</td>)}</tr>)}
              </tbody>
            </table></div>
          </section>
        )}

        {searched && tips.length > 0 && (
          <section className="tips" aria-label="Ways to see more homes">
            <p className="mono">To see more homes</p>
            <ul>
              {tips.map((t) => (
                <li key={`${t.field}-${t.value}`}>
                  <span>{tipText(t, f.mode)} <span className="faint">· {t.gain} more home{t.gain === 1 ? '' : 's'} within your limits</span></span>
                  <button type="button" className="ghost mono" onClick={() => applyTip(t)}>Try it</button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {searched && (
          <div className="results-head">
            <p className="mono count">{results.length
              ? `${String(results.length).padStart(2, '0')} homes · best fit first`
              : 'No homes match. Try a higher budget, a longer commute, or fewer must-haves.'}</p>
            {results.length > 0 && (
              <div className="view-toggle" role="group" aria-label="Show results as">
                {(['list', 'map'] as const).map((v) => (
                  <button key={v} type="button" className="ghost mono" aria-pressed={view === v} onClick={() => setView(v)}>{v}</button>
                ))}
              </div>
            )}
          </div>
        )}

        {view === 'map' && results.length > 0 && work && (
          <>
            <p className="faint">Click the map to move your office there; the commute times update.</p>
            <Suspense fallback={<p className="faint">Loading map…</p>}><HomeMap work={work} pins={pins} onPick={pickOffice} /></Suspense>
          </>
        )}

        {view === 'list' && (
          <ul className="homes">
            {results.map((r, i) => {
              const id = r.listing.id
              const rules = f.mode === 'rent' ? ruleChips(r.listing.rules) : []
              return (
                <li key={id} className="home" style={css({ '--i': Math.min(i, 12) })}>
                  <div>
                    <p className="mono faint">{r.listing.bhk} BHK · {r.listing.area} sq ft · {FURNISHING[r.listing.furnishing]}</p>
                    <h3 className="title">{r.listing.locality}<span>, {r.listing.city}</span></h3>
                    <p className="price">{inr(r.listing.price, f.mode)} <span>· {r.commute_min} min to {pinned ? 'your pin' : hub}</span></p>
                    {r.price_check && <PriceCheckView c={r.price_check} locality={r.listing.locality} />}
                    {(r.listing.owner_verified || r.listing.sample) && (
                      <p className="badges">
                        {r.listing.owner_verified && <span className="badge ok">✓ Verified owner</span>}
                        {r.listing.sample && <span className="badge">Sample listing</span>}
                      </p>
                    )}
                    {(r.strengths.length > 0 || r.taste_boost > 0) && (
                      <p className="why good">{[...r.strengths, ...(r.taste_boost > 0 ? ['Similar to homes you saved'] : [])].join(' · ')}</p>
                    )}
                    {r.tradeoffs.length > 0 && <p className="why bad">Keep in mind: {r.tradeoffs.join(' · ').toLowerCase()}</p>}
                    {rules.length > 0 && <ul className="chips small" aria-label="House rules">{rules.map((c) => <li key={c}>{c}</li>)}</ul>}
                    {r.living && <LivingView l={r.living} />}
                    <details className="breakdown">
                      <summary className="mono">{f.mode === 'rent' ? 'Move-in money →' : 'EMI and value →'}</summary>
                      <div className="record-box"><CostsView c={r.costs} mode={f.mode} city={r.listing.city} /></div>
                    </details>
                    <details className="breakdown">
                      <summary className="mono">Why this score →</summary>
                      <div className="bars">
                        {KEYS.map((k) => (
                          <div key={k} className="bar-row">
                            <span>{k}</span><span className="bar"><i style={css({ '--v': r.breakdown[k] })} /></span><span>{r.breakdown[k]}</span>
                          </div>
                        ))}
                      </div>
                    </details>
                  </div>
                  <div className="home-side">
                    <div className="ring" style={css({ '--p': r.score })} role="img" aria-label={`Fits you ${Math.round(r.score)} out of 100`}>
                      <span>{Math.round(r.score)}</span>
                    </div>
                    <div className="actions">
                      <button type="button" className="ghost mono" aria-pressed={saved.includes(id)} onClick={() => toggleSave(id)}>
                        {saved.includes(id) ? '♥ Saved' : '♡ Save'}</button>
                      <button type="button" className="ghost mono" aria-pressed={compare.includes(id)}
                        disabled={!compare.includes(id) && compare.length >= 3} onClick={() => setCompare((c) => toggle(c, id, 3))}>
                        {compare.includes(id) ? '✓ Comparing' : '+ Compare'}</button>
                      {user?.role === 'tenant' && !r.listing.sample && <BookVisit listingId={id} />}
                      {user && (reported.includes(id) ? <p className="faint small-text">Thanks, we’ll check it.</p> : (
                        <details className="report">
                          <summary className="mono">Report</summary>
                          <div>{REPORT_REASONS.map(([k, label]) => <button key={k} type="button" className="link" onClick={() => report(id, k)}>{label}</button>)}</div>
                        </details>
                      ))}
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>

      {compare.length > 0 && (
        <div className="tray mono" role="status">
          {compare.length === 1 ? 'Pick one more home to compare' : `${compare.length} homes picked`}
          {compare.length >= 2 && <button type="button" className="btn" onClick={() => { setView('list'); document.getElementById('compare')?.scrollIntoView() }}>See side by side</button>}
          <button type="button" className="tray-x" aria-label="Clear comparison" onClick={() => setCompare([])}>×</button>
        </div>
      )}
    </main>
  )
}
