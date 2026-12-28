<script>
  // the filter panel on the left. The list and the charts both follow it.
  import { D } from '../lib/store.js'
  import { blankFilters } from '../lib/engine.js'
  import { app, toggle } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  import Facet from './Facet.svelte'
  let { facets, total, on, open = false, onclose } = $props()
  let facet = $derived(Object.fromEntries(facets.map(x => [x.key, x])))
  let mine = $derived(facets.filter(x => x.key.startsWith('custom.')))
  let ranged = $derived.by(() => { app.rev; return D.columns.filter(c => ['text', 'number', 'date'].includes(c.type)) })
  const f = $derived(app.filters)
  // starts open when a filter inside it is already on, so nothing narrows the list from a closed group
  const more = ['subsectors', 'entity_type', 'city'].some(k => app.filters.sel[k]?.length) || !!(app.filters.y0 || app.filters.y1 || app.filters.pin)
  const setRange = (key, part, v) => app.filters.range[key] = { ...app.filters.range[key], [part]: v }
</script>

{#snippet pick(key, open = false)}
  {#if facet[key]}<Facet label={facet[key].label} values={facet[key].values} counts={facet[key].counts} selected={f.sel[key] || []} {open} ontoggle={v => toggle(key, v)} />{/if}
{/snippet}
{#snippet between(label, a, b, blank)}
  <div class="range"><strong>{label}</strong>
    <input inputmode="decimal" placeholder="From" aria-label="{label} from" bind:value={app.filters[a]}>
    <input inputmode="decimal" placeholder="To" aria-label="{label} to" bind:value={app.filters[b]}>
    {#if blank}<label class="blank"><input type="checkbox" aria-label="{label} blank" bind:checked={app.filters[blank]}> {f[a] || f[b] ? 'Include blanks' : 'Only blanks'}</label>{/if}
  </div>
{/snippet}

<aside class:open aria-label="Filters">
  <div class="top"><h2>Filters</h2>{#if on}<button class="link" onclick={() => app.filters = blankFilters()}>Clear all filters</button>{/if}<button class="btn primary done" onclick={onclose}>Show {num(total)}</button></div>
  <div class="groups">
    <h3>Company</h3>
    {@render pick('district', true)}{@render pick('sectors', app.filters.sel.sectors?.length > 0)}{@render pick('status', app.filters.sel.status?.length > 0)}
    <details open={more}><summary>More company filters</summary>
      {@render pick('subsectors')}{@render pick('entity_type')}{@render pick('city')}
      {@render between('Incorporation year', 'y0', 'y1')}
      <div class="range"><strong>PIN code</strong><input class="full" inputmode="numeric" placeholder="Starts with" aria-label="PIN code" bind:value={app.filters.pin}></div>
    </details>
    <h3>Money</h3>
    {@render between('Revenue (₹ Cr)', 'rev0', 'rev1', 'revBlank')}
    {@render between('Equity raised (₹ Cr)', 'eq0', 'eq1', 'eqBlank')}
    {@render between('Paid-up capital (₹ Cr)', 'cap0', 'cap1')}
    <div class="range"><strong>Profit or loss</strong><div class="seg full">{#each [['', 'Any'], ['profit', 'Profit'], ['loss', 'Loss']] as [v, l]}<button aria-pressed={f.result === v} onclick={() => app.filters.result = v}>{l}</button>{/each}</div></div>
    <h3>IPO</h3>
    {@render pick('ipo')}{@render pick('screen')}
    {#if mine.length || ranged.length}<h3>Team columns</h3>{/if}
    {#each mine as x (x.key)}{@render pick(x.key)}{/each}
    {#each ranged as c (c.key)}
      <div class="range"><strong>{c.label}</strong>
        {#if c.type === 'text'}<input class="full" placeholder="Contains" aria-label={c.label} value={f.range[c.key]?.text || ''} oninput={e => setRange(c.key, 'text', e.target.value)}>
        {:else}{#each ['from', 'to'] as part}<input type={c.type === 'date' ? 'date' : 'number'} placeholder={part === 'from' ? 'From' : 'To'} aria-label="{c.label} {part}" value={f.range[c.key]?.[part] || ''} oninput={e => setRange(c.key, part, e.target.value)}>{/each}{/if}</div>
    {/each}
  </div>
</aside>

<style>
  aside{width:262px;flex:none;min-height:0;display:flex;flex-direction:column;background:var(--card);border-right:1px solid var(--edge)}
  .top{display:flex;gap:10px;align-items:center;justify-content:space-between;padding:13px 16px 11px;border-bottom:1px solid var(--line)}h2{margin:0;font-size:17px}.done{display:none}
  .groups{flex:1;min-height:0;overflow:hidden auto;padding:0 16px 26px}
  h3{margin:18px 0 6px;font-size:14px;color:var(--mut)}
  details{border-top:1px solid var(--line)}summary{padding:11px 0;font-weight:600;cursor:pointer;color:var(--acc)}
  .range{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;padding:11px 0;border-top:1px solid var(--line)}
  .range strong,.full,.blank{grid-column:1/-1}.range input:not([type=checkbox]){width:100%}.blank{display:flex;gap:9px;align-items:center}.seg button{flex:1}
  @media (max-width:800px){aside{display:none;width:100%;border:0}aside.open{display:flex}.done{display:block}}
</style>
