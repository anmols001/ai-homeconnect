import { lazy, Suspense, useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import Account from './Account'
import { api, type User } from './api'
import Auth from './Auth'
import Checklist from './Checklist'
import Flatmates from './Flatmates'
import Landing from './Landing'
import Reset from './Reset'
import { useT } from './i18n'
import Search from './Search'

const Admin = lazy(() => import('./Admin')) // only admins ever load this code

export default function App() {
  const { t, lang, setLang } = useT()
  const [route, setRoute] = useState(location.hash)
  const [user, setUser] = useState<User | null>() // undefined while we check the login cookie

  useEffect(() => { api<User>('/auth/me').then(setUser, () => setUser(null)) }, [])

  useEffect(() => {
    const onHash = () => {
      const go = () => { flushSync(() => setRoute(location.hash)); window.scrollTo(0, 0) }
      // cross-fade between pages where the browser supports it, plain switch elsewhere
      if (document.startViewTransition) {
        // a fast second navigation skips the first transition; that rejects these promises and is harmless
        const vt = document.startViewTransition(go)
        vt.ready.catch(() => undefined); vt.finished.catch(() => undefined)
      } else go()
    }
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])

  const at = (p: string) => route.startsWith(p)
  const needsLogin = (page: JSX.Element) => (user === undefined ? null : user ? page : <Auth onDone={setUser} />)
  const view = at('#/search') ? <Search user={user} />
    : at('#/reset') ? <Reset />
    : at('#/checklist') ? <Checklist />
    : at('#/login') ? <Auth onDone={setUser} />
      : at('#/account') ? needsLogin(<Account user={user!} onLogout={() => setUser(null)} onUser={setUser} />)
        : at('#/flatmates') ? needsLogin(<Flatmates user={user!} />)
        : at('#/admin') ? needsLogin(user?.is_admin ? <Suspense fallback={null}><Admin /></Suspense> : <main className="wrap"><p className="lede">{t('This page is for admins only.')}</p></main>)
          : <Landing />
  const landing = !['#/search', '#/login', '#/account', '#/admin', '#/flatmates', '#/checklist', '#/reset'].some(at)

  return (
    <div className={landing ? 'page landing' : 'page'}>
      <header className="wrap top">
        <a className="brand" href="#/">AI Home<span>Connect</span></a>
        <nav className="mono nav">
          <a href="#/search">{t('Find a home')}</a>
          <a href="#/checklist">{t('Rent checklist')}</a>
          {user?.role === 'tenant' ? <a href="#/flatmates">{t('Flatmates')}</a> : null}
          {user?.is_admin ? <a href="#/admin">Admin</a> : null}
          {user ? <a href="#/account">{t(user.role === 'owner' ? 'My homes' : 'My stays')}</a> : <a href="#/login">{t('Log in')}</a>}
          <button type="button" className="link lang" lang={lang === 'en' ? 'hi' : 'en'} aria-label={t('Change language')}
            onClick={() => setLang(lang === 'en' ? 'hi' : 'en')}>{lang === 'en' ? 'हिन्दी' : 'English'}</button>
        </nav>
      </header>
      {view}
      <footer className="wrap mono">{t('A final-year project · Listings marked “sample” are made-up data, not real homes')}</footer>
    </div>
  )
}
