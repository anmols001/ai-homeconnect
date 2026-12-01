import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

const user = { id: 1, name: 'Meera', email: 'm@x.in', role: 'tenant', is_admin: 0, verified: 0, verify_note: null }

// Only /auth/me is answered; every other call fails quietly, which these pages handle.
function loggedInAs(u: object | null) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) =>
    url === '/api/auth/me' && u ? { ok: true, json: async () => u } : { ok: false, json: async () => ({ detail: 'no' }) }))
}

beforeEach(() => { window.scrollTo = vi.fn() })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); location.hash = '' })

describe('App', () => {
  it('shows the landing page and a Log in link to visitors', async () => {
    loggedInAs(null)
    location.hash = ''
    render(<App />)
    expect(await screen.findByRole('link', { name: 'Log in' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Flatmates' })).toBeNull()
  })

  it('asks for a login before showing My stays', async () => {
    loggedInAs(null)
    location.hash = '#/account'
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeTruthy()
  })

  it('shows tenants Flatmates and My stays, but not Admin', async () => {
    loggedInAs(user)
    render(<App />)
    expect(await screen.findByRole('link', { name: 'Flatmates' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'My stays' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Admin' })).toBeNull()
  })

  it('keeps non-admins out of the admin page', async () => {
    loggedInAs(user)
    location.hash = '#/admin'
    render(<App />)
    expect(await screen.findByText('This page is for admins only.')).toBeTruthy()
  })

  it('shows owners My homes and no Flatmates link', async () => {
    loggedInAs({ ...user, role: 'owner' })
    render(<App />)
    expect(await screen.findByRole('link', { name: 'My homes' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Flatmates' })).toBeNull()
  })
})
