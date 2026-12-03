import { useState, type ReactNode } from 'react'
import { initialLang, LANG_KEY, LangContext, setCurrentLang, type Lang } from './i18n'

export default function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => { const l = initialLang(); setCurrentLang(l); document.documentElement.lang = l; return l })
  function setLang(l: Lang) {
    setCurrentLang(l) // before the re-render, so every t() call in it already sees the new language
    document.documentElement.lang = l
    try { localStorage.setItem(LANG_KEY, l) } catch { /* private mode: it just will not be remembered */ }
    setLangState(l)
  }
  return <LangContext.Provider value={{ lang, setLang }}>{children}</LangContext.Provider>
}
