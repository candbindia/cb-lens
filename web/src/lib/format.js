export const num = x => x.toLocaleString('en-IN')
const n = (x, d) => x.toLocaleString('en-IN', { maximumFractionDigits: d })
export function money(v) {   // rupees
  if (v === null || v === undefined) return 'n/a'
  const a = Math.abs(v), s = v < 0 ? '−' : ''
  return s + (a >= 1e7 ? '₹' + n(a / 1e7, 1) + ' Cr' : a >= 1e5 ? '₹' + n(a / 1e5, 1) + ' L' : '₹' + n(a, 0))
}
export const pct = v => v === null || v === undefined ? 'n/a' : n(v * 100, 1).replace('-', '−') + '%'
export const date = v => {
  if (!v) return 'n/a'
  const d = typeof v === 'number' ? new Date(Math.floor(v / 10000), Math.floor(v / 100) % 100 - 1, v % 100) : new Date(v)
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}
// only real web links become clickable
export const link = u => !u ? null : /^https?:\/\//i.test(u) ? u : /^[\w.-]+\.[a-z]{2,}(\/|$)/i.test(u) ? 'https://' + u : null
