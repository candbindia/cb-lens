// The filters of a Playground list: which of the file's columns can be picked from, and one pass that gives the rows and every count.
export const EMPTY = 'Not filled'
export const blankPlay = () => ({ q: '', sel: {}, range: {}, result: '' })
const PLACE = ['district', 'city'], tidy = v => String(v).trim().replace(/\s+/g, ' ')
const lim = v => v === '' || v == null || !isFinite(+v) ? null : +v

// The same answer in other capitals is one answer; the spelling used most is shown.
function answers(cells, split) {
  const seen = new Map(), parts = cells.map(v => {
    const all = v === null ? [] : split ? String(v).split(/[,;|\n]+/).map(tidy).filter(Boolean) : [tidy(v)]
    return [...new Set(all.map(t => { const k = t.toLowerCase(), m = seen.get(k) ?? seen.set(k, new Map()).get(k); m.set(t, (m.get(t) ?? 0) + 1); return k }))]
  })
  const label = new Map([...seen].map(([k, m]) => [k, [...m].sort((a, b) => b[1] - a[1])[0][0]]))
  return { kinds: seen.size, of: parts.map(p => p.length ? p.map(k => label.get(k)) : [EMPTY]) }
}

// Columns with a few answers that come back get tick boxes, amounts get From and To. The rest, such as phone numbers, are found by typing.
export function columnFilters(list, rows) {
  const out = []
  list.columns.forEach((c, i) => {
    if (c.field === 'name' || c.field === 'cin') return
    const cells = rows.map(r => r.cells[i]), filled = cells.filter(v => v !== null).length
    if (!filled) return
    if (c.money) { if (cells.some(v => typeof v === 'number')) out.push({ key: 'c' + i, label: c.head, col: i, money: true }); return }
    let a = answers(cells, false)
    // “Funding, IPO advice” is two answers in one cell
    if (!PLACE.includes(c.field) && cells.some(v => /[,;|\n]/.test(String(v ?? '')))) { const b = answers(cells, true); if (b.kinds < a.kinds) a = b }
    if (a.kinds > 60 || a.kinds >= filled || (a.kinds > 6 && filled / a.kinds < 2)) return
    out.push({ key: 'c' + i, label: c.head, col: i, place: PLACE.includes(c.field), values: [...new Set(a.of.flat())], of: new Map(rows.map((r, n) => [r.row, a.of[n]])) })
  })
  return out
}

// A row that misses in one group only still counts there, so each count says how many rows ticking it would give.
export function runPlay(rows, groups, f, app) {
  const q = f.q.trim().toLowerCase(), counts = groups.map(g => new Map()), pass = []
  const span = (key, v) => { const r = f.range[key], lo = lim(r?.[0]), hi = lim(r?.[1]); return lo === null && hi === null || typeof v === 'number' && (lo === null || v >= lo * 1e7) && (hi === null || v <= hi * 1e7) }
  for (const r of rows) {
    const o = app(r)
    if (q && !(r.cells.some(v => v !== null && String(v).toLowerCase().includes(q)) || r.note.toLowerCase().includes(q) || o.name.toLowerCase().includes(q))) continue
    if (!span('revenue', o.revenue)) continue
    if (f.result && (o.profit === null || (f.result === 'profit' ? o.profit <= 0 : o.profit >= 0))) continue
    let fails = 0, which = -1
    const own = groups.map((g, k) => {
      if (g.money) { if (!span(g.key, r.cells[g.col])) fails += 2; return [] }
      const v = g.of ? g.of.get(r.row) : o[g.key], s = f.sel[g.key]
      if (s?.length && !v.some(x => s.includes(x))) { fails++; which = k }
      return v
    })
    if (fails > 1) continue
    own.forEach((v, k) => { if (!fails || k === which) for (const x of v) counts[k].set(x, (counts[k].get(x) ?? 0) + 1) })
    if (!fails) pass.push(r)
  }
  return { rows: pass, groups: groups.map((g, k) => g.money ? g : { ...g, counts: g.values.map(v => counts[k].get(v) ?? 0) }) }
}
