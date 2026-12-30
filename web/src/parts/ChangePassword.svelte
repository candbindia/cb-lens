<script>
  import { changePassword } from '../lib/api.js'
  import { app, toast } from '../lib/state.svelte.js'
  let { onclose } = $props()
  let now = $state(''), next = $state(''), again = $state(''), error = $state(''), busy = $state(false), dialog = $state()
  $effect(() => { dialog.showModal(); return () => dialog?.close() })
  async function save(e) {
    e.preventDefault(); error = ''
    if (next !== again) { error = 'The two new passwords are not the same'; return }
    busy = true
    try { await changePassword(app.me.email, now, next); onclose(); toast('Password changed') } catch (x) { error = x.message }
    busy = false
  }
</script>

<dialog bind:this={dialog} aria-labelledby="pw-title" oncancel={e => { e.preventDefault(); onclose() }} onkeydown={e => { if (e.key === 'Escape') e.stopPropagation() }}>
  <form onsubmit={save}><h2 id="pw-title">Change password</h2>
    <input type="email" value={app.me.email} autocomplete="username" hidden readonly>
    <label>Current password<input type="password" bind:value={now} required autocomplete="current-password"></label>
    <label>New password<input type="password" bind:value={next} required minlength="10" placeholder="10 or more characters" autocomplete="new-password"></label>
    <label>New password again<input type="password" bind:value={again} required autocomplete="new-password"></label>
    {#if error}<p role="alert">{error}</p>{/if}
    <div class="row"><button class="btn primary" disabled={busy} aria-busy={busy || undefined}>{busy ? 'Changing…' : 'Change password'}</button><button type="button" class="btn" onclick={onclose}>Cancel</button></div></form>
</dialog>

<style>
  dialog{border:0;border-radius:6px;padding:22px 24px;width:min(400px,92vw);background:var(--card);color:inherit;box-shadow:var(--shadow)}dialog::backdrop{background:rgb(28 39 51 / .42)}
  form{display:grid;gap:13px}label{display:grid;gap:4px;font-weight:500}label input{font-weight:400}p{margin:0;color:var(--bad-ink);font-weight:600}
</style>
