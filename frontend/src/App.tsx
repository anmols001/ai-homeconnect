import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import Account from './Account'
import { api, type User } from './api'
import Auth from './Auth'
import Landing from './Landing'
import Search from './Search'

export default function App() {
  const [route, setRoute] = useState(location.hash)
  const [user, setUser] = useState<User | null>() // undefined while we check the login cookie

  useEffect(() => { api<User>('/auth/me').then(setUser, () => setUser(null)) }, [])

  useEffect(() => {
    const onHash = () => {
      const go = () => { flushSync(() => setRoute(location.hash)); window.scrollTo(0, 0) }
      // cross-fade between pages where the browser supports it, plain switch elsewhere
      if (document.startViewTransition) document.startViewTransition(go)
      else go()
    }
    addEventListener('hashchange', onHash)
    return () => removeEventListener('hashchange', onHash)
  }, [])

  const at = (p: string) => route.startsWith(p)
  const view = at('#/search') ? <Search />
    : at('#/login') ? <Auth onDone={setUser} />
      : at('#/account') ? (user === undefined ? null : user ? <Account user={user} onLogout={() => setUser(null)} /> : <Auth onDone={setUser} />)
        : <Landing />
  const landing = !['#/search', '#/login', '#/account'].some(at)

  return (
    <div className={landing ? 'page landing' : 'page'}>
      <header className="wrap top">
        <a className="brand" href="#/">AI Home<span>Connect</span></a>
        <nav className="mono nav">
          <a href="#/search">Find a home</a>
          {user ? <a href="#/account">My stays</a> : <a href="#/login">Log in</a>}
        </nav>
      </header>
      {view}
      <footer className="wrap mono">A final-year project · Listings shown are sample data, not real homes</footer>
    </div>
  )
}
