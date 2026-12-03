import { useState, type FormEvent } from 'react'
import { api } from './api'

/** Step two of a password reset: the page the emailed link opens, `#/reset?token=...`. */
export default function Reset() {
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
        <div className="panel-head"><p className="mono">Almost there</p><h1>Choose a new password</h1></div>
        {done ? (
          <p role="status" className="field">Your password is changed, and every device was logged out. <a href="#/login">Log in</a> with the new one.</p>
        ) : !token ? (
          <p role="alert" className="field form-error">This link is incomplete. Use the link from the email, or <a href="#/login">ask for a new one</a>.</p>
        ) : (
          <>
            <label className="field"><span className="mono">New password (8 or more characters)</span>
              <input type="password" required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            {error && <p role="alert" className="field form-error">{error} <a href="#/login">Ask for a new link</a></p>}
            <button className="panel-go" disabled={busy}><span>{busy ? 'Please wait…' : 'Change password'}</span><span aria-hidden="true">→</span></button>
          </>
        )}
      </form>
    </main>
  )
}
