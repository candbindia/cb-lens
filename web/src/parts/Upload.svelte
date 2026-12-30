<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { sync } from '../lib/store.js'
  import { app, toast, refreshMe } from '../lib/state.svelte.js'
  import { num, money } from '../lib/format.js'
  import ImportList from './ImportList.svelte'
  let { onloaded } = $props()
  const KINDS = { master: 'Master database', funding: 'Funding rounds', ipo: 'IPO listings', codissia: 'CODISSIA workbook', list: 'Any other list' }

  let found = $state.raw(null), working = $state(''), error = $state(''), past = $state.raw([]), input = $state(), undone = $state.raw(null), tab = $state(0), matching = $state(false)
  const history = () => api('/admin/uploads').then(r => past = r).catch(e => toast(e.message))
  onMount(history)
  const reset = () => { found = null; if (input) input.value = '' }
  // a smaller number after loading usually means a half-filled file
  let shrinks = $derived(found?.counts.filter(c => c.after < c.before && !c.what.startsWith('Differences')) ?? [])

  async function choose(file) {
    if (!file) return
    found = null; undone = null; error = ''; working = `Checking ${file.name}. Nothing is saved yet. A large file can take a minute.`
    try { found = await api('/admin/upload?name=' + encodeURIComponent(file.name), 'POST', file); tab = 0 } catch (e) { error = e.message; reset() }
    working = ''
  }
  async function choose_mode(mode) {
    if (mode === found.mode) return
    working = 'Checking again. Nothing is saved yet.'; error = ''
    try { found = await api(`/admin/upload/${found.token}/check?mode=${mode}`, 'POST'); tab = 0 } catch (e) { error = e.message }
    working = ''
  }
  let open = $derived(found?.details[Math.min(tab, found.details.length - 1)])
  async function load() {
    if ((shrinks.length || found.warnings.length) && !confirm('There are warnings about this file. Load it anyway?')) return
    working = 'Loading. Keep this page open.'; error = ''
    try {
      await api('/admin/upload/' + found.token, 'POST')
      toast('File loaded'); reset(); refreshMe()
      if (await sync()) app.rev++
      history(); onloaded?.()
    } catch (e) { error = e.message }
    working = ''
  }
  function cancel() { api('/admin/upload/' + found.token, 'DELETE').catch(() => {}); reset() }
  async function undo(x) {
    if (!confirm(`Undo the upload of ${x.filename}? Changes your team made since stay.`)) return
    working = 'Undoing. Keep this page open.'; error = ''; undone = null
    try {
      undone = await api(`/admin/uploads/${x.id}/undo`, 'POST'); refreshMe()
      if (await sync()) app.rev++
      history(); onloaded?.()
    } catch (e) { error = e.message; history() }
    working = ''
  }
  const when = at => new Date(at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
</script>

{#if !matching}
<div class="top"><h1>Upload data</h1><span class="mut">You see what will change before anything is saved</span></div>
<section class="box">
  <div class="pickrow"><label class="btn primary file" class:off={!!working}>{found ? 'Choose another file' : 'Choose a file'}<input type="file" accept=".xlsx" aria-label="File to upload" bind:this={input} disabled={!!working} onchange={e => choose(e.target.files[0])}></label>
    {#if found}<span class="tag blue">{found.label}</span><b class="nm">{found.filename}</b>{:else}<span class="mut">The master database, funding rounds, IPO listings or CODISSIA workbook, as an .xlsx file</span>{/if}</div>
  {#if working}<p role="status" class="say">{working}</p>{/if}
  {#if error}<p class="note bad" role="alert">{error}</p>{/if}
  {#if found}
    {#if found.mode}
      <fieldset><legend>This file is</legend>
        {#each [['add', 'More rows for the list', 'Older rows that are not in the file stay'], ['replace', 'The whole list', 'Older rows that are not in the file are removed']] as [k, t, d]}
          <label><input type="radio" name="mode" value={k} checked={found.mode === k} disabled={!!working} onchange={() => choose_mode(k)}><span><b>{t}</b><span class="mut">{d}</span></span></label>{/each}
      </fieldset>
    {/if}
    <table class="plain counts"><thead><tr><th>What changes</th><th class="r">Now</th><th class="r">After loading</th><th class="r">Change</th></tr></thead><tbody>
      {#each found.counts as c}{@const d = c.after - c.before}<tr><td><b>{c.what}</b></td><td class="r">{num(c.before)}</td><td class="r">{num(c.after)}</td><td class="r delta" class:up={d > 0} class:less={d < 0}>{d > 0 ? '+' : d < 0 ? '−' : ''}{num(Math.abs(d))}</td></tr>{/each}
    </tbody></table>
    {#if found.notes.length}<ul class="mut">{#each found.notes as n}<li>{n}</li>{/each}</ul>{/if}
    <div class="notes">
      {#if found.seen}<div class="note hot"><b>Already loaded</b>This exact file was loaded on {when(found.seen.at)} by {found.seen.who}.</div>{/if}
      {#if shrinks.length}<div class="note hot"><b>Fewer after loading</b>{shrinks.map(c => c.what).join(', ')}. Check this is the full file.</div>{/if}
      {#if found.warnings.length}<div class="note hot"><b>Check before loading</b><ul>{#each found.warnings as w}<li>{w}</li>{/each}</ul></div>{/if}
      {#if found.duplicate_count}<div class="note"><details><summary>{num(found.duplicate_count)} repeated {found.duplicate_count === 1 ? 'row' : 'rows'}</summary><ul>{#each found.duplicates as d}<li>{d}</li>{/each}</ul>
        {#if found.duplicate_count > found.duplicates.length}First {found.duplicates.length} shown.{/if}</details></div>{/if}</div>
    {#if open}
      <div class="tabs" role="group" aria-label="What this file changes">{#each found.details as d, i (d.label)}<button aria-pressed={d === open} onclick={() => tab = i}>{d.label} <span>{num(d.count)}</span></button>{/each}</div>
      {#if open.note}<p class="mut">{open.note}</p>{/if}
      <div class="rows"><table class="plain"><thead><tr>{#each open.columns as h}<th>{h}</th>{/each}</tr></thead><tbody>
        {#each open.rows as r}<tr>{#each r as v}<td>{v?.money === undefined ? v : money(v.money)}</td>{/each}</tr>{/each}</tbody></table></div>
      {#if open.rows.length < open.count || open.rows.length >= 100}<p class="mut">First {num(open.rows.length)} rows shown.</p>{/if}
    {:else if found.kind === 'master' || found.kind === 'ipo'}<p>Everything in this file is already in the app.</p>{/if}
    <div class="row end"><button class="btn primary" disabled={!!working} onclick={load}>Load this file</button><button class="btn" disabled={!!working} onclick={cancel}>Cancel</button><span class="mut">Nothing is saved until you press Load.</span></div>
  {/if}
  {#if undone}
    <p role="status" class="say">Undone: {undone.filename}.
      {#if undone.kept_values} {num(undone.kept_values)} values your team changed since were left as they are.{/if}
      {#if undone.kept_row_count} Kept because your team has worked on them: {undone.kept_rows.join(', ')}{undone.kept_row_count > undone.kept_rows.length ? '…' : ''}.{/if}</p>
  {/if}
</section>
{/if}
<ImportList bind:open={matching} onsaved={() => { refreshMe(); history(); onloaded?.() }} />
{#if !matching}
<section class="box list"><div class="head"><h3>Earlier uploads</h3>{#if past[0]?.can_undo}<button class="btn danger" disabled={!!working} title="{past[0].filename}, {when(past[0].at)}" onclick={() => undo(past[0])}>Undo last upload</button>{/if}</div>
  {#if past.length}<table class="plain past"><thead><tr><th>File</th><th>When</th><th>Who</th><th>What changed</th></tr></thead><tbody>
    {#each past as x (x.id)}<tr class:gone={x.undone_at}><td><b>{x.filename}</b><small class="mut">{KINDS[x.kind] || x.kind}</small></td><td>{when(x.at)}</td><td>{x.who}</td>
      <td>{#if x.undone_at}<b>Undone by {x.summary.undone_by}.</b>{' '}{/if}{x.summary.said || x.summary.counts.filter(c => c.before !== c.after).map(c => `${c.what}: ${num(c.before)} → ${num(c.after)}`).join('; ') || 'Counts unchanged'}</td></tr>{/each}</tbody></table>
  {:else}<p class="mut none">Files you load here are listed, and the last one can be undone.</p>{/if}</section>
{/if}

<style>
  .pickrow{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}.file{position:relative;cursor:pointer}.file input{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer;padding:0}.file::before{content:none}.file:focus-within{outline:2px solid var(--acc);outline-offset:2px}.off{opacity:.5}
  .nm{font-size:17px;overflow-wrap:anywhere}p{max-width:80ch;margin:10px 0 0}ul{padding-left:18px;margin:8px 0 0}.say{font-weight:600}
  fieldset{border:0;padding:0;margin:14px 0 0;display:flex;flex-wrap:wrap;gap:10px}legend{padding:0 0 6px;font-weight:600}
  fieldset label{flex:1 1 260px;display:flex;gap:10px;padding:10px 12px;border:1px solid var(--edge);border-radius:4px}fieldset label:has(:checked){border-color:var(--acc);background:var(--soft)}fieldset span span,fieldset b{display:block}
  .counts{margin-top:14px}.counts th:first-child{width:46%}.delta{font-weight:600;color:var(--mut)}.up{color:var(--good-ink)}.less{color:var(--bad-ink)}
  .notes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:12px;margin-top:14px}.notes:empty{display:none}
  .note{background:var(--bg);border-radius:4px;padding:11px 14px;overflow-wrap:anywhere}.note>b{display:block}.note.hot{background:var(--hot-bg);color:#5E2C0A}.note.bad{background:var(--bad-bg);color:#6B2412;font-weight:600}.note ul{margin:3px 0 0}
  .tabs{display:flex;flex-wrap:wrap;gap:0 22px;margin-top:16px;border-bottom:1px solid var(--line)}.tabs button{padding:9px 0;font-weight:600}.tabs span{font-weight:400}.tabs button:hover{color:var(--acc)}.tabs [aria-pressed=true]{color:#134A9C;box-shadow:inset 0 -3px var(--acc)}
  .rows{max-height:320px;overflow:hidden auto;margin:8px 0}.end{margin-top:14px}
  .list{padding:0;overflow:clip}.head{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:11px 14px}.head h3{margin:0}.none{margin:0;padding:0 14px 14px}
  .past{border-top:1px solid var(--line)}.past small{display:block}.past th:nth-child(1){width:28%}.past th:nth-child(2),.past th:nth-child(3){width:19%}.gone td{color:var(--mut)}td{overflow-wrap:anywhere}
  @media (max-width:640px){.past tr>:nth-child(3){display:none}.past th:nth-child(1){width:38%}.past th:nth-child(2){width:24%}}
</style>
