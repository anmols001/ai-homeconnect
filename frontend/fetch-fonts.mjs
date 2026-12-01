// Downloads Boska and Switzer unmodified from Fontshare into public/fonts (git-ignored).
// The ITF Free Font License allows self-hosting but not redistributing the files, so they are never committed.
import { mkdirSync, existsSync, writeFileSync } from 'node:fs'

const FAMILIES = ['boska@400,401', 'switzer@300,400,500,600']
const dir = new URL('./public/fonts/', import.meta.url)
mkdirSync(dir, { recursive: true })
const UA = { 'User-Agent': 'Mozilla/5.0 Chrome/130' } // without a browser UA the API may not return woff2

try {
  for (const f of FAMILIES) {
    const css = await (await fetch(`https://api.fontshare.com/v2/css?f[]=${f}&display=swap`, { headers: UA })).text()
    for (const block of css.match(/@font-face\s*{[^}]*}/g) ?? []) {
      const family = block.match(/font-family:\s*'([^']+)'/)[1].toLowerCase()
      const weight = block.match(/font-weight:\s*(\d+)/)[1]
      const italic = /font-style:\s*italic/.test(block) ? '-italic' : ''
      const url = 'https:' + block.match(/url\('(\/\/[^']+\.woff2)'\)/)[1]
      const out = new URL(`${family}-${weight}${italic}.woff2`, dir)
      if (existsSync(out)) continue
      const res = await fetch(url)
      if (!res.ok) throw new Error(`${url}: ${res.status}`)
      writeFileSync(out, Buffer.from(await res.arrayBuffer()))
      console.log('fetched', out.pathname.split('/').pop())
    }
  }
} catch (e) {
  console.warn('fonts not fetched, the site will use fallback fonts:', e.message) // never block a build over fonts
}
