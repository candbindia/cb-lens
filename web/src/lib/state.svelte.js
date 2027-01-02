import { blankFilters } from './engine.js'
import { api, warm } from './api.js'
import { hopeless } from './ask.js'
import { understand } from './answer.js'
import { merge } from './askai.js'
export const app = $state({ me: null, rev: 0, view: 'companies', filters: blankFilters(), sort: ['revenue', true], listTop: 0, asked: null,
  company: null, ipoTab: 'pipeline', compare: null, versus: null, compareMode: 'sector', play: null, cards: [], dirty: false, toast: '', views: [], part: 'upload' })

// Every move to another page is a step in the browser's history, so Back, Esc and the page's own Back all do the same thing.
const KEYS = ['view', 'company', 'ipoTab', 'compare', 'versus', 'compareMode', 'play', 'cards', 'part']
const snap = () => Object.fromEntries(KEYS.map(k => [k, $state.snapshot(app[k])]))
let trail = [], at = 0, skip = false
export const moved = { back: false }   // which way the last step went, for the page motion
const stay = () => app.dirty && !confirm('Leave without saving your changes?')
function visit(next) {
  if (stay()) return false
  app.dirty = false
  trail[at] = snap(); trail.length = ++at; moved.back = false
  Object.assign(app, next)
  history.pushState({ at }, '')
  return true
}
export function back() { if (at) history.back(); else go('companies') }
export const canGoBack = () => at > 0
addEventListener('popstate', e => {
  if (skip) { skip = false; return }
  const to = Math.min(e.state?.at ?? 0, trail.length)
  if (to === at) return
  if (stay()) { skip = true; history.go(at - to); return }
  app.dirty = false
  trail[at] = snap(); moved.back = to < at
  if (trail[to]) { at = to; Object.assign(app, trail[to]) }
})
history.replaceState({ at: 0 }, '')
export function resetTrail() { trail = []; at = 0; app.dirty = false; history.replaceState({ at: 0 }, '') }

export function go(view, filters) {
  if (!visit({ view, cards: [] })) return
  if (filters) { app.filters = { ...blankFilters(), ...filters }; app.listTop = 0; app.asked = null }
}
// a question typed in the search box sets the filters. One that can't be read leaves the list as it was, and says why.
export function ask(q) {
  q = q.trim()
  if (app.view !== 'companies' && !visit({ view: 'companies', cards: [] })) return false
  const r = understand(q)
  if (r.ok) { app.filters = r.filters; app.sort = r.sort; app.listTop = 0 } else if (app.filters.q.trim() === q) app.filters.q = ''
  const harder = !!app.me?.ai && !r.sure && !r.why && !hopeless(r.left) && r.rest.length > 2, long = r.rest.length > 300
  app.asked = { q, n: ++turn, ok: r.ok, by: 'app', busy: harder && !long, note: harder && long ? 'long' : '', why: r.why, answer: r.ok || r.answer ? r.answer : null, says: r.says, left: r.left, start: JSON.stringify(app.filters) }
  if (harder && !long) askAI(q, r, turn)
  return true
}
let turn = 0
// What the app can't read by itself goes to the AI. Meanwhile the part it could read is already on screen.
async function askAI(q, r, mine) {
  const now = () => JSON.stringify([app.filters, app.sort]), before = now()
  const x = await api('/ask', 'POST', { q: r.rest }, false, true).catch(() => ({ state: 'busy' }))
  if (app.asked?.n !== mine) return   // another question, or none, by now
  app.asked.busy = false
  if (x.state !== 'ok') { app.asked.note = x.state; app.asked.each = x.each; return }
  if (now() !== before) { app.asked.note = 'moved'; return }
  const m = merge(r, x.form)
  if (!m.ok) { if (!r.ok) Object.assign(app.asked, { why: !x.form.is_list, left: m.left }); return }
  app.filters = m.filters; app.sort = m.sort; app.listTop = 0
  Object.assign(app.asked, { ok: true, by: m.helped ? 'ai' : 'app', says: m.says, left: m.left })
}
export const openProfile = p => visit({ view: 'company', company: p })
// resting the pointer on a company starts fetching its page, so it is usually there by the time of the click
let resting
export function rest(id) { clearTimeout(resting); if (id) resting = setTimeout(() => companyPaths(id).forEach(warm), 60) }
export const companyPaths = id => [`/companies/${id}`, `/companies/${id}/compare`]
export const openAdmin = part => (app.view !== 'admin' || app.part !== part) && visit({ view: 'admin', part, cards: [] })
export const openPlay = (id = null) => visit({ view: 'play', play: id, cards: [] })
export const openIpo = tab => visit({ view: 'ipo', ipoTab: tab, cards: [] })
export const openCompare = (id, mode = 'sector') => visit({ view: 'compare', compare: id, versus: null, compareMode: mode })
export const swapCompare = () => visit({ compare: app.versus, versus: app.compare, compareMode: 'one' })
export const leaveCompare = back

// saved views are listed in the sidebar, on both list pages and under More, so they are kept in one place
export const loadViews = () => api('/views', 'GET', undefined, false, true).then(v => app.views = v).catch(e => toast(e.message))
// the counts in the sidebar and the upload date in the footer, after an upload
export const refreshMe = () => api('/me', 'GET', undefined, false, true).then(m => Object.assign(app.me, m)).catch(() => {})

let timer
export function toast(m) { app.toast = m; clearTimeout(timer); timer = setTimeout(() => app.toast = '', 6000) }
export function toggle(key, value) {
  const s = app.filters.sel[key] || []
  app.filters.sel[key] = s.includes(value) ? s.filter(x => x !== value) : [...s, value]
}
