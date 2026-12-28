let config, session = JSON.parse(sessionStorage.getItem('cbci') || 'null')
const keep = s => { session = s; s ? sessionStorage.setItem('cbci', JSON.stringify(s)) : sessionStorage.removeItem('cbci') }
export const signedIn = () => !!session
export const signOut = () => keep(null)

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

// with Supabase each person can change their own password; in local mode an Admin sets it
export const canChangePassword = async () => (await getConfig()).mode === 'supabase'
export async function changePassword(email, now, next) {
  await getConfig()
  await supabaseToken('password', { email, password: now }).catch(() => { throw new Error('Your current password is not right') })
  const r = await fetch(`${config.supabaseUrl}/auth/v1/user`, { method: 'PUT', headers: { apikey: config.key, 'Content-Type': 'application/json', Authorization: 'Bearer ' + session.token }, body: JSON.stringify({ password: next }) })
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.msg || j.message || j.error_description || 'The password could not be changed') }
}

export async function api(path, method = 'GET', body, raw) {
  if (!session) throw Object.assign(new Error('Please sign in'), { status: 401 })
  if (session.refresh && Date.now() > session.expires - 60000) {
    await getConfig()
    await supabaseToken('refresh_token', { refresh_token: session.refresh }).catch(() => {})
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
