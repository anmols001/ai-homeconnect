import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import Checklist from './Checklist'

beforeEach(() => localStorage.clear())
afterEach(cleanup)

describe('Checklist', () => {
  it('counts ticks and remembers them in this browser', () => {
    const { unmount } = render(<Checklist />)
    expect(screen.getByRole('status').textContent).toMatch(/^0 of \d+ done$/)
    fireEvent.click(screen.getByRole('checkbox', { name: /Check the person renting it out really owns it/ }))
    expect(screen.getByRole('status').textContent).toMatch(/^1 of \d+ done$/)
    unmount()
    render(<Checklist />) // a fresh visit to the page
    expect((screen.getByRole('checkbox', { name: /really owns it/ }) as HTMLInputElement).checked).toBe(true)
  })

  it('un-ticks, and survives broken saved data', () => {
    localStorage.setItem('rent-checklist', '{not json')
    render(<Checklist />)
    const box = screen.getByRole('checkbox', { name: /Pay rent by bank transfer/ })
    fireEvent.click(box)
    fireEvent.click(box)
    expect(screen.getByRole('status').textContent).toMatch(/^0 of/)
  })
})
