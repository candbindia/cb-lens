<script>
  // On the company list and Insights, typing filters them. Everywhere else it suggests companies to open.
  import { D, lower } from '../lib/store.js'
  import { app, go, openProfile, rest } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  import Mono from './Mono.svelte'

  let box = $state(), text = $state(''), open = $state(false), at = $state(0)
  export function focus() { box?.focus(); box?.select() }
  let live = $derived(app.view === 'companies' || app.view === 'insights')
  let found = $derived.by(() => {
    app.rev
    const t = text.trim().toLowerCase()
    if (live || t.length < 2) return { total: 0, rows: [] }
    const start = [], inside = []; let total = 0
    for (let i = 0; i < lower.length; i++) {
      const k = lower[i].indexOf(t)
      if (k < 0) continue
      total++
      if (k === 0) { if (start.length < 7) start.push(i) } else if (inside.length < 7) inside.push(i)
    }
    return { total, rows: start.concat(inside).slice(0, 7).map(i => ({ id: D.id[i], name: D.name[i], sector: D.sectors.d[D.sectors.i[i][0]] || '', district: D.district.d[D.district.i[i]] })) }
  })
  const done = () => { open = false; text = ''; at = 0; box?.blur() }
  function pick(r) { done(); openProfile({ id: r.id }) }
  function all() { const q = text; done(); go('companies', { q }) }
  function key(e) {
    if (live) return
    const n = found.rows.length
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (n) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : n)) % (n + 1) } }
    else if (e.key === 'Enter' && found.total) { e.preventDefault(); at < n ? pick(found.rows[at]) : all() }
    else if (e.key === 'Escape' && open && text) { e.preventDefault(); done() }
  }
</script>

<div class="search" onfocusout={e => { if (!e.currentTarget.contains(e.relatedTarget)) open = false }}>
  <label><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M16.5 16.5L21 21"></path></svg>
    <input bind:this={box} type="search" aria-label="Search company name or CIN" placeholder="Search {(app.rev, num(D.n))} companies by name or CIN" title="Ctrl + K"
      bind:value={() => live ? app.filters.q : text, v => { if (live) app.filters.q = v; else { text = v; open = true; at = 0 } }} onfocus={() => open = true} onkeydown={key}><kbd>Ctrl K</kbd></label>
  {#if open && !live && text.trim().length > 1}
    <div class="list fade-in">
      {#each found.rows as r, i (r.id)}
        <button class:at={i === at} onpointerenter={() => rest(r.id)} onpointerleave={() => rest()} onclick={() => pick(r)}><Mono name={r.name} sector={r.sector} /><span><b>{r.name}</b><small class="mut">{[r.district, r.sector].filter(Boolean).join(', ')}</small></span></button>
      {:else}<p class="mut">No company matches “{text.trim()}”.</p>{/each}
      {#if found.total > found.rows.length}<button class="all" class:at={at === found.rows.length} onclick={all}>List all {num(found.total)} matches</button>{/if}
    </div>
  {/if}
</div>

<style>
  .search{position:relative;flex:1;max-width:620px;min-width:0}
  label{display:flex;align-items:center;gap:9px;border:1px solid #A9B5C1;border-radius:4px;padding:0 11px;height:38px;color:var(--mut)}
  label:focus-within{outline:2px solid var(--acc);outline-offset:1px}
  input{flex:1;border:0;padding:0;outline:0;color:var(--ink);height:100%}
  kbd{font:inherit;font-size:13px;border:1px solid #CBD4DD;border-radius:3px;padding:0 6px;background:var(--panel);white-space:nowrap}label:focus-within kbd{display:none}@media (max-width:1200px){kbd{display:none}}
  .list{position:absolute;left:0;right:0;top:calc(100% + 6px);z-index:30;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:6px}
  .list button{display:flex;gap:10px;align-items:center;width:100%;padding:7px 8px;border-radius:4px;text-align:left}
  .list button:hover,.list .at{background:var(--soft)}
  .list span{min-width:0}.list b,.list small{display:block;overflow:hidden;text-overflow:ellipsis}
  .all{font-weight:600;color:var(--acc)}p{margin:8px}
</style>
