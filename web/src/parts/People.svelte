<script>
  // everything about who can sign in. What an Admin can't undo asks first, and a new password is shown once.
  import { api } from '../lib/api.js'
  import { app, toast } from '../lib/state.svelte.js'
  import Mono from './Mono.svelte'
  let { data, call, load } = $props()
  const blank = () => ({ email: '', name: '', role: 'member' })
  let nu = $state(blank()), box = $state(null), typed = $state(''), busy = $state(false), error = $state(''), dialog = $state(), copied = $state(false)
  const label = u => u.name || u.email
  const when = at => new Date(at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
  const named = e => data.users.find(u => u.email === e)?.name || e
  const change = (u, patch) => call('/admin/users', 'POST', { email: u.email, name: u.name, role: u.role, can_export: u.can_export, active: u.active, ...patch })
  $effect(() => { if (box && dialog && !dialog.open) dialog.showModal() })
  function open(kind, u, more) { error = typed = ''; copied = false; box = { kind, u, ...more } }
  function shut() { dialog?.close(); box = null }
  async function run(job) { busy = true; error = ''; try { await job() } catch (e) { error = e.message } busy = false }
  async function add(e) {
    e.preventDefault()
    const u = { ...nu, email: nu.email.trim().toLowerCase(), name: nu.name.trim() }
    if (!data.manage) {
      // the same request also edits a person, so a repeated email must not quietly reset someone
      if (data.users.some(x => x.email === u.email)) return toast('That email is already on the list')
      if (await call('/admin/users', 'POST', { ...u, active: true, can_export: false }, 'Person added')) nu = blank()
      return
    }
    await run(async () => { const { password } = await api('/admin/people', 'POST', u); nu = blank(); open('give', u, { password, added: true }); await load() })
    if (error) { toast(error); error = '' }
  }
  const give = () => run(async () => { const u = box.u, { password } = await api('/admin/people/password', 'POST', { email: u.email }); open('give', u, { password }); await load() })
  async function askDelete(u) { open('delete', u); run(async () => { const t = await api('/admin/people/things', 'POST', { email: u.email }); if (box?.kind === 'delete' && box.u.email === u.email) box = { ...box, t } }) }
  const remove = e => { e.preventDefault(); run(async () => { const u = box.u; await api('/admin/people/delete', 'POST', { email: u.email, typed }); shut(); toast(`${label(u)} is deleted`); await load() }) }
  async function copy() { try { await navigator.clipboard.writeText(box.password); copied = true } catch { error = 'Copying didn’t work. Select the password and copy it.' } }
  const some = (n, one, more) => `${n} ${n === 1 ? one : more}`
</script>

<div class="top"><h1>People</h1><span class="mut">Who can sign in, and what they can do</span></div>
{#each data.asks as a (a.email)}{@const u = data.users.find(x => x.email === a.email)}{#if u}
  <section class="ask"><div><b>{label(u)} needs a new password</b><p>Asked {when(a.at)}. Check it is really {label(u)} before you help.</p></div>
    {#if a.email === app.me.email}<p>This is you. Another Admin can help.</p>{:else}<button class="btn primary" onclick={() => open('sure', u)}>Make a new password</button>{/if}<button class="btn" onclick={() => call('/admin/people/ignore', 'POST', { email: a.email }, 'Ignored')}>Ignore</button></section>{/if}{/each}

<section class="box list" class:manage={data.manage}>
  <div class="tr head" aria-hidden="true"><span>Name</span><span>Role</span><span>Can export</span><span>Can sign in</span><span></span></div>
  {#each data.users as u (u.email)}{@const me = u.email === app.me.email}
    <div class="tr" role="group" aria-label={label(u)}><div class="who"><Mono name={label(u)} /><span><b>{u.name || 'No name'}</b>{#if me}{' '}<span class="mut">(you)</span>{/if}<small class="mut">{u.email}</small></span></div>
      <span class="role"><select value={u.role} aria-label="Role for {u.email}" disabled={me} title={me ? 'You can’t remove your own Admin access' : ''} onchange={e => change(u, { role: e.target.value })}><option value="member">Member</option><option value="admin">Admin</option></select></span>
      <label class="tick"><input type="checkbox" aria-label="Export for {u.email}" checked={u.can_export} onchange={e => change(u, { can_export: e.target.checked })}><span>Can export</span></label>
      <label class="tick"><input type="checkbox" aria-label="Sign-in for {u.email}" checked={u.active} disabled={me} onchange={e => change(u, { active: e.target.checked })}><span>Can sign in</span></label>
      {#if data.manage && !me}<div class="acts"><button class="btn" aria-label="New password for {u.email}" onclick={() => open('sure', u)}>New password</button><button class="btn red" aria-label="Delete {u.email}" onclick={() => askDelete(u)}>Delete</button></div>{/if}</div>{/each}</section>

<section class="box"><h3>Add a person</h3>
  <form class="fields" onsubmit={add}><label>Name<input bind:value={nu.name} maxlength="80"></label><label>Email<input type="email" bind:value={nu.email} required></label>
    <label>Role<select bind:value={nu.role}><option value="member">Member</option><option value="admin">Admin</option></select></label>
    <button class="btn primary" disabled={busy}>Add person</button></form>
  {#if data.manage}<p class="mut">The app then shows a first password for you to pass on. They choose their own when they sign in.</p>
  {:else}<p class="mut">Then create the same email in Supabase, under Authentication → Users → Add user → Create new user. Give it a first password and tick Auto Confirm. They can change the password from the menu under their name.</p>
    <p class="mut">To do all of this here instead, and to help with forgotten passwords, add <code>SUPABASE_SECRET_KEY</code> in Railway.</p>{/if}</section>

{#if data.people_log.length}<details class="box"><summary>Latest changes</summary>
  <ul>{#each data.people_log as x (x.at)}<li><b>{named(x.who)}</b> {x.did} <b>{named(x.person)}</b><span class="mut">{when(x.at)}</span></li>{/each}</ul></details>{/if}

{#if box}<dialog bind:this={dialog} aria-labelledby="who-title" oncancel={e => { e.preventDefault(); if (box.kind !== 'give' && !busy) shut() }} onkeydown={e => { if (e.key === 'Escape') e.stopPropagation() }}>
  {#if box.kind === 'sure'}<h2 id="who-title">Make a new password for {label(box.u)}?</h2>
    <p>First check it is really {label(box.u)}, with a call or in person. An email or a message could be from someone else.</p>
    <p>The old password stops working at once.</p>
    {#if !box.u.active}<p>Sign-in is turned off for {label(box.u)}. Tick <b>Can sign in</b> as well.</p>{/if}
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <div class="row"><button class="btn primary" disabled={busy} aria-busy={busy || undefined} onclick={give}>Make a new password</button><button class="btn" disabled={busy} onclick={shut}>Cancel</button></div>
  {:else if box.kind === 'give'}<h2 id="who-title">{box.added ? `${label(box.u)} is added. Pass this on` : `New password for ${label(box.u)}`}</h2>
    <div class="word"><code>{box.password}</code><button class="btn" onclick={copy}>{copied ? 'Copied' : 'Copy'}</button></div>
    <p><b>It is shown only now.</b> If it gets lost, just make another one.</p>
    <p>It works for 24 hours. At the first sign-in, {label(box.u)} chooses a new one that only {label(box.u)} knows.</p>
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <div class="row"><button class="btn primary" onclick={shut}>I have passed it on</button></div>
  {:else}<form onsubmit={remove}><h2 id="who-title">Delete {label(box.u)}?</h2>
    <p>This can’t be undone. {label(box.u)} can no longer sign in.</p>
    <div class="sum"><p><b>Kept:</b> edits to companies, the history with the name{box.t?.shared ? `, and ${some(box.t.shared, 'shared view', 'shared views')}` : ''}</p>
      <p><b>Deleted:</b> {#if !box.t}…{:else if !box.t.lists && !box.t.views}nothing else. There are no private lists or views.{:else}{[box.t.lists && some(box.t.lists, 'private Playground list', 'private Playground lists'), box.t.views && some(box.t.views, 'private view', 'private views')].filter(Boolean).join(' and ')}{/if}</p></div>
    <p>Only away for a while? Cancel, and untick <b>Can sign in</b> instead.</p>
    <label>Type {box.u.email} to confirm<input bind:value={typed} autocomplete="off" autocapitalize="off" spellcheck="false"></label>
    {#if error}<p class="wrong" role="alert">{error}</p>{/if}
    <div class="row"><button class="btn gone" disabled={busy || !box.t || typed.trim().toLowerCase() !== box.u.email}>Delete {label(box.u)}</button><button type="button" class="btn" disabled={busy} onclick={shut}>Cancel</button></div></form>{/if}
</dialog>{/if}

<style>
  .ask{background:var(--warm,#FCE8D8);color:#5E2C0A;border-radius:4px;padding:12px 16px;display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}.ask div{flex:1 1 320px}.ask b{font-size:16px}.ask p{margin:2px 0 0}
  .list{padding:0;overflow:clip}.tr{display:grid;grid-template-columns:minmax(0,1fr) 120px 92px 96px;gap:12px;align-items:center;padding:9px 14px;border-bottom:1px solid var(--line)}.tr:last-child{border-bottom:0}.manage .tr{grid-template-columns:minmax(0,1fr) 120px 92px 96px 230px}
  .head{background:var(--panel);color:var(--mut);font-weight:600}.list:not(.manage) .head span:last-child{display:none}
  .who{display:flex;gap:10px;align-items:center;min-width:0}.who>:global(:last-child){min-width:0}.who b{font-weight:600}.who small{display:block;font-size:14px;overflow-wrap:anywhere}
  .tick{display:flex;gap:8px;align-items:center}.tick span{display:none}.acts{display:flex;gap:8px;justify-content:flex-end}.red{color:var(--bad-ink)}.red:hover{border-color:currentColor;color:var(--bad-ink)}
  p{margin:12px 0 0}details summary{cursor:pointer;font-weight:600}ul{list-style:none;margin:10px 0 0;padding:0;display:grid;gap:6px}li span{margin-left:10px}
  dialog{border:0;border-radius:6px;padding:22px 24px;width:min(470px,92vw);background:var(--card);color:inherit;box-shadow:var(--shadow);font-size:15px}dialog::backdrop{background:rgb(28 39 51 / .42)}
  dialog h2{font-size:20px;line-height:1.3;overflow-wrap:anywhere}dialog label{display:grid;gap:5px;font-weight:500;margin-top:13px;overflow-wrap:anywhere}dialog label input{font-weight:400}dialog .row{margin-top:16px}.wrong{color:var(--bad-ink);font-weight:600}
  .word{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:var(--s1);border-radius:4px;padding:13px 15px;margin-top:13px}.word code{flex:1;font-size:20px;font-weight:600;color:var(--strong);user-select:all;overflow-wrap:anywhere}
  .sum{background:var(--panel);border-radius:4px;padding:11px 14px;margin-top:13px;display:grid;gap:6px}.sum p{margin:0}
  .gone{background:#B3321D;border-color:#B3321D;color:#fff;font-weight:600}.gone:hover{background:#8F2513;color:#fff}.gone:disabled{background:#E3E8ED;border-color:#E3E8ED;color:#5B6876;opacity:1}
  @media (max-width:1180px){.head{display:none}.tr,.manage .tr{grid-template-columns:minmax(0,1fr) auto;gap:10px 14px;padding:13px 14px}.tick span{display:inline}.acts{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr}.acts .btn{text-align:center}.ask .btn{flex:1;text-align:center}}
</style>
