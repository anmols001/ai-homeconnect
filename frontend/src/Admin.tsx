import { useCallback, useEffect, useState, type CSSProperties } from 'react'
import { api } from './api'
import { translate as t } from './i18n'

type Owner = { id: number; name: string; email: string; verify_note: string }
type Reported = { id: number; title: string; city: string; active: number; owner_name: string | null; reports: number; reasons: string }
type Stats = {
  users: Record<string, number>; listings: number; owner_listings: number; stays: number; reviews: number; searches: number
  top_cities: { city: string; n: number }[]; budgets: Record<'rent' | 'buy', Record<string, number>>
  most_saved: { id: number; title: string; city: string; n: number }[]
}
const CSV_HINT = `mode,city,locality,price,bhk,area,furnishing,amenities,bachelors_ok,veg_only,pets_ok,gate_closes,lat,lng,schools,safety,transit,green,lifestyle
rent,Noida,Sector 62,24000,2,1100,semi,gym|lift,yes,no,no,23:00,28.6270,77.3649,8,7,9,6,7`
const REASON: Record<string, string> = { broker: 'broker', fake: 'fake details', already_rented: 'already rented', other: 'other' }

function Bars({ data }: { data: Record<string, number> }) {
  const max = Math.max(1, ...Object.values(data))
  return (
    <div className="bars">
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="bar-row wide"><span>{t(k)}</span><span className="bar"><i style={{ '--v': (v / max) * 100 } as CSSProperties} /></span><span>{v}</span></div>
      ))}
    </div>
  )
}

export default function Admin() {
  const [owners, setOwners] = useState<Owner[]>([])
  const [reported, setReported] = useState<Reported[]>([])
  const [stats, setStats] = useState<Stats>()
  const [csv, setCsv] = useState('')
  const [imported, setImported] = useState<{ imported: number; errors: { line: number; error: string }[] }>()
  const [error, setError] = useState('')

  const load = useCallback(() => {
    Promise.all([api<Owner[]>('/admin/verifications'), api<Reported[]>('/admin/reports'), api<Stats>('/admin/analytics')])
      .then(([o, r, s]) => { setOwners(o); setReported(r); setStats(s) }, (e: Error) => setError(e.message))
  }, [])
  useEffect(load, [load])

  async function act(path: string, body: object) {
    setError('')
    try { await api(path, body); load() } catch (e) { setError((e as Error).message) }
  }

  async function runImport() {
    setError('')
    try { setImported(await api('/admin/import', { csv })); load() } catch (e) { setError((e as Error).message) }
  }

  return (
    <main className="wrap admin">
      <p className="mono">{t('Admin')}</p>
      <h1 className="section-title">{t('Keeping it broker-free')}</h1>
      {error && <p role="alert" className="error">{error}</p>}

      {stats && (
        <>
          <dl className="stats">
            {([['Tenants', stats.users.tenant ?? 0], ['Owners', stats.users.owner ?? 0], ['Homes listed', stats.listings],
              ['By owners', stats.owner_listings], ['Stays', stats.stays], ['Reviews', stats.reviews], ['Searches', stats.searches]] as const)
              .map(([k, v]) => <div key={k}><dt className="mono faint">{t(k)}</dt><dd>{v}</dd></div>)}
          </dl>
          <div className="admin-grid">
            <section><p className="mono">{t('Rent budgets searched')}</p><Bars data={stats.budgets.rent} /></section>
            <section><p className="mono">{t('Buy budgets searched')}</p><Bars data={stats.budgets.buy} /></section>
            <section><p className="mono">{t('Top cities')}</p><Bars data={Object.fromEntries(stats.top_cities.map((c) => [c.city, c.n]))} /></section>
            <section><p className="mono">{t('Most saved homes')}</p>
              {stats.most_saved.length ? <ol className="plain">{stats.most_saved.map((s) => <li key={s.id}>{s.title}, {s.city} <span className="faint">· {s.n}</span></li>)}</ol>
                : <p className="faint small-text">{t('No saves yet.')}</p>}</section>
          </div>
        </>
      )}

      <section className="admin-block">
        <p className="mono">{t('Owner verification')}</p>
        {owners.length === 0 ? <p className="faint small-text">{t('No owners waiting.')}</p> : (
          <ul className="homes">{owners.map((o) => (
            <li key={o.id} className="home stay">
              <div><h3 className="title">{o.name}</h3><p className="meta">{o.email}</p><p className="notice">{t('Proof: {note}', { note: o.verify_note })}</p></div>
              <div className="home-side"><div className="actions">
                <button type="button" className="ghost mono" onClick={() => act(`/admin/verify/${o.id}`, { approve: true })}>{t('Approve')}</button>
                <button type="button" className="ghost mono" onClick={() => act(`/admin/verify/${o.id}`, { approve: false })}>{t('Reject')}</button>
              </div></div>
            </li>))}</ul>
        )}
      </section>

      <section className="admin-block">
        <p className="mono">{t('Reported listings · 3 reports hide a home automatically')}</p>
        {reported.length === 0 ? <p className="faint small-text">{t('Nothing reported.')}</p> : (
          <ul className="homes">{reported.map((r) => (
            <li key={r.id} className="home stay">
              <div>
                <p className="mono faint">{t(r.active ? 'Visible' : 'Hidden')} · {t(r.reports === 1 ? '{n} report' : '{n} reports', { n: r.reports })}</p>
                <h3 className="title">{r.title}<span>, {r.city}</span></h3>
                <p className="meta">{t('Owner: {name} · Reasons: {reasons}', { name: r.owner_name ?? t('sample data'), reasons: r.reasons.split(',').map((x) => t(REASON[x] ?? x)).join(', ') })}</p>
              </div>
              <div className="home-side"><div className="actions">
                <button type="button" className="ghost mono" onClick={() => act(`/listings/${r.id}/active`, { active: !r.active })}>{t(r.active ? 'Hide' : 'Restore')}</button>
              </div></div>
            </li>))}</ul>
        )}
      </section>

      <section className="admin-block">
        <p className="mono">{t('Import listings from CSV')}</p>
        <p className="faint small-text">{t('First line is the header. Amenities are separated with |. Bad rows are skipped and listed below.')}</p>
        <textarea className="csv" rows={6} value={csv} placeholder={CSV_HINT} onChange={(e) => setCsv(e.target.value)} aria-label={t('CSV data')} />
        <div className="stay-actions"><button type="button" className="btn" disabled={!csv.trim()} onClick={runImport}>{t('Import')}</button></div>
        {imported && (
          <div className="notice" role="status">
            {t(imported.imported === 1 ? 'Imported {n} home.' : 'Imported {n} homes.', { n: imported.imported })}
            {imported.errors.map((e) => <div key={e.line}>{t('Line {line}: {error}', { line: e.line, error: e.error })}</div>)}
          </div>
        )}
      </section>
    </main>
  )
}
