<script module>
  // kept while other pages are open, so coming back finds the same filters, order and place
  const FACETS = [['year', 'Listing year'], ['industry', 'Sector'], ['location', 'City'], ['banker', 'Merchant banker'], ['exchange', 'SME exchange']]
  const blank = () => ({ q: '', board: '', size0: '', size1: '', pe0: '', pe1: '', sel: Object.fromEntries(FACETS.map(f => [f[0], []])) })
  const kept = $state({ f: blank(), sort: ['listed_on', true], top: 0 })
</script>

<script>
  import { untrack } from 'svelte'
  import { page as fetchPage } from '../lib/api.js'
  import { app, toast } from '../lib/state.svelte.js'
  import { num, short } from '../lib/format.js'
  import Facet from '../parts/Facet.svelte'
  import Panel from '../parts/Panel.svelte'
  import Skeleton from '../parts/Skeleton.svelte'
  import ListingCard from '../parts/ListingCard.svelte'
  import ListedCharts from '../parts/ListedCharts.svelte'

  let f = $derived(kept.f), sort = $derived(kept.sort)
  const COLS = [['name', 'Company'], ['listed_on', 'Listed'], ['location', 'City'], ['industry', 'Sector'], ['size', 'Issue size', 'r'], ['pe', 'P/E', 'r'], ['banker', 'Merchant banker']]
  let rows = $state.raw([]), loaded = $state(false), panel = $state(false), room = $state(1000), height = $state(600), top = $state(0), page = $state(), table = $state()
  const saved = () => { try { return localStorage.getItem('cbci-ipo-charts') !== 'off' } catch { return true } }
  let charts = $state(saved())
  function flipCharts() { charts = !charts; try { localStorage.setItem('cbci-ipo-charts', charts ? 'on' : 'off') } catch {} }
  $effect(() => { app.rev; fetchPage('/listings', r => { rows = r.map(x => ({ ...x, year: x.listed_on?.slice(0, 4) ?? null, exchange: x.exchange?.trim() || null })); loaded = true }).catch(e => toast(e.message)) })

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
      // each filter, and its chart, counts the rows that pass all the others: SME first, then Mainboard
      for (const [k] of FACETS) if (r[k] !== null && (miss === null || miss === k)) { const x = maps[k].get(r[k]) || [0, 0]; x[r.board === 'SME' ? 0 : 1]++; maps[k].set(r[k], x) }
      if (miss === null) out.push(r)
    }
    const [k, desc] = sort, s = desc ? -1 : 1
    out.sort((a, b) => a[k] === null ? (b[k] === null ? 0 : 1) : b[k] === null ? -1 : a[k] < b[k] ? -s : a[k] > b[k] ? s : 0)
    return { rows: out, maps }
  })
  let facets = $derived(FACETS.map(([k, label]) => {
    const values = [...new Set([...found.maps[k].keys(), ...f.sel[k]])]
    return { k, label, values, counts: values.map(v => { const x = found.maps[k].get(v); return x ? x[0] + x[1] : 0 }) }
  }))
  let total = $derived(found.rows.reduce((a, r) => a + (r.size || 0), 0))
  let median = $derived.by(() => {
    const v = found.rows.map(r => r.pe).filter(x => x !== null && x > 0).sort((a, b) => a - b), n = v.length
    return n ? (n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2) : null
  })
  const between = (label, a, b) => f[a] || f[b] ? [{ text: `${label} ${f[a] && f[b] ? `${f[a]} to ${f[b]}` : f[a] ? `from ${f[a]}` : `up to ${f[b]}`}`, off: () => { f[a] = ''; f[b] = '' } }] : []
  let chips = $derived([...(f.board ? [{ text: f.board, off: () => f.board = '' }] : []), ...(f.q.trim() ? [{ text: `“${f.q.trim()}”`, off: () => f.q = '' }] : []),
    ...FACETS.flatMap(([k]) => f.sel[k].map(v => ({ text: v, off: () => flip(k, v) }))), ...between('₹ Cr', 'size0', 'size1'), ...between('P/E', 'pe0', 'pe1')])
  const clear = () => kept.f = blank()

  let H = $derived(room < 620 ? 62 : 46)
  // the whole page scrolls, charts first; only the rows on screen are drawn
  let start = $derived(Math.max(0, top - (table?.offsetTop ?? 0)))
  let first = $derived(Math.max(0, Math.floor(start / H) - 6))
  let visible = $derived(found.rows.slice(first, first + Math.ceil(height / H) + 14))
  // back where it was left, once there are rows to scroll through
  $effect(() => { if (loaded && page) page.scrollTop = untrack(() => kept.top) })
  // a new question while deep in the list starts at its first row
  let asked = JSON.stringify([kept.f, kept.sort])
  $effect(() => { const now = JSON.stringify([f, sort]); if (now !== asked) { asked = now; if (page && table && page.scrollTop > table.offsetTop - 13) page.scrollTop = table.offsetTop - 13 } })

  const id = r => r.board + r.sno
  let card = $derived(rows.find(r => id(r) === app.cards.at(-1)))
  const flip = (k, v) => f.sel[k] = f.sel[k].includes(v) ? f.sel[k].filter(x => x !== v) : [...f.sel[k], v]
  function board(b) { f.board = b; if (b === 'Mainboard') f.sel.exchange = [] }   // only SME rows name an exchange
  const by = k => kept.sort = [k, sort[0] === k ? !sort[1] : ['listed_on', 'size', 'pe'].includes(k)]
  const month = new Intl.DateTimeFormat('en-IN', { month: 'short', year: 'numeric', timeZone: 'UTC' })
  const n1 = v => v.toLocaleString('en-IN', { maximumFractionDigits: 1 })
  const show = (r, k) => r[k] === null || r[k] === '' ? 'n/a' : k === 'listed_on' ? month.format(new Date(r[k])) : k === 'size' ? `₹${n1(r.size)} Cr` : k === 'pe' ? n1(r.pe) : r[k]
</script>

<svelte:window onkeydown={e => { if (e.key === 'Escape' && !e.defaultPrevented && panel) panel = false }} />

<div class="layout" class:open={panel}>
  <Panel on={chips.length} total={found.rows.length} open={panel} onclear={clear} onclose={() => panel = false}>
    <div class="range first"><input class="full" type="search" placeholder="Find a listing" aria-label="Find a listing" bind:value={f.q}>
      <div class="seg full" role="group" aria-label="Board">{#each [['', 'All'], ['SME', 'SME'], ['Mainboard', 'Mainboard']] as [v, l]}<button aria-pressed={f.board === v} onclick={() => board(v)}>{l}</button>{/each}</div></div>
    {#each facets as x (x.k)}{#if x.k !== 'exchange' || f.board !== 'Mainboard'}<Facet label={x.label} values={x.values} counts={x.counts} selected={f.sel[x.k]} ontoggle={v => flip(x.k, v)} open={x.k === 'year' || f.sel[x.k].length > 0} newest={x.k === 'year'} />{/if}{/each}
    {#each [['Issue size (₹ Cr)', 'size0', 'size1'], ['P/E ratio', 'pe0', 'pe1']] as [label, a, b]}
      <div class="range"><strong>{label}</strong><input inputmode="decimal" placeholder="From" aria-label="{label} from" bind:value={f[a]}><input inputmode="decimal" placeholder="To" aria-label="{label} to" bind:value={f[b]}></div>{/each}
  </Panel>

  <section class="main" bind:this={page} bind:clientHeight={height} onscroll={() => { top = page.scrollTop; kept.top = top }}>
    <div class="tools"><h1>Listed IPOs, all India</h1>
      <span><b class="count">{num(found.rows.length)}</b> {found.rows.length === 1 ? 'listing' : 'listings'}</span>
      <span><b>{total >= 1e5 ? short(total) : `₹${num(Math.round(total))} Cr`}</b> raised</span>
      <span title="Listings with a P/E of zero or below are left out"><b>{median === null ? 'n/a' : n1(median)}</b> median P/E</span>
      <span class="grow"></span><button class="btn filt" onclick={() => panel = true}>{chips.length ? `Filters, ${chips.length} on` : 'Filters'}</button>
      {#if rows.length}<button class="btn" aria-pressed={charts} onclick={flipCharts}>{charts ? 'Hide charts' : 'Show charts'}</button>{/if}</div>
    {#if chips.length}<div class="chips">{#each chips as c (c.text)}<button class="chip" aria-label="Remove filter {c.text}" onclick={c.off}>{c.text} ×</button>{/each}<button class="link" onclick={clear}>Clear all</button></div>{/if}
    {#if !loaded}<div class="box"><Skeleton tiles={0} rows={10} /></div>
    {:else if !rows.length}<div class="box empty"><b>No listings yet</b><p>An Admin can upload the IPO file under Admin, and the listings appear here.</p></div>
    {:else if !found.rows.length}<div class="box empty"><b>No listings match</b><p>Take off a filter, or start again.</p><button class="btn primary" onclick={clear}>Clear all</button></div>
    {:else}
      {#if charts}<ListedCharts rows={found.rows} maps={found.maps} picked={f.sel} onpick={flip} />{/if}
      <div class="table" bind:this={table} bind:clientWidth={room}>
        <div class="tr head">{#each COLS as [k, l, c]}<button class="c-{k} {c || ''}" class:sorted={sort[0] === k} onclick={() => by(k)}>{l}{sort[0] === k ? (sort[1] ? ' ↓' : ' ↑') : ''}</button>{/each}</div>
        <div class="body" style="height:{found.rows.length * H}px">
          {#each visible as r, i (id(r))}
            <!-- the name is the keyboard way in; a click anywhere on the row does the same -->
            <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
            <div class="tr line" class:on={card === r} style="top:{(first + i) * H}px;height:{H}px" onclick={() => app.cards = [id(r)]}>
              {#each COLS as [k, , c]}<div class="c-{k} {c || ''}" class:none={show(r, k) === 'n/a'} title={String(show(r, k))}>{#if k === 'name'}<button class="link">{r.name}</button><small class="mut"><i class={r.board === 'SME' ? 'sme' : 'mb'}></i>{r.board}<span class="ph">, {show(r, 'listed_on')}</span></small>{:else}{show(r, k)}{/if}</div>{/each}
            </div>{/each}
        </div>
      </div>{/if}
  </section>
</div>

{#if card}{#key id(card)}<ListingCard r={card} {rows} />{/key}{/if}

<style>
  .layout{flex:1;min-height:0;display:flex}.first{border-top:0!important}
  .main{position:relative;flex:1;min-width:0;overflow:hidden auto;display:flex;flex-direction:column;gap:14px;padding:13px var(--page) 24px;container-type:inline-size}.main>*{flex:none}
  .tools{display:flex;flex-wrap:wrap;gap:6px 24px;align-items:center}.tools b{font-size:17px}.grow{flex:1}.filt{display:none}
  .chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.chip{background:#D9E6F8;color:#134A9C;border-radius:4px;padding:4px 9px;font-weight:500;max-width:100%;overflow:hidden;text-overflow:ellipsis}.chip:hover{background:#C7DAF4}
  .empty{padding:30px 36px}.empty b{font-size:17px}.empty p{margin:4px 0 12px}
  .table{background:var(--card);border:1px solid var(--edge);border-radius:4px}
  .tr{display:grid;grid-template-columns:minmax(0,2fr) 88px minmax(0,.8fr) minmax(0,1.1fr) 118px 62px minmax(0,1.5fr);gap:14px;align-items:center;padding:0 12px}
  .tr>*{min-width:0;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tr>.r{text-align:right}
  .head{position:sticky;top:-13px;z-index:2;height:36px;background:var(--head);color:var(--mut);border-bottom:1px solid #CFD7DF;border-radius:4px 4px 0 0}.head button{font-weight:600}.head button:hover,.sorted{color:var(--ink)}
  .body{position:relative}.line{position:absolute;left:0;right:0;border-bottom:1px solid var(--line);cursor:pointer}.line:hover{background:#F5F9FF}.line.on{background:var(--soft)}.none{color:#5F6D7C}
  .c-name .link{display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;text-align:left}.c-name small{display:block;line-height:1.3}
  small i{display:inline-block;width:9px;height:9px;margin-right:6px}.sme{background:var(--hot)}.mb{background:var(--strong)}.ph{display:none}
  .tr button:focus-visible{outline-offset:-2px}
  @container (max-width:900px){.c-banker{display:none}.tr{grid-template-columns:minmax(0,2fr) 88px minmax(0,.9fr) minmax(0,1.1fr) 118px 62px}}
  @container (max-width:700px){.c-location{display:none}.tr{grid-template-columns:minmax(0,2fr) 88px minmax(0,1.1fr) 118px 62px}}
  @container (max-width:600px){.c-listed_on,.c-industry{display:none}.ph{display:inline}.tr{grid-template-columns:minmax(0,1fr) 104px 48px;gap:10px}h1{width:100%}.grow{display:none}}
  @media (max-width:800px){.filt{display:block}.layout.open .main{display:none}}
</style>
