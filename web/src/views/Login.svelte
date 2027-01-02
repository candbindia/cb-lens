<script>
  import { onMount } from 'svelte'
  import { signIn, askAdmin, canAskAdmin, choosePassword } from '../lib/api.js'
  // choose: signed in with a password from the Admin, and now has to choose one's own
  let { onsignin, choose = false, onleave } = $props()
  let email = $state(''), password = $state(''), next = $state(''), again = $state(''), error = $state(''), busy = $state(false), at = $state('sign'), can = $state(false)
  onMount(() => { canAskAdmin().then(x => can = x).catch(() => {}) })
  let step = $derived(choose ? 'own' : at)
  const show = x => { at = x; error = '' }
  async function run(e, job) {
    e.preventDefault(); busy = true; error = ''
    try { await job() } catch (x) { error = x.message }
    busy = false
  }
  const enter = e => run(e, async () => { await signIn(email, password); await onsignin(); password = '' })
  const ask = e => run(e, async () => { await askAdmin(email); show('sent') })
  const own = e => run(e, async () => {
    if (next !== again) throw new Error('The two passwords are not the same')
    await choosePassword(next); next = again = ''; await onsignin()
  })
  // Tamil Nadu's districts as squares: column, row, and how many companies (0 few to 3 many). Coimbatore, the home of the list, stands out.
  const MAP = [[6, 1, 1], [7, 1, 3], [2, 2, 3], [3, 2, 1], [4, 2, 2], [5, 2, 0], [6, 2, 2], [7, 2, 2], [3, 3, 1], [4, 3, 1], [5, 3, 0], [6, 3, 0], [1, 4, 1], [2, 4, 3], [3, 4, 3], [4, 4, 2], [5, 4, 0], [6, 4, 2],
    [1, 5, 4], [2, 5, 3], [3, 5, 2], [4, 5, 3], [5, 5, 2], [6, 5, 0], [2, 6, 1], [3, 6, 2], [4, 6, 1], [5, 6, 0], [6, 6, 0], [3, 7, 3], [4, 7, 1], [5, 7, 1], [2, 8, 0], [3, 8, 3], [4, 8, 1], [3, 9, 2], [2, 9, 2]]
  const SHADE = ['#2A3B50', '#2F507E', '#4A7ABD', '#8FB6E8', 'var(--hot)']
</script>

<div class="login">
  <div class="name"><div><h1>C&amp;B Lens</h1><p>Tamil Nadu companies, screened for IPO potential.</p></div>
    <div class="map" aria-hidden="true">{#each MAP as [x, y, s]}<i style="grid-area:{y}/{x};background:{SHADE[s]}"></i>{/each}</div></div>
  {#if step === 'sign'}<form onsubmit={enter}>
    <h2>Sign in</h2>
    <label>Email <input type="email" bind:value={email} required autocomplete="username"></label>
    <label>Password <input type="password" bind:value={password} required autocomplete="current-password"></label>
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <button class="btn primary" disabled={busy} aria-busy={busy || undefined}>{busy ? 'Signing in…' : 'Sign in'}</button>
    {#if can}<button type="button" class="link" onclick={() => show('forgot')}>Forgot password?</button><p class="mut">No account? Ask your Admin to add you.</p>
    {:else}<p class="mut">No account, or forgot your password? Ask your Admin.</p>{/if}
  </form>
  {:else if step === 'forgot'}<form onsubmit={ask}>
    <h2>Forgot your password?</h2>
    <p>Type your email. Your Admin gets a message in the app and gives you a new password.</p>
    <label>Email <input type="email" bind:value={email} required autocomplete="username"></label>
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <button class="btn primary" disabled={busy} aria-busy={busy || undefined}>{busy ? 'Asking…' : 'Ask my Admin'}</button>
    <button type="button" class="link" onclick={() => show('sign')}>‹ Back to sign in</button>
  </form>
  {:else if step === 'sent'}<form onsubmit={e => { e.preventDefault(); show('sign') }}>
    <h2 role="status">Your Admin has been asked</h2>
    <p>If that email has an account, your Admin will contact you with a new password.</p>
    <p>In a hurry? Call them.</p>
    <button class="btn primary">Back to sign in</button>
  </form>
  {:else}<form onsubmit={own}>
    <h2>Choose your own password</h2>
    <p>You signed in with a password from your Admin. Choose one that only you know.</p>
    <input type="email" value={email} autocomplete="username" hidden readonly>
    <label>New password <input type="password" bind:value={next} required minlength="10" maxlength="72" placeholder="10 or more characters" autocomplete="new-password"></label>
    <label>New password again <input type="password" bind:value={again} required autocomplete="new-password"></label>
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <button class="btn primary" disabled={busy} aria-busy={busy || undefined}>{busy ? 'Saving…' : 'Save and continue'}</button>
    <button type="button" class="link" onclick={onleave}>Sign out</button>
  </form>{/if}
</div>

<style>
  .login{min-height:100svh;display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);background:var(--card);font-size:15px}
  .name{background:var(--rail);color:#fff;padding:clamp(24px,4vw,56px);display:grid;grid-template-columns:minmax(0,1fr) minmax(0,360px);gap:40px;align-items:center}
  h1{font-size:44px;line-height:1.1}.name p{font-size:19px;color:#D5DEE7;max-width:17em;margin:14px 0 0}
  .map{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}.map i{aspect-ratio:1}
  form{align-self:center;width:100%;max-width:472px;padding:clamp(24px,4vw,56px);display:grid;gap:16px}h2{font-size:25px}
  label{display:grid;gap:5px;font-weight:500}label input{padding:10px 12px;font-weight:400;border-color:#8895A3}
  form p{margin:0}.wrong{color:var(--bad-ink);font-weight:600}form .btn{padding:11px;text-align:center}form .link{justify-self:start}
  @media (max-width:1100px){.name{grid-template-columns:minmax(0,1fr);align-content:center}.map{max-width:300px;width:100%}}
  @media (max-width:760px){.login{grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr}.map{display:none}.name{padding:32px 24px}h1{font-size:33px}form{align-self:start}}
</style>
