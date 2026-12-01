import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ruleChips, rupees } from './api'

describe('rupees', () => {
  it('writes amounts the way people say them', () => {
    expect(rupees(24000)).toBe('₹24,000')
    expect(rupees(1_200_000)).toBe('₹12 L')
    expect(rupees(450_000)).toBe('₹4.5 L')
    expect(rupees(12_500_000)).toBe('₹1.25 Cr')
  })
})

describe('ruleChips', () => {
  it('turns house rules into short phrases', () => {
    expect(ruleChips({ bachelors_ok: false, veg_only: true, pets_ok: true, gate_closes: '22:30' }))
      .toEqual(['No bachelors', 'Veg only', 'Pets OK', 'Gate closes 22:30'])
  })
  it('says nothing about rules that are unknown', () => expect(ruleChips()).toEqual([]))
})

describe('api', () => {
  afterEach(() => vi.unstubAllGlobals())
  const reply = (ok: boolean, body: unknown) => vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok, json: async () => body }))

  it('returns the JSON body and prefixes /api', async () => {
    reply(true, { id: 1 })
    expect(await api('/auth/me')).toEqual({ id: 1 })
    expect(fetch).toHaveBeenCalledWith('/api/auth/me', { method: 'GET' })
  })
  it('POSTs JSON when given a body', async () => {
    reply(true, {})
    await api('/auth/login', { email: 'a@b.c' })
    expect(fetch).toHaveBeenCalledWith('/api/auth/login', expect.objectContaining({ method: 'POST', body: '{"email":"a@b.c"}' }))
  })
  it('throws the server message', async () => {
    reply(false, { detail: 'Wrong email or password' })
    await expect(api('/auth/login', {})).rejects.toThrow('Wrong email or password')
  })
  it('names the field for validation errors', async () => {
    reply(false, { detail: [{ loc: ['body', 'password'], msg: 'too short' }] })
    await expect(api('/auth/register', {})).rejects.toThrow('password: too short')
  })
  it('falls back to a plain message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, json: async () => { throw new Error('not json') } }))
    await expect(api('/x')).rejects.toThrow('Something went wrong')
  })
})
