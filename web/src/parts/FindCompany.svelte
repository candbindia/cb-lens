<script>
  // Type a name or CIN and pick the company.
  import { onMount } from 'svelte'
  import { D, lower, str } from '../lib/store.js'
  import { money } from '../lib/format.js'
  let { onpick, busy = false } = $props()
  let q = $state(''), box = $state()
  onMount(() => box.focus())
  // those starting with what is typed come first
  let hits = $derived.by(() => {
    const t = q.trim().toLowerCase(), start = [], inside = []
    if (t.length < 2) return []
    for (let i = 0; i < lower.length && start.length < 6; i++) { const k = lower[i].indexOf(t); if (k === 0) start.push(i); else if (k > 0 && inside.length < 6) inside.push(i) }
    return start.concat(inside).slice(0, 6)
  })
</script>

<div class="finder"><input type="search" placeholder="Type a company name or CIN" aria-label="Find the company" bind:this={box} bind:value={q}>
  {#each hits as i (D.id[i])}<button class="opt" disabled={busy} onclick={() => onpick(D.id[i])}><span><b>{D.name[i]}</b><small class="mut">{[str('district', i), D.cin[i]].filter(Boolean).join(', ')}</small></span><span>{D.revenue[i] === null ? '' : money(D.revenue[i])}</span></button>
  {:else}{#if q.trim().length > 1}<p class="mut">No company matches.</p>{/if}{/each}</div>

<style>
  .finder{display:grid;gap:6px}input{width:100%}p{margin:0}
  .opt{display:flex;justify-content:space-between;gap:12px;align-items:center;width:100%;text-align:left;white-space:normal;border:1px solid var(--edge);border-radius:4px;padding:8px 12px}.opt:hover:not(:disabled){border-color:var(--acc);background:var(--soft)}.opt>span{min-width:0}b,small{overflow-wrap:anywhere}small{display:block}.opt>span:last-child{flex:none}
</style>
