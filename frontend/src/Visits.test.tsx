import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { VisitList } from './Visits'

const visit = { id: 1, title: '2 BHK', locality: 'Kondapur', city: 'Hyderabad', slot: '2099-01-05T10:00', note: '', status: 'requested',
  other_name: 'Meera', other_email: null, past: false }
const user = (role: string) => ({ id: 1, name: 'A', email: 'a@x.in', role, is_admin: 0, verified: 0, verify_note: null }) as never

function visitsAre(v: object[]) { vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => v }))) }
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('VisitList', () => {
  it('lets an owner accept or decline a waiting request', async () => {
    visitsAre([visit])
    render(<VisitList user={user('owner')} />)
    expect(await screen.findByText(/Waiting for you/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Accept' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Decline' })).toBeTruthy()
  })

  it('lets a tenant only cancel, and shows the owner email once accepted', async () => {
    visitsAre([{ ...visit, status: 'accepted', other_email: 'owner@x.in' }])
    render(<VisitList user={user('tenant')} />)
    expect(await screen.findByText('owner@x.in')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Accept' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy()
  })

  it('offers no actions once the time has passed', async () => {
    visitsAre([{ ...visit, past: true }])
    render(<VisitList user={user('owner')} />)
    expect(await screen.findByText(/Time passed/)).toBeTruthy()
    expect(screen.queryByRole('button')).toBeNull()
  })
})
