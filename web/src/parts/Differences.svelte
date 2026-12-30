<script>
  import { openProfile } from '../lib/state.svelte.js'
  import { D } from '../lib/store.js'
  import { money, num, fy } from '../lib/format.js'
  let { data, call } = $props(), busy = $state(false)
  const NAMES = { name: 'Legal name', entity_type: 'Entity type', pin: 'PIN code', cap: 'Paid-up capital', profit: 'Net profit', ebitda: 'EBITDA', inc: 'Incorporated', subsectors: 'Sub-sectors', fin_date: 'Year of figures' }
  const YEARLY = ['revenue', 'profit', 'ebitda', 'fin_date']
  const label = f => f.startsWith('custom.') ? D.columns.find(c => c.key === f.slice(7))?.label || f.slice(7) : NAMES[f] || f[0].toUpperCase() + f.slice(1).replace(/_/g, ' ')
  const show = (f, v) => v === null || v === '' || v?.length === 0 ? 'Blank' : ['revenue', 'profit', 'ebitda', 'cap'].includes(f) ? money(v) : Array.isArray(v) ? v.join(', ') : f === 'fin_date' ? fy(v) : f === 'employees' ? num(+v) : String(v)
  let many = $derived(data.conflicts.length)
  async function one(x, use) { busy = true; await call('/admin/conflicts/' + x.id, 'POST', { use }, use === 'file' ? 'Changed to the file’s value' : 'Your team’s value stays'); busy = false }
  async function all(use) {
    if (!confirm(use === 'file' ? `Replace your team's value with the file's in all ${many}? Each one can be undone later from the company's history.` : `Keep your team's value in all ${many}?`)) return
    busy = true; await call('/admin/conflicts', 'POST', { use, ids: data.conflicts.map(x => x.id) }, `${num(many)} settled`); busy = false
  }
</script>

<div class="top"><h1>Differences</h1><span class="grow"></span>
  {#if many > 1}<button class="btn" disabled={busy} onclick={() => all('team')}>Keep all ours</button><button class="btn" disabled={busy} onclick={() => all('file')}>Use file for all</button>{/if}</div>
{#if !many}<section class="box"><b>Nothing to review</b><p class="mut">When a new file disagrees with something your team typed in, it shows up here and you choose which value to keep.</p></section>
{:else}
  <section class="box"><p class="mut">Your team changed these before the last upload, and the file says something else. Until you choose, your team's value stays.{data.conflict_count > many ? ` Showing the first ${num(many)} of ${num(data.conflict_count)}.` : ''}</p>
    {#each data.conflicts as x (x.id)}<div class="diff"><div><button class="link" onclick={() => openProfile({ id: x.company_id })}>{x.name}</button><div class="mut">{label(x.field)}{YEARLY.includes(x.field) && data.conflicts.some(o => o !== x && o.company_id === x.company_id && YEARLY.includes(o.field)) ? '. This company’s figures and year are settled together' : ''}</div></div>
      <div class="side ours"><small class="mut">Your team</small><b>{show(x.field, x.team_value)}</b><button class="btn" disabled={busy} onclick={() => one(x, 'team')}>Keep ours</button></div>
      <div class="side"><small class="mut">New file</small><b>{show(x.field, x.file_value)}</b><button class="btn" disabled={busy} onclick={() => one(x, 'file')}>Use file</button></div></div>{/each}</section>{/if}

<style>
  p{margin:0 0 12px;max-width:75ch}b+p{margin:4px 0 0}
  .diff{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) minmax(0,1fr);gap:12px;align-items:center;padding:13px 0;border-top:1px solid var(--line)}.link{white-space:normal;text-align:left}
  .side{border:1px solid var(--edge);border-radius:4px;padding:9px 12px;display:grid;gap:2px;justify-items:start;height:100%;align-content:space-between}.side b{overflow-wrap:anywhere;margin-bottom:7px}.ours{border-color:#A9C6EE;background:#F1F6FE}
  @media (max-width:640px){.diff{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.diff>:first-child{grid-column:1/-1}}
</style>
