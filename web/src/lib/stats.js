import { D, str, tags, custom } from './store.js'
export const BANDS = [['Under ₹1 Cr', 0, 1], ['₹1–10 Cr', 1, 10], ['₹10–50 Cr', 10, 50], ['₹50–250 Cr', 50, 250], ['₹250–1,000 Cr', 250, 1000], ['Over ₹1,000 Cr', 1000, Infinity]]
export const CAPS = [['Under ₹1 L', 0, .01], ['₹1–10 L', .01, .1], ['₹10 L–1 Cr', .1, 1], ['₹1–10 Cr', 1, 10], ['₹10–25 Cr', 10, 25], ['Over ₹25 Cr', 25, Infinity]]
export const median = v => { if (!v.length) return null; const s = [...v].sort((a, b) => a - b), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2 }
export const top = (map, n = Infinity) => [...map].filter(x => x[0]).sort((a, b) => b[1] - a[1]).slice(0, n)
export const yearNow = () => new Date().getFullYear()
const add = (m, k) => m.set(k, (m.get(k) || 0) + 1)

// one pass over some rows of the list
export function measure(rows) {
  const y = yearNow(), district = new Map(), sector = new Map(), status = new Map(), year = new Map(), sectorPL = new Map(), live = new Map(), cross = new Map(), team = new Map()
  const drops = D.columns.filter(c => c.type === 'dropdown' || c.type === 'yesno'); for (const c of drops) team.set(c.key, new Map())
  const rev = BANDS.map(() => 0), cap = CAPS.map(() => 0), revenues = [], margins = [], sectorRev = new Map()
  let active = 0, profit = 0, loss = 0, fresh = 0, withFig = 0, mb = 0, sme = 0
  for (const i of rows) {
    const d = str('district', i), on = str('status', i) === 'Active', r = D.revenue[i], p = D.profit[i], secs = tags('sectors', i), sc = str('screen', i)
    add(district, d); add(status, str('status', i)); if (on) active++
    { const q = live.get(d) || [0, 0]; q[on ? 0 : 1]++; live.set(d, q) }
    const yy = D.inc[i] / 10000 | 0; if (yy) add(year, yy); if (yy === y) fresh++
    if (r !== null && r >= 0) withFig++
    if (r > 0) { revenues.push(r); rev[BANDS.findIndex(b => r / 1e7 < b[2])]++ }
    if (D.cap[i] !== null) cap[CAPS.findIndex(b => D.cap[i] / 1e7 < b[2])]++
    if (D.margin[i] !== null) margins.push(D.margin[i])
    if (p !== null && p !== 0) { if (p > 0) profit++; else loss++ }
    if (sc === 'Mainboard-scale') mb++; else if (sc === 'SME-scale') sme++
    for (const s of secs) {
      add(sector, s); add(cross, d + '|' + s)
      if (r > 0) { let l = sectorRev.get(s); if (!l) sectorRev.set(s, l = []); l.push(r) }
      if (p !== null && p !== 0) { const q = sectorPL.get(s) || [0, 0]; q[p > 0 ? 0 : 1]++; sectorPL.set(s, q) }
    }
    for (const c of drops) { const v = custom(c.key, i); if (v) add(team.get(c.key), v) }
  }
  return { n: rows.length, active, profit, loss, fresh, withFig, mb, sme, district, sector, status, live, cross, sectorPL, sectorRev, rev, cap,
    withRev: revenues.length, median: median(revenues), margin: median(margins), drops, team,
    years: (n = 15) => Array.from({ length: n }, (_, k) => [y - n + 1 + k, year.get(y - n + 1 + k) || 0]) }
}
export const everyRow = () => Array.from({ length: D.n }, (_, i) => i)
