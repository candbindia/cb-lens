<script>
  import { num } from '../lib/format.js'
  let { data, call } = $props()
  const TYPES = { text: 'Text', number: 'Number', date: 'Date', dropdown: 'Dropdown', yesno: 'Yes / No', notes: 'Long notes' }
  const blank = () => ({ label: '', type: 'dropdown', options: '' })
  let nu = $state(blank()), editing = $state(''), label = $state(''), options = $state(''), dropping = $state('')
  let most = $derived(Math.max(1, ...data.columns.map(c => data.filled[c.key] || 0)))
  const edit = c => { editing = c.key; label = c.label; options = c.options.join(', '); dropping = '' }
  async function save(e, c) { e.preventDefault(); if (await call('/columns/' + c.key, 'PATCH', { label, ...(c.type === 'dropdown' && { options: options.split(',') }) })) editing = '' }
  async function drop(c) { if (await call('/columns/' + c.key, 'DELETE', undefined, 'Column deleted')) dropping = '' }
  async function add(e) { e.preventDefault(); if (await call('/columns', 'POST', { ...nu, options: nu.options.split(',') }, 'Column added')) nu = blank() }
  const focus = el => el.focus()
</script>

<div class="top"><h1>Team columns</h1><span class="mut">Columns your team fills in, on every company</span></div>
{#if data.columns.length}<section class="box list">
  <div class="tr th"><span>Column</span><span>Type</span><span>Choices</span><span>Filled in</span><span></span></div>
  {#each data.columns as c (c.key)}{@const n = data.filled[c.key] || 0}
    {#if editing === c.key}<form class="tr edit" onsubmit={e => save(e, c)}><input use:focus aria-label="Column name" bind:value={label} required maxlength="40"><span class="mut">{TYPES[c.type]}</span>
        {#if c.type === 'dropdown'}<input class="opts" aria-label="Choices" bind:value={options} required>{:else}<span class="opts"></span>{/if}
        <span class="acts"><button class="btn primary">Save</button><button type="button" class="btn" onclick={() => editing = ''}>Cancel</button></span></form>
    {:else}<div class="tr"><b>{c.label}</b><span class="mut">{TYPES[c.type]}</span><span class="ch">{c.options.join(', ')}</span>
        <span class="fill">{num(n)}<span><i style="width:{n / most * 100}%"></i></span></span>
        <span class="acts"><button class="btn" aria-label="Edit {c.label}" onclick={() => edit(c)}>Edit</button><button class="btn danger" aria-label="Delete {c.label}" onclick={() => { dropping = c.key; editing = '' }}>Delete</button></span></div>{/if}
    {#if dropping === c.key}<div class="sure" role="alert"><span><b>Delete {c.label} for everyone?</b> {n ? `The ${num(n)} ${n === 1 ? 'value' : 'values'} your team entered ${n === 1 ? 'goes' : 'go'} with it.` : 'Nobody has filled it in.'}</span><button class="btn" use:focus onclick={() => dropping = ''}>Keep it</button><button class="btn red" onclick={() => drop(c)}>Delete column</button></div>{/if}{/each}</section>
{:else}<section class="box"><b>No team columns yet</b><p class="mut">Add one below, such as Lead status or Owner. Everyone can then fill it in from the company list.</p></section>{/if}
<section class="box"><h3>Add a column</h3>
  <form class="fields" onsubmit={add}><label>Name<input placeholder="Lead source" bind:value={nu.label} required maxlength="40"></label>
    <label>Type<select bind:value={nu.type}>{#each Object.entries(TYPES) as [k, l]}<option value={k}>{l}</option>{/each}</select></label>
    {#if nu.type === 'dropdown'}<label>Choices, separated by commas<input placeholder="Referral, Event, Website" bind:value={nu.options} required></label>{/if}
    <button class="btn primary">Add column</button></form></section>

<style>
  p{margin:4px 0 0}.list{padding:0;overflow:clip}
  .tr{display:grid;grid-template-columns:minmax(0,1.1fr) 92px minmax(0,1.6fr) minmax(0,1fr) 148px;gap:14px;align-items:center;padding:9px 14px;border-bottom:1px solid var(--line)}.list>:last-child{border-bottom:0}
  .th{background:var(--head);color:var(--mut);font-weight:600;border-bottom-color:#CFD7DF}.tr b,.ch{overflow-wrap:anywhere}
  .edit{background:var(--panel)}.edit input{width:100%}.opts{grid-column:span 2}.acts{display:flex;gap:8px;justify-content:flex-end}
  .fill{display:flex;gap:9px;align-items:center}.fill>span{flex:1;height:9px;background:#E9EDF1}.fill i{display:block;height:100%;background:var(--mid)}
  .sure{background:var(--bad-bg);color:#6B2412;padding:12px 14px;display:flex;flex-wrap:wrap;gap:10px;align-items:center}.sure span{flex:1 1 280px}.red,.red:hover:not(:disabled){background:var(--bad-ink);border-color:var(--bad-ink);color:#fff;font-weight:600}
  @media (max-width:760px){.th{display:none}.tr{grid-template-columns:minmax(0,1fr) auto}.ch:empty,span.opts{display:none}.ch,.opts{grid-column:1/-1}.acts{grid-column:1/-1;justify-content:flex-start}.fill{grid-column:1/-1}}
</style>
