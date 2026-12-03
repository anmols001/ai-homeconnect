import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Auth from './Auth'
import Reset from './Reset'

afterEach(() => { cleanup(); vi.unstubAllGlobals(); location.hash = '' })
const reply = (ok: boolean, body: unknown) => vi.stubGlobal('fetch', vi.fn(async () => ({ ok, json: async () => body })))

describe('forgot password', () => {
  it('asks for an email and gives the same answer for any address', async () => {
    reply(true, { ok: true })
    render(<Auth onDone={() => undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'Forgot your password?' }))
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'who@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: /Email me a link/ }))
    expect((await screen.findByRole('status')).textContent).toMatch(/If there is an account for who@example.com/)
    expect(fetch).toHaveBeenCalledWith('/api/auth/forgot', expect.objectContaining({ body: '{"email":"who@example.com"}' }))
  })
})

describe('reset page', () => {
  it('sends the token from the link with the new password', async () => {
    location.hash = '#/reset?token=abc123'
    reply(true, { ok: true })
    render(<Reset />)
    fireEvent.change(screen.getByLabelText(/New password/), { target: { value: 'a-new-password' } })
    fireEvent.click(screen.getByRole('button', { name: /Change password/ }))
    expect((await screen.findByRole('status')).textContent).toMatch(/Your password is changed/)
    expect(fetch).toHaveBeenCalledWith('/api/auth/reset', expect.objectContaining({ body: '{"token":"abc123","password":"a-new-password"}' }))
  })

  it('shows the server message when the link has expired', async () => {
    location.hash = '#/reset?token=old'
    reply(false, { detail: 'This link has expired or was already used. Ask for a new one.' })
    render(<Reset />)
    fireEvent.change(screen.getByLabelText(/New password/), { target: { value: 'a-new-password' } })
    fireEvent.click(screen.getByRole('button', { name: /Change password/ }))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(/expired or was already used/))
  })

  it('does not offer the form without a token', () => {
    location.hash = '#/reset'
    render(<Reset />)
    expect(screen.getByRole('alert').textContent).toMatch(/link is incomplete/)
    expect(screen.queryByLabelText(/New password/)).toBeNull()
  })
})
