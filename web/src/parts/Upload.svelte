<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { sync } from '../lib/store.js'
  import { app, toast, refreshMe } from '../lib/state.svelte.js'
  import { num, money } from '../lib/format.js'
  let { onloaded } = $props()

  let found = $state.raw(null), working = $state(''), error = $state(''), past = $state.raw([]), input = $state(), undone = $state.raw(null), tab = $state(0)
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

<div class="card pad">
  <h3>Upload data</h3>
  <p class="mut">Master database, funding rounds, IPO listings or the fixed CODISSIA workbook, one .xlsx file at a time. You see what will change before anything is saved.</p>
  <input type="file" accept=".xlsx" aria-label="File to upload" bind:this={input} disabled={!!working} onchange={e => choose(e.target.files[0])}>
  {#if working}<p role="status">{working}</p>{/if}
  {#if error}<p class="problem" role="alert">{error}</p>{/if}
  {#if found}
    <h3 class="file">{found.label}: {found.filename}</h3>
    {#if found.mode}
      <fieldset><legend>This file is</legend>
        {#each [['add', 'More rows for the list', 'Older rows that are not in the file stay'], ['replace', 'The whole list', 'Older rows that are not in the file are removed']] as [k, t, d]}
          <label><input type="radio" name="mode" value={k} checked={found.mode === k} disabled={!!working} onchange={() => choose_mode(k)}><span><b>{t}</b><span class="mut">{d}</span></span></label>{/each}
      </fieldset>
    {/if}
    <table class="plain"><thead><tr><th>What</th><th class="r">Now</th><th class="r">After loading</th></tr></thead><tbody>
      {#each found.counts as c}<tr><td>{c.what}</td><td class="r">{num(c.before)}</td><td class="r" class:less={c.after < c.before}>{num(c.after)}</td></tr>{/each}
    </tbody></table>
    <ul class="mut">{#each found.notes as n}<li>{n}</li>{/each}</ul>
    {#if found.seen}<p class="problem">This exact file was already loaded on {when(found.seen.at)} by {found.seen.who}.</p>{/if}
    {#if found.warnings.length}<div class="problem">Check before loading:<ul>{#each found.warnings as w}<li>{w}</li>{/each}</ul></div>{/if}
    {#if found.duplicate_count}<details><summary>Repeated rows ({num(found.duplicate_count)})</summary><ul>{#each found.duplicates as d}<li>{d}</li>{/each}</ul>
      {#if found.duplicate_count > found.duplicates.length}<p class="mut">First {found.duplicates.length} shown.</p>{/if}</details>{/if}
    {#if shrinks.length}<p class="problem">Fewer after loading: {shrinks.map(c => c.what).join(', ')}. Check this is the full file.</p>{/if}
    {#if open}
      <div class="tabs" role="group" aria-label="What this file changes">{#each found.details as d, i (d.label)}<button aria-pressed={d === open} onclick={() => tab = i}>{d.label} <span>{num(d.count)}</span></button>{/each}</div>
      {#if open.note}<p class="mut">{open.note}</p>{/if}
      <div class="rows"><table class="plain"><thead><tr>{#each open.columns as h}<th>{h}</th>{/each}</tr></thead><tbody>
        {#each open.rows as r}<tr>{#each r as v}<td>{v?.money === undefined ? v : money(v.money)}</td>{/each}</tr>{/each}</tbody></table></div>
      {#if open.rows.length < open.count || open.rows.length >= 100}<p class="mut">First {num(open.rows.length)} rows shown.</p>{/if}
    {:else if found.kind === 'master' || found.kind === 'ipo'}<p>Everything in this file is already in the app.</p>{/if}
    <div class="row"><button class="btn primary" disabled={!!working} onclick={load}>Load</button><button class="btn" disabled={!!working} onclick={cancel}>Cancel</button></div>
  {/if}
  {#if undone}
    <p role="status">Undone: {undone.filename}.
      {#if undone.kept_values} {num(undone.kept_values)} values your team changed since were left as they are.{/if}
      {#if undone.kept_row_count} Kept because your team has worked on them: {undone.kept_rows.join(', ')}{undone.kept_row_count > undone.kept_rows.length ? '…' : ''}.{/if}</p>
  {/if}
  {#if past[0]?.can_undo}<p class="row"><button class="btn danger" disabled={!!working} onclick={() => undo(past[0])}>Undo last upload</button><span class="mut">{past[0].filename}, {when(past[0].at)}</span></p>{/if}
  {#if past.length}
    <details><summary>Earlier uploads ({past.length})</summary>
      <table class="plain"><thead><tr><th>When</th><th>Who</th><th>File</th><th>What changed</th></tr></thead><tbody>
        {#each past as x (x.id)}
          <tr><td>{when(x.at)}</td><td>{x.who}</td><td>{x.filename}</td>
            <td>{#if x.undone_at}<b>Undone by {x.summary.undone_by}.</b> {/if}{x.summary.counts.filter(c => c.before !== c.after).map(c => `${c.what}: ${num(c.before)} → ${num(c.after)}`).join('; ') || 'Counts unchanged'}</td></tr>
        {/each}
      </tbody></table>
    </details>
  {/if}
</div>

<style>
  input[type=file]{max-width:100%;border:0;padding:0}.file{margin:16px 0 6px}p{max-width:80ch}ul{padding-left:18px}
  .problem{color:var(--strong);font-weight:600}.less{font-weight:700;color:var(--strong)}
  fieldset{border:0;padding:0;margin:0 0 14px;display:flex;flex-wrap:wrap;gap:10px}legend{padding:0 0 6px;font-weight:600}
  label{flex:1 1 260px;display:flex;gap:10px;padding:10px 12px;border:1px solid var(--edge);border-radius:4px}label:has(:checked){border-color:var(--acc);background:var(--soft)}label span span{display:block}
  .tabs{display:flex;flex-wrap:wrap;gap:0 22px;margin-top:16px;border-bottom:1px solid var(--line)}.tabs button{padding:9px 0;font-weight:600}.tabs span{font-weight:400}.tabs button:hover{color:var(--acc)}.tabs [aria-pressed=true]{color:#134A9C;box-shadow:inset 0 -3px var(--acc)}
  .rows{max-height:320px;overflow:hidden auto;margin:8px 0}
  summary{color:var(--acc);margin-top:12px}td{overflow-wrap:anywhere}
</style>
