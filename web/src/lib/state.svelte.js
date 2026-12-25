import { blankFilters } from './engine.js'
export const app = $state({ me: null, rev: 0, view: 'home', filters: blankFilters(), profile: null, trail: [], ipoTab: 'pipeline', compare: null, versus: null, stack: [], cards: [], toast: '' })
// profiles opened from one another form a trail, so Esc can step back through it
export function openProfile(p, from) { if (app.profile) app.trail.push({ ...app.profile, ...from }); app.profile = p }
export function backProfile() { app.profile = app.trail.pop() || null }
export function closeProfile() { app.trail = []; app.profile = null }
// the comparison is a page of its own; leaving it puts back the screen and profile it was opened from
export function openCompare(id) {
  app.stack.push({ view: app.view, compare: app.compare, versus: app.versus, profile: app.profile && { ...app.profile }, trail: [...app.trail] })
  closeProfile(); app.compare = id; app.versus = null; app.view = 'compare'
}
export function leaveCompare() {
  const s = app.stack.pop()
  if (!s) { app.view = 'companies'; return }
  app.view = s.view; app.compare = s.compare; app.versus = s.versus; app.trail = s.trail; app.profile = s.profile
}
let timer
export function toast(m) { app.toast = m; clearTimeout(timer); timer = setTimeout(() => app.toast = '', 6000) }
export function go(view, filters) { app.stack = []; if (filters) app.filters = { ...blankFilters(), ...filters }; app.view = view }
export function toggle(key, value) {
  const s = app.filters.sel[key] || []
  app.filters.sel[key] = s.includes(value) ? s.filter(x => x !== value) : [...s, value]
}
