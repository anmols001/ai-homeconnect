import { useEffect, useState, type CSSProperties, type FormEvent } from 'react'

type Listing = { id: number; title: string; locality: string; city: string; price: number; area: number; bhk: number; furnishing: string; amenities: string[] }
type Result = { listing: Listing; score: number; taste_boost: number; commute_min: number; breakdown: Record<string, number>; strengths: string[]; tradeoffs: string[] }
type Meta = { note: string; cities: string[]; hubs: Record<string, Record<string, [number, number]>>; personas: Record<string, Record<string, number>> }

const KEYS = ['budget', 'commute', 'schools', 'safety', 'transit', 'green', 'lifestyle', 'growth', 'amenities', 'space']
const PERSONA_NAMES: Record<string, string> = { young_professional: 'Working professional', family: 'Family', investor: 'Investor', remote_worker: 'Work from home' }
const FURNISHING: Record<string, string> = { unfurnished: 'Unfurnished', semi: 'Semi-furnished', full: 'Fully furnished' }
const inr = (p: number, mode: string) =>
  mode === 'rent' ? `₹${p.toLocaleString('en-IN')} a month` : p >= 1e7 ? `₹${(p / 1e7).toFixed(2)} Cr` : `₹${Math.round(p / 1e5)} lakh`
const css = (vars: Record<string, number>) => vars as CSSProperties

function loadSaved(): number[] {
  try { return JSON.parse(localStorage.getItem('saved') || '[]') } catch { return [] }
}

export default function Search() {
  const [meta, setMeta] = useState<Meta>()
  const [f, setF] = useState({ mode: 'rent', city: 'Noida', hub: '', budget: 30000, commute: 40, people: 2, bhk: '', persona: 'young_professional' })
  const [weights, setWeights] = useState<Record<string, number>>({})
  const [results, setResults] = useState<Result[]>([])
  const [searched, setSearched] = useState(false)
  const [saved, setSaved] = useState<number[]>(loadSaved)
  const [compare, setCompare] = useState<number[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    fetch('/api/meta').then((r) => r.json()).then((m: Meta) => { setMeta(m); setWeights(m.personas.young_professional) })
      .catch(() => setError('Cannot reach the server. Is the backend running on port 8000?'))
  }, [])
  useEffect(() => { try { localStorage.setItem('saved', JSON.stringify(saved)) } catch { /* private mode: saves last this visit only */ } }, [saved])

  const hubs = meta?.hubs[f.city] ?? {}
  const hub = f.hub in hubs ? f.hub : Object.keys(hubs)[0]
  const set = (k: string, v: string | number) => setF({ ...f, [k]: v })

  async function search(e?: FormEvent) {
    e?.preventDefault()
    if (!meta) return
    setLoading(true); setError('')
    const body = {
      mode: f.mode, city: f.city, work: hubs[hub], people: f.people, max_commute: f.commute,
      max_budget: f.mode === 'buy' ? f.budget * 1e5 : f.budget, // buy budget is typed in lakh, rent in ₹ a month
      bhk: f.bhk ? [Number(f.bhk)] : [], weights, saved_ids: saved,
    }
    try {
      const r = await fetch('/api/recommend', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      if (!r.ok) throw new Error((await r.json()).detail?.toString() ?? r.statusText)
      setResults(await r.json()); setCompare([]); setSearched(true)
    } catch (err) { setError(String(err)) } finally { setLoading(false) }
  }

  const toggle = (list: number[], id: number, max = Infinity) =>
    list.includes(id) ? list.filter((x) => x !== id) : list.length < max ? [...list, id] : list
  const compared = results.filter((r) => compare.includes(r.listing.id))

  return (
    <main className="wrap search">
      <form onSubmit={search} className="panel">
        <div className="panel-head">
          <p className="mono">Find a home</p>
          <h1>Where would you like to live?</h1>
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
          <select value={hub} onChange={(e) => set('hub', e.target.value)}>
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

        <details className="field more">
          <summary className="mono">More preferences</summary>
          <div className="prefs">
            <label>Home size
              <select value={f.bhk} onChange={(e) => set('bhk', e.target.value)}>
                <option value="">Any</option>{[1, 2, 3, 4].map((b) => <option key={b} value={b}>{b} BHK</option>)}
              </select></label>
            <label>Who is moving
              <select value={f.persona} onChange={(e) => { set('persona', e.target.value); if (meta) setWeights(meta.personas[e.target.value]) }}>
                {meta && Object.keys(meta.personas).map((p) => <option key={p} value={p}>{PERSONA_NAMES[p] ?? p}</option>)}
              </select></label>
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
            <p className="lede reveal" style={css({ '--d': 2 })}>Fill in the panel and press Show homes. Every home comes with the reasons it fits you, and what to keep in mind.</p>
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
                <tr><th>Fits you</th>{compared.map((r) => <td key={r.listing.id}><b>{Math.round(r.score)}</b> / 100</td>)}</tr>
                {KEYS.map((k) => <tr key={k}><th>{k}</th>{compared.map((r) => <td key={r.listing.id}>{r.breakdown[k]}</td>)}</tr>)}
              </tbody>
            </table></div>
          </section>
        )}

        {searched && (
          <p className="mono count">{results.length
            ? `${String(results.length).padStart(2, '0')} homes · best fit first`
            : 'No homes match. Try a higher budget or a longer commute.'}</p>
        )}
        <ul className="homes">
          {results.map((r, i) => {
            const id = r.listing.id
            return (
              <li key={id} className="home" style={css({ '--i': Math.min(i, 12) })}>
                <div>
                  <p className="mono faint">{r.listing.bhk} BHK · {r.listing.area} sq ft · {FURNISHING[r.listing.furnishing]}</p>
                  <h3 className="title">{r.listing.locality}<span>, {r.listing.city}</span></h3>
                  <p className="price">{inr(r.listing.price, f.mode)} <span>· {r.commute_min} min to {hub}</span></p>
                  {(r.strengths.length > 0 || r.taste_boost > 0) && (
                    <p className="why good">{[...r.strengths, ...(r.taste_boost > 0 ? ['Similar to homes you saved'] : [])].join(' · ')}</p>
                  )}
                  {r.tradeoffs.length > 0 && <p className="why bad">Keep in mind: {r.tradeoffs.join(' · ').toLowerCase()}</p>}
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
                    <button type="button" className="ghost mono" aria-pressed={saved.includes(id)} onClick={() => setSaved((s) => toggle(s, id))}>
                      {saved.includes(id) ? '♥ Saved' : '♡ Save'}</button>
                    <button type="button" className="ghost mono" aria-pressed={compare.includes(id)}
                      disabled={!compare.includes(id) && compare.length >= 3} onClick={() => setCompare((c) => toggle(c, id, 3))}>
                      {compare.includes(id) ? '✓ Comparing' : '+ Compare'}</button>
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      </div>

      {compare.length > 0 && (
        <div className="tray mono" role="status">
          {compare.length === 1 ? 'Pick one more home to compare' : `${compare.length} homes picked`}
          {compare.length >= 2 && <button type="button" className="btn" onClick={() => document.getElementById('compare')?.scrollIntoView()}>See side by side</button>}
          <button type="button" className="tray-x" aria-label="Clear comparison" onClick={() => setCompare([])}>×</button>
        </div>
      )}
    </main>
  )
}
