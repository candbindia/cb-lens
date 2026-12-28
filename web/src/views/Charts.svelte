<script>
  // charts of whatever the filters leave. A click on a mark sets the matching filter on the left.
  import { D } from '../lib/store.js'
  import { app, toggle } from '../lib/state.svelte.js'
  import { num, pct } from '../lib/format.js'
  import { measure, top, BANDS, CAPS, yearNow } from '../lib/stats.js'
  import { shades, shadeInk } from '../lib/look.js'
  import { tip } from '../lib/tip.js'
  import Bars from '../parts/Bars.svelte'
  let { rows } = $props()
  const FROM = 1975, now = yearNow()
  let m = $derived.by(() => { app.rev; return measure(rows) })
  let years = $derived(Array.from({ length: now - FROM + 1 }, (_, k) => [FROM + k, m.year.get(FROM + k) || 0]))
  let early = $derived([...m.year].reduce((a, [y, n]) => a + (y < FROM ? n : 0), 0))
  let peak = $derived(years.reduce((a, x) => x[1] > a[1] ? x : a))
  let districts = $derived(top(m.district, 10)), sectors = $derived(top(m.sector, 10))
  let small = $derived(districts.slice(0, 6).map(([d]) => ({ d, data: Array.from({ length: 10 }, (_, k) => [now - 9 + k, m.trend.get(d + '|' + (now - 9 + k)) || 0]) })))
  let smallMax = $derived(Math.max(1, ...small.flatMap(s => s.data.map(x => x[1]))))
  let heat = $derived.by(() => { const r = districts.slice(0, 8).map(x => x[0]), c = sectors.slice(0, 7).map(x => x[0]), get = (d, s) => m.cross.get(d + '|' + s) || 0; return { r, c, get, max: Math.max(1, ...r.flatMap(d => c.map(s => get(d, s)))) } })
  let pl = $derived(sectors.map(([s]) => [s, ...(m.sectorPL.get(s) || [0, 0])]).filter(x => x[1] + x[2]))

  const pick = key => v => toggle(key, v)
  const band = (list, a, b) => label => { const x = list.find(y => y[0] === label); app.filters[a] = x[1] ? String(x[1]) : ''; app.filters[b] = x[2] === Infinity ? '' : String(x[2]) }
  const year = y => { const one = app.filters.y0 === String(y) && app.filters.y1 === String(y); app.filters.y0 = app.filters.y1 = one ? '' : String(y) }
  // the yearly chart is one tab stop; arrow keys move between years
  let at = $state(null), spot = $state(null), plot = $state()
  let read = $derived(at === null ? peak : years[at])
  function move(e, i) {
    const to = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: years.length - 1 }[e.key]
    if (to === undefined || !years[to]) return
    e.preventDefault(); spot = to; plot.children[to].focus()
  }
</script>

{#if rows.length}
<div class="charts">
  <div class="all three">
    {#if districts.length > 1}<Bars title="Top districts" note="Chennai data may be incomplete" data={districts} onpick={pick('district')} />{/if}
    <Bars title="Top sectors" data={sectors} onpick={pick('sectors')} />
    <Bars title="Status at the registrar" data={top(m.status, 6)} onpick={pick('status')} />
  </div>

  <section class="box all"><div class="hd"><h3>New companies by incorporation year</h3><span class="mut"><b>{read[0]}</b>: {num(read[1])}{at === null ? ', the most in any year' : read[0] === now ? ' so far' : ''}</span></div>
    <div class="plot" bind:this={plot} role="group" aria-label="Choose a year" onpointerleave={() => at = null}>
      {#each years as [y, n], i (y)}<button class:on={app.filters.y0 === String(y) && app.filters.y1 === String(y)} tabindex={i === (spot ?? years.length - 1) ? 0 : -1} aria-label="{y}: {num(n)} companies"
        onpointerenter={() => at = i} onfocus={() => at = i} onblur={() => at = null} onkeydown={e => move(e, i)} onclick={() => year(y)}><i style="height:{n / Math.max(1, peak[1]) * 100}%"></i></button>{/each}
    </div>
    <div class="axis mut">{#each years as [y] (y)}<span>{#if y % 10 === 0 || y === FROM}<em>{y}</em>{/if}</span>{/each}</div>
    <p class="mut">Click a year to filter to it. {early ? `${num(early)} from before ${FROM} are not drawn.` : ''}</p></section>

  <Bars title="Revenue size" note="{num(m.withRev)} have revenue" data={BANDS.map((b, k) => [b[0], m.rev[k]])} columns onpick={band(BANDS, 'rev0', 'rev1')} />
  <Bars title="Paid-up capital" note="Companies with a figure" data={CAPS.map((b, k) => [b[0], m.cap[k]])} columns onpick={band(CAPS, 'cap0', 'cap1')} />

  {#if small.length > 1}<section class="box all"><div class="hd"><h3>New companies a year, by district</h3><span class="mut">Last 10 years, one shared scale</span></div>
    <div class="small">{#each small as s (s.d)}{@const best = s.data.reduce((a, x) => x[1] > a[1] ? x : a)}
      <button onclick={() => toggle('district', s.d)} use:tip={s.data.map(x => `${x[0]}: ${num(x[1])}`).join(', ')} aria-label="{s.d}: most in {best[0]}, {best[1]}"><b>{s.d}</b><span class="mut">Most: {num(best[1])} in {best[0]}</span>
        <span class="spark">{#each s.data as [y, v] (y)}<i style="height:{v / smallMax * 100}%"></i>{/each}</span><span class="ends mut"><span>{now - 9}</span><span>{now}</span></span></button>{/each}</div></section>{/if}

  {#if heat.r.length > 1 && heat.c.length}<section class="box all"><div class="hd"><h3>Where sectors cluster</h3><span class="mut">Darker is more companies. Click a square to filter to both.</span></div>
    <table class="heat"><thead><tr><th></th>{#each heat.c as c}<th>{c}</th>{/each}</tr></thead><tbody>
      {#each heat.r as d}<tr><th>{d}</th>{#each heat.c as c}{@const v = heat.get(d, c)}{@const k = v ? Math.min(4, Math.floor(v / heat.max * 5)) : -1}
        <td><button style="background:{k < 0 ? 'transparent' : shades[k]};color:{k < 0 ? 'var(--ink)' : shadeInk[k]}" use:tip={`${d}, ${c}: ${num(v)}`} onclick={() => { app.filters.sel.district = [d]; app.filters.sel.sectors = [c] }}>{num(v)}</button></td>{/each}</tr>{/each}</tbody></table></section>{/if}

  <section class="box" class:all={districts.length < 2}><h3>Profit or loss by sector</h3>
    <div class="pl mut"><span></span><span class="r">Profit</span><span></span><span>Loss</span><span class="r c">In profit</span></div>
    {#each pl as [s, p, l] (s)}<button class="pl" onclick={() => toggle('sectors', s)}><span title={s}>{s}</span><span class="r">{num(p)}</span><span class="bar"><i style="flex:{p};background:var(--good)"></i><i style="flex:{l};background:var(--bad)"></i></span><span>{num(l)}</span><span class="r c">{pct(p / (p + l))}</span></button>
    {:else}<p class="mut">No profit figures on record.</p>{/each}</section>
  {#if districts.length > 1}<section class="box"><h3>Active or not, by district</h3>
    <div class="pl mut"><span></span><span class="r">Active</span><span></span><span>Other</span><span class="r c">Active</span></div>
    {#each districts as [d] (d)}{@const q = m.live.get(d)}<button class="pl" onclick={() => toggle('district', d)}><span>{d}</span><span class="r">{num(q[0])}</span><span class="bar"><i style="flex:{q[0]};background:var(--mid)"></i><i style="flex:{q[1]};background:#CBD4DD"></i></span><span>{num(q[1])}</span><span class="r c">{pct(q[0] / (q[0] + q[1]))}</span></button>{/each}</section>{/if}

  <div class="all tail">
  {#each m.drops as c (c.key)}{@const data = top(m.team.get(c.key), 10)}{#if data.length}<Bars title={c.label} note="Team column, blanks left out" {data} onpick={pick('custom.' + c.key)} />{/if}{/each}</div>
</div>
{/if}

<style>
  .charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;align-items:stretch}.charts>:global(*){min-width:0}.all{grid-column:1/-1}
  .hd{display:flex;flex-wrap:wrap;gap:2px 14px;align-items:baseline;margin-bottom:8px}.hd h3{margin:0}p{margin:4px 0 0}
  .plot{display:flex;height:150px}.plot button{flex:1;min-width:0;height:100%;display:flex;align-items:flex-end;padding:0 1px}.plot i{display:block;width:100%;min-height:1px;background:var(--mid)}
  .plot button:hover i,.plot button:focus-visible i{background:var(--strong)}.plot .on i{background:var(--hot)}
  .axis{display:flex;border-top:1px solid var(--edge);height:23px}.axis span{flex:1;min-width:0;position:relative}.axis em{position:absolute;left:1px;top:3px;font-style:normal;font-size:13px}
  .small{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px 16px}.small button{display:flex;flex-direction:column;text-align:left;padding:8px;margin:-4px;border-radius:4px;min-width:0}.small button:hover{background:var(--soft)}
  .spark{display:flex;align-items:flex-end;gap:2px;height:58px;margin-top:6px}.spark i{flex:1;background:var(--mid);min-height:1px}.ends{display:flex;justify-content:space-between;font-size:13px}
  .heat{border-collapse:separate;border-spacing:2px;width:100%;table-layout:fixed}.heat th{font-weight:600;font-size:13px;text-align:left;vertical-align:bottom;padding:3px 4px 3px 0;overflow-wrap:break-word;color:var(--mut)}.heat tbody th{vertical-align:middle}.heat td{padding:0}.three{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));gap:14px}.three>:global(*){min-width:0}.tail:empty{display:none}.tail{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:14px}.heat button{width:100%;padding:7px 2px;text-align:center;font-weight:500}
  .pl{display:grid;grid-template-columns:minmax(0,1.3fr) 52px minmax(30px,1fr) 52px 62px;gap:8px;width:calc(100% + 16px);margin:0 -8px;padding:4px 8px;border-radius:4px;align-items:center;text-align:left}button.pl:hover{background:var(--soft)}
  .pl>span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.r{text-align:right}.bar{display:flex;gap:2px;height:12px}
  @container (max-width:820px){.charts{grid-template-columns:minmax(0,1fr)}.small{grid-template-columns:repeat(3,minmax(0,1fr))}}
  @container (max-width:560px){.axis span:first-child em{display:none}.small{grid-template-columns:repeat(2,minmax(0,1fr))}.heat tr>:nth-child(n+5){display:none}.pl .c{display:none}.pl{grid-template-columns:minmax(0,1.3fr) 46px minmax(30px,.8fr) 46px}}
</style>
