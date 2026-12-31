import { D, lower, custom, str, order } from './store.js'
import { hits } from './topics.js'

export const BASE_FACETS = [['district', 'District'], ['sectors', 'Sector'], ['subsectors', 'Sub-sector'], ['status', 'Status'],
  ['entity_type', 'Entity type'], ['city', 'City'], ['ipo', 'IPO verdict (3 years)'], ['screen', 'IPO rough screen (1 year)']]
export const BLANK = '(blank)'
export const blankFilters = () => ({ q: '', does: '', skip: [], pin: '', y0: '', y1: '', cap0: '', cap1: '', auth0: '', auth1: '', pr0: '', pr1: '', rev0: '', rev1: '', revBlank: false, eq0: '', eq1: '', eqBlank: false, result: '', sel: {}, range: {} })

function facets() {
  const out = BASE_FACETS.map(([key, label]) => ({ key, label, values: D[key].d, multi: key === 'sectors' || key === 'subsectors', codes: D[key].i }))
  for (const c of D.columns) {
    if (c.type !== 'dropdown' && c.type !== 'yesno') continue
    const values = [BLANK, ...(c.type === 'yesno' ? ['Yes', 'No'] : c.options)], codes = new Int16Array(D.n)
    for (const [i, v] of Object.entries(D.custom[c.key] || {})) { let j = values.indexOf(v); if (j < 0) j = values.push(v) - 1; codes[i] = j }
    out.push({ key: 'custom.' + c.key, label: c.label, values, codes })
  }
  return out
}

const lim = v => v === '' || v == null || !isFinite(+v) ? null : +v

// One pass. A row that fails exactly one facet still counts towards that facet's own options.
export function run(f, sortKey, desc) {
  const F = facets(), n = D.n
  const sel = F.map(x => {
    const s = f.sel[x.key]
    if (!s?.length) return null
    const m = new Uint8Array(x.values.length)
    for (let j = 0; j < x.values.length; j++) if (s.includes(x.values[j])) m[j] = 1
    return m
  })
  const counts = F.map(x => new Int32Array(x.values.length))
  const pass = new Uint8Array(n)
  const q = f.q.trim().toLowerCase(), pin = f.pin.trim()
  const y0 = lim(f.y0), y1 = lim(f.y1), c0 = lim(f.cap0), c1 = lim(f.cap1), r0 = lim(f.rev0), r1 = lim(f.rev1)
  // "blank" adds the companies with no figure to the range; on its own it shows only those
  const money = (v, lo, hi, blank) => {
    if (lo === null && hi === null) return !blank || v === null
    if (v === null) return !!blank
    return (lo === null || v >= lo * 1e7 - .5) && (hi === null || v <= hi * 1e7 + .5)   // half a rupee either way, so an exact amount is found
  }
  const e0 = lim(f.eq0), e1 = lim(f.eq1), a0 = lim(f.auth0), a1 = lim(f.auth1), p0 = lim(f.pr0), p1 = lim(f.pr1)
  const tests = Object.entries(f.range).map(([key, r]) => {
    const col = D.columns.find(c => c.key === key)
    if (!col) return null
    if (col.type === 'number' || col.type === 'date') {
      const num = col.type === 'number', lo = r.from ? (num ? +r.from : r.from) : null, hi = r.to ? (num ? +r.to : r.to) : null
      if (lo === null && hi === null) return null
      return i => { let v = custom(key, i); if (v === '') return false; if (num) v = +v; return (lo === null || v >= lo) && (hi === null || v <= hi) }
    }
    const t = (r.text || '').toLowerCase()
    return t ? i => String(custom(key, i)).toLowerCase().includes(t) : null
  }).filter(Boolean)
  const does = f.does ? hits(f.does, f.skip)?.at : null   // “What they do”: by tag or by name
  let total = 0
  for (let i = 0; i < n; i++) {
    if (does && !does[i]) continue
    if (q && !lower[i].includes(q)) continue
    if (pin && !str('pin', i).startsWith(pin)) continue
    if (y0 !== null || y1 !== null) { const y = D.inc[i] / 10000 | 0; if (!y || (y0 !== null && y < y0) || (y1 !== null && y > y1)) continue }
    if (!money(D.cap[i], c0, c1) || !money(D.auth_cap[i], a0, a1) || !money(D.profit[i], p0, p1) || !money(D.revenue[i], r0, r1, f.revBlank) || !money(D.equity[i], e0, e1, f.eqBlank)) continue
    if (f.result) { const p = D.profit[i]; if (p === null || (f.result === 'profit' ? p <= 0 : p >= 0)) continue }
    if (tests.length && !tests.every(t => t(i))) continue
    let fails = 0, which = -1
    for (let k = 0; k < F.length && fails < 2; k++) {
      const m = sel[k]; if (!m) continue
      const v = F[k].codes[i]
      let ok = false
      if (F[k].multi) { for (const t of v) if (m[t]) { ok = true; break } } else ok = m[v] === 1
      if (!ok) { fails++; which = k }
    }
    if (fails > 1) continue
    for (let k = 0; k < F.length; k++) {
      if (fails === 1 && k !== which) continue
      const v = F[k].codes[i]
      if (F[k].multi) { for (const t of v) counts[k][t]++ } else counts[k][v]++
    }
    if (fails === 0) { pass[i] = 1; total++ }
  }
  const rows = new Int32Array(total)
  let j = 0
  for (const i of order(sortKey, desc)) if (pass[i]) rows[j++] = i
  return { rows, total, facets: F.map((x, k) => ({ key: x.key, label: x.label, values: x.values, counts: counts[k] })) }
}
