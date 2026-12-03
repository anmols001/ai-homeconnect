import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { amenityName, api, ruleChips, rupees, type Rules } from './api'
import { translate as t } from './i18n'

type Home = {
  id: number; title: string; mode: 'rent' | 'buy'; city: string; locality: string; price: number; bhk: number; area: number
  furnishing: string; possession: string; amenities: string[]; rules: Rules; active: boolean
}
const EMPTY = {
  mode: 'rent', city: 'Noida', locality: '', price: 25000, bhk: 2, area: 1000, furnishing: 'semi', possession: 'ready',
  amenities: [] as string[], rules: { bachelors_ok: true, veg_only: false, pets_ok: true, gate_closes: '' },
}

export default function OwnerHomes() {
  const [homes, setHomes] = useState<Home[]>()
  const [localities, setLocalities] = useState<Record<string, string[]>>({})
  const [amenityList, setAmenityList] = useState<string[]>([])
  const [form, setForm] = useState(EMPTY)
  const [editing, setEditing] = useState<number | null>(null)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(() => { api<Home[]>('/listings/mine').then(setHomes, (e: Error) => setError(e.message)) }, [])
  useEffect(() => {
    load()
    api<Record<string, string[]>>('/localities').then(setLocalities).catch(() => undefined)
    api<{ amenities: string[] }>('/meta').then((m) => setAmenityList(m.amenities)).catch(() => undefined)
  }, [load])

  const set = (k: string, v: unknown) => setForm({ ...form, [k]: v })
  const setRule = (k: string, v: unknown) => setForm({ ...form, rules: { ...form.rules, [k]: v } })
  const locs = localities[form.city] ?? []
  const locality = locs.includes(form.locality) ? form.locality : locs[0] ?? ''

  function startEdit(h: Home) {
    setForm({ ...EMPTY, ...h, rules: { ...EMPTY.rules, ...h.rules, gate_closes: h.rules.gate_closes ?? '' } })
    setEditing(h.id); setOpen(true); setError('')
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    const body = { ...form, locality, rules: { ...form.rules, gate_closes: form.rules.gate_closes || null } }
    try {
      await api(editing ? `/listings/${editing}` : '/listings', body)
      setForm(EMPTY); setEditing(null); setOpen(false); load()
    } catch (err) { setError((err as Error).message) }
  }

  async function setActive(h: Home) {
    try { await api(`/listings/${h.id}/active`, { active: !h.active }); load() } catch (err) { setError((err as Error).message) }
  }

  return (
    <section className="owner-homes">
      <div className="results-head">
        <div><p className="mono">{t('Your homes')}</p><h2 className="section-title">{t('Homes you list')}</h2></div>
        {!open && <button type="button" className="btn" onClick={() => { setForm(EMPTY); setEditing(null); setOpen(true) }}>{t('+ List a home')}</button>}
      </div>
      {error && <p role="alert" className="error">{error}</p>}

      {open && (
        <form className="card-form" onSubmit={submit}>
          <p className="mono">{t(editing ? 'Edit home' : 'New home')} · {t('listing is free, no broker')}</p>
          <div className="form-grid">
            <label>{t('For')}
              <select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value, price: e.target.value === 'buy' ? 8000000 : 25000 })}>
                <option value="rent">{t('Rent')}</option><option value="buy">{t('Sale')}</option>
              </select></label>
            <label>{t('City')}
              <select value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value, locality: '' })}>
                {Object.keys(localities).map((c) => <option key={c}>{c}</option>)}
              </select></label>
            <label>{t('Locality')}
              <select value={locality} onChange={(e) => set('locality', e.target.value)}>
                {locs.map((l) => <option key={l}>{l}</option>)}
              </select></label>
            <label>{t(form.mode === 'rent' ? 'Rent (₹ a month)' : 'Price (₹)')}
              <input type="number" min={1} required value={form.price} onChange={(e) => set('price', Number(e.target.value))} /></label>
            <label>{t('BHK')}<input type="number" min={1} max={10} required value={form.bhk} onChange={(e) => set('bhk', Number(e.target.value))} /></label>
            <label>{t('Area (sq ft)')}<input type="number" min={100} max={20000} required value={form.area} onChange={(e) => set('area', Number(e.target.value))} /></label>
            <label>{t('Furnishing')}
              <select value={form.furnishing} onChange={(e) => set('furnishing', e.target.value)}>
                <option value="unfurnished">{t('Unfurnished')}</option><option value="semi">{t('Semi-furnished')}</option><option value="full">{t('Fully furnished')}</option>
              </select></label>
            {form.mode === 'buy' && (
              <label>{t('Possession')}
                <select value={form.possession} onChange={(e) => set('possession', e.target.value)}>
                  <option value="ready">{t('Ready to move')}</option><option value="under_construction">{t('Under construction')}</option>
                </select></label>
            )}
          </div>
          <fieldset className="q">
            <legend>{t('Amenities')}</legend>
            <div className="pills">
              {amenityList.map((a) => (
                <label key={a}><input type="checkbox" checked={form.amenities.includes(a)}
                  onChange={() => set('amenities', form.amenities.includes(a) ? form.amenities.filter((x) => x !== a) : [...form.amenities, a])} />
                  <span>{amenityName(a)}</span></label>
              ))}
            </div>
          </fieldset>
          {form.mode === 'rent' && (
            <fieldset className="q">
              <legend>{t('House rules · tenants see these before they visit')}</legend>
              <div className="pills">
                {([['bachelors_ok', 'Bachelors welcome'], ['veg_only', 'Veg only'], ['pets_ok', 'Pets allowed']] as const).map(([k, label]) => (
                  <label key={k}><input type="checkbox" checked={!!form.rules[k]} onChange={(e) => setRule(k, e.target.checked)} /><span>{t(label)}</span></label>
                ))}
              </div>
              <label className="inline-field">{t('Gate closes at (leave empty if no limit)')}
                <input type="time" value={form.rules.gate_closes} onChange={(e) => setRule('gate_closes', e.target.value)} /></label>
            </fieldset>
          )}
          <p className="faint small-text">{t('Schools, safety and transport ratings come from the locality, so tenants get fair comparisons.')}</p>
          <div className="stay-actions">
            <button className="btn">{t(editing ? 'Save changes' : 'List this home')}</button>
            <button type="button" className="link" onClick={() => { setOpen(false); setEditing(null) }}>{t('Cancel')}</button>
          </div>
        </form>
      )}

      {homes?.length === 0 && !open && <p className="lede">{t('No homes listed yet. Listing is free and goes straight to tenants, no broker.')}</p>}
      <ul className="homes">
        {homes?.map((h) => (
          <li key={h.id} className="home stay">
            <div>
              <p className="mono faint">{t(h.active ? (h.mode === 'rent' ? 'Listed for rent' : 'Listed for sale') : 'Paused · not shown in search')}</p>
              <h3 className="title">{h.title}<span>, {h.city}</span></h3>
              <p className="price">{h.mode === 'rent' ? t('{price} a month', { price: rupees(h.price) }) : rupees(h.price)} <span>· {t('{n} sq ft', { n: h.area })}</span></p>
              {h.mode === 'rent' && <ul className="chips small">{ruleChips(h.rules).map((c) => <li key={c}>{c}</li>)}</ul>}
            </div>
            <div className="home-side">
              <div className="actions">
                <button type="button" className="ghost mono" onClick={() => startEdit(h)}>{t('Edit')}</button>
                <button type="button" className="ghost mono" onClick={() => setActive(h)}>{t(h.active ? 'Pause' : 'Relist')}</button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
