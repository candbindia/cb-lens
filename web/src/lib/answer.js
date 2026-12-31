// Questions that want an answer, not only a list: which is biggest, how many, what is typical, and this one or that one.
// The words that ask for it are taken out here; the rest of the question is read as filters, the same way as for a list.
// The answer is worked out from the companies those filters leave, so it stays true when a filter is changed by hand.
import { D, str, tags } from './store.js'
import { run } from './engine.js'
import { read } from './ask.js'
import { TOPICS, key } from './topics.js'
import { num, money, pct } from './format.js'
import { median } from './stats.js'

const GROUPS = [['subsectors', 'sub-sector', 'sub-sectors', /^sub/], ['sectors', 'sector', 'sectors', /^(?:sector|industr)/], ['city', 'town', 'towns', /^(?:cit|town)/], ['entity_type', 'company type', 'company types', /^(?:company |entity )?type/], ['status', 'status', 'statuses', /^status/], ['district', 'district', 'districts', /./]]
const G = '(?:sub[- ]?sectors?|sectors?|industry|industries|districts?|regions?|areas?|places?|locations?|city|cities|towns?|(?:company|entity) types?|types? of compan(?:y|ies)|status(?:es)?)'
const HIGH = 'most profitable|most common|most popular|biggest|largest|highest|top|main|major|leading|dominant|commonest|strongest|best|richest|most', LOW = 'least profitable|least common|smallest|lowest|fewest|weakest|worst|poorest|least'
const SUP = `(?:${HIGH}|${LOW})`
const FIGURE = '(?:net |profit )?margins?|(?:net )?(?:revenues?|turnover|sales|profits?|income|earnings|ebitda)|paid[- ]?up capital|authori[sz]ed capital|capital|equity raised'
// “revenue above 50 crore” belongs to a filter, so it is not what is being asked for
const FREE = String.raw`(?!\s*(?:is |of |are |was )*(?:above|over|below|under|more|less|greater|between|from|up ?to|at least|at most|exactly|equals?|[<>=\d₹]))(?!\s*(?:making|companies|firms))`
const METRIC = { revenue: ['revenue', 'revenue'], profit: ['profit', 'net profit'], ebitda: ['ebitda', 'EBITDA'], cap: ['cap', 'paid-up capital'], auth_cap: ['auth_cap', 'authorised capital'], equity: ['equity', 'equity raised'], margin: ['margin', 'profit margin'] }
const metricOf = w => /margin/.test(w) ? 'margin' : /ebitda/.test(w) ? 'ebitda' : /authori/.test(w) ? 'auth_cap' : /capital/.test(w) ? 'cap' : /equity/.test(w) ? 'equity' : /profit/.test(w) ? 'profit' : 'revenue'
const re = t => new RegExp(t, 'g')
const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1)

export function understand(question) {
  let s = ' ' + question.toLowerCase().replace(/[“”"‘’?!]/g, m => m === '’' ? "'" : ' ').replace(/\bwhat's\b/g, 'what is').replace(/\s+/g, ' ').trim() + ' '
  const first = s, plain = () => ({ ...read(question), rest: question, answer: null })
  if (/^ (?:why|should|will|when)\b/.test(s)) return plain()
  let hit = null
  const take = (t, fn = () => {}) => { let done = false; s = s.replace(new RegExp(t), (...m) => { done = true; hit = m; fn(...m); return ' ' }); return done }

  // ---- this one or that one
  if (/\b(?:vs\.?|versus|compared? (?:to|with)|compare|comparison|difference between)(?= )|\b(?:bigger|larger|stronger|better|smaller|more [a-z ]*) than\b/.test(s) || /^ (?:is |are |which is (?:bigger|larger|better|stronger),? )?[a-z]+ or [a-z]+ /.test(s)) {
    let t = s.replace(/\b(?:vs\.?|versus|compared? (?:to|with)|than|or)(?= )/g, ' and ').replace(/\b(?:compare|comparison|of|between|difference|which|has|have|more|is|are|the|bigger|larger|stronger|better|smaller|companies|firms|by|terms)\b/g, ' ').replace(re(`\\b(?:${FIGURE}|size|number)\\b${FREE}`), ' ').replace(/\s+/g, ' ').replace(/^ and | and $/g, ' ')
    const r = read(t), places = r.filters.sel.district || r.filters.sel.city || [], jobs = r.filters.does ? r.filters.does.split(', ') : [], said = /\b(?:vs|versus|compare\w*|difference|than)\b/.test(s)
    const by = places.length > 1 && places.length < 5 && !r.says.some(m => /near|close|around/.test(m)) ? 'place' : said && jobs.length > 1 && jobs.length < 5 ? 'does' : ''
    if (by) return { ...r, says: r.says.filter(m => !m.startsWith('This looks for')), rest: t.trim(), answer: { kind: 'two', by } }
    if (said) return plain()
  }

  // ---- which is biggest, or one line for each
  let group = '', low = false, most = 0, by = null, counting = false
  const seen = w => { group = GROUPS.find(x => x[3].test(w))[0] }
  const top = (_, ...m) => { const w = m.find(x => typeof x === 'string' && new RegExp(`^${G}$`).test(x)); if (w) seen(w) }
  const lead = () => { const h = hit[0]; low = new RegExp(`\\b(?:${LOW})\\b`).test(h); most = +(h.match(/\d+/)?.[0] || 0); if (/profitable/.test(h)) by = 'good' }
  if (take(`\\bhow many (${G})(?= )`, top)) counting = true
  else if (take(`\\b(?:which|what) (?:is |are |was |were )?(?:the )?(?:${SUP} )?(?:\\d+ )?(?:${SUP} )?(${G})(?= )`, top) || take(`\\b(?:the )?${SUP} (?:\\d+ )?(${G})(?= )`, top)) lead()
  else if (take(`\\b(${G}) (?=(?:with|having|has|have) (?:the )?${SUP}\\b)`, top) || take(`\\b(?:by|per|across|for each|in each|in every|each|every) (${G})(?= )`, top) || take(`\\b(${G})[- ]?wise\\b`, top)) {}
  else if (take('\\bwhere (?:are |is |do |does |can i find )?(?:the )?(?:most|majority|bulk)(?: of)?(?: the)?\\b')) { group = 'district'; by = 'n' }
  if (group) {
    if (/\b(?:grow\w*|growth|trend\w*|declin\w*|increas\w*|rising|falling)\b/.test(first)) return { ...read(''), ok: false, sure: false, why: 'growth', left: [], says: [], rest: '', answer: null }
    if (/\b(?:should|invest\w*|future|potential|promising|recommend\w*|next year)\b/.test(first)) return { ...read(''), ok: false, sure: false, why: true, left: [], says: [], rest: '', answer: null }
    const mean = '(?:average|avg|mean|typical|median)'
    const figure = (m, w, sum, f) => {
      if (!w && !sum && !/^ ?(?:by|earns?|makes?) /.test(m)) return m
      const k = metricOf(f); by = k === 'profit' ? 'pr' : k === 'margin' ? 'mar' : new RegExp(mean).test(sum || '') ? 'med' : 'rev'; if (w && new RegExp(`^(?:${LOW})$`).test(w)) low = true
      return ' '
    }
    s = s.replace(new RegExp(`(?:\\b(?:has|have|having|with|earns?|makes?|by|in|on) )?(?:the )?(?:\\b(${SUP}|maximum|greatest|more) )?(?:\\b(total|overall|combined|annual|${mean}) )?\\b(${FIGURE})\\b${FREE}`), figure)
    take('\\b(?:earns?|makes?|earning|making) (?:the )?(?:most|highest|more)(?: money)?\\b', () => by = 'rev')
    take(`\\b(?:(?:has|have|having|with|is|are|contains?) )?(?:the )?(${SUP}|maximum|greatest|more)\\b(?: (?:number|count)(?: of)?\\b)?`, (m, w) => { if (/profitable/.test(w)) by = 'good'; else if (/most|fewest|more|maximum|number/.test(m)) by ||= 'n'; if (new RegExp(`^(?:${LOW})$`).test(w)) low = true })
    take('\\b(?:by )?(?:number|count) of\\b', () => by ||= 'n')
  }

  // ---- what is typical, how much in all, or how many
  let answer = group ? { kind: 'top', group, by, low, most, counting } : null
  if (!answer) {
    if (take(`\\b(average|avg|mean|typical|median|usual|total|combined|overall|sum of(?: the)?)(?: (?:the|annual|yearly))* (${FIGURE})\\b${FREE}`)) answer = { kind: 'typical', of: metricOf(hit[2]), sum: /total|combined|overall|sum/.test(hit[1]) }
    else if (take(`\\bhow much (?:(?:total|combined) )?(${FIGURE})?`)) answer = { kind: 'typical', of: metricOf(hit[1] || ''), sum: true }
    else if (take('\\bhow many\\b') || take('^ (?:what is |give |show |find )?(?:me )?(?:the )?(?:total )?(?:number|count|no\\.?) of\\b')) answer = { kind: 'count' }
  }
  if (!answer) return plain()
  s = s.replace(/\b(?:earns?|contributes?|contains?|operate|does)\b|\b(?:makes?|made) (?=(?:in|from|at|for) |$)/g, ' ').replace(/ (?:do|there) /g, ' ')
  const rest = s.replace(/\s+/g, ' ').trim(), r = read(rest), empty = !r.ok && !r.left.length && !r.why
  return { ...r, ok: r.ok || empty, sure: r.sure || empty, sort: ['revenue', true], says: r.says.filter(m => !/^The list is not cut/.test(m)), rest, answer }
}

// ---------- saying which companies these are
const THING = /(?:hospital|school|college|hotel|mill|shop|store|farm|clinic|bank|nbfc|builder|maker|exporter|trader|dealer|manufacturer|supplier|foundry|foundrie|jeweller|developer|factory|factorie|restaurant|startup|distributor|processor|bakery|bakerie|contractor|nursing home|universit(?:y|ie)|institute|agency|agencie|resort|pharmacy|pharmacie|producer|grower|estate)s?$/i
const many = w => /s$/.test(w) ? w : /[^aeiou]y$/.test(w) ? w.slice(0, -1) + 'ies' : w + 's'
const one = w => /ies$/.test(w) ? w.slice(0, -3) + 'y' : w.replace(/s$/, '')
const kindOf = t => THING.test(t) ? many(t) : `${t} companies`
export function nouns(f) {
  const jobs = f.does.trim() ? f.does.split(/,| or | and /).map(x => x.trim()).filter(Boolean) : []
  const base = !jobs.length ? 'companies' : jobs.length === 1 ? kindOf(jobs[0]) : jobs.every(t => THING.test(t)) ? list(jobs.map(many)) : `${list(jobs)} companies`
  return [f.sel.status?.length === 1 && f.sel.status[0] === 'Active' ? 'active' : '', f.result === 'loss' ? 'loss-making' : f.result === 'profit' ? 'profitable' : '', base].filter(Boolean).join(' ')
}
const span = (a, b, w) => a && a === b ? `${w} of ₹${a} Cr` : a && b ? `${w} of ₹${a} Cr to ₹${b} Cr` : a ? `${w} of ₹${a} Cr or more` : b ? `${w} up to ₹${b} Cr` : ''
export function whereOf(f, not) {
  const p = [...(not === 'district' ? [] : f.sel.district || []), ...(not === 'city' ? [] : f.sel.city || [])]
  const w = [span(f.rev0, f.rev1, 'revenue'), span(f.pr0, f.pr1, 'net profit'), span(f.cap0, f.cap1, 'paid-up capital'), span(f.auth0, f.auth1, 'authorised capital'), span(f.eq0, f.eq1, 'equity raised')].filter(Boolean)
  const y = f.y0 && f.y0 === f.y1 ? ` started in ${f.y0}` : f.y0 && f.y1 ? ` started ${f.y0} to ${f.y1}` : f.y0 ? ` started in ${f.y0} or later` : f.y1 ? ` started in ${f.y1} or earlier` : ''
  return (p.length > 3 ? ` in ${p.length} places` : p.length ? ` in ${list(p)}` : '') + y + (w.length ? ` with ${list(w)}` : '')
}
const cap = t => t[0].toUpperCase() + t.slice(1)

// ---------- working it out
const facts = rows => {
  const o = { n: rows.length, active: 0, rev: 0, revs: [], pr: 0, good: 0, known: 0, large: 0, max: 0, who: -1, mars: [] }
  for (const i of rows) add(o, i)
  o.n = rows.length; return o
}
function add(o, i) {
  const r = D.revenue[i], p = D.profit[i]
  if (str('status', i) === 'Active') o.active++
  if (r > 0) { o.revs.push(r); o.rev += r; if (r > o.max) { o.max = r; o.who = i } if (r >= 5e8) o.large++ }
  if (D.margin[i] !== null) o.mars.push(D.margin[i])
  if (p !== null) { o.pr += p; if (p !== 0) { o.known++; if (p > 0) o.good++ } }
}
export const MEASURES = { n: 'Number of companies', rev: 'Total revenue', med: 'Typical revenue', pr: 'Total net profit', good: 'Made a profit', mar: 'Typical profit margin' }
const ENOUGH = 20   // a typical figure or a share needs at least this many companies behind it
const value = { n: o => o.n, rev: o => o.rev, med: o => o.revs.length >= ENOUGH ? median(o.revs) : null, pr: o => o.known >= 1 ? o.pr : null, good: o => o.known >= ENOUGH ? o.good / o.known : null, mar: o => o.mars.length >= ENOUGH ? median(o.mars) : null }
export const shown = (k, v) => k === 'n' ? num(v) : k === 'good' || k === 'mar' ? pct(v) : money(v)

function groups(rows, col) {
  const m = new Map(); let none = 0, twice = false
  for (const i of rows) {
    const names = col === 'sectors' || col === 'subsectors' ? tags(col, i) : [str(col, i)].filter(Boolean)
    if (!names.length) none++
    if (names.length > 1) twice = true
    for (const g of names) { let o = m.get(g); if (!o) m.set(g, o = { name: g, n: 0, active: 0, rev: 0, revs: [], pr: 0, good: 0, known: 0, large: 0, max: 0, who: -1, mars: [] }); o.n++; add(o, i) }
  }
  return { all: [...m.values()], none, twice }
}
export function ranked(all, by, low) { return all.map(o => [o.name, value[by](o)]).filter(x => x[1] !== null && (by === 'n' || by === 'good' || by === 'mar' || x[1] !== 0)).sort((a, b) => (low ? a[1] - b[1] : b[1] - a[1]) || a[0].localeCompare(b[0])) }

// a total that is mostly one company says little about the others
const giant = (o, name) => o.revs.length > 1 && o.max > o.rev / 2 ? [`One company, ${D.name[o.who]}, makes up ${pct(o.max / o.rev)} of the total revenue${name && ` for ${name}`}.`] : []

const CHENNAI = 'Our data on Chennai may be incomplete, so its real numbers can be higher.'

// filters: what is on now. rows: the companies they leave.
export function answerFor(a, f, rows) {
  if (!rows.length) return null
  if (a.kind === 'top') return topAnswer(a, f, rows)
  if (a.kind === 'two') return twoAnswer(a, f)
  const who = nouns(f), where = whereOf(f), n = rows.length
  if (a.kind === 'count') {
    const o = facts(rows), some = !(f.rev0 || f.rev1)
    return { head: [`${num(n)} ${n === 1 ? one(who) : who}${where}.`], says: [], stats: [[num(o.active), 'still active'], [num(o.revs.length), 'have a revenue figure'], some ? [num(o.large), 'earn ₹50 Cr or more'] : [money(median(o.revs)), 'typical revenue (the middle one)'], [o.known ? pct(o.good / o.known) : 'n/a', `of ${num(o.known)} made a profit`]] }
  }
  const [col, name] = METRIC[a.of], v = []
  for (const i of rows) { const x = D[col][i]; if (x !== null && x !== undefined && (a.of !== 'revenue' && a.of !== 'equity' || x > 0)) v.push(x) }
  if (!v.length) return { head: [`None of these ${num(n)} ${n === 1 ? one(who) : who} has a figure for ${name}.`], says: [], stats: [] }
  const show = a.of === 'margin' ? pct : money, mid = median(v), sum = v.reduce((x, y) => x + y, 0), avg = sum / v.length, basis = `Worked out from the ${num(v.length)} of ${num(n)} that have a figure for ${name}.${['cap', 'auth_cap', 'equity'].includes(a.of) ? '' : ' Figures are from each company’s latest year on record.'}`
  const says = [], typical = a.of === 'revenue' ? `The typical ${one(who)}${where} earns ${show(mid)} a year.` : `The typical ${one(who)}${where} has ${/^e/i.test(name) ? 'an' : 'a'} ${name} of ${show(mid)}.`
  if (a.of === 'margin') return { head: [typical], says: [basis], stats: [[show(mid), 'typical profit margin (the middle one)'], [num(v.filter(x => x > 0).length), 'made a profit'], [num(v.filter(x => x < 0).length), 'made a loss'], [num(v.length), 'have both figures']] }
  if (Math.abs(avg) > 2 * Math.abs(mid)) says.push(`A few very large companies pull the average ${avg > mid ? 'up' : 'down'}, so the typical one, in the middle of the list, says more.`)
  if (a.of === 'revenue') says.push(...giant(facts(rows), ''))
  const all = a.of === 'revenue' ? `${cap(who)}${where} earn ${show(sum)} a year in all.` : `${cap(who)}${where} have ${show(sum)} of ${name} in all.`
  return { head: a.sum ? [all, `The typical one ${a.of === 'revenue' ? 'earns' : 'has'} ${show(mid)}.`] : [typical, `The average is ${show(avg)}.`], says: [...says, basis],
    stats: [[show(mid), `typical ${name} (the middle one)`], [show(avg), `average ${name}`], [show(sum), 'in all'], [num(v.filter(x => x >= 5e8).length), '₹50 Cr or more']] }
}

function topAnswer(a, f, rows) {
  const [, single, plural] = GROUPS.find(x => x[0] === a.group), { all, none, twice } = groups(rows, a.group)
  if (!all.length) return null
  const who = nouns(f), where = whereOf(f, a.group), says = [], head = []
  const best = k => { const r = ranked(all, k, a.low); return r.length ? { names: r.filter(x => x[1] === r[0][1]).map(x => x[0]), v: r[0][1] } : null }
  const say = (k, b) => {
    const x = b.names.length > 3 ? `${b.names.length} ${plural}` : list(b.names), s = b.names.length < 2, only = f.does.trim() || f.result ? ` ${who}` : ' companies', V = shown(k, b.v), each = s ? '' : ' each'
    if (k === 'n') return `${x} ${s ? 'has' : 'have'} the ${a.low ? 'fewest' : 'most'}${only}, ${V}${each}.`
    if (k === 'rev') return `${x} ${s ? 'earns' : 'earn'} the ${a.low ? 'least' : 'most'}, ${V} in all.`
    if (k === 'med') return `${x} ${s ? 'has' : 'have'} the ${a.low ? 'lowest' : 'highest'} typical revenue, ${V}.`
    if (k === 'mar') return `${x} ${s ? 'has' : 'have'} the ${a.low ? 'lowest' : 'highest'} typical profit margin, ${V}.`
    if (k === 'pr') return `${x} ${s ? 'makes' : 'make'} the ${a.low ? 'lowest' : 'highest'} net profit, ${V} in all.`
    return `${x} ${s ? 'has' : 'have'} the ${a.low ? 'smallest' : 'largest'} share in profit, ${V}.`
  }
  if (a.counting) head.push(`${num(all.length)} ${all.length === 1 ? single : plural} ${all.length === 1 ? 'has' : 'have'} ${who}${where}.`)
  const n = best('n'), r = best('rev')
  if (a.by) { const b = best(a.by); if (b) head.push(say(a.by, b)); else head.push(`Too few companies have the figures to say which ${single} comes first.`) }
  else if (r && n.names.join() === r.names.join()) head.push(`${list(n.names)} is ${a.low ? 'smallest' : 'biggest'} both ways: ${num(n.v)} ${n.v === 1 ? one(who) : who}, earning ${money(r.v)} in all.`)
  else { head.push(say('n', n)); if (r) head.push(say('rev', r)) }
  if (r && !a.low && (!a.by || a.by === 'rev') && r.names.length === 1) says.push(...giant(all.find(o => o.name === r.names[0]), r.names[0]))
  if (['med', 'good', 'mar'].includes(a.by)) says.push(`Only ${plural} with at least ${ENOUGH} companies that have the figure are compared.`)
  if (twice) says.push(`A company with two ${plural} counts in both.`)
  if (none) says.push(`${num(none)} of the ${num(rows.length)} companies ${none === 1 ? 'has' : 'have'} no ${single} on record, so ${none === 1 ? 'it is' : 'they are'} not counted.`)
  if ((a.group === 'district' || a.group === 'city') && all.some(o => o.name === 'Chennai')) says.push(CHENNAI)
  return { head, says, bars: { all, group: a.group, plural, by: a.by || 'n', low: a.low, most: Math.min(30, Math.max(3, a.most || 10)), where: `${f.does.trim() ? `, ${who}` : ''}${where}` } }
}

function twoAnswer(a, f) {
  const col = a.by === 'does' ? 'does' : f.sel.district?.length > 1 ? 'district' : 'city', names = col === 'does' ? f.does.split(/,| or | and /).map(x => x.trim()).filter(Boolean) : f.sel[col] || []
  if (names.length < 2 || names.length > 4) return null
  const sides = names.map(x => { const g = structuredClone(f); if (col === 'does') { g.does = x; g.skip = [] } else g.sel[col] = [x]; return { name: x, ...facts(run(g, 'name', false).rows) } })
  if (sides.every(s => !s.n)) return null
  const title = s => col === 'does' ? cap(kindOf(s.name)) : s.name, who = col === 'does' ? 'companies' : nouns(f), where = col === 'does' ? whereOf(f) : ''
  const lead = g => { const v = sides.map(g), m = Math.max(...v.filter(x => x !== null)); return v.filter(x => x === m).length === 1 ? sides[v.indexOf(m)] : null }
  const mid = o => o.revs.length >= 3 ? median(o.revs) : null, n = lead(o => o.n), big = sides.every(s => mid(s) !== null) ? lead(mid) : null, two = sides.length === 2, says = []
  const head = [], its = s => col === 'does' ? title(s) : `${s.name}’s`
  if (n && n === big) head.push(col === 'does' ? `There are ${two ? 'more' : 'most'} ${kindOf(n.name)}${where}, and they are larger.` : `${n.name} has ${two ? 'more' : 'the most'} ${who}, and they are larger.`)
  else { head.push(!n ? `They have the same number of ${who}.` : col === 'does' ? `There are more ${kindOf(n.name)}${where}.` : `${n.name} has ${two ? 'more' : 'the most'} ${who}.`); if (big) head.push(`${its(big)} are ${two ? 'larger' : 'the largest'}.`) }
  if (big) says.push(`“Larger” goes by the typical one, in the middle of the list: ${list(sides.map(s => `${money(mid(s))} in ${s.name}`))}.`)
  else says.push('Too few of them have a revenue figure to say whose are larger.')
  for (const s of sides) says.push(...giant(s, title(s)))
  if (col === 'does') says.push('A company that does both counts on both sides.')
  if (names.includes('Chennai')) says.push(CHENNAI)
  const line = (label, g, show) => { const v = sides.map(g), m = Math.max(...v.map(x => x ?? -Infinity)); return { label, cells: v.map(x => ({ t: x === null ? 'n/a' : show(x), best: x !== null && x === m && v.filter(y => y === m).length === 1 })) } }
  return { head, says, two: { title: cap(who), names: sides.map(title), col, keys: names, lines: [line('Companies', o => o.n, num), line('Still active', o => o.active, num), line('Total revenue', o => o.rev || null, money), line('Typical revenue', mid, money), line('₹50 Cr or more', o => o.large, num), line('Made a profit', o => o.known ? o.good / o.known : null, pct)] } }
}
