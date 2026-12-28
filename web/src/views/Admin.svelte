<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, sync } from '../lib/store.js'
  import { app, toast } from '../lib/state.svelte.js'
  import Skeleton from '../parts/Skeleton.svelte'
  import Upload from '../parts/Upload.svelte'

  let data = $state(null), mode = $state('')
  let nu = $state({ email: '', name: '', role: 'member', password: '' })
  const LABELS = { mb_avg_ebitda: 'Mainboard: 3-year average EBITDA (₹ Cr)', mb_networth: 'Mainboard: net worth each year (₹ Cr)', mb_nta: 'Mainboard: net tangible assets (₹ Cr)',
    bse_networth: 'BSE SME: net worth (₹ Cr)', bse_nta: 'BSE SME: net tangible assets (₹ Cr)', bse_leverage: 'BSE SME: maximum debt ÷ net worth',
    sme_ebitda: 'SME: EBITDA in two of three years (₹ Cr)', sme_capital_cap: 'SME: paid-up capital cap (₹ Cr)' }
  async function load() { try { data = await api('/admin'); app.me.conflicts = data.conflicts.length } catch (e) { toast(e.message) } }
  onMount(async () => { load().then(() => { if (app.part) { document.getElementById('a-' + app.part)?.scrollIntoView(); app.part = '' } }); mode = (await (await fetch('/api/config')).json()).mode })
  async function call(path, method, body, done = 'Saved') {
    try { await api(path, method, body); toast(done); if (await sync()) app.rev++ } catch (e) { toast(e.message) }
    await load()
  }
  const addUser = e => { e.preventDefault(); call('/admin/users', 'POST', { ...nu, active: true, can_export: false }, 'User added'); nu = { email: '', name: '', role: 'member', password: '' } }
  const change = (u, patch) => call('/admin/users', 'POST', { ...u, ...patch })
  let cols = $derived.by(() => { app.rev; return D.columns })
</script>

<div class="wrap">
  <h2>Admin</h2>
  <Upload onloaded={load} />
  {#if data}
    <div class="card pad people" id="a-people">
      <h3>People</h3>
      <table class="plain"><thead><tr><th>Email</th><th>Name</th><th>Role</th><th>Can export</th><th>Active</th></tr></thead><tbody>
        {#each data.users as u (u.email)}
          <tr><td>{u.email}</td><td>{u.name || ''}</td>
            <td><select value={u.role} aria-label="Role for {u.email}" disabled={u.email === app.me.email} onchange={e => change(u, { role: e.target.value })}><option value="member">Member</option><option value="admin">Admin</option></select></td>
            <td><input type="checkbox" aria-label="Export for {u.email}" checked={u.can_export} onchange={e => change(u, { can_export: e.target.checked })}></td>
            <td><input type="checkbox" aria-label="Active {u.email}" checked={u.active} disabled={u.email === app.me.email} onchange={e => change(u, { active: e.target.checked })}></td></tr>
        {/each}
      </tbody></table>
      <form class="row" onsubmit={addUser}>
        <input type="email" placeholder="Email" bind:value={nu.email} required><input placeholder="Name" bind:value={nu.name}>
        <select bind:value={nu.role} aria-label="Role"><option value="member">Member</option><option value="admin">Admin</option></select>
        {#if mode === 'local'}<input type="password" placeholder="Password (8+ characters)" bind:value={nu.password} minlength="8" required autocomplete="new-password">{/if}
        <button class="btn primary">Add person</button>
      </form>
      {#if mode === 'supabase'}<p class="mut">Also invite the same email in Supabase (Authentication → Users), so they can set a password.</p>{/if}
    </div>
    <div class="card pad">
      <h3>Team columns</h3>
      {#each cols as c (c.key)}
        <div class="row line">
          <input value={c.label} aria-label="Column name" onchange={e => call('/columns/' + c.key, 'PATCH', { label: e.target.value })}>
          <span class="badge">{c.type}</span>
          {#if c.type === 'dropdown'}<input class="opts" value={c.options.join(', ')} aria-label="Options" onchange={e => call('/columns/' + c.key, 'PATCH', { options: e.target.value.split(',') })}>{/if}
          <button class="btn danger" onclick={() => confirm(`Remove the column “${c.label}” for everyone?`) && call('/columns/' + c.key, 'DELETE', undefined, 'Column removed')}>Remove</button>
        </div>
      {:else}<p class="mut">No team columns yet. Add one from Companies → Columns.</p>{/each}
    </div>
    <div class="card pad" id="a-rules">
      <h3>IPO thresholds</h3>
      <form onsubmit={e => { e.preventDefault(); call('/admin/thresholds', 'POST', data.thresholds) }}>
        <div class="th">{#each Object.keys(LABELS) as k}<label>{LABELS[k]}<input type="number" step="any" bind:value={data.thresholds[k]} required></label>{/each}</div>
        <button class="btn primary">Save thresholds</button>
      </form>
    </div>
    <div class="card pad" id="a-differences">
      <h3>Differences from the latest data upload ({data.conflicts.length})</h3>
      {#if data.conflicts.length}
        <table class="plain"><thead><tr><th>Company</th><th>Field</th><th>Your team's value</th><th>New file's value</th><th></th></tr></thead><tbody>
          {#each data.conflicts as x (x.id)}
            <tr><td>{x.name}</td><td>{x.field}</td><td>{x.team_value}</td><td>{x.file_value}</td>
              <td class="row"><button class="btn" onclick={() => call('/admin/conflicts/' + x.id, 'POST', { use: 'team' })}>Keep ours</button><button class="btn" onclick={() => call('/admin/conflicts/' + x.id, 'POST', { use: 'file' })}>Use file</button></td></tr>
          {/each}
        </tbody></table>
      {:else}<p class="mut">None.</p>{/if}
    </div>
  {:else}<Skeleton rows={10} />{/if}
</div>

<style>
  .wrap{padding:20px var(--page) 36px;display:flex;flex-direction:column;gap:30px;max-width:1160px}
  form{margin-top:12px}form.row input{flex:1 1 150px}.line{padding:3px 0}td select,td button{max-width:100%}td.row{gap:6px}.opts{flex:1}
  .th{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:8px;margin-bottom:10px}.th label{display:flex;justify-content:space-between;gap:8px;align-items:center}.th input{width:100px}
  @media (max-width:600px){.people tr>:nth-child(2){display:none}.people tr>:first-child{width:38%}td select{padding:4px 2px}table :global(th),table :global(td){padding-right:6px!important}.wrap :global(table.plain){font-stretch:88%}}
</style>
