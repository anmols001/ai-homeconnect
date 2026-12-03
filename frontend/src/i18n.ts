import { createContext, useContext } from 'react'
import { HI } from './hi'

export type Lang = 'en' | 'hi'
export const LANG_KEY = 'lang'

/** First visit: Hindi if the browser asks for it, otherwise English. After that, whatever the person chose. */
export function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(LANG_KEY)
    if (saved === 'en' || saved === 'hi') return saved
  } catch { /* private mode: fall through */ }
  return navigator.language?.toLowerCase().startsWith('hi') ? 'hi' : 'en'
}

let current: Lang = 'en'
export function setCurrentLang(l: Lang) { current = l }

/** The English text is the key. A string with no Hindi entry shows in English, so nothing ever goes blank. {name} marks a value to fill in. */
export function translate(s: string, vars?: Record<string, string | number>): string {
  const text = current === 'hi' ? HI[s] ?? s : s
  return vars ? text.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? '')) : text
}

export const LangContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: 'en', setLang: () => undefined })

/** `t` for text, `lang` for things that depend on the language, such as date formats. Re-renders the caller when the language changes. */
export function useT() {
  const { lang, setLang } = useContext(LangContext)
  return { t: translate, lang, setLang }
}

/** Locale for dates, following the chosen language. */
export const locale = () => (current === 'hi' ? 'hi-IN' : 'en-IN')
