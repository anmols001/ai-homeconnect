import { useCallback, useEffect, useState, type CSSProperties, type FormEvent } from 'react'
import { api, rupees, type User } from './api'

type Profile = {
  city: string; budget: number; sleep: string; food: string; smoking: string; clean: number; guests: string; gender: string
  same_gender_only: boolean; about: string
}
type Match = Omit<Profile, 'same_gender_only'> & {
  user_id: number; name: string; email: string | null; score: number; breakdown: Record<string, number>
  strengths: string[]; tradeoffs: string[]; i_interested: boolean; mutual: boolean
}

const SLEEP: [string, string][] = [['Early riser', 'early'], ['Flexible', 'flexible'], ['Night owl', 'late']]
const FOOD: [string, string][] = [['Vegetarian', 'veg'], ['Eats non-veg', 'non_veg']]
const SMOKING: [string, string][] = [['Non-smoker', 'no'], ['Smokes outside only', 'outside'], ['Smokes indoors', 'yes']]
const GUESTS: [string, string][] = [['Rarely', 'rarely'], ['Sometimes', 'sometimes'], ['Often', 'often']]
const GENDER: [string, string][] = [['Woman', 'woman'], ['Man', 'man'], ['Other', 'other']]
const label = (list: [string, string][], v: string) => list.find(([, x]) => x === v)?.[0] ?? v
const BARS: [string, string][] = [['sleep', 'Sleep'], ['food', 'Food'], ['smoking', 'Smoking'], ['clean', 'Cleanliness'], ['guests', 'Guests'], ['budget', 'Budget']]
const css = (vars: Record<string, number>) => vars as CSSProperties

const EMPTY: Profile = { city: 'Noida', budget: 15000, sleep: 'flexible', food: 'veg', smoking: 'no', clean: 3, guests: 'sometimes', gender: '', same_gender_only: false, about: '' }

function Choice({ name, list, value, onChange, required }: { name: string; list: [string, string | number][]; value: unknown; onChange: (v: string | number) => void; required?: boolean }) {
  return (
    <div className="pills">
      {list.map(([text, v]) => (
        <label key={text}><input type="radio" name={name} checked={value === v} required={required} onChange={() => onChange(v)} /><span>{text}</span></label>
      ))}
    </div>
  )
}

export default function Flatmates({ user }: { user: User }) {
  const [cities, setCities] = useState<string[]>([])
  const [saved, setSaved] = useState<Profile | null | undefined>() // undefined while loading
  const [form, setForm] = useState<Profile>(EMPTY)
  const [matches, setMatches] = useState<Match[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const tenant = user.role === 'tenant'

  const loadMatches = useCallback(() => { api<Match[]>('/flatmates/matches').then(setMatches, (e: Error) => setError(e.message)) }, [])

  useEffect(() => {
    if (!tenant) return
    api<{ cities: string[] }>('/meta').then((m) => setCities(m.cities)).catch(() => undefined)
    api<{ profile: (Omit<Profile, 'same_gender_only'> & { same_gender_only: number }) | null }>('/flatmates/me').then(({ profile }) => {
      if (profile) { setSaved({ ...profile, same_gender_only: !!profile.same_gender_only }); setForm({ ...profile, same_gender_only: !!profile.same_gender_only }); loadMatches() }
      else setSaved(null)
    }, (e: Error) => setError(e.message))
  }, [tenant, loadMatches])

  const set = (k: keyof Profile, v: unknown) => setForm({ ...form, [k]: v })

  async function save(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setError('')
    try { await api('/flatmates/me', form); setSaved(form); loadMatches() } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  async function remove() {
    try { await api('/flatmates/me', undefined, 'DELETE'); setSaved(null); setMatches([]); setForm(EMPTY) } catch (err) { setError((err as Error).message) }
  }

  async function toggleInterest(m: Match) {
    try { await api(`/flatmates/${m.user_id}/interest`, undefined, m.i_interested ? 'DELETE' : 'POST'); loadMatches() } catch (err) { setError((err as Error).message) }
  }

  if (!tenant) return <main className="wrap"><p className="lede">Flatmate matching is for tenants. Log in with a tenant account to use it.</p></main>

  return (
    <main className="wrap account">
      <form className="panel" onSubmit={save}>
        <div className="panel-head">
          <p className="mono">Flatmates</p>
          <h1>{saved ? 'Your habits' : 'Who would you live with?'}</h1>
        </div>
        <label className="field sel"><span className="mono">City</span>
          <select value={form.city} onChange={(e) => set('city', e.target.value)}>
            {(cities.length ? cities : [form.city]).map((c) => <option key={c}>{c}</option>)}
          </select></label>
        <label className="field"><span className="mono">Your share of rent (₹ a month)</span>
          <input type="number" min={1} required value={form.budget} onChange={(e) => set('budget', Number(e.target.value))} /></label>
        <fieldset className="field"><legend className="mono">Sleep</legend>
          <Choice name="sleep" list={SLEEP} value={form.sleep} onChange={(v) => set('sleep', v)} /></fieldset>
        <fieldset className="field"><legend className="mono">Food</legend>
          <Choice name="food" list={FOOD} value={form.food} onChange={(v) => set('food', v)} /></fieldset>
        <fieldset className="field"><legend className="mono">Smoking</legend>
          <Choice name="smoking" list={SMOKING} value={form.smoking} onChange={(v) => set('smoking', v)} /></fieldset>
        <fieldset className="field"><legend className="mono">How tidy · 1 = relaxed, 5 = spotless</legend>
          <Choice name="clean" list={[1, 2, 3, 4, 5].map((n) => [String(n), n])} value={form.clean} onChange={(v) => set('clean', v)} /></fieldset>
        <fieldset className="field"><legend className="mono">Guests at home</legend>
          <Choice name="guests" list={GUESTS} value={form.guests} onChange={(v) => set('guests', v)} /></fieldset>
        <fieldset className="field"><legend className="mono">I am</legend>
          <Choice name="gender" list={GENDER} value={form.gender} onChange={(v) => set('gender', v)} required />
          <label className="check"><input type="checkbox" checked={form.same_gender_only} onChange={(e) => set('same_gender_only', e.target.checked)} /> Only match me with people of my gender</label></fieldset>
        <label className="field"><span className="mono">A line about you (optional)</span>
          <input maxLength={300} value={form.about} onChange={(e) => set('about', e.target.value)} placeholder="Works at a bank, cooks on weekends" /></label>
        {error && <p role="alert" className="field form-error">{error}</p>}
        <button className="panel-go" disabled={busy}><span>{busy ? 'Saving…' : saved ? 'Save and refresh matches' : 'Find flatmates'}</span><span aria-hidden="true">→</span></button>
        {saved && <button type="button" className="panel-remove mono" onClick={remove}>Delete my flatmate profile</button>}
      </form>

      <div className="results-col">
        {!saved && (
          <div className="intro">
            <p className="mono reveal">Share a flat</p>
            <p className="intro-title reveal" style={css({ '--d': 1 })}>Find people you will actually <em>get along with.</em></p>
            <p className="lede reveal" style={css({ '--d': 2 })}>
              Tell us your habits. We match you with other tenants in your city and explain why you fit or clash.
              Nobody sees your email unless you both say you’re interested.
            </p>
          </div>
        )}
        {saved && (
          <>
            <p className="mono">Matches in {saved.city}</p>
            <h2 className="section-title">{matches.length ? `${matches.length} possible flatmate${matches.length === 1 ? '' : 's'}` : 'No matches yet'}</h2>
            {matches.length === 0 && <p className="lede">Nobody else in {saved.city} has a profile that fits yours yet. Ask friends who are looking for a flat to add theirs.</p>}
            <ul className="homes">
              {matches.map((m, i) => (
                <li key={m.user_id} className="home" style={css({ '--i': Math.min(i, 12) })}>
                  <div>
                    <p className="mono faint">{label(GENDER, m.gender)} · can pay {rupees(m.budget)} a month</p>
                    <h3 className="title">{m.name}</h3>
                    <ul className="chips small" aria-label="Habits">
                      {[label(SLEEP, m.sleep), label(FOOD, m.food), label(SMOKING, m.smoking), `Tidy ${m.clean}/5`, `Guests: ${label(GUESTS, m.guests).toLowerCase()}`].map((c) => <li key={c}>{c}</li>)}
                    </ul>
                    {m.strengths.length > 0 && <p className="why good">{m.strengths.join(' · ')}</p>}
                    {m.tradeoffs.length > 0 && <p className="why bad">Keep in mind: {m.tradeoffs.join(' · ').toLowerCase()}</p>}
                    {m.about && <blockquote className="about">“{m.about}”</blockquote>}
                    {m.mutual && (
                      <p className="notice" role="status">You both want to be flatmates. Reach {m.name} at <a href={`mailto:${m.email}`}>{m.email}</a>.</p>
                    )}
                    {m.i_interested && !m.mutual && <p className="faint small-text">Interest sent. You’ll see their email if they pick you too.</p>}
                    <details className="breakdown">
                      <summary className="mono">Why this score →</summary>
                      <div className="bars">
                        {BARS.map(([k, text]) => (
                          <div key={k} className="bar-row">
                            <span>{text}</span><span className="bar"><i style={css({ '--v': m.breakdown[k] })} /></span><span>{m.breakdown[k]}</span>
                          </div>
                        ))}
                      </div>
                    </details>
                  </div>
                  <div className="home-side">
                    <div className="ring" style={css({ '--p': m.score })} role="img" aria-label={`Match ${Math.round(m.score)} out of 100`}><span>{Math.round(m.score)}</span></div>
                    <div className="actions">
                      <button type="button" className="ghost mono" aria-pressed={m.i_interested} onClick={() => toggleInterest(m)}>
                        {m.i_interested ? '✓ Interested' : "I'm interested"}</button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </main>
  )
}
