import { blankFilters } from './engine.js'
export const app = $state({ me: null, rev: 0, view: 'home', filters: blankFilters(), profile: null, toast: '' })
let timer
export function toast(m) { app.toast = m; clearTimeout(timer); timer = setTimeout(() => app.toast = '', 6000) }
export function go(view, filters) { if (filters) app.filters = { ...blankFilters(), ...filters }; app.view = view }
export function toggle(key, value) {
  const s = app.filters.sel[key] || []
  app.filters.sel[key] = s.includes(value) ? s.filter(x => x !== value) : [...s, value]
}
