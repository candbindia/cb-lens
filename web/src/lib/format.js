export const num = x => x.toLocaleString('en-IN')
const n = (x, d) => x.toLocaleString('en-IN', { maximumFractionDigits: d })
export function money(v) {   // rupees
  if (v === null || v === undefined) return 'n/a'
  const a = Math.abs(v), s = v < 0 ? '−' : ''
  return s + (a >= 1e7 ? '₹' + n(a / 1e7, a >= 1e10 ? 0 : 1) + ' Cr' : a >= 1e5 ? '₹' + n(a / 1e5, 1) + ' L' : '₹' + n(a, 0))
}
export const short = v => v >= 1e5 ? '₹' + n(v / 1e5, 1) + ' lakh Cr' : '₹' + n(v, 0) + ' Cr'   // crores
export const pct = v => {
  if (v === null || v === undefined) return 'n/a'
  const p = v * 100, a = Math.abs(p)
  // a tiny loss must not read as zero
  return (a > 0 && a < .1 ? p.toLocaleString('en-IN', { maximumSignificantDigits: 1 }) : n(p, 1)).replace('-', '−') + '%'
}
export const date = v => {
  if (!v) return 'n/a'
  const d = typeof v === 'number' ? new Date(Math.floor(v / 10000), Math.floor(v / 100) % 100 - 1, v % 100) : new Date(v)
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}
// only real web links become clickable
export const link = u => !u ? null : /^https?:\/\//i.test(u) ? u : /^[\w.-]+\.[a-z]{2,}(\/|$)/i.test(u) ? 'https://' + u : null

// a year-end as people say it: 31 March 2026 is FY26. Any other day is shown as it is.
export const fy = d => !d ? '' : d.slice(5) === '03-31' ? 'FY' + d.slice(2, 4) : new Date(d).toLocaleDateString('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })
