import type { CSSProperties } from 'react'

const css = (vars: Record<string, number>) => vars as CSSProperties

const POINTS = [
  ['Notes from past tenants', 'Water hours, power cuts, monsoon flooding, how fast repairs happened, and whether the deposit came back. Written at move-out, only by people who actually lived there.'],
  ['House rules up front', 'Bachelors, food, pets, guests and gate timings are listed before you visit, so you only see homes that will say yes.'],
  ['Reviews both ways', 'Tenants review owners and owners review tenants after a real stay. Neither sees the other’s review until both are in.'],
  ['Sorted by how it fits you', 'Budget, distance to office, family size and what matters to you. Every home says why it is ranked where it is.'],
]

const RULES = ['Bachelors welcome', 'Veg only', 'No pets', 'Guests till 10 pm', 'Gate closes 11 pm', 'Families only']
const LINES = [<>Rent straight</>, <>from the owner.</>, <em>Know the house</em>, <>before you move in.</>]

export default function Landing() {
  return (
    <main>
      <section className="hero">
        <div className="wrap hero-top">
          <p className="mono reveal">Owner to tenant<br />No broker in between</p>
          <p className="mono reveal center" style={css({ '--d': 1 })}>Delhi NCR · Bengaluru<br />Hyderabad</p>
          <p className="mono reveal right" style={css({ '--d': 2 })}><a href="#/search">Explore homes<br />near your office →</a></p>
        </div>

        <div className="wrap hero-mid">
          <div>
            <h1 className="lines">
              {LINES.map((l, i) => <span key={i}><span style={css({ '--d': i })}>{l}</span></span>)}
            </h1>
            <p className="lede reveal" style={css({ '--d': 5 })}>
              Past tenants tell you how long the water runs, how often the power goes,
              and whether they got their deposit back.
            </p>
            <div className="reveal" style={css({ '--d': 6 })}>
              <a className="btn" href="#/search">Find a home</a>
              <button className="link" onClick={() => document.getElementById('how')?.scrollIntoView()}>How it works</button>
            </div>
          </div>

          <div className="hang">
            <i className="cord" /><i className="cord" />
            <aside className="note" aria-label="Example note from a past tenant">
              <p className="mono">Example note · past tenant</p>
              <h2>2 BHK, Sector 137, Noida</h2>
              <p className="mono faint">Lived here 2 years · left March 2025</p>
              <dl>
                <dt>Water</dt><dd>24 hours, good pressure</dd>
                <dt>Power cuts</dt><dd>1–2 a month, backup runs lights and fans</dd>
                <dt>Monsoon</dt><dd>No waterlogging on the lane</dd>
                <dt>Repairs</dt><dd>Geyser fixed in 2 days</dd>
                <dt>Deposit</dt><dd>Full ₹40,000 back in 9 days</dd>
              </dl>
              <blockquote>“Owner is strict about the 11 pm gate. Otherwise very easy to deal with.”</blockquote>
            </aside>
          </div>
        </div>

        <p className="wordmark" aria-hidden="true">
          {'HOMECONNECT'.split('').map((c, i) => <span key={i} style={css({ '--i': i })}>{c}</span>)}
        </p>
      </section>

      <section id="how" className="wrap band">
        <p className="mono on-scroll">How it is different</p>
        <h2 className="on-scroll">The things a broker never tells you, from people who lived there.</h2>
        <ol className="points">
          {POINTS.map(([title, text]) => (
            <li key={title} className="on-scroll"><b>{title}</b><p>{text}</p></li>
          ))}
        </ol>
      </section>

      <section className="wrap band">
        <p className="mono on-scroll">House rules</p>
        <h2 className="on-scroll">Know the rules before the visit.</h2>
        <ul className="chips on-scroll" aria-label="Example house rules">
          {RULES.map((r) => <li key={r}>{r}</li>)}
        </ul>
        <p className="lede on-scroll">Tell us who is moving in and we hide the homes that would turn you away.</p>
        <a className="btn on-scroll" href="#/search">Start looking</a>
      </section>
    </main>
  )
}
