<script>
  import { api } from '../lib/api.js'
  import { app, toast } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  import Facet from '../parts/Facet.svelte'
  import Skeleton from '../parts/Skeleton.svelte'
  import ListingCard from '../parts/ListingCard.svelte'

  const H = 52
  // the file's columns, in the file's order
  const COLS = [['sno', 'S.No.', 'r'], ['name', 'Company'], ['listed_on', 'Listing year'], ['location', 'Location'], ['state', 'State'],
    ['sector', 'Sector'], ['subsector', 'Sub sector'], ['industry', 'Apollo sector'], ['size', 'IPO size (Cr)', 'r'], ['pe', 'P/E ratio', 'r'],
    ['exchange', 'Exchange'], ['banker', 'Merchant banker']]
  const FACETS = [['year', 'Listing year'], ['industry', 'Apollo sector'], ['location', 'Location'], ['state', 'State'], ['sector', 'Sector'],
    ['subsector', 'Sub sector'], ['exchange', 'Exchange'], ['banker', 'Merchant banker']]
  const blank = () => ({ q: '', board: '', size0: '', size1: '', pe0: '', pe1: '', sel: Object.fromEntries(FACETS.map(f => [f[0], []])) })

  let rows = $state.raw([]), loaded = $state(false), f = $state(blank()), sort = $state(['listed_on', true])
  let top = $state(0), height = $state(600), body = $state()
  $effect(() => { app.rev; api('/listings').then(r => { rows = r.map(x => ({ ...x, year: x.listed_on?.slice(0, 4) ?? null, exchange: x.exchange?.trim() ?? null })); loaded = true }).catch(e => toast(e.message)) })

  const lim = v => v.trim() === '' || isNaN(+v) ? null : +v
  const inRange = (v, lo, hi) => (lo === null && hi === null) || (v !== null && (lo === null || v >= lo) && (hi === null || v <= hi))
  // which of the choice filters a row fails: none, one (its name) or several
  function failed(r) {
    let one = null
    for (const [k] of FACETS) if (f.sel[k].length && !f.sel[k].includes(r[k])) { if (one) return false; one = k }
    return one
  }
  let found = $derived.by(() => {
    const t = f.q.trim().toLowerCase(), s0 = lim(f.size0), s1 = lim(f.size1), p0 = lim(f.pe0), p1 = lim(f.pe1)
    const out = [], maps = Object.fromEntries(FACETS.map(([k]) => [k, new Map()]))
    for (const r of rows) {
      if ((f.board && r.board !== f.board) || (t && !r.name.toLowerCase().includes(t)) || !inRange(r.size, s0, s1) || !inRange(r.pe, p0, p1)) continue
      const miss = failed(r)
      if (miss === false) continue
      // each filter counts the rows that pass all the others
      for (const [k] of FACETS) if (r[k] !== null && (miss === null || miss === k)) maps[k].set(r[k], (maps[k].get(r[k]) || 0) + 1)
      if (miss === null) out.push(r)
    }
    const [k, desc] = sort, s = desc ? -1 : 1
    out.sort((a, b) => a[k] === null ? (b[k] === null ? 0 : 1) : b[k] === null ? -1 : a[k] < b[k] ? -s : a[k] > b[k] ? s : 0)
    return { rows: out, maps }
  })
  let facets = $derived(FACETS.map(([k, label]) => {
    const values = [...new Set([...found.maps[k].keys(), ...f.sel[k]])]
    return { k, label, values, counts: values.map(v => found.maps[k].get(v) || 0) }
  }))
  let total = $derived(found.rows.reduce((a, r) => a + (r.size || 0), 0))
  let median = $derived.by(() => {
    const v = found.rows.map(r => r.pe).filter(x => x !== null && x > 0).sort((a, b) => a - b), n = v.length
    return n ? (n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2) : null
  })
  let first = $derived(Math.max(0, Math.floor(top / H) - 5))
  let visible = $derived(found.rows.slice(first, first + Math.ceil(height / H) + 10))
  let active = $derived(f.q || f.board || f.size0 || f.size1 || f.pe0 || f.pe1 || FACETS.some(([k]) => f.sel[k].length))
  // start from the top whenever the filters or the order change
  $effect(() => { JSON.stringify([f, sort]); if (body) { body.scrollTop = 0; top = 0 } })

  const id = r => r.board + r.sno
  let card = $derived(rows.find(r => id(r) === app.cards.at(-1)))
  const openCard = r => app.cards = [id(r)]

  const flip = (k, v) => f.sel[k] = f.sel[k].includes(v) ? f.sel[k].filter(x => x !== v) : [...f.sel[k], v]
  function board(b) { f.board = b; if (b === 'Mainboard') f.sel.exchange = [] }   // only SME rows name an exchange
  const by = k => sort = [k, sort[0] === k ? !sort[1] : ['listed_on', 'size', 'pe'].includes(k)]
  const month = new Intl.DateTimeFormat('en-IN', { month: 'short', year: 'numeric', timeZone: 'UTC' })
  const show = (r, k) => r[k] === null || r[k] === '' ? 'n/a' : k === 'listed_on' ? month.format(new Date(r[k])) : k === 'size' || k === 'pe' ? r[k].toLocaleString('en-IN') : r[k]
</script>

<div class="layout">
  <aside aria-label="Listed IPO filters">
    <div class="pad2"><input type="search" placeholder="Find a company" bind:value={f.q}>
      {#if active}<button class="link" onclick={() => f = blank()}>Clear all</button>{/if}</div>
    {#each facets as x (x.k)}
      {#if x.k !== 'exchange' || f.board !== 'Mainboard'}
        <Facet label={x.label} values={x.values} counts={x.counts} selected={f.sel[x.k]} ontoggle={v => flip(x.k, v)} open={x.k === 'year'} newest={x.k === 'year'} />
      {/if}
    {/each}
    {#each [['IPO size (Cr)', 'size0', 'size1'], ['P/E ratio', 'pe0', 'pe1']] as [label, a, b]}
      <div class="range"><span>{label}</span>
        <input inputmode="decimal" placeholder="From" aria-label="{label} from" bind:value={f[a]}>
        <input inputmode="decimal" placeholder="To" aria-label="{label} to" bind:value={f[b]}></div>
    {/each}
  </aside>

  <div class="main">
    <div class="bar">
      <div class="seg" role="group" aria-label="Board">{#each [['', 'All'], ['SME', 'SME'], ['Mainboard', 'Mainboard']] as [v, l]}<button aria-pressed={f.board === v} onclick={() => board(v)}>{l}</button>{/each}</div>
      <span><b class="count">{num(found.rows.length)}</b> listings</span>
      <span><b>₹{total.toLocaleString('en-IN', { maximumFractionDigits: 0 })} Cr</b> total issue size</span>
      <span title="Listings with a P/E of zero or below are left out"><b>{median === null ? 'n/a' : median.toLocaleString('en-IN', { maximumFractionDigits: 1 })}</b> median P/E</span>
    </div>
    {#if !loaded}<Skeleton tiles={0} rows={10} />
    {:else if !rows.length}<p class="card pad">No listings loaded yet. Load the IPO file and they appear here.</p>
    {:else}
    <div class="table">
      <div class="tr head">{#each COLS as [k, l, c]}<button class="c-{k} {c || ''}" onclick={() => by(k)}>{l}{sort[0] === k ? (sort[1] ? ' ↓' : ' ↑') : ''}</button>{/each}</div>
      <div class="body" bind:this={body} bind:clientHeight={height} onscroll={e => top = e.currentTarget.scrollTop}>
        <div style="height:{found.rows.length * H}px;position:relative">
          {#each visible as r, i (r.board + r.sno)}
            <!-- the name is the keyboard way in; a click anywhere on the row does the same -->
            <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
            <div class="tr line" style="top:{(first + i) * H}px;height:{H}px" onclick={() => openCard(r)}>
              {#each COLS as [k, , c]}
                <div class="c-{k} {c || ''}">
                  {#if k === 'name'}
                    <span><button class="link" title={r.name}>{r.name}</button>
                      {#if !f.board}<small class="mut">{r.board}</small>{/if}</span>
                  {:else}<span class="two" class:none={show(r, k) === 'n/a'} title={String(show(r, k))}>{show(r, k)}</span>{/if}
                </div>
              {/each}
            </div>
          {:else}<p class="mut pad">Nothing matches.</p>{/each}
        </div>
      </div>
    </div>
    {/if}
  </div>
</div>

{#if card}{#key id(card)}<ListingCard r={card} {rows} />{/key}{/if}

<style>
  .layout{display:grid;grid-template-columns:240px minmax(0,1fr);flex:1;min-height:0;margin-top:10px}
  aside{overflow:hidden auto;background:var(--panel);padding:10px 16px 24px var(--page)}
  .pad2{padding:6px 20px 6px var(--page);display:flex;flex-direction:column;gap:6px;align-items:flex-start}.pad2 input{width:100%}
  .range{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px;padding:8px 20px 8px var(--page)}
  .range span{grid-column:1/-1;font-weight:550}.range input{width:100%;min-width:0}
  .main{display:flex;flex-direction:column;min-width:0;min-height:0;padding:0 var(--page) 0 24px;gap:10px}
  .bar{display:flex;flex-wrap:wrap;gap:8px 24px;align-items:center}.count{font-size:25px;font-weight:680}
  .table{display:flex;flex-direction:column;flex:1;min-height:0;overflow:hidden}
  .tr{display:grid;grid-template-columns:40px minmax(0,1.8fr) 96px minmax(0,1fr) repeat(3,minmax(76px,.9fr)) minmax(104px,1fr) 100px 68px 72px minmax(128px,1.4fr);gap:12px;align-items:center}
  .tr>*{min-width:0;text-align:left}.tr>.r{text-align:right}
  .head{color:var(--mut);border-bottom:2px solid var(--strong);font-weight:600;padding-top:8px;padding-bottom:8px;scrollbar-gutter:stable;overflow:hidden}
  .head button{font-weight:600;overflow:hidden;line-height:1.3}
  .body{flex:1;min-height:0;overflow:hidden auto;scrollbar-gutter:stable}
  .line{position:absolute;left:0;right:0;border-bottom:1px solid var(--line)}
  .line:hover{background:var(--head);cursor:pointer}.none{color:oklch(62% .02 var(--h))}
  .two{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2;overflow:hidden;line-height:1.35;overflow-wrap:anywhere}
  .c-name>span{display:block;line-height:1.35}
  .c-name .link{color:var(--ink);display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;text-align:left}
  .c-name small{display:block}
  /* narrower screens drop the mostly blank columns first */
  @media (max-width:1560px){.c-state,.c-sector,.c-subsector{display:none}.tr{grid-template-columns:40px minmax(0,1.8fr) 96px minmax(0,1fr) minmax(104px,1fr) 100px 68px 72px minmax(128px,1.4fr)}}
  @media (max-width:1180px){.c-sno,.c-exchange,.c-banker{display:none}.tr{grid-template-columns:minmax(0,1.8fr) 96px minmax(0,1fr) minmax(104px,1fr) 100px 68px}}
  @media (max-width:800px){.layout{grid-template-columns:minmax(0,1fr);grid-template-rows:30svh minmax(0,1fr)}.main{padding-left:var(--page);padding-top:12px}}
  @media (max-width:600px){.c-location,.c-industry,.c-listed_on{display:none}.tr{grid-template-columns:minmax(0,1fr) 100px 68px}}
</style>
