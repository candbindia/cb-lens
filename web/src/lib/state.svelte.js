import { blankFilters } from './engine.js'
export const app = $state({ me: null, rev: 0, view: 'market', filters: blankFilters(), sort: ['revenue', true], listTop: 0,
  company: null, area: null, ipoTab: 'pipeline', compare: null, versus: null, compareMode: 'sector', cards: [], dirty: false, toast: '' })

// Every move to another page is a step in the browser's history, so Back, Esc and the page's own Back all do the same thing.
const KEYS = ['view', 'company', 'area', 'ipoTab', 'compare', 'versus', 'compareMode', 'cards']
const snap = () => Object.fromEntries(KEYS.map(k => [k, $state.snapshot(app[k])]))
let trail = [], at = 0, skip = false
const stay = () => app.dirty && !confirm('Leave without saving your changes?')
function visit(next) {
  if (stay()) return false
  app.dirty = false
  trail[at] = snap(); trail.length = ++at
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
  trail[at] = snap()
  if (trail[to]) { at = to; Object.assign(app, trail[to]) }
})
history.replaceState({ at: 0 }, '')
export function resetTrail() { trail = []; at = 0; app.dirty = false; history.replaceState({ at: 0 }, '') }

export function go(view, filters) {
  if (!visit({ view, cards: [] })) return
  if (filters) { app.filters = { ...blankFilters(), ...filters }; app.listTop = 0 }
}
export const openProfile = p => visit({ view: 'company', company: p })
// one sector or district, or with nothing given, charts of whatever the list is filtered to
export const openArea = (key, value) => visit({ view: 'area', area: key ? { key, value } : null })
export const openCompare = (id, mode = 'sector') => visit({ view: 'compare', compare: id, versus: null, compareMode: mode })
export const leaveCompare = back

let timer
export function toast(m) { app.toast = m; clearTimeout(timer); timer = setTimeout(() => app.toast = '', 6000) }
export function toggle(key, value) {
  const s = app.filters.sel[key] || []
  app.filters.sel[key] = s.includes(value) ? s.filter(x => x !== value) : [...s, value]
}
