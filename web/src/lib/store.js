// The company list lives here, outside Svelte's reactivity, so 76k rows stay cheap.
import { api, outdated } from './api.js'
export let D = null
export let lower = [], rowOf = new Map()
const orders = new Map()

const db = () => new Promise((ok, no) => {
  const r = indexedDB.open('cbci', 1)
  r.onupgradeneeded = () => r.result.createObjectStore('kv')
  r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error)
})
async function idb(mode, fn) {
  try {
    const d = await db()
    return await new Promise((ok, no) => { const q = fn(d.transaction('kv', mode).objectStore('kv')); q.onsuccess = () => ok(q.result); q.onerror = () => no(q.error) })
  } catch { return null }   // private windows may refuse storage; the app still works
}
let saveTimer
const save = () => { clearTimeout(saveTimer); saveTimer = setTimeout(() => D && idb('readwrite', s => s.put(D, 'snap')), 1500) }
export async function forget() { clearTimeout(saveTimer); D = null; await idb('readwrite', s => s.clear()) }

function index() {
  orders.clear()
  lower = D.name.map((n, i) => (n + ' ' + D.cin[i]).toLowerCase())
  rowOf = new Map(D.id.map((id, i) => [id, i]))
  derive()
}
// worked out from the list: net profit as a share of revenue
function derive() {
  D.margin = D.revenue.map((r, i) => r > 0 && D.profit[i] !== null ? D.profit[i] / r : null)
}

export async function load() {
  const cached = await idb('readonly', s => s.get('snap'))
  if (cached?.auth_cap) {   // a copy saved by an older version has no authorised capital
    D = cached; index()
    const c = await sync()
    if (c !== 'reset') return
  }
  D = await api('/snapshot'); index(); save(); await sync()
}

const code = (col, v) => { let j = D[col].d.indexOf(v); if (j < 0) j = D[col].d.push(v) - 1; return j }

export async function sync() {
  const changed = await catchUp()
  if (changed) outdated()
  return changed
}
async function catchUp() {
  if (!D) return false
  const c = await api(`/changes?since=${D.version}&dataset=${encodeURIComponent(D.dataset)}`, 'GET', undefined, false, true)
  if (c.reset) { await idb('readwrite', s => s.clear()); D = await api('/snapshot'); index(); save(); return 'reset' }
  // a removed company leaves a gap in every column, so the list is fetched again; it happens rarely
  if (c.removed?.some(id => rowOf.has(id))) { D = await api('/snapshot'); index(); save(); return true }
  const colsChanged = JSON.stringify(c.columns) !== JSON.stringify(D.columns)
  D.columns = c.columns
  for (const r of c.rows) {
    let i = rowOf.get(r.id)
    if (i === undefined) { i = D.n++; D.id[i] = r.id; rowOf.set(r.id, i) }   // added since this list was fetched
    for (const k of ['cin', 'name', 'inc', 'v', 'cap', 'auth_cap', 'revenue', 'profit', 'ebitda', 'equity']) D[k][i] = r[k]
    for (const k of ['district', 'city', 'pin', 'entity_type', 'status', 'screen', 'ipo']) D[k].i[i] = code(k, r[k])
    for (const k of ['sectors', 'subsectors']) D[k].i[i] = r[k].map(t => code(k, t))
    for (const k in D.custom) delete D.custom[k][i]
    for (const [k, v] of Object.entries(r.custom)) (D.custom[k] ||= {})[i] = v
    lower[i] = (r.name + ' ' + r.cin).toLowerCase()
  }
  D.version = c.version
  if (c.rows.length) { orders.clear(); derive() }
  if (c.rows.length || colsChanged) { save(); return true }
  return false
}

export const custom = (key, i) => D.custom[key]?.[i] ?? ''
export const str = (col, i) => D[col].d[D[col].i[i]]
export const tags = (col, i) => D[col].i[i].map(t => D[col].d[t])

export const stage = i => str('ipo', i) || str('screen', i)
// sorted row order per column; blanks always go last
export function order(key, desc) {
  const id = key + desc
  if (orders.has(id)) return orders.get(id)
  let val
  if (key.startsWith('custom.')) {
    const k = key.slice(7), numeric = D.columns.find(c => c.key === k)?.type === 'number'
    val = i => { const v = D.custom[k]?.[i]; return v === undefined ? null : numeric ? +v : String(v).toLowerCase() }
  } else if (key === 'name') val = i => lower[i]
  else if (key === 'stage') val = i => stage(i) || null
  else if (key === 'sectors' || key === 'subsectors') val = i => tags(key, i).join() || null
  else if (D[key]?.d) val = i => str(key, i) || null
  else val = i => D[key][i] === 0 && key === 'inc' ? null : D[key][i]
  const vals = Array.from({ length: D.n }, (_, i) => val(i)), some = [], none = []
  for (let i = 0; i < D.n; i++) (vals[i] === null ? none : some).push(i)
  const s = desc ? -1 : 1
  some.sort((a, b) => vals[a] < vals[b] ? -s : vals[a] > vals[b] ? s : 0)
  const out = some.concat(none)
  orders.set(id, out)
  return out
}
