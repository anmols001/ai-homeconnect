import { describe, expect, it } from 'vitest'
import { HI } from './hi'
import { setCurrentLang, translate } from './i18n'

const holes = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join()

describe('Hindi dictionary', () => {
  it('keeps every {placeholder} of the English text', () => {
    for (const [en, hi] of Object.entries(HI)) expect(holes(hi), en).toBe(holes(en))
  })
  it('has no empty translations', () => {
    for (const [en, hi] of Object.entries(HI)) expect(hi.trim(), en).not.toBe('')
  })
})

describe('translate', () => {
  it('stays English by default and fills values', () => {
    setCurrentLang('en')
    expect(translate('Gate closes {time}', { time: '11 pm' })).toBe('Gate closes 11 pm')
  })
  it('uses Hindi, fills values, and falls back to English when missing', () => {
    setCurrentLang('hi')
    expect(translate('Show homes')).toBe(HI['Show homes'])
    expect(translate('{n} min', { n: 5 })).toBe('5 मिनट')
    expect(translate('No such text')).toBe('No such text')
    setCurrentLang('en')
  })
})
