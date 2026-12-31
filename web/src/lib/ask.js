// Reads a question such as “textile companies in Erode above ₹50 Cr” and turns it into filters. No AI: it knows places, businesses, amounts, years and a few words.
// Each step takes out the words it understood. What is left at the end was not understood, and the person is told so.
import { D } from './store.js'
import { blankFilters } from './engine.js'
import { TOPICS, key, stem, hits } from './topics.js'

const PLACES = { kovai: 'Coimbatore', covai: 'Coimbatore', cbe: 'Coimbatore', madras: 'Chennai', trichy: 'Tiruchirappalli', tiruchi: 'Tiruchirappalli', tirupur: 'Tiruppur', thiruppur: 'Tiruppur', thirupur: 'Tiruppur', tuticorin: 'Thoothukudi', nellai: 'Tirunelveli', thirunelveli: 'Tirunelveli',
  tanjore: 'Thanjavur', kanchi: 'Kanchipuram', kancheepuram: 'Kanchipuram', tiruvallur: 'Thiruvallur', chengalpet: 'Chengalpattu', chingleput: 'Chengalpattu', villupuram: 'Viluppuram', ootacamund: 'Ooty', udhagamandalam: 'Ooty', 'the nilgiris': 'Nilgiris', nilgiri: 'Nilgiris', kanniyakumari: 'Kanyakumari', 'kanya kumari': 'Kanyakumari',
  ramnad: 'Ramanathapuram', sivagangai: 'Sivaganga', thiruvannamalai: 'Tiruvannamalai', pudukottai: 'Pudukkottai', nagapatnam: 'Nagapattinam', mayavaram: 'Mayiladuthurai', dindugal: 'Dindigul', tiruvarur: 'Thiruvarur', virudunagar: 'Virudhunagar', gobi: 'Gobichettipalayam', kangayam: 'Kangeyam' }
// “near Salem”: the district and the ones next to it
const NEAR = { Ariyalur: 'Tiruchirappalli Thanjavur Cuddalore', Chengalpattu: 'Chennai Kanchipuram', Chennai: 'Thiruvallur Kanchipuram Chengalpattu', Coimbatore: 'Tiruppur Nilgiris Erode', Cuddalore: 'Viluppuram Kallakurichi Mayiladuthurai', Dharmapuri: 'Krishnagiri Salem', Dindigul: 'Madurai Theni Karur', Erode: 'Tiruppur Namakkal Karur',
  Kallakurichi: 'Viluppuram Salem Cuddalore', Kanchipuram: 'Chengalpattu Thiruvallur Ranipet', Kanyakumari: 'Tirunelveli', Karur: 'Namakkal Dindigul Tiruchirappalli', Krishnagiri: 'Dharmapuri Tirupattur', Madurai: 'Dindigul Virudhunagar Sivaganga', Mayiladuthurai: 'Nagapattinam Thiruvarur Cuddalore', Nagapattinam: 'Thiruvarur Mayiladuthurai', Namakkal: 'Salem Karur Erode',
  Nilgiris: 'Coimbatore Erode', Pudukkottai: 'Thanjavur Sivaganga Tiruchirappalli', Ramanathapuram: 'Sivaganga Virudhunagar Thoothukudi', Ranipet: 'Vellore Kanchipuram', Salem: 'Namakkal Dharmapuri', Sivaganga: 'Madurai Ramanathapuram Pudukkottai', Tenkasi: 'Tirunelveli Virudhunagar', Thanjavur: 'Thiruvarur Ariyalur Tiruchirappalli', Theni: 'Dindigul Madurai',
  Thiruvallur: 'Chennai Kanchipuram Ranipet', Thiruvarur: 'Nagapattinam Thanjavur Mayiladuthurai', Thoothukudi: 'Tirunelveli Virudhunagar Ramanathapuram', Tiruchirappalli: 'Karur Thanjavur Pudukkottai', Tirunelveli: 'Tenkasi Thoothukudi Kanyakumari', Tirupattur: 'Vellore Krishnagiri', Tiruppur: 'Coimbatore Erode', Tiruvannamalai: 'Vellore Viluppuram Kallakurichi',
  Vellore: 'Ranipet Tirupattur', Viluppuram: 'Cuddalore Kallakurichi Tiruvannamalai', Virudhunagar: 'Madurai Thoothukudi Tenkasi' }
// words that say nothing about which companies
const STOP = new Set(`a an the all any every some me us our we i my you your show list give find get see want need looking look search for of in at on by with from to and or that which who are is was were be have has having do does did can could would like please only just also there their them these those
company companies firm firms business businesses enterprise enterprises maker makers manufacturer manufacturers manufacturing manufacture making producer producers producing player players unit units organisation organisations organization industry industries sector sectors field space line area type kind based located situated around near nearby close within district city town region
tamil nadu tamilnadu tn india indian how many number count total what whats where names name details data lakh crore cr rs inr rupee rupees revenue turnover sales size year years started founded incorporated registered set up established formed first order sorted sort high low than then as it its this other but dt dist also hi hello cos co ltd who last doing`.split(/\s+/))
// words that ask for something the app has no filter for, even where a company name holds them
const CANT = new Set(`big bigger large small smaller mid midsize medium tiny growing growth fast slow good better best worst strong weak risky risk safe famous popular top leading rich poor cheap expensive undervalued promising potential interesting important similar competitor competitors compare debt loan loans employee employees staff owner owners family run director directors promoter-led supply supplies supplying supplier suppliers serve serves customer customers client clients buy buying sell selling
startup startups unicorn why how when whom because losing should will email phone contact website address news valuation funded funding investor investors unlisted listed ebitda margin margins profit profits loss losses capital equity`.split(/\s+/))
// beside another business these add nothing: textile mills, gold shops, tea estates
const FILL = new Set(['mill', 'shop', 'store', 'estate', 'farm', 'factory', 'work', 'plant', 'dealer', 'trader', 'export', 'exporter', 'developer', 'product', 'service', 'goods', 'item', 'operator', 'house', 'brand', 'outlet', 'processing', 'processor', 'supplier', 'chain', 'group', 'feed', 'trading', 'retail', 'tech'])
// amounts: the unit in ₹ Crores, the figure it is about, and the words between the two
const UNIT = String.raw`(?:thousand crores?|lakh crores?|crores?|crs?\b|lakhs?|lacs?|l\b|millions?|mn\b|billions?|bn\b)`
const worth = u => /^thousand/.test(u) ? 1000 : /^lakh cr/.test(u) ? 1e5 : { c: 1, l: .01, m: .1, b: 100 }[u[0]]
const A = String.raw`(\d+(?:\.\d+)?)\s*(${UNIT})?(?!\s*(?:%|percent|years?|yrs?|employees|people))`
const FIGURE = String.raw`(authori[sz]ed (?:share )?capital|net profits?|profits?|(?:net )?loss(?:es)?|ebitda|margins?|paid[- ]?up(?: share)?(?: capital| equity)?|share capital|capital|equity(?: raised)?|funding|revenues?|turnover|sales|valuation|debts?|loans?|net ?worth|assets|income|size)`
const about = String.raw`(?:\b${FIGURE}\s+(?:(?:is|are|was|were|of|at|with|having|has|have|that|which|should|be|being|the|a|an|value|amount|figure|worth|by|in|=|-)\s+)*)?`, after = String.raw`(?:\s*(?:rupees |rs )?(?:in |of |as )?${FIGURE}\b(?![- ](?:making|earning|makers?|compan|firms?)))?`
const MORE = String.raw`(?:above|over|(?:more|greater|bigger|larger|higher)(?: than)?|at ?least|minimum(?: of)?|min|exceeds|exceeding|crossing|crossed|starting from|from|>=?)`, LESS = String.raw`(?:below|under|(?:less|lower|smaller|lesser)(?: than)?|up ?to|at most|maximum(?: of)?|max|within|<=?)`
const BORN = String.raw`(?:(?:which |that )?(?:were |was |are |is )?(?:started|founded|incorporated|registered|set up|established|formed|born)\s+)?`

function near(a, b) {   // one letter wrong, missing or too many; two in a long name
  const most = Math.min(a.length, b.length) >= 9 ? 2 : 1
  if (Math.abs(a.length - b.length) > most) return false
  let row = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 1; i <= a.length; i++) { const next = [i]; for (let j = 1; j <= b.length; j++) next[j] = Math.min(next[j - 1] + 1, row[j] + 1, row[j - 1] + (a[i - 1] !== b[j - 1])); row = next }
  return row[b.length] <= most
}
const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1)
const year = new Date().getFullYear()
const re = t => new RegExp(t, 'g')

// every district and town that can be looked for, with its other spellings
function placeNames() {
  const spots = [...D.district.d.map(n => [n, 'district']), ...D.city.d.filter(n => /^[A-Z][a-z]+$/.test(n) && !D.district.d.includes(n)).map(n => [n, 'city'])].filter(x => x[0])
  const where = new Map(spots.map(x => [x[0].toLowerCase(), x])); for (const [a, b] of Object.entries(PLACES)) { const x = spots.find(y => y[0] === b); if (x) where.set(a, x) }
  return where
}
export function placeOf(name) {
  const w = name.toLowerCase().replace(/\b(?:district|city|town)\b/g, '').trim(), where = placeNames()
  return where.get(w) || (w.length > 5 ? [...where].find(([k]) => k.length > 5 && k[0] === w[0] && near(k, w))?.[1] : null) || null
}
export function settle(got, says) {
  if (got.city.size && got.district.size) for (const c of got.city) {   // a town and a district together: both are looked for by district
    const j = D.city.d.indexOf(c), n = new Map(); D.city.i.forEach((v, i) => { if (v === j) n.set(D.district.i[i], (n.get(D.district.i[i]) || 0) + 1) })
    const d = D.district.d[[...n].sort((a, b) => b[1] - a[1])[0]?.[0]]
    if (d && got.district.has(d) && got.district.size === 1) got.district.clear()
    else if (d) { got.city.delete(c); got.district.add(d); says.push(`${c} was read as the whole of ${d} district.`) }
  }
}

// What was left out asks for something no filter has, or says “not”. An AI can't help with that, so it isn't asked.
const HOPELESS = new Set(`fast growing growth slow employee employees staff people workers owner owners family run promoter-led director directors phone email contact website address news loan loans debt free valuation margin margins ebitda cheap expensive undervalued best good better strong weak rich poor famous popular risky risk safe`.split(' '))
export const hopeless = left => left.length > 0 && left.every(t => /^(?:not|except|excluding|exclude|other than|outside|without|avoid)\b/.test(t) || /%|percent|\b(?:employees|people|staff|workers)\b/.test(t) || t.split(/[ -]+/).every(w => HOPELESS.has(w)))

export function read(question) {
  const f = blankFilters(), says = [], left = [], topics = []
  let sort = ['revenue', true], known = 0, seq = ''
  let s = ' ' + question.toLowerCase().replace(/[“”"‘’?!;:()]/g, ' ').replace(/(\d),(?=\d)/g, '$1').replace(/₹|\brs\.?(?=\s*\d)|\binr\b/g, ' ').replace(/(\d)(cr|crores?|lakhs?|l)\b/g, '$1 $2').replace(/(\d)\s*\+/g, 'above $1').replace(/above (\d+)\s*(cr\w*|lakhs?|l)\b\s*\+/g, 'above $1 $2').replace(/\s+/g, ' ') + ' '
  s = s.replace(/(\d+(?:\.\d+)?) (cr|crores?|lakhs?) ?\+/g, 'above $1 $2').replace(/(\d+(?:\.\d+)?) (cr|crores?|lakhs?) (?:and|or) (?:above|more|over)/g, 'above $1 $2').replace(/(\d+(?:\.\d+)?) (cr|crores?|lakhs?) (?:and|or) (?:below|less|under)/g, 'below $1 $2')
  // “10 lakhs above”, “not less than 10”, “greater then”: one way of saying each
  s = s.replace(/\b(more|greater|bigger|larger|higher|less|lesser|lower|smaller) ?th[ae]n\b/g, '$1 than').replace(/\b(?:not|no) (?:less|lesser|lower) than\b/g, 'at least').replace(/\b(?:not|no) (?:more|greater|higher) than\b|\bnot (?:exceeding|above|over)(?= \d)/g, 'at most').replace(/\bnot (?:below|under)(?= \d)/g, 'at least').replace(/ ([<>]=?) ?(?=\d)/g, ' $1 ')
  s = s.replace(re(`(\\d+(?:\\.\\d+)?) (${UNIT}) (?:and |or |& )?(?:above|more|over|plus|upwards|onwards|minimum)(?= |$)(?! (?:than )?\\d)`), 'above $1 $2').replace(re(`(\\d+(?:\\.\\d+)?) (${UNIT}) (?:and |or |& )?(?:below|less|under|maximum)(?= |$)(?! (?:than )?\\d)`), 'below $1 $2').replace(re(`(?:${MORE}) (?=above \\d)`), '').replace(re(`(?:${LESS}) (?=below \\d)`), '')
  s = s.replace(/ (?:(?:is|are|was|were|of|at) )?(?:exactly|precisely|(?:exactly )?equals?(?: to)?|(?<![<>] ?)=)(?: (?:rupees|exactly|to|of))? ?(?=\d)/g, ' exactly ')
  const dollars = /\$|\busd\b|\bdollars?\b/.test(s)
  s = s.replace(/\bhow many\b/g, ' ').replace(/\bit (?=compan|firm|sector|industr|park|exporter)/g, 'software ')
  const take = (re, fn) => { s = s.replace(re, (...m) => { const r = fn(...m); if (r === false) return m[0]; known++; return ' | ' }) }
  const miss = t => { t = t.replace(/[|]/g, ' ').replace(/\s+/g, ' ').trim(); if (t && !left.includes(t)) left.push(t) }
  const pickSel = (k, v) => { f.sel[k] = [...new Set([...(f.sel[k] || []), ...v])] }

  take(/\b(?:that |which )?(?:are |is )?(?:not|non)[- ](?:loss[- ]making|in loss|making (?:a )?loss)\b/g, () => { f.result = 'profit' })
  take(/\b(?:that |which )?(?:are |is )?(?:not (?:profitable|(?:in|making(?: a)?|profit[- ]making) ?profits?|profit[- ]making)|without (?:a )?profits?|no profits?)\b/g, () => { f.result = 'loss' })
  // ---- things said in the negative come first, so “not in Chennai” is never read as Chennai
  take(/\b(?:no|without|blank|unknown|missing) (?:any )?(?:revenue|turnover|sales)(?: figures?| data)?\b/g, () => { f.revBlank = true })
  take(/\bnon[- ]?profits?\b|\bngos?\b|\bsection 8\b|\bcharit\w+/g, () => pickSel('entity_type', ['Non-Profit']))
  s = s.replace(/\b(?:not|except(?: for)?|excluding|exclude|other than|outside(?: of)?|without|avoid|isn't|aren't|non[- ])\s*(?:in |from |based in |the )*[^|,]*?(?=\s(?:in|and|but|with|above|below|over|under|started|from)\s|[|,]|\s*$)/g, m => { miss(m); return ' | ' })
  // ---- amounts of things there is no filter for
  s = s.replace(/\b(?:debt|loan)[- ]free\b|\bcapital goods\b/g, m => { miss(m); return ' | ' })
  s = s.replace(/\b(?:fy|q[1-4]) ?\d{2,4}\b|\b(?:above|over|below|under|more than|less than)?\s*\d+(?:\.\d+)?\s*(?:%|percent)(?: \w+)?/g, m => { miss(m); return ' | ' })
  s = s.replace(new RegExp(String.raw`(?:${MORE}|${LESS})?\s*\d+\s*(?:employees|people|staff|workers)`, 'g'), m => { miss(m); return ' | ' })

  // ---- place on the map, by number
  take(/\bpin ?(?:code)?s?\s*(?:is |of |starting (?:with )?|from )?(\d{2,6})\b|(?<!(?:above|over|than|below|under|least|most|greater|more|less|capital|up to) )\b(6\d{5})\b/g, (_, a, b) => { f.pin = a || b })

  // ---- years
  const Y = '((?:19|20)\\d\\d)'
  take(re(`\\b${BORN}(?:between|from) ${Y} (?:and|to|till|-) ${Y}\\b`), (_, a, b) => { f.y0 = a; f.y1 = b })
  take(re(`\\b${BORN}${Y} ?(?:-|to) ?${Y}\\b`), (_, a, b) => { f.y0 = a; f.y1 = b })
  take(re(`\\b${BORN}(?:after|post) ${Y}\\b`), (_, a) => { f.y0 = String(+a + 1) })
  take(re(`\\b${BORN}(?:since|from) ${Y}(?: onwards)?\\b`), (_, a) => { f.y0 = a })
  take(re(`\\b${BORN}(?:before|pre|prior to) ${Y}\\b`), (_, a) => { f.y1 = String(a - 1) })
  take(re(`\\b${BORN}(?:till|until|up to) ${Y}\\b(?! ?(?:cr|l))`), (_, a) => { f.y1 = a })
  take(re(`\\b${BORN}(?:in|during) (?:the year )?${Y}\\b`), (_, a) => { f.y0 = f.y1 = a })
  take(re(`\\b${BORN}(?:in |during )?(last|this) year\\b`), (_, w) => { f.y0 = f.y1 = String(year - (w === 'last')); says.push(`That is, started in ${f.y0}.`) })
  const from = n => { f.y0 = String(year - n); says.push(`That is, started in ${year - n} or later.`) }
  take(re(`\\b${BORN}(?:in |within |over |during )?(?:the )?(?:last|past) (\\d+) (?:years|yrs)\\b`), (_, n) => from(+n))
  take(/\b(?:less than|under|below|younger than|within) (\d+) (?:years|yrs)(?: old| of age)?\b/g, (_, n) => from(+n))
  take(/\b(?:more than|over|above|older than|at least) (\d+) (?:years|yrs)(?: old| of age)?\b|\b(\d+)\+ (?:years|yrs)(?: old)?\b/g, (_, n, m) => { f.y1 = String(year - (n || m)); says.push(`That is, started in ${year - (n || m)} or earlier.`) })

  // ---- amounts, in ₹ Crores
  const cr = (n, u) => String(+(n * (u ? worth(u) : n >= 1e5 ? 1e-7 : 1)).toFixed(4))   // a long number with no unit is in rupees
  const rs = x => (n => n < 1 ? `₹${+(n * 100).toFixed(2)} L` : `₹${n} Cr`)(Math.abs(x))
  // a figure named with no amount beside it. An amount elsewhere may belong to it, so that amount is never guessed to be revenue
  const loose = /\b(?:authori[sz]ed|paid[- ]?up|capital(?! goods| market)|equity|funding|valuation|debts?(?! free)|loans?|ebitda|net ?worth|assets|income)\b/.test(s.replace(re(`${about}(?:between |of |exactly )?(?:${MORE}|${LESS})? ?${A}(?: ?(?:to|and|-|till) ?${A})?${after}`), m => re(`\\b${FIGURE}\\b`).test(m) ? ' ' : m))
  const money = (what, lo, hi, m, guess) => {
    what = (what || '').replace(/-/g, ' ')
    const [a, b] = dollars || !what && loose || /ebitda|margin|valuation|debt|loan|worth|assets|income/.test(what) ? [] : /authori/.test(what) ? ['auth0', 'auth1'] : /profit|loss/.test(what) ? ['pr0', 'pr1'] : /capital|paid/.test(what) ? ['cap0', 'cap1'] : /equity|funding/.test(what) ? ['eq0', 'eq1'] : ['rev0', 'rev1']
    if (!a) { miss(m); known--; return }
    if (/loss/.test(what)) { [lo, hi] = [hi === null ? null : String(-hi), lo === null ? null : String(-lo)]; f.result = 'loss' }   // a loss of 5 or more is a profit of -5 or less
    if (lo !== null) f[a] = lo
    if (hi !== null) f[b] = hi
    const name = { cap0: 'paid-up capital', auth0: 'authorised capital', pr0: 'net profit', eq0: 'equity raised', rev0: 'revenue' }[a], loss = /loss/.test(what)
    if (guess) says.push(`“${guess}” was read as ${loss ? 'a loss' : name} from ${rs(lo ?? hi)}.`)
    else if ((a === 'cap0' || a === 'auth0') && /\b(?:above|over|than|more|greater|higher|bigger|larger|below|under|less|>|<)(?!=)/.test(m)) says.push(`Companies at exactly ${rs(lo ?? hi)} are included.`)
  }
  take(re(`${about}(?:between |from |of |exactly )?${A} ?(?:to|and|-|till) ?${A}${after}`), (m, w, a, u, b, v, x) => { if (!u && !v && +a > 1900 && +b > 1900 && !w && !x) return false; money(w || x, cr(a, u || v), cr(b, v || u), m) })
  take(re(`${about}\\bexactly ${A}${after}`), (m, w, a, u, x) => money(w || x, cr(a, u), cr(a, u), m))
  take(re(`${about}${MORE} ?${A}${after}`), (m, w, a, u, x) => money(w || x, cr(a, u), null, m))
  take(re(`${about}${LESS} ?${A}${after}`), (m, w, a, u, x) => money(w || x, null, cr(a, u), m))
  take(re(`${about}\\b(\\d+(?:\\.\\d+)?) (${UNIT})(?![a-z])${after}`), (m, w, a, u, x) => money(w || x, cr(a, u), null, m, `${a} ${u}`))

  // ---- order
  const by = (k, d, m) => { sort = [k, d]; const n = m?.match(/\d+/)?.[0]; if (n) says.push(`The list is not cut short: the first ${n} rows are your ${n}.`) }
  const N = String.raw`(?:top |first )?(?:\d+ )?`
  take(re(`\\b${N}(?:most profitable|highest (?:net )?profits?|highest profit making|high(?:ly)? (?:profitable|profit[- ]making|profits?(?! margin))|by (?:net )?profit)\\b`), m => by('profit', true, m))
  take(re(`\\b${N}(?:highest|best) (?:profit )?margins?\\b`), m => by('margin', true, m))
  take(re(`\\b${N}(?:highest) ebitda\\b`), m => by('ebitda', true, m))
  take(re(`\\b${N}(?:smallest|lowest)(?: (?:revenue|turnover|sales))?(?: first)?\\b`), m => by('revenue', false, m))
  take(re(`\\b${N}(?:newest|latest|youngest|most recent|recently (?:started|incorporated|registered))(?: first)?\\b`), m => by('inc', true, m))
  take(re(`\\b${N}(?:oldest)(?: first)?\\b`), m => by('inc', false, m))
  take(re(`\\b(?:${N}(?:largest|biggest|highest(?: revenue| turnover| sales)?)(?: first)?|(?:top|first) \\d+|top)\\b`), m => sort[0] === 'revenue' ? by('revenue', sort[1], m) : by(...sort, m))

  // ---- profit or loss, IPO screen, status, type
  take(/\b(?:loss[- ]making|making (?:a )?loss(?:es)?|(?:in|at a|made a|with) loss(?:es)?|losing money|unprofitable|(?<!profits? (?:and|or|&) |profits?\/)loss)\b/g, () => { f.result = 'loss' })
  take(/\b(?:profit[- ]making|making (?:a )?profits?|(?:in|at a|made a|with(?: a)?) profits?(?! (?:margins?|growth|growing|above|over|below|under|of|more|less))|profitable|making money|(?:made|makes?|making|earn(?:s|ed|ing)?) (?:a )?(?:profits?|money)|profit[- ](?:earning|makers?|gaining)|(?:in|with) (?:the )?gains?)\b/g, () => { f.result = 'profit' })
  // the bare word, as in "profit companies", unless it goes with an amount, a margin or growth, or with "loss"
  if (!f.result) take(/(?<!\b(?:or|and|net|gross|operating|by) )\bprofits?\b(?! (?:margins?|growth|growing|above|over|below|under|of|more|less|between|from|up|at|and|or|after|before|per|%|\d))/g, () => { f.result = 'profit' })
  take(/\bmain ?board(?:[- ](?:scale|ready|ipos?|size|candidates?|leads?|potential|listing))*\b/g, () => pickSel('screen', ['Mainboard-scale']))
  take(/\bsmes?(?:[- ](?:scale|ready|ipos?|size|exchange|platform|candidates?|leads?|potential|listing))*\b/g, () => pickSel('screen', ['SME-scale']))
  take(/\b(?:(?:big|large|good|ready|fit|eligible|suitable|right) (?:enough )?for (?:an |a )?ipos?|ipos?[- ]?(?:ready|potential|candidates?|leads?|eligible|prospects?|worthy|fit|scale)?)\b/g, () => {
    if (!f.sel.screen) { pickSel('screen', ['Mainboard-scale', 'SME-scale']); says.push('“IPO” was read as Mainboard-scale or SME-scale.') } })
  const status = (re, want) => take(re, () => { const v = D.status.d.filter(x => want.test(x)); if (!v.length) return false; pickSel('status', v) })
  status(/\b(?:active|running|operational|live)\b/g, /^Active$/); status(/\b(?:struck off|strike off|closed(?: down)?|shut(?: down)?|dead)\b/g, /^Strike off/); status(/\b(?:under |in )?liquidat\w+\b/g, /liquidat/i); status(/\b(?:insolven\w+|bankrupt\w*|cirp|nclt)\b/g, /CIRP/); status(/\bdormant\b/g, /dormant/i); status(/\b(?:amalgamated|merged)\b/g, /amalgamated/i)
  take(/\b(?:private limited|pvt\.? ltd\.?|private(?= compan))/g, () => pickSel('entity_type', ['Private Limited Company'])); take(/\b(?:public limited|public(?= compan))/g, () => pickSel('entity_type', ['Public Limited Company'])); take(/\b(?:llps?|limited liability partnerships?|partnerships?)\b/g, () => pickSel('entity_type', ['Limited Liability Partnership']))

  // ---- the team's own columns: “marked Hot”. The same choice in two columns needs the column's name too.
  const own = D.columns.filter(c => c.type === 'dropdown').flatMap(c => c.options.map(o => ({ c, o, k: o.toLowerCase() }))).filter(x => x.k.length > 2)
  const lit = t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  for (const x of own.sort((a, b) => b.k.length - a.k.length)) {
    const named = `(?:${lit(x.c.label.toLowerCase())}\\s+(?:is |as |= ?)?)`, alone = own.filter(y => y.k === x.k).length === 1 && !TOPICS.has(key(x.k))
    take(re(`\\b(?:marked |tagged |with )?${named}${alone ? '?' : ''}${lit(x.k)}(?![a-z0-9])(?: leads?)?`), () => pickSel('custom.' + x.c.key, [x.o]))
  }

  // ---- places
  const where = placeNames()
  const got = { district: new Set(), city: new Set() }
  const place = x => { got[x[1]].add(x[0]); seq += 'p' }
  take(re(`\\b(near|around|close to|nearby)?\\s*(${[...where.keys()].sort((a, b) => b.length - a.length).join('|')})(?: district| city| side| area)?\\b`), (m, n, w) => {
    const x = where.get(w), next = n && x[1] === 'district' ? (NEAR[x[0]] || '').split(' ').filter(d => D.district.d.includes(d) && d) : []
    place(x); next.forEach(d => got.district.add(d))
    if (n) says.push(next.length ? `“${m.trim()}” was read as ${list([x[0], ...next])}.` : `“${m.trim()}” was read as ${x[0]} only.`)
  })
  s = s.replace(/[a-z]{6,}/g, w => {
    if (STOP.has(w) || CANT.has(w) || TOPICS.has(stem(w))) return w
    const x = [...where].find(([k]) => k.length > 5 && k[0] === w[0] && near(k, w))
    if (!x) return w
    known++; place(x[1]); says.push(`“${w}” was read as ${x[1][0]}.`); return ' | '
  })
  settle(got, says)
  if (got.district.size) f.sel.district = [...got.district]
  if (got.city.size) f.sel.city = [...got.city]

  // ---- what they do. In “engineering colleges” the last word says what the company is, so the last known phrase wins.
  for (const run of s.split(/[|,.\/&]| and | or | - /)) {
    const w = run.split(/[^a-z0-9-]+/).map(t => t.replace(/^-+|-+$/g, '')).filter(Boolean), found = [], odd = []   // odd: [place in the phrase, words]
    for (let i = 0; i < w.length;) {
      let n = Math.min(4, w.length - i)
      while (n && !TOPICS.has(key(w.slice(i, i + n).join(' ')))) n--
      if (n) { found.push({ at: i, text: w.slice(i, i + n).join(' '), t: TOPICS.get(key(w.slice(i, i + n).join(' '))) }); i += n; continue }
      const t = w[i], bits = t.split('-')
      if (bits.some(b => CANT.has(b)) || !(STOP.has(t) || t.length < 2 && !/\d/.test(t))) odd.push({ at: i, text: t })
      i++
    }
    const strong = found.filter(x => !FILL.has(key(x.text))), main = (strong.length ? strong : found).at(-1)
    if (main) {
      topics.push(main.text); seq += 't'; known++
      for (const x of found) if (x.t !== main.t && !FILL.has(key(x.text))) odd.push(x)
    } else {
      // a word that is not in the list: looked for as it is, when at least five companies have it
      const own = odd.filter(x => !x.text.split('-').some(b => CANT.has(b)) && !/\d/.test(x.text)), text = own.filter(x => !FILL.has(key(x.text))).map(x => x.text).join(' ')
      const h = text.length > 3 ? hits(text) : null
      if (h && h.at.reduce((a, v) => a + (v > 0), 0) >= 5) { topics.push(text); seq += 't'; known++; for (const x of own) odd.splice(odd.indexOf(x), 1) }
    }
    for (let i = odd.length; i--;) if (/^\d{1,3}$/.test(odd[i].text) && /^\s*(?:give|show|list|get|find|me|\s)*\d/i.test(question)) { says.push(`The list is not cut short: the first ${odd[i].text} rows are the largest ${odd[i].text}.`); odd.splice(i, 1) }
    odd.sort((a, b) => a.at - b.at)
    let line = [], last = -9
    for (const x of odd) { if (FILL.has(key(x.text))) continue; if (x.at !== last + 1 && line.length) { miss(line.join(' ')); line = [] } line.push(x.text); last = x.at }
    if (line.length) miss(line.join(' '))
  }
  if (!known && !left.length && /\ball\b/.test(s)) known++
  f.does = [...new Set(topics)].join(', ')
  if (/t+p+t+p/.test(seq)) says.push(`This looks for ${list([...new Set(topics)])} in ${list([...got.district, ...got.city])}, not one per place.`)
  const why = /^\s*(why|how (?!many)|compare|explain|should|will|when)\b/i.test(question)
  return { ok: known > 0 && !why, sure: known > 0 && !left.length && !why, why, filters: f, sort, says, left }
}
