import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PlaceSearch from './PlaceSearch'

const hubs: [number, number][] = [[28.6, 77.3]]
const type = (text: string) => fireEvent.change(screen.getByLabelText('Search for your office'), { target: { value: text } })
function answers(rows: object[], ok = true) { return vi.stubGlobal('fetch', vi.fn(async () => ({ ok, json: async () => rows }))) }
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('PlaceSearch', () => {
  it('does not ask OpenStreetMap for one or two letters', () => {
    answers([])
    render(<PlaceSearch hubs={hubs} onPick={() => undefined} />)
    type('ab')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    expect(fetch).not.toHaveBeenCalled()
  })

  it('searches only when asked, not while typing', () => {
    answers([])
    render(<PlaceSearch hubs={hubs} onPick={() => undefined} />)
    type('Sector 62')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('hands the chosen place to the page as [lat, lng] and closes the list', async () => {
    answers([{ display_name: 'Sector 62, Noida, Uttar Pradesh, India', lat: '28.62', lon: '77.36' }])
    const onPick = vi.fn()
    render(<PlaceSearch hubs={hubs} onPick={onPick} />)
    type('Sector 62')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Sector 62, Noida, Uttar Pradesh' }))
    expect(onPick).toHaveBeenCalledWith([28.62, 77.36])
    expect(screen.queryByRole('button', { name: 'Sector 62, Noida, Uttar Pradesh' })).toBeNull()
  })

  it('says when nothing was found, and when the service is down', async () => {
    answers([])
    render(<PlaceSearch hubs={hubs} onPick={() => undefined} />)
    type('Nowhere')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    expect(await screen.findByText(/Nothing found near this city/)).toBeTruthy()
    answers([], false)
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    expect(await screen.findByRole('alert')).toBeTruthy()
  })
})
