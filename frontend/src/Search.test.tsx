import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Search from './Search'

const meta = {
  note: 'SAMPLE DATA', cities: ['Noida'], hubs: { Noida: { 'Sector 62 IT hub': [28.627, 77.365] } }, amenities: ['gym'],
  personas: { young_professional: { budget: 3, commute: 3 } },
}
const home = {
  listing: { id: 1, title: '2 BHK in Sector 62', locality: 'Sector 62', city: 'Noida', price: 24000, area: 1100, bhk: 2, furnishing: 'semi', amenities: [],
    lat: 28.62, lng: 77.36, rules: {}, sample: true, owner_verified: false, mode: 'rent' },
  score: 80, taste_boost: 0, commute_min: 6, breakdown: {}, strengths: [], tradeoffs: [],
  costs: { deposit: 48000, deposit_months: 2, move_in: 72000 }, price_check: null, living: null,
}

let searches: { log: boolean; work: number[] }[] = []
beforeEach(() => {
  searches = []
  window.scrollTo = vi.fn()
  localStorage.clear()
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { body?: string }) => {
    if (url === '/api/meta') return { ok: true, json: async () => meta }
    if (url === '/api/recommend') { searches.push(JSON.parse(init!.body!)); return { ok: true, json: async () => [home] } }
    if (url === '/api/recommend/tips') return { ok: true, json: async () => [] }
    if (url.startsWith('https://nominatim.openstreetmap.org/')) {
      return { ok: true, json: async () => [{ display_name: 'Sector 62, Noida, Uttar Pradesh, India', lat: '28.62', lon: '77.36' }] }
    }
    return { ok: false, json: async () => ({ detail: 'no' }) }
  }))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('Search page', () => {
  it('shows homes as soon as it opens, without logging that as a search', async () => {
    render(<Search user={null} />)
    expect(await screen.findByText('Sector 62')).toBeTruthy()
    expect(searches).toHaveLength(1)
    expect(searches[0].log).toBe(false)
  })

  it('logs the search when the person presses Show homes', async () => {
    render(<Search user={null} />)
    await screen.findByText('Sector 62')
    fireEvent.click(screen.getByRole('button', { name: /Show homes/ }))
    await waitFor(() => expect(searches).toHaveLength(2))
    expect(searches[1].log).toBe(true)
  })

  it('picking a place from the office search pins it and searches again from there', async () => {
    render(<Search user={null} />)
    await screen.findByText('Sector 62')
    fireEvent.change(screen.getByLabelText('Search for your office'), { target: { value: 'Sector 62' } })
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Sector 62, Noida, Uttar Pradesh' }))
    await waitFor(() => expect(searches).toHaveLength(2))
    expect(searches[1].work).toEqual([28.62, 77.36])
    expect(searches[1].log).toBe(true)
    expect((screen.getByRole('combobox', { name: /Office near/ }) as HTMLSelectElement).value).toBe('__pin')
  })
})
