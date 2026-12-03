import { useState } from 'react'
import { findPlaces, type Place } from './api'
import { useT } from './i18n'

/** Type an office or area, press Search, pick a result: it becomes the pinned office. Not a form, it sits inside one. */
export default function PlaceSearch({ hubs, onPick }: { hubs: [number, number][]; onPick: (at: [number, number]) => void }) {
  const { t, lang } = useT()
  const [q, setQ] = useState('')
  const [found, setFound] = useState<Place[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  async function go() {
    if (q.trim().length < 3 || !hubs.length) return
    setBusy(true); setErr('')
    try { setFound(await findPlaces(q.trim(), hubs, lang)) } catch (e) { setErr((e as Error).message); setFound(null) } finally { setBusy(false) }
  }

  return (
    <div className="field place">
      <span className="mono">{t('Or find your office by name')}</span>
      <div className="place-row">
        <input value={q} maxLength={100} placeholder={t('e.g. Sector 62 or Cyber Hub')} aria-label={t('Search for your office')}
          onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); go() } }} />
        <button type="button" className="mono" disabled={busy} onClick={go}>{busy ? t('Looking…') : t('Search')}</button>
      </div>
      {err && <p role="alert" className="form-error small-text">{err}</p>}
      {found && (found.length === 0
        ? <p className="faint small-text">{t('Nothing found near this city. OpenStreetMap knows areas and landmarks better than company names. Try those, or click the map.')}</p>
        : <ul className="place-list">{found.map((p) => (
          <li key={p.name + p.at.join()}><button type="button" onClick={() => { onPick(p.at); setFound(null); setQ('') }}>{p.name}</button></li>
        ))}</ul>)}
      <p className="faint small-text">{t('Search by OpenStreetMap. Your words are sent to them.')}</p>
    </div>
  )
}
