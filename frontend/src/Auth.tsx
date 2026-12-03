import { useState, type ChangeEvent, type FormEvent } from 'react'
import { api, type User } from './api'

/** Step one of a password reset: ask for the email. The answer is the same whether or not the address has an account. */
function Forgot({ back }: { back: () => void }) {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault(); setError('')
    try { await api('/auth/forgot', { email }); setSent(true) } catch (err) { setError((err as Error).message) }
  }
  return (
    <main className="wrap auth">
      <form className="panel" onSubmit={submit}>
        <div className="panel-head"><p className="mono">Locked out?</p><h1>Reset your password</h1></div>
        {sent ? (
          <p role="status" className="field">If there is an account for {email}, we have emailed it a link. The link works once, for 30 minutes.</p>
        ) : (
          <>
            <label className="field"><span className="mono">Email</span>
              <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            {error && <p role="alert" className="field form-error">{error}</p>}
            <button className="panel-go"><span>Email me a link</span><span aria-hidden="true">→</span></button>
          </>
        )}
      </form>
      <p className="switch"><button type="button" className="link" onClick={back}>Back to log in</button></p>
    </main>
  )
}

export default function Auth({ onDone }: { onDone: (u: User) => void }) {
  const [mode, setMode] = useState<'login' | 'signup' | 'forgot'>('login')
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'tenant' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string) => (e: ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value })
  const login = mode === 'login'

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const u = await api<User>(login ? '/auth/login' : '/auth/register', login ? { email: form.email, password: form.password } : form)
      onDone(u)
      if (!location.hash.startsWith('#/account')) location.hash = '#/account'
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  if (mode === 'forgot') return <Forgot back={() => setMode('login')} />

  return (
    <main className="wrap auth">
      <form className="panel" onSubmit={submit}>
        <div className="panel-head">
          <p className="mono">{login ? 'Welcome back' : 'New here'}</p>
          <h1>{login ? 'Log in' : 'Create your account'}</h1>
        </div>
        {!login && (
          <>
            <label className="field"><span className="mono">Your name</span>
              <input required minLength={2} maxLength={60} autoComplete="name" value={form.name} onChange={set('name')} /></label>
            <fieldset className="field">
              <legend className="mono">I am</legend>
              <div className="pills">
                {[['tenant', 'Looking for a home'], ['owner', 'Renting out a home']].map(([v, label]) => (
                  <label key={v}><input type="radio" name="role" value={v} checked={form.role === v} onChange={set('role')} /><span>{label}</span></label>
                ))}
              </div>
            </fieldset>
          </>
        )}
        <label className="field"><span className="mono">Email</span>
          <input type="email" required autoComplete="email" value={form.email} onChange={set('email')} /></label>
        <label className="field"><span className="mono">Password{login ? '' : ' (8 or more characters)'}</span>
          <input type="password" required minLength={login ? 1 : 8} autoComplete={login ? 'current-password' : 'new-password'}
            value={form.password} onChange={set('password')} /></label>
        {error && <p role="alert" className="field form-error">{error}</p>}
        <button className="panel-go" disabled={busy}>
          <span>{busy ? 'Please wait…' : login ? 'Log in' : 'Create account'}</span><span aria-hidden="true">→</span>
        </button>
      </form>
      {login && <p className="switch"><button type="button" className="link" onClick={() => setMode('forgot')}>Forgot your password?</button></p>}
      <p className="switch">
        {login ? 'New here?' : 'Already have an account?'}
        <button type="button" className="link" onClick={() => { setMode(login ? 'signup' : 'login'); setError('') }}>
          {login ? 'Create an account' : 'Log in'}</button>
      </p>
    </main>
  )
}
