<script>
  // Last step of importing a list: every change it would make, old value and new, before anything is saved.
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { sync } from '../lib/store.js'
  import { app, toast } from '../lib/state.svelte.js'
  import { num, money, date } from '../lib/format.js'
  import Skeleton from './Skeleton.svelte'
  let { file, say, onback, onclose, onlost, onsaved, backto = 'Where it goes' } = $props()

  const TABS = [['filled', 'Filled in'], ['changed', 'Changed'], ['insert', 'New companies'], ['clash', 'To Differences'], ['kept', 'Kept as they are'], ['out', 'Not saved']]
  const SAYS = { filled: 'These were blank, and the list has a value.', changed: 'What we have is replaced by the list’s value.', insert: 'These are added. The year started and type come from the CIN when the list doesn’t give them.',
    clash: 'Your team typed these. Your value stays, and an Admin chooses under Differences.', kept: 'The list says something else, but what we have stays.', out: 'These rows of the list are not used.' }
  let mode = $state('fill'), p = $state.raw(null), tab = $state(''), error = $state(''), busy = $state('')
  async function show(m = mode) {
    busy = 'Working out the changes.'
    try { p = await api(`/admin/import/${file.token}/preview`, 'POST', { mode: m }); mode = m; error = ''; if (!p.counts[tab]) tab = TABS.find(([k]) => p.counts[k])?.[0] ?? '' }
    catch (e) { if (e.status === 410) onlost(e.message); else error = e.message }
    busy = ''
  }
  onMount(() => show())
  async function save() {
    if (p.jumps && !confirm(`${num(p.jumps.count)} amounts are more than ten times what we have, or less than a tenth. That often means the wrong unit. Save anyway?`)) return
    busy = 'Saving. Keep this page open.'; error = ''
    try {
      const r = await api(`/admin/import/${file.token}/save`, 'POST', { mode, mark: p.mark })
      toast(`Saved: ${r.said}`)
      if (await sync()) app.rev++
      onsaved()
    } catch (e) { if (e.status === 410) onlost(e.message); else { const m = e.message; if (e.status === 409) await show(); error = m } }
    busy = ''
  }
  async function leftOut() {
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(await api(`/admin/import/${file.token}/leftout`, 'POST', { mode }, true)); a.download = 'rows-not-saved.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000) } catch (e) { toast(e.message) }
  }
  const field = k => file.fields.find(f => f.key === k) ?? { key: k, label: k }
  let changes = $derived(p ? p.counts.filled + p.counts.changed + p.counts.insert + p.counts.clash : 0)
  let rows = $derived(p?.lists[tab] ?? [])
</script>

<div class="top"><h1>Check and save</h1><span class="mut nm">{file.filename}</span><span class="grow"></span><button class="btn" disabled={!!busy} onclick={onback}>‹ {backto}</button>{#if onclose}<button class="btn" disabled={!!busy} onclick={onclose}>Close this file</button>{/if}<button class="btn primary" disabled={!changes || !!busy} onclick={save}>Save this list</button></div>
{#if error}<div class="note bad" role="alert"><span>{error}</span>{#if !p}<button class="btn" onclick={() => show()}>Try again</button>{/if}</div>{/if}
{#if !p}{#if !error}<div class="box"><p role="status">Working out the changes.</p><Skeleton rows={6} /></div>{/if}
{:else}
  <fieldset disabled={!!busy}><legend>When the list and the app both have a value</legend>
    {#each [['fill', 'Keep ours', 'The list only fills in blanks and adds new companies'], ['replace', 'Use the list’s', 'Different values are replaced. What your team typed, and newer figures, still stay']] as [k, t, d]}
      <label><input type="radio" name="how" checked={mode === k} onchange={() => show(k)}><span><b>{t}</b><span class="mut">{d}</span></span></label>{/each}</fieldset>
  {#if p.seen}<p class="note hot"><span><b>Saved before.</b> This exact list was saved on {date(p.seen.at)} by {p.seen.who}.</span></p>{/if}
  {#if p.jumps}<p class="note hot"><span><b>Check the units.</b> {num(p.jumps.count)} of {num(p.jumps.of)} amounts that differ are more than ten times what we have, or less than a tenth. For example, {p.jumps.first.company}: {field(p.jumps.first.field).label} {say(field(p.jumps.first.field), p.jumps.first.now)}, and the list says {say(field(p.jumps.first.field), p.jumps.first.after)}.</span></p>{/if}
  <section class="box flush"><div class="tabs" role="group" aria-label="What this list changes">{#each TABS as [k, l]}{#if p.counts[k]}<button aria-pressed={tab === k} onclick={() => tab = k}>{l} <span>{num(p.counts[k])}</span></button>{/if}{/each}</div>
    {#if tab}<div class="hd"><p class="mut">{SAYS[tab]}</p>{#if tab === 'out'}<button class="btn" onclick={leftOut}>Download these rows</button>{/if}</div>
      <table class="plain {tab}"><thead><tr>{#each tab === 'insert' ? ['Company', 'CIN', 'District', 'Revenue'] : tab === 'out' ? ['Row', 'Company', 'Why'] : tab === 'filled' ? ['Company', 'What', 'New value'] : ['Company', 'What', 'In the app', 'In the list', ...(tab === 'kept' ? ['Why ours stays'] : [])] as h}<th>{h}</th>{/each}</tr></thead><tbody>
        {#each rows as x}<tr>{#if tab === 'insert'}<td><b>{x.name}</b></td><td>{x.cin}</td><td>{x.district || 'n/a'}</td><td>{x.revenue == null ? 'n/a' : money(x.revenue)}</td>
          {:else if tab === 'out'}<td>{num(x.row)}</td><td>{x.name || 'n/a'}</td><td>{x.why}</td>
          {:else}<td><b>{x.company}</b>{#if tab === 'kept'}<small class="mut ph">{x.why}</small>{/if}</td><td>{field(x.field).label}</td>{#if tab !== 'filled'}<td>{say(field(x.field), x.now) === 'n/a' ? 'Blank' : say(field(x.field), x.now)}</td>{/if}<td>{say(field(x.field), x.after)}</td>{#if tab === 'kept'}<td>{x.why}</td>{/if}{/if}</tr>{/each}</tbody></table>
      {#if p.counts[tab] > rows.length}<p class="mut pad">First {num(rows.length)} of {num(p.counts[tab])} shown.</p>{/if}
    {/if}</section>
  <p role="status">{#if busy}{busy}{:else if changes}<b>{num(p.updated)}</b> {p.updated === 1 ? 'company' : 'companies'} updated, <b>{num(p.added)}</b> added{#if p.counts.clash}, <b>{num(p.counts.clash)}</b> to review{/if}. You can undo it in one click from Earlier uploads, until the next upload.{:else}There is nothing to save. The app already has what this list says{p.counts.kept ? ', or keeps its own value' : ''}.{/if}</p>
{/if}

<style>
  .nm{overflow-wrap:anywhere}p{margin:0}.flush{padding:0;overflow:clip}.pad{padding:10px 14px}
  .note{display:flex;flex-wrap:wrap;gap:10px;align-items:center;border-radius:4px;padding:11px 14px;overflow-wrap:anywhere}.note.bad{background:var(--bad-bg);color:#6B2412;font-weight:600}.note.hot{background:var(--hot-bg);color:#5E2C0A}
  fieldset{border:0;padding:0;margin:0;min-width:0;display:flex;flex-wrap:wrap;gap:10px}legend{padding:0 0 6px;font-weight:600}
  fieldset label{flex:1 1 260px;display:flex;gap:10px;padding:10px 12px;border:1px solid var(--edge);border-radius:4px;background:var(--card)}fieldset input{margin-top:2px}fieldset label{align-items:flex-start}fieldset label:has(:checked){border-color:var(--acc);background:var(--soft)}fieldset span span,fieldset b{display:block}
  .tabs{display:flex;flex-wrap:wrap;gap:4px 6px;padding:10px 12px 0}.tabs button{border-radius:4px;padding:6px 11px;font-weight:500}.tabs button:hover:not([aria-pressed=true]){background:var(--soft)}.tabs span{color:var(--mut);margin-left:3px;font-weight:400}.tabs [aria-pressed=true],.tabs [aria-pressed=true] span{color:#fff}.tabs [aria-pressed=true]{background:var(--strong)}
  .hd{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;justify-content:space-between;padding:10px 14px;min-height:54px}
  .ph{display:none}td{overflow-wrap:anywhere}th:first-child{width:32%}.out th:first-child{width:76px}.out th:nth-child(2){width:36%}
  @media (max-width:640px){.kept tr>:nth-child(5){display:none}.ph{display:block}.insert tr>:nth-child(4){display:none}.plain td,.plain th{padding:8px 7px}}
</style>
