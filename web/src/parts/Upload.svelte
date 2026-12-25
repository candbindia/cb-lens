<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { sync } from '../lib/store.js'
  import { app, toast } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  let { onloaded } = $props()

  let found = $state.raw(null), working = $state(''), error = $state(''), past = $state.raw([]), input = $state()
  const history = () => api('/admin/uploads').then(r => past = r).catch(e => toast(e.message))
  onMount(history)
  const reset = () => { found = null; if (input) input.value = '' }
  // a smaller number after loading usually means a half-filled file
  let shrinks = $derived(found?.counts.filter(c => c.after < c.before && !c.what.startsWith('Differences')) ?? [])

  async function choose(file) {
    if (!file) return
    found = null; error = ''; working = `Checking ${file.name}. Nothing is saved yet. A large file can take a minute.`
    try { found = await api('/admin/upload?name=' + encodeURIComponent(file.name), 'POST', file) } catch (e) { error = e.message; reset() }
    working = ''
  }
  async function load() {
    if (shrinks.length && !confirm('This file leaves fewer records than you have now. Load it anyway?')) return
    working = 'Loading. Keep this page open.'; error = ''
    try {
      await api('/admin/upload/' + found.token, 'POST')
      toast('File loaded'); reset()
      if (await sync()) app.rev++
      history(); onloaded?.()
    } catch (e) { error = e.message }
    working = ''
  }
  function cancel() { api('/admin/upload/' + found.token, 'DELETE').catch(() => {}); reset() }
  const when = at => new Date(at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
</script>

<div class="card pad">
  <h3>Upload data</h3>
  <p class="mut">Master database, funding rounds, IPO listings or the fixed CODISSIA workbook, one .xlsx file at a time. You see what will change before anything is saved.</p>
  <input type="file" accept=".xlsx" aria-label="File to upload" bind:this={input} disabled={!!working} onchange={e => choose(e.target.files[0])}>
  {#if working}<p role="status">{working}</p>{/if}
  {#if error}<p class="problem" role="alert">{error}</p>{/if}
  {#if found}
    <h4>{found.label}: {found.filename}</h4>
    <table class="plain"><thead><tr><th>What</th><th class="r">Now</th><th class="r">After loading</th></tr></thead><tbody>
      {#each found.counts as c}<tr><td>{c.what}</td><td class="r">{num(c.before)}</td><td class="r" class:less={c.after < c.before}>{num(c.after)}</td></tr>{/each}
    </tbody></table>
    <ul class="mut">{#each found.notes as n}<li>{n}</li>{/each}</ul>
    {#if found.kind === 'funding' || found.kind === 'ipo'}<p>This file replaces all the {found.kind === 'ipo' ? 'IPO listings' : 'funding data'} loaded before.</p>{/if}
    {#if shrinks.length}<p class="problem">Fewer after loading: {shrinks.map(c => c.what).join(', ')}. Check this is the full file.</p>{/if}
    <div class="row"><button class="btn primary" disabled={!!working} onclick={load}>Load</button><button class="btn" disabled={!!working} onclick={cancel}>Cancel</button></div>
  {/if}
  {#if past.length}
    <details><summary>Earlier uploads ({past.length})</summary>
      <table class="plain"><thead><tr><th>When</th><th>Who</th><th>File</th><th>What changed</th></tr></thead><tbody>
        {#each past as x (x.id)}
          <tr><td>{when(x.at)}</td><td>{x.who}</td><td>{x.filename}</td>
            <td>{x.summary.counts.filter(c => c.before !== c.after).map(c => `${c.what}: ${num(c.before)} → ${num(c.after)}`).join('; ') || 'Counts unchanged'}</td></tr>
        {/each}
      </tbody></table>
    </details>
  {/if}
</div>

<style>
  input[type=file]{max-width:100%}h4{margin:14px 0 6px}ul{padding-left:18px}
  .problem{color:var(--strong);font-weight:600}.less{font-weight:700;color:var(--strong)}
  summary{cursor:pointer;color:var(--acc);font-weight:600;margin-top:10px}td{overflow-wrap:anywhere}
</style>
