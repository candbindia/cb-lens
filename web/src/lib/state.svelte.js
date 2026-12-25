import { blankFilters } from './engine.js'
export const app = $state({ me: null, rev: 0, view: 'home', filters: blankFilters(), profile: null, trail: [], ipoTab: 'pipeline', toast: '' })
// profiles opened from one another form a trail, so Esc can step back through it
export function openProfile(p, from) { if (app.profile) app.trail.push({ ...app.profile, ...from }); app.profile = p }
export function backProfile() { app.profile = app.trail.pop() || null }
export function closeProfile() { app.trail = []; app.profile = null }
let timer
export function toast(m) { app.toast = m; clearTimeout(timer); timer = setTimeout(() => app.toast = '', 6000) }
export function go(view, filters) { if (filters) app.filters = { ...blankFilters(), ...filters }; app.view = view }
export function toggle(key, value) {
  const s = app.filters.sel[key] || []
  app.filters.sel[key] = s.includes(value) ? s.filter(x => x !== value) : [...s, value]
}
