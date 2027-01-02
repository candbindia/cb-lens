import { begin, press } from './wait.svelte.js'
let config, session = JSON.parse(sessionStorage.getItem('cbci') || 'null')
const keep = s => { session = s; s ? sessionStorage.setItem('cbci', JSON.stringify(s)) : sessionStorage.removeItem('cbci') }
export const signedIn = () => !!session
export const signOut = () => { keep(null); outdated(true) }

async function getConfig() { return config ||= await (await fetch('/api/config')).json() }

async function supabaseToken(grant, body) {
  const r = await fetch(`${config.supabaseUrl}/auth/v1/token?grant_type=${grant}`, {
    method: 'POST', headers: { apikey: config.key, 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const j = await r.json()
  if (!r.ok) throw new Error(j.error_description || j.msg || 'Sign-in failed')
  keep({ token: j.access_token, refresh: j.refresh_token, expires: Date.now() + j.expires_in * 1000 })
}

export async function signIn(email, password) {
  await getConfig()
  if (config.mode === 'supabase') return supabaseToken('password', { email, password })
  const r = await fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
  const j = await r.json()
  if (!r.ok) throw new Error(j.detail || 'Sign-in failed')
  keep({ token: j.token })
}

// can an Admin give new passwords inside the app
export const canAskAdmin = async () => !!(await getConfig()).manage
export const askAdmin = email => fetch('/api/forgot', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) }).then(r => { if (!r.ok) throw new Error('That didn’t go through. Try again in a minute.') })
// after a password from the Admin: choose one's own, then sign in with it
export async function choosePassword(next) { const { email } = await api('/password', 'POST', { next }); await signIn(email, next) }

// with Supabase each person can change their own password; in local mode an Admin sets it
export const canChangePassword = async () => (await getConfig()).mode === 'supabase'
export async function changePassword(email, now, next) {
  await getConfig()
  await supabaseToken('password', { email, password: now }).catch(() => { throw new Error('Your current password is not right') })
  const r = await fetch(`${config.supabaseUrl}/auth/v1/user`, { method: 'PUT', headers: { apikey: config.key, 'Content-Type': 'application/json', Authorization: 'Bearer ' + session.token }, body: JSON.stringify({ password: next }) })
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.msg || j.message || j.error_description || 'The password could not be changed') }
}

let renewing = null
// quiet: background work the person isn't waiting for, so nothing on screen shows it
export async function api(path, method = 'GET', body, raw, quiet) {
  // matching a list's columns, or asking the AI, changes nothing in the database, so the pages in memory stay good
  const write = method !== 'GET', changes = write && !raw && !path.startsWith('/admin/import') && path !== '/ask' && path !== '/admin/people/things', ends = quiet ? [] : [begin(), ...(write ? [press()] : [])]
  if (changes) outdated(true)
  try { return await send(path, method, body, raw) } finally { if (changes) outdated(true); ends.forEach(f => f()) }
}

// Pages already seen, kept in memory until sign-out: shown at once the next time, then checked quietly.
const seen = new Map(), asked = new Map()
let era = 0
// after someone else's change the kept pages may be old, but are still good to show for a moment; after one's own they are dropped
export function outdated(drop) { era++; asked.clear(); if (drop) seen.clear(); else for (const x of seen.values()) x.at = 0 }
function ask(path) {
  if (asked.has(path)) return asked.get(path)
  const mine = era
  const p = api(path, 'GET', undefined, false, true).then(data => {
    if (mine === era) { seen.delete(path); seen.set(path, { data, at: Date.now() }); if (seen.size > 80) seen.delete(seen.keys().next().value) }
    return data
  }).finally(() => { if (asked.get(path) === p) asked.delete(path) })
  asked.set(path, p)
  return p
}
export async function page(path, show) {
  const old = seen.get(path)
  if (old) { show(old.data); if (Date.now() - old.at < 4000) return }
  const end = old ? null : begin()
  try { const data = await ask(path); if (!old || JSON.stringify(data) !== JSON.stringify(old.data)) show(data) } finally { end?.() }
}
// fetched ahead, when the pointer rests on something that opens this page
export function warm(path) { if (session && !seen.has(path)) ask(path).catch(() => {}) }

async function send(path, method, body, raw) {
  if (!session) throw Object.assign(new Error('Please sign in'), { status: 401 })
  if (session.refresh && Date.now() > session.expires - 60000) {
    // several requests may notice together; the sign-in is renewed once for all of them
    renewing ||= getConfig().then(() => supabaseToken('refresh_token', { refresh_token: session.refresh })).catch(() => {}).finally(() => renewing = null)
    await renewing
  }
  const file = body instanceof Blob   // an uploaded file goes as it is
  const r = await fetch('/api' + path, { method, body: file ? body : body && JSON.stringify(body),
    headers: { Authorization: 'Bearer ' + session?.token, ...(body && { 'Content-Type': file ? 'application/octet-stream' : 'application/json' }) } })
  if (!r.ok) {
    const j = await r.json().catch(() => ({}))
    throw Object.assign(new Error(typeof j.detail === 'string' ? j.detail : 'Something went wrong (' + r.status + ')'), { status: r.status })
  }
  return raw ? r.blob() : r.json()
}
