<script>
  // the filter panel on the left. The list and the charts both follow it.
  import { D } from '../lib/store.js'
  import { blankFilters } from '../lib/engine.js'
  import { app, toggle } from '../lib/state.svelte.js'
  import Facet from './Facet.svelte'
  import Panel from './Panel.svelte'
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

<Panel {on} {total} {open} {onclose} onclear={() => app.filters = blankFilters()}>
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
</Panel>
