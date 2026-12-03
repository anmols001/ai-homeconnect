import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'
import { useT } from './i18n'

export type Pin = { id: number; lat: number; lng: number; score: number; label: string }

/** Matching homes as score pins, the office as a dark dot, with 5/10/15 km rings around it. */
export default function HomeMap({ work, pins, onPick }: { work: [number, number]; pins: Pin[]; onPick: (p: [number, number]) => void }) {
  const { t, lang } = useT()
  const el = useRef<HTMLDivElement>(null)
  const pick = useRef(onPick)
  pick.current = onPick // always the latest handler, without rebuilding the map when it changes

  useEffect(() => {
    if (!el.current) return
    const map = L.map(el.current, { scrollWheelZoom: false }).setView(work, 12)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map)
    map.on('click', (e) => pick.current([e.latlng.lat, e.latlng.lng])) // click anywhere to move your office there
    for (const km of [5, 10, 15]) {
      L.circle(work, { radius: km * 1000, color: '#7a3550', weight: 1, fill: false, dashArray: '4 6', interactive: false }).addTo(map)
    }
    L.circleMarker(work, { radius: 8, color: '#fff6e3', weight: 2, fillColor: '#241b1f', fillOpacity: 1 }).bindTooltip(t('Your office (click the map to move it)')).addTo(map)
    for (const p of pins) {
      const popup = document.createElement('div')
      popup.textContent = p.label // textContent, so listing text can never inject HTML
      L.marker([p.lat, p.lng], { title: p.label, icon: L.divIcon({ className: 'pin', html: `<span>${Math.round(p.score)}</span>`, iconSize: [34, 34] }) })
        .bindPopup(popup).addTo(map)
    }
    if (pins.length) map.fitBounds(L.latLngBounds([work, ...pins.map((p) => [p.lat, p.lng] as [number, number])]).pad(0.15))
    return () => { map.remove() }
  }, [work, pins, lang]) // eslint-disable-line react-hooks/exhaustive-deps

  return <div ref={el} className="map" role="region" aria-label={t('Map of matching homes. Click to set where you work.')} />
}
