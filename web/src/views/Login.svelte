<script>
  import { signIn } from '../lib/api.js'
  let { onsignin } = $props()
  let email = $state(''), password = $state(''), error = $state(''), busy = $state(false)
  async function submit(e) {
    e.preventDefault(); busy = true; error = ''
    try { await signIn(email, password); await onsignin() } catch (x) { error = x.message }
    busy = false
  }
</script>

<form class="card" onsubmit={submit}>
  <h2>C&amp;B Company Intelligence</h2>
  <label>Email <input type="email" bind:value={email} required autocomplete="username"></label>
  <label>Password <input type="password" bind:value={password} required autocomplete="current-password"></label>
  {#if error}<p role="alert">{error}</p>{/if}
  <button class="btn primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
</form>

<style>
  form{max-width:340px;margin:18svh auto;padding:26px;display:flex;flex-direction:column;gap:14px}
  label{display:flex;flex-direction:column;gap:4px}p{margin:0;color:var(--strong);font-weight:600}
</style>
