<script>
  import { onMount } from 'svelte'
  import { app, toast } from '../lib/state.svelte.js'
  import Mono from './Mono.svelte'
  let { data, call } = $props(), mode = $state('')
  const blank = () => ({ email: '', name: '', role: 'member', password: '' })
  let nu = $state(blank())
  onMount(async () => { mode = (await (await fetch('/api/config')).json()).mode })
  const change = (u, patch) => call('/admin/users', 'POST', { ...u, ...patch })
  async function add(e) {
    e.preventDefault()
    // the same request also edits a person, so a repeated email must not quietly reset someone
    if (data.users.some(u => u.email === nu.email.trim().toLowerCase())) return toast('That email is already on the list')
    if (await call('/admin/users', 'POST', { ...nu, active: true, can_export: false }, 'Person added')) nu = blank()
  }
</script>

<div class="top"><h1>People</h1><span class="mut">Who can sign in, and what they can do</span></div>
<section class="box list"><table class="plain"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Can export</th><th>Can sign in</th></tr></thead><tbody>
  {#each data.users as u (u.email)}{@const me = u.email === app.me.email}
    <tr><td><div class="who"><Mono name={u.name || u.email} /><span>{u.name || 'No name'}{#if me}{' '}<span class="mut">(you)</span>{/if}<small class="mut">{u.email}</small></span></div></td><td>{u.email}</td>
      <td><select value={u.role} aria-label="Role for {u.email}" disabled={me} title={me ? 'You can’t remove your own Admin access' : ''} onchange={e => change(u, { role: e.target.value })}><option value="member">Member</option><option value="admin">Admin</option></select></td>
      <td><input type="checkbox" aria-label="Export for {u.email}" checked={u.can_export} onchange={e => change(u, { can_export: e.target.checked })}></td>
      <td><input type="checkbox" aria-label="Sign-in for {u.email}" checked={u.active} disabled={me} onchange={e => change(u, { active: e.target.checked })}></td></tr>{/each}</tbody></table></section>
<section class="box"><h3>Add a person</h3>
  <form class="fields" onsubmit={add}><label>Name<input bind:value={nu.name} maxlength="80"></label><label>Email<input type="email" bind:value={nu.email} required></label>
    <label>Role<select bind:value={nu.role}><option value="member">Member</option><option value="admin">Admin</option></select></label>
    {#if mode === 'local'}<label>First password<input type="password" placeholder="8 or more characters" bind:value={nu.password} minlength="8" required autocomplete="new-password"></label>{/if}
    <button class="btn primary">Add person</button></form>
  {#if mode === 'supabase'}<p class="mut">Then create the same email in Supabase, under Authentication → Users → Add user → Create new user. Give it a first password and tick Auto Confirm. They can change the password from the menu under their name.</p>{/if}</section>

<style>
  .list{padding:0;overflow:clip}td{vertical-align:middle!important}.who{display:flex;gap:10px;align-items:center;font-weight:600}.who .mut{font-weight:400}.who small{display:none}
  th:nth-child(1){width:26%}th:nth-child(2){width:32%}select{max-width:100%}p{margin:12px 0 0}
  @media (max-width:640px){tr>:nth-child(2){display:none}th:nth-child(1){width:38%}th:nth-child(3){width:27%}.who :global(>span:first-child){display:none}.who small{display:block}td,th{padding:8px 6px!important}select{padding:6px 2px}}
</style>
