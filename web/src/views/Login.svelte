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

<div class="login">
  <div class="name"><h1>C&amp;B Lens</h1><p>Tamil Nadu companies, their figures and their IPO readiness.</p></div>
  <form onsubmit={submit}>
    <h2>Sign in</h2>
    <label>Email <input type="email" bind:value={email} required autocomplete="username"></label>
    <label>Password <input type="password" bind:value={password} required autocomplete="current-password"></label>
    {#if error}<p role="alert">{error}</p>{/if}
    <button class="btn primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
  </form>
</div>

<style>
  .login{min-height:100svh;display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)}
  .name{background:var(--strong);color:#fff;padding:clamp(20px,6vw,88px);display:flex;flex-direction:column;justify-content:flex-end}
  h1{font-size:clamp(38px,6vw,84px);line-height:1;font-weight:700;font-stretch:118%;margin:0}
  .name p{font-size:19px;font-weight:450;max-width:26em;margin:14px 0 0}
  form{align-self:end;width:100%;padding:clamp(20px,6vw,88px) clamp(20px,4vw,56px);display:flex;flex-direction:column;gap:14px;max-width:440px}
  label{display:flex;flex-direction:column;gap:4px;font-weight:600}label input{padding:9px 11px;font-weight:430}
  form p{margin:0;color:var(--strong);font-weight:650}form .btn{padding:9px}
  @media (max-width:760px){.login{grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr}form{align-self:start}}
</style>
