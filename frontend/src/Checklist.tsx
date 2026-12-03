import { useState } from 'react'
import { useT } from './i18n'

type Item = { id: string; text: string; why: string }
const SECTIONS: { title: string; items: Item[] }[] = [
  { title: 'Before you pay anything', items: [
    { id: 'see', text: 'See the home in person, in daylight', why: 'Check water pressure, phone signal, damp patches and the power backup. Compare with the notes from past tenants on the search page.' },
    { id: 'owner', text: 'Check the person renting it out really owns it', why: 'Ask to see the sale deed, a property tax receipt or a recent electricity bill in their name, and match the name to their ID. If someone else is dealing for them, get the owner’s permission in writing.' },
    { id: 'society', text: 'If it is in a housing society, ask about its rules for tenants', why: 'Some societies need a no-objection letter or a tenant registration, and charge monthly maintenance that someone has to pay.' },
    { id: 'record', text: 'Look at the owner’s record on this site', why: 'A “Verified owner” badge and reviews from past tenants tell you more than a promise does.' },
    { id: 'advance', text: 'Pay nothing big before you have read a draft agreement', why: 'If you pay a small token, pay by bank transfer or UPI and get a written receipt saying what it is for and when it is returned.' },
  ] },
  { title: 'What the agreement should say', items: [
    { id: 'parties', text: 'Names, addresses and IDs of both sides, and the exact address of the home', why: 'Check each name and number yourself against the original ID.' },
    { id: 'rent', text: 'The rent, the due date and how it is paid', why: 'Write the amount in numbers and words, and say whether maintenance is included.' },
    { id: 'term', text: 'How long it lasts, and the lock-in period', why: 'Most home rentals run for 11 months. A lease for more than a year has to be registered under the Registration Act. Stamp duty is set by each state, so ask what applies in yours.' },
    { id: 'deposit', text: 'The deposit, when it comes back and what can be taken out of it', why: 'Name the number of days after you move out. The central Model Tenancy Act suggests at most 2 months’ rent for a home, but it only applies in states that have adopted it, and many owners ask for more.' },
    { id: 'increase', text: 'How much the rent goes up each year', why: 'Write the percentage or the rule, so it is not a surprise at renewal.' },
    { id: 'notice', text: 'The notice period for both sides', why: 'Say how many months’ notice the owner and the tenant must give, in writing.' },
    { id: 'bills', text: 'Who pays for what: maintenance, electricity, water, repairs', why: 'Say which repairs are the owner’s job and which are yours, and who pays for painting when you leave.' },
    { id: 'rules', text: 'The house rules, matching what the listing said', why: 'Guests, pets, bachelors, vegetarian-only, gate timing and subletting. If the listing said one thing, the agreement should say the same.' },
    { id: 'police', text: 'Who will do the police verification', why: 'Many cities ask owners to give the police their tenants’ details. Agree who does it and when.' },
    { id: 'sign', text: 'Both sides sign every page, and each keeps an original', why: 'A photo on a phone is not an original.' },
  ] },
  { title: 'On move-in day', items: [
    { id: 'photos', text: 'Photograph or film every room, wall and fitting', why: 'Date the photos and send them to the owner the same day, so you both hold the same record.' },
    { id: 'inventory', text: 'Sign a list of furniture and appliances', why: 'Note anything already broken or marked.' },
    { id: 'meters', text: 'Note the electricity, water and gas meter readings', why: 'Ask that bills are in your name from now on, or that the owner shows you the last paid bill.' },
    { id: 'keys', text: 'Count the keys, and ask whether the locks were changed', why: 'You should know exactly who else holds a key.' },
    { id: 'receipt', text: 'Get a receipt for the deposit and the first month’s rent', why: 'It should show the amount, the date and what it was for.' },
  ] },
  { title: 'While you live there', items: [
    { id: 'pay', text: 'Pay rent by bank transfer or UPI and keep the proof', why: 'Cash leaves nothing to show later.' },
    { id: 'hra', text: 'Ask for a rent receipt each month', why: 'You need them for an HRA tax claim. If the rent is more than ₹1 lakh a year, the claim needs the owner’s PAN, so ask early.' },
    { id: 'repairs', text: 'Report repairs in writing, and keep a copy', why: 'A message or email counts. A phone call does not.' },
  ] },
  { title: 'When you leave', items: [
    { id: 'leave', text: 'Give notice in writing, as the agreement says', why: 'Keep proof that it was sent and on what date.' },
    { id: 'walk', text: 'Walk through the home with the owner, against your move-in photos', why: 'Agree any deduction in writing before you hand over the keys.' },
    { id: 'refund', text: 'Get the deposit back as agreed, and clear the last bills', why: 'Note the final meter readings and ask for a short note saying nothing is owed.' },
  ] },
]
const TOTAL = SECTIONS.reduce((n, s) => n + s.items.length, 0)
const KEY = 'rent-checklist'

function loadTicks(): string[] {
  try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') } catch { return [] } // private mode or bad data: start fresh
}

export default function Checklist() {
  const { t } = useT()
  const [done, setDone] = useState<string[]>(loadTicks)
  function toggle(id: string) {
    const next = done.includes(id) ? done.filter((d) => d !== id) : [...done, id]
    setDone(next)
    try { localStorage.setItem(KEY, JSON.stringify(next)) } catch { /* private mode: it just will not be remembered */ }
  }

  return (
    <main className="wrap checklist">
      <p className="mono">{t('Renting a home')}</p>
      <h1 className="section-title">{t('Before you sign, and after')}</h1>
      <p className="lede">{t('A plain checklist for tenants. Your ticks are saved in this browser only.')}</p>
      <p className="mono" role="status" aria-live="polite">{t('{done} of {total} done', { done: done.length, total: TOTAL })}</p>
      {SECTIONS.map((s) => (
        <fieldset key={s.title} className="check-group">
          <legend className="mono">{t(s.title)}</legend>
          {s.items.map((i) => (
            <label key={i.id} className="check-item">
              <input type="checkbox" checked={done.includes(i.id)} onChange={() => toggle(i.id)} />
              <span><strong>{t(i.text)}</strong><small>{t(i.why)}</small></span>
            </label>
          ))}
        </fieldset>
      ))}
      <p className="faint small-text">
        {t('This is general information, not legal advice. Rules differ by state and change, so check the details for your city.')}{' '}
        {t('Points were checked in December 2026 against:')}{' '}
        <a href="https://blog.ipleaders.in/stamp-duty-attestation-registration-lease-agreements/" rel="noreferrer">{t('stamp duty and registration of leases')}</a>,{' '}
        <a href="https://www.deccanherald.com/india/union-cabinet-approves-model-tenancy-act-district-wise-rent-courts-new-security-deposit-rules-992937.html" rel="noreferrer">{t('the Model Tenancy Act')}</a> {t('and')}{' '}
        <a href="https://cleartax.in/s/landlord-pan-card-mandatory-for-hra-exemption" rel="noreferrer">{t('the landlord’s PAN for HRA')}</a>.
      </p>
    </main>
  )
}
