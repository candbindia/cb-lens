<script>
  // One sector, one district, or charts of whatever the company list is filtered to.
  import { D, str, tags, order } from '../lib/store.js'
  import { run, blankFilters } from '../lib/engine.js'
  import { app, go, back, toggle, openProfile, openArea } from '../lib/state.svelte.js'
  import { num, money, pct } from '../lib/format.js'
  import { measure, median, top, BANDS, CAPS, yearNow } from '../lib/stats.js'
  import { STAGE, shades, shadeInk } from '../lib/look.js'
  import { stage } from '../lib/store.js'
  import { tip } from '../lib/tip.js'
  import Bars from '../parts/Bars.svelte'
  import Mono from '../parts/Mono.svelte'

  const area = $state.snapshot(app.area), sector = area?.key === 'sectors', filtered = !area
  const only = area ? { ...blankFilters(), sel: { [area.key]: [area.value] } } : null
  let rows = $derived.by(() => { app.rev; return run(only || $state.snapshot(app.filters), 'revenue', true).rows })
  let m = $derived(measure(rows))
  let subs = $derived.by(() => {
    const map = new Map()
    for (const i of rows) if (D.sectors.i[i].length === 1) for (const s of tags('subsectors', i)) { const x = map.get(s) || [0, []]; x[0]++; if (D.revenue[i] > 0) x[1].push(D.revenue[i]); map.set(s, x) }
    return [...map].map(([n, [c, r]]) => ({ n, c, med: median(r) })).sort((a, b) => b.c - a.c)
  })
  let largest = $derived(Array.from(rows.subarray(0, 8)).filter(i => D.revenue[i] > 0))
  let heat = $derived.by(() => { const r = top(m.district, 8).map(x => x[0]), c = top(m.sector, 7).map(x => x[0]), get = (d, s) => m.cross.get(d + '|' + s) || 0
    return { r, c, get, max: Math.max(1, ...r.flatMap(d => c.map(s => get(d, s)))) } })
  let known = $derived(m.profit + m.loss)
  const list = extra => { const f = only ? { sel: { [area.key]: [area.value] } } : $state.snapshot(app.filters); go('companies', { ...f, ...extra, sel: { ...f.sel, ...extra?.sel } }) }
  const pick = key => v => filtered ? toggle(key, v) : list({ sel: { [key]: [v] } })
  const band = (set, a, b) => l => { const x = set.find(y => y[0] === l), v = { [a]: x[1] ? String(x[1]) : '', [b]: x[2] === Infinity ? '' : String(x[2]) }; filtered ? Object.assign(app.filters, v) : list(v) }
  const year = v => filtered ? Object.assign(app.filters, { y0: v, y1: v }) : list({ y0: v, y1: v })
</script>

<div class="wrap">
  <div class="crumb"><button class="link" onclick={() => filtered ? back() : go('market')}>{filtered ? '‹ Back to the list' : 'Market'}</button>{#if !filtered}<span class="mut">/ {sector ? 'Sectors' : 'Districts'}</span>{/if}</div>
  <div class="top"><h1>{filtered ? 'Charts for this list' : area.value}</h1>
    <span class="strip"><span><b class="count">{num(m.n)}</b>companies</span><span><b>{num(m.active)}</b>active</span><span><b>{money(m.median)}</b>median revenue</span><span><b>{pct(m.margin)}</b>median margin</span><span><b>{num(m.fresh)}</b>new in {yearNow()}</span></span>
    <button class="btn primary" onclick={() => list()}>List these companies</button></div>
  {#if filtered}<p class="mut">Click a bar to narrow the list to it.</p>{/if}

  <div class="three">
    {#if sector}
      <section class="box"><h3>Sub-sectors</h3>
        {#if subs.length}<table class="plain"><thead><tr><th style="width:46%">Sub-sector</th><th>Companies</th><th class="r" style="width:25%">Median revenue</th></tr></thead><tbody>
          {#each subs.slice(0, 7) as s (s.n)}<tr><td><button class="link" onclick={() => list({ sel: { subsectors: [s.n] } })}>{s.n}</button></td><td><span class="cnt"><span>{num(s.c)}</span><i style="width:{s.c / subs[0].c * 60}%"></i></span></td><td class="r">{money(s.med)}</td></tr>{/each}</tbody></table>
          <p class="mut small">Counted from companies in {area.value} alone.{subs.length > 7 ? ` ${subs.length - 7} smaller ones not shown.` : ''}</p>
        {:else}<p class="mut">No sub-sectors on record.</p>{/if}</section>
    {:else}<Bars title="Top sectors" note="A company can be in more than one" data={top(m.sector, 8)} onpick={pick('sectors')} />{/if}
    {#if area?.key !== 'district'}<Bars title={filtered ? 'Top districts' : 'Where they are'} data={top(m.district, 8)} onpick={pick('district')} />{:else}<Bars title="Status at the registrar" data={top(m.status, 6)} onpick={pick('status')} />{/if}
    <section class="box"><h3>Profit or loss</h3>
      {#if known}<div class="big">{Math.round(m.profit / known * 100)}%</div><div class="mut">of {num(known)} with a figure made a profit</div>
        <div class="split"><button aria-label="In profit" style="flex:{m.profit};background:var(--good)" onclick={() => filtered ? app.filters.result = 'profit' : list({ result: 'profit' })}></button><button aria-label="At a loss" style="flex:{m.loss};background:var(--bad)" onclick={() => filtered ? app.filters.result = 'loss' : list({ result: 'loss' })}></button></div>
        <div class="ends"><span><b>{num(m.profit)}</b> in profit</span><span><b>{num(m.loss)}</b> at a loss</span></div>
      {:else}<p class="mut">No profit figures on record.</p>{/if}</section>
  </div>
  <div class="two">
    <Bars title="Revenue size" note={`${num(m.withRev)} have revenue`} data={BANDS.map((b, k) => [b[0], m.rev[k]])} columns onpick={band(BANDS, 'rev0', 'rev1')} />
    <Bars title="New companies a year" data={m.years()} columns last onpick={year} />
  </div>
  <section class="box"><div class="hd"><h3>Largest companies</h3><span class="mut">By revenue</span><button class="link" onclick={() => list()}>See all {num(m.n)}</button></div>
    {#if largest.length}<div class="rows">
      {#each largest as i (D.id[i])}{@const t = STAGE[stage(i)]}
        <button onclick={() => openProfile({ id: D.id[i] })}><Mono name={D.name[i]} sector={tags('sectors', i)[0]} /><b class="nm">{D.name[i]}</b><span class="a mut">{sector ? tags('subsectors', i)[0] || '' : tags('sectors', i)[0] || ''}</span><span class="b mut">{str('district', i)}</span><b class="r">{money(D.revenue[i])}</b><span class="r c">{pct(D.margin[i])}</span><span class="d">{#if t}<span class="tag {t[1]}">{t[0]}</span>{/if}</span></button>
      {/each}</div>{:else}<p class="mut">None of these companies has revenue on record.</p>{/if}</section>
  {#if !sector}
    <section class="box"><h3>Profit or loss by sector</h3>
      <div class="pl mut"><span></span><span class="r">Profit</span><span></span><span>Loss</span><span class="r c">In profit</span></div>
      {#each top(m.sector, 10).map(([s]) => [s, ...(m.sectorPL.get(s) || [0, 0])]).filter(x => x[1] + x[2]) as [s, p, l] (s)}
        <button class="pl" onclick={() => pick('sectors')(s)}><span>{s}</span><span class="r">{num(p)}</span><span class="bar"><i style="flex:{p};background:var(--good)"></i><i style="flex:{l};background:var(--bad)"></i></span><span>{num(l)}</span><span class="r c">{pct(p / (p + l))}</span></button>
      {:else}<p class="mut">No profit figures on record.</p>{/each}</section>
  {/if}
  {#if !area || sector}
    <section class="box"><h3>Active or not, by district</h3>
      <div class="pl mut"><span></span><span class="r">Active</span><span></span><span>Other</span><span class="r c">Active</span></div>
      {#each top(m.district, 8) as [d] (d)}{@const q = m.live.get(d)}
        <button class="pl" onclick={() => pick('district')(d)}><span>{d}</span><span class="r">{num(q[0])}</span><span class="bar"><i style="flex:{q[0]};background:var(--mid)"></i><i style="flex:{q[1]};background:#CBD4DD"></i></span><span>{num(q[1])}</span><span class="r c">{pct(q[0] / (q[0] + q[1]))}</span></button>{/each}</section>
  {/if}
  {#if filtered && heat.r.length && heat.c.length}
    <section class="box"><h3>Where sectors cluster</h3>
      <table class="heat"><thead><tr><th></th>{#each heat.c as c}<th>{c}</th>{/each}</tr></thead><tbody>
        {#each heat.r as d}<tr><th>{d}</th>{#each heat.c as c}{@const v = heat.get(d, c)}{@const k = v ? Math.min(4, Math.floor(v / heat.max * 5)) : -1}
          <td><button style="background:{k < 0 ? 'transparent' : shades[k]};color:{k < 0 ? 'var(--ink)' : shadeInk[k]}" use:tip={`${d}, ${c}: ${num(v)}`} onclick={() => { app.filters.sel.district = [d]; app.filters.sel.sectors = [c] }}>{num(v)}</button></td>{/each}</tr>{/each}</tbody></table></section>
  {/if}
  {#if filtered}<div class="two"><Bars title="Paid-up capital" data={CAPS.map((b, k) => [b[0], m.cap[k]])} columns onpick={band(CAPS, 'cap0', 'cap1')} /><Bars title="Status at the registrar" data={top(m.status, 6)} onpick={pick('status')} /></div>{/if}
  {#each m.drops as c (c.key)}{@const data = top(m.team.get(c.key), 10)}{#if data.length}<Bars title={c.label} note="Team column" {data} onpick={pick('custom.' + c.key)} />{/if}{/each}
</div>

<style>
  .wrap{padding:14px var(--page) 26px;display:grid;gap:14px}.wrap>*{min-width:0}p{margin:0}.small{font-size:13px;margin-top:8px}
  .crumb{display:flex;gap:6px;font-size:13px}
  .top{display:flex;flex-wrap:wrap;gap:8px 28px;align-items:center}.top h1{font-size:25px}.top .btn{margin-left:auto}
  .three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
  .cnt{display:grid;grid-template-columns:44px 1fr;gap:8px;align-items:center}.cnt span{text-align:right}.cnt i{height:11px;background:var(--mid);min-width:2px}
  .big{font-size:29px;font-weight:600;line-height:1.3}.split{display:flex;gap:2px;height:26px;margin:14px 0 7px}.split button{min-width:2px}.ends{display:flex;justify-content:space-between}
  .hd{display:flex;gap:12px;align-items:baseline;margin-bottom:6px}.hd h3{margin:0}.hd .link{margin-left:auto}
  .rows button{display:grid;grid-template-columns:27px minmax(0,2.2fr) minmax(0,1.5fr) minmax(0,1fr) 100px 70px 140px;gap:12px;align-items:center;width:calc(100% + 16px);margin:0 -8px;padding:7px 8px;border-radius:4px;text-align:left;border-bottom:1px solid var(--line)}
  .rows button:hover,button.pl:hover{background:var(--soft)}.rows button>*{overflow:hidden;text-overflow:ellipsis}.nm{color:var(--acc)}.r{text-align:right}
  .pl{display:grid;grid-template-columns:minmax(0,230px) 60px minmax(40px,1fr) 60px 76px;gap:10px;align-items:center;width:calc(100% + 16px);margin:0 -8px;padding:5px 8px;border-radius:4px;text-align:left}.pl>span:first-child{overflow:hidden;text-overflow:ellipsis}
  .bar{display:flex;gap:2px;height:13px}
  .heat{width:100%;table-layout:fixed;border-spacing:2px}.heat th{font-weight:500;color:var(--mut);font-size:13px;text-align:left;overflow-wrap:anywhere}.heat button{width:100%;padding:8px 2px}
  @media (max-width:1050px){.three{grid-template-columns:repeat(2,minmax(0,1fr))}.a,.b{display:none}.rows button{grid-template-columns:27px minmax(0,1fr) 96px 70px 140px}}
  @media (max-width:760px){.three,.two{grid-template-columns:minmax(0,1fr)}.top .btn{margin-left:0}.rows .c,.rows .d{display:none}.rows button{grid-template-columns:27px minmax(0,1fr) auto}.pl{grid-template-columns:minmax(0,1.2fr) 46px minmax(30px,1fr) 46px}.pl .c{display:none}.heat tr>:nth-child(n+5){display:none}}
</style>
