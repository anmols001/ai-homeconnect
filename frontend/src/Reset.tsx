import { useState, type FormEvent } from 'react'
import { api } from './api'
import { useT } from './i18n'

/** Step two of a password reset: the page the emailed link opens, `#/reset?token=...`. */
export default function Reset() {
  const { t } = useT()
  const token = new URLSearchParams(location.hash.split('?')[1] ?? '').get('token') ?? ''
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { await api('/auth/reset', { token, password }); setDone(true) } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  return (
    <main className="wrap auth">
      <form className="panel" onSubmit={submit}>
        <div className="panel-head"><p className="mono">{t('Almost there')}</p><h1>{t('Choose a new password')}</h1></div>
        {done ? (
          <p role="status" className="field">{t('Your password is changed, and every device was logged out.')} <a href="#/login">{t('Log in')}</a> {t('with the new one.')}</p>
        ) : !token ? (
          <p role="alert" className="field form-error">{t('This link is incomplete. Use the link from the email, or')} <a href="#/login">{t('ask for a new one')}</a>.</p>
        ) : (
          <>
            <label className="field"><span className="mono">{t('New password (8 or more characters)')}</span>
              <input type="password" required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            {error && <p role="alert" className="field form-error">{error} <a href="#/login">{t('Ask for a new link')}</a></p>}
            <button className="panel-go" disabled={busy}><span>{t(busy ? 'Please wait…' : 'Change password')}</span><span aria-hidden="true">→</span></button>
          </>
        )}
      </form>
    </main>
  )
}
