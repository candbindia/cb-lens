// Puts the AI's filled-in form together with what the app read by itself. The app's own reading always wins where it has one;
// the AI only fills the gaps, and everything it added is said in words taken from the filters, not from the AI.
import { blankFilters } from './engine.js'
import { hits, TOPICS, key } from './topics.js'
import { placeOf, settle } from './ask.js'
import { D } from './store.js'

const RANGE = { revenue: ['rev0', 'rev1', 'revenue'], net_profit: ['pr0', 'pr1', 'net profit'], paid_up_capital: ['cap0', 'cap1', 'paid-up capital'], authorised_capital: ['auth0', 'auth1', 'authorised capital'], equity_raised: ['eq0', 'eq1', 'equity raised'] }
const STATUS = { active: /^Active$/, 'struck off': /^Strike off/, liquidation: /liquidat/i, insolvency: /CIRP/, dormant: /dormant/i, amalgamated: /amalgamated/i }
const TYPE = { 'private limited': 'Private Limited Company', 'public limited': 'Public Limited Company', llp: 'Limited Liability Partnership', 'non-profit': 'Non-Profit', 'one person': 'One Person Company' }
const SIZE = { mainboard: ['Mainboard-scale'], sme: ['SME-scale'], 'mainboard or sme': ['Mainboard-scale', 'SME-scale'] }
const ORDER = { 'largest revenue': ['revenue', true], 'smallest revenue': ['revenue', false], 'highest profit': ['profit', true], 'highest margin': ['margin', true], newest: ['inc', true], oldest: ['inc', false] }
const PLAIN = new Set('belt region area side zone part kind type around about'.split(' '))   // these only go along with another word
const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1)
const bits = t => t.toLowerCase().split(/[^a-z0-9]+/).filter(w => w.length > 2)
const count = t => hits(t)?.at.reduce((a, v) => a + (v > 0), 0) || 0

export function merge(r, form) {
  const f = structuredClone(r.filters), set = new Set(), left = []
  let sort = r.sort, says = [...r.says]
  const guessed = k => form.guesses.some(g => g.field === k)

  // what they do: only words that find companies
  const terms = form.business.map(t => t.toLowerCase()).filter(t => TOPICS.has(key(t)) || count(t) >= 5), missed = form.business.filter(t => !terms.includes(t.toLowerCase()))
  if (terms.length && !(f.does && terms.every(t => f.does.split(', ').some(x => key(x) === key(t) || TOPICS.has(key(x)) && TOPICS.get(key(x)) === TOPICS.get(key(t))))) && (!f.does || guessed('business') || r.left.length)) { f.does = terms.join(', '); set.add('business') }

  // a place the app has read stays as it is, unless a part of the question it couldn't read, such as “the delta”, names more
  const unread = new Set(r.left.flatMap(bits)), more = form.guesses.some(g => g.field === 'places' && bits(g.words).some(w => unread.has(w)))
  if (form.places.length && (more || !f.sel.district && !f.sel.city)) {
    const got = { district: new Set(f.sel.district), city: new Set(f.sel.city) }, had = JSON.stringify([f.sel.district, f.sel.city])
    for (const p of form.places) { const x = placeOf(p); if (x) got[x[1]].add(x[0]) }
    settle(got, [])
    for (const k of ['district', 'city']) { if (got[k].size) f.sel[k] = [...got[k]]; else delete f.sel[k] }
    if (JSON.stringify([f.sel.district, f.sel.city]) !== had) { set.add('places'); says = says.filter(m => !/ only\.$|^This looks for/.test(m)) }
  }

  // an amount the app has already used is not used a second time for something else
  const used = new Set(Object.values(RANGE).flatMap(([a, b]) => [f[a], f[b]]).filter(Boolean).map(x => Math.abs(+x)))
  for (const [k, [a, b]] of Object.entries(RANGE)) {
    if (f[a] || f[b]) continue
    const [lo, hi] = form[k].map(v => v === null || used.has(Math.abs(v)) ? null : v)
    if (lo === null && hi === null || lo === 0 && hi === null && k !== 'net_profit') continue
    if (k === 'net_profit' && (lo === 0 && hi === null || hi === 0 && lo === null)) { f.result ||= lo === 0 ? 'profit' : 'loss'; set.add('profit_or_loss'); continue }
    f[a] = lo === null ? '' : String(lo); f[b] = hi === null ? '' : String(hi); set.add(k)
  }
  if (!f.y0 && !f.y1 && form.started.some(Boolean)) { [f.y0, f.y1] = form.started.map(y => y ? String(y) : ''); set.add('started') }
  if (!f.result && form.profit_or_loss !== 'any') { f.result = form.profit_or_loss; set.add('profit_or_loss') }
  const pick = (k, field, v) => { v = v.filter(Boolean); if (!f.sel[k]?.length && v.length) { f.sel[k] = v; set.add(field) } }
  if (STATUS[form.status]) pick('status', 'status', D.status.d.filter(x => STATUS[form.status].test(x)))
  if (TYPE[form.company_type]) pick('entity_type', 'company_type', D.entity_type.d.filter(x => x === TYPE[form.company_type]))
  if (SIZE[form.ipo_size]) pick('screen', 'ipo_size', SIZE[form.ipo_size])
  for (const t of form.team) if (D.columns.some(c => c.key === t.key)) { const k = 'custom.' + t.key; if (!f.sel[k]?.includes(t.choice)) { f.sel[k] = [...(f.sel[k] || []), t.choice]; set.add('team') } }
  if (ORDER[form.order] && String(r.sort) === 'revenue,true' && String(ORDER[form.order]) !== 'revenue,true') { sort = ORDER[form.order]; set.add('order') }

  const span = (a, b) => { const c = x => `₹${x} Cr`; return a && a === b ? `exactly ${c(a)}` : a && b ? `${c(a)} to ${c(b)}` : a ? `from ${c(a)}` : b ? `up to ${c(b)}` : '' }
  const meaning = k => {
    if (RANGE[k]) { const [a, b, name] = RANGE[k], s = span(f[a], f[b]); return s && `${name} ${s}` }
    if (k === 'business') return f.does && `“${f.does}”`
    if (k === 'places') return list([...(f.sel.district || []), ...(f.sel.city || [])])
    if (k === 'started') return f.y0 && f.y1 ? `started ${f.y0} to ${f.y1}` : f.y0 ? `started in ${f.y0} or later` : f.y1 ? `started in ${f.y1} or earlier` : ''
    if (k === 'profit_or_loss') return f.result && `made a ${f.result}`
    if (k === 'status') return list(f.sel.status || [])
    if (k === 'company_type') return list(f.sel.entity_type || [])
    if (k === 'ipo_size') return list(f.sel.screen || [])
    if (k === 'team') return list(form.team.map(t => t.choice))
    if (k === 'order') return ORDER[form.order] ? `${form.order} first` : ''
  }
  const told = new Set(), seen = new Set(), put = t => { if (t && !left.some(x => x.toLowerCase() === t.toLowerCase())) left.push(t) }
  for (const g of form.guesses) {
    const m = meaning(g.field)
    if (!m || !set.has(g.field)) continue
    says.push(`“${g.words}” was read as ${m}.`); told.add(g.field); bits(g.words).forEach(w => seen.add(w))
  }
  const quiet = [...set].filter(k => !told.has(k)).map(meaning).filter(Boolean)
  if (quiet.length) says.push(`The AI also set: ${quiet.join('; ')}.`)

  // Left out: what the AI says it can't do, unless the app could, and whatever neither of them mentions
  const open = new Set(r.left.flatMap(bits))
  if (set.has('business')) terms.flatMap(bits).forEach(w => seen.add(w))
  for (const t of form.left_out) if (!r.ok && !r.left.length || bits(t).some(w => open.has(w) && !seen.has(w))) { put(t); bits(t).forEach(w => seen.add(w)) }
  // word by word: “young” being explained says nothing about “organic” beside it
  for (const t of r.left) {
    if (!bits(t).length) { put(t); continue }
    let run = []
    for (const w of [...t.split(' '), '']) {
      const b = bits(w), open = w && (b.length ? b.some(x => !seen.has(x) && !PLAIN.has(x)) : run.length > 0)
      if (open) run.push(w); else { if (bits(run.join(' ')).length) put(run.join(' ')); run = [] }
    }
  }
  if (missed.length && !f.does) missed.forEach(put)
  const blank = JSON.stringify({ ...blankFilters(), sel: {} }), any = JSON.stringify({ ...f, sel: Object.fromEntries(Object.entries(f.sel).filter(x => x[1].length)) }) !== blank || set.has('order')
  return { ok: form.is_list && any, filters: f, sort, says, left, helped: set.size > 0 }
}
