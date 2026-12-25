<script>
  import { D, str, tags, custom } from '../lib/store.js'
  import { run, blankFilters } from '../lib/engine.js'
  import { app, toggle, go } from '../lib/state.svelte.js'
  import { num, money, pct } from '../lib/format.js'
  import { tip } from '../lib/tip.js'
  import Bars from '../parts/Bars.svelte'

  const BANDS = [['Under ₹1 Cr', 0, 1], ['₹1–10 Cr', 1, 10], ['₹10–50 Cr', 10, 50], ['₹50–250 Cr', 50, 250], ['₹250–1,000 Cr', 250, 1000], ['Over ₹1,000 Cr', 1000, Infinity]]
  const CAPS = [['Under ₹1 L', 0, .01], ['₹1–10 L', .01, .1], ['₹10 L–1 Cr', .1, 1], ['₹1–10 Cr', 1, 10], ['₹10–25 Cr', 10, 25], ['Over ₹25 Cr', 25, Infinity]]
  const top = (map, n) => [...map].filter(x => x[0]).sort((a, b) => b[1] - a[1]).slice(0, n)
  const add = (m, k) => m.set(k, (m.get(k) || 0) + 1)

  let s = $derived.by(() => {
    app.rev
    const rows = run($state.snapshot(app.filters), 'name', false).rows
    const district = new Map(), sector = new Map(), status = new Map(), year = new Map(), cross = new Map(), pl = new Map(), team = new Map(), live = new Map(), trend = new Map()
    const rev = BANDS.map(() => 0), cap = CAPS.map(() => 0), revenues = []
    const now = new Date(), since = (now.getFullYear() - 1) * 10000 + (now.getMonth() + 1) * 100 + now.getDate()
    let active = 0, recent = 0
    const drops = D.columns.filter(c => c.type === 'dropdown' || c.type === 'yesno')
    for (const c of drops) team.set(c.key, new Map())
    for (const i of rows) {
      const d = str('district', i), st = str('status', i), secs = tags('sectors', i)
      add(district, d); add(status, st)
      if (st === 'Active') active++
      { const q = live.get(d) || [0, 0]; q[st === 'Active' ? 0 : 1]++; live.set(d, q) }
      if (D.inc[i] >= since) recent++
      if (D.inc[i]) { add(year, D.inc[i] / 10000 | 0); add(trend, d + '|' + (D.inc[i] / 10000 | 0)) }
      const r = D.revenue[i], p = D.profit[i]
      for (const x of secs) {
        add(sector, x); add(cross, d + '|' + x)
        if (r > 0 && p !== null && p !== 0) { const q = pl.get(x) || [0, 0]; q[p > 0 ? 0 : 1]++; pl.set(x, q) }
      }
      if (r > 0) { revenues.push(r); rev[BANDS.findIndex(b => r / 1e7 < b[2])]++ }
      if (D.cap[i] !== null) cap[CAPS.findIndex(b => D.cap[i] / 1e7 < b[2])]++
      for (const c of drops) { const v = custom(c.key, i); if (v) add(team.get(c.key), v) }
    }
    revenues.sort((a, b) => a - b)
    const topD = top(district, 10), topS = top(sector, 10), heatS = topS.slice(0, 7), y = now.getFullYear()
    return {
      n: rows.length, active, recent, median: revenues.length ? revenues[revenues.length >> 1] : null, withRev: revenues.length,
      topD, topS, status: top(status, 6), years: Array.from({ length: 16 }, (_, k) => [String(y - 15 + k), year.get(y - 15 + k) || 0]),
      rev: BANDS.map((b, k) => [b[0], rev[k]]), cap: CAPS.map((b, k) => [b[0], cap[k]]),
      heat: { rows: topD.slice(0, 8).map(x => x[0]), cols: heatS.map(x => x[0]), get: (d, x) => cross.get(d + '|' + x) || 0,
        max: Math.max(1, ...topD.slice(0, 8).flatMap(d => heatS.map(x => cross.get(d[0] + '|' + x[0]) || 0))) },
      pl: topS.map(([x]) => [x, ...(pl.get(x) || [0, 0])]).filter(x => x[1] + x[2]),
      live: topD.map(([d]) => [d, ...live.get(d)]),
      multiples: topD.slice(0, 6).map(([d]) => ({ d, data: Array.from({ length: 10 }, (_, k) => [y - 9 + k, trend.get(d + '|' + (y - 9 + k)) || 0]) })),
      team: drops.map(c => ({ c, data: top(team.get(c.key), 10) })).filter(t => t.data.length)
    }
  })
  const pick = key => v => toggle(key, v)
  const band = (list, a, b) => label => { const x = list.find(y => y[0] === label); app.filters[a] = x[1] ? String(x[1]) : ''; app.filters[b] = x[2] === Infinity ? '' : String(x[2]) }
  const year = v => { app.filters.y0 = v; app.filters.y1 = v }
  let filtered = $derived(JSON.stringify(app.filters) !== JSON.stringify(blankFilters()))
</script>

<div class="wrap">
  <div class="row"><h2>Insights</h2><span class="mut">Charts follow your filters. Click a bar to narrow them.</span><span class="grow"></span>
    {#if filtered}<button class="btn" onclick={() => app.filters = blankFilters()}>Clear filters</button>{/if}
    <button class="btn primary" onclick={() => go('companies')}>See these companies</button></div>
  <div class="card strip">
    <div><b>{num(s.n)}</b>companies</div><div><b>{s.n ? pct(s.active / s.n) : 'n/a'}</b>active</div>
    <div><b>{num(s.recent)}</b>incorporated in the last 12 months</div><div><b>{money(s.median)}</b>median revenue ({num(s.withRev)} companies)</div>
  </div>
  <div class="grid">
    <Bars title="Top districts" note="Chennai data may be incomplete." data={s.topD} onpick={pick('district')} />
    <Bars title="Top sectors" note="A company can be in more than one sector." data={s.topS} onpick={pick('sectors')} />
    <Bars title="Status at the registrar" note="The six most common." data={s.status} onpick={pick('status')} />
    <div class="span"><Bars title="New companies per year" note="Companies in this database, by incorporation year. This year is not over." data={s.years} columns onpick={year} /></div>
    {#if s.multiples.length}
      {@const peak = Math.max(1, ...s.multiples.flatMap(m => m.data.map(x => x[1])))}
      <div class="card pad wide">
        <h3>New companies per year, by district</h3>
        <p class="mut scale">Last 10 years, on one shared scale. This year is not over, and Chennai data may be incomplete.</p>
        <div class="multiples">
          {#each s.multiples as m (m.d)}
            {@const best = m.data.reduce((a, x) => x[1] > a[1] ? x : a)}
            <button class="small" onclick={() => toggle('district', m.d)} use:tip={m.data.map(x => `${x[0]}: ${num(x[1])}`).join(' · ')} aria-label="{m.d}: most in {best[0]}, {best[1]}">
              <b>{m.d}</b><span class="mut">peak {num(best[1])} in {best[0]}</span>
              <span class="spark">{#each m.data as [yr, v] (yr)}<i style="height:{v / peak * 100}%"></i>{/each}</span>
              <span class="ends mut"><span>{m.data[0][0]}</span><span>{m.data[m.data.length - 1][0]}</span></span>
            </button>
          {/each}
        </div>
      </div>
    {/if}
    <Bars title="Revenue size" half note={`${num(s.withRev)} of ${num(s.n)} companies have revenue above zero.`} data={s.rev} columns onpick={band(BANDS, 'rev0', 'rev1')} />
    <Bars half title="Paid-up capital" note="Companies with a figure on record." data={s.cap} columns onpick={band(CAPS, 'cap0', 'cap1')} />
    <div class="card pad wide">
      <h3>Where sectors cluster</h3>
      {#if s.heat.rows.length && s.heat.cols.length}
        <table class="heat">
          <thead><tr><th></th>{#each s.heat.cols as c}<th>{c}</th>{/each}</tr></thead>
          <tbody>{#each s.heat.rows as d}<tr><th>{d}</th>{#each s.heat.cols as c}
            {@const v = s.heat.get(d, c)}{@const a = v / s.heat.max}
            <td><button style="background:oklch(46% .082 var(--h) / {v ? 0.05 + 0.5 * a : 0})" use:tip={`${d}, ${c}: ${num(v)}`}
              onclick={() => { app.filters.sel.district = [d]; app.filters.sel.sectors = [c] }}>{num(v)}</button></td>{/each}</tr>{/each}</tbody>
        </table>
      {:else}<p class="mut">No data for these filters.</p>{/if}
    </div>
    <div class="card pad wide">
      <h3>Profit or loss by sector</h3>
      <p class="mut scale">Only companies with revenue and a profit figure.</p>
      <div class="pl head mut"><span></span><span class="n">Profit</span><span></span><span>Loss</span><span class="v">Share profitable</span></div>
      {#each s.pl as [sec, p, l] (sec)}
        <button class="pl" onclick={() => toggle('sectors', sec)}>
          <span class="l">{sec}</span><span class="n">{num(p)}</span><span class="stack"><span style="flex:{p};background:var(--acc)"></span><span style="flex:{l};background:var(--light)"></span></span>
          <span>{num(l)}</span><span class="v">{pct(p / (p + l))}</span>
        </button>
      {:else}<p class="mut">No data for these filters.</p>{/each}
    </div>
    <div class="card pad wide">
      <h3>Active or not, by district</h3>
      <p class="mut scale">Top 10 districts.</p>
      <div class="pl head mut"><span></span><span class="n">Active</span><span></span><span>Other status</span><span class="v">Share active</span></div>
      {#each s.live as [d, on, off] (d)}
        <button class="pl" onclick={() => toggle('district', d)}>
          <span class="l">{d}</span><span class="n">{num(on)}</span><span class="stack"><span style="flex:{on};background:var(--acc)"></span><span style="flex:{off};background:var(--light)"></span></span>
          <span>{num(off)}</span><span class="v">{pct(on / (on + off))}</span>
        </button>
      {:else}<p class="mut">No data for these filters.</p>{/each}
    </div>
    {#each s.team as t (t.c.key)}<Bars title={t.c.label} note="Team column (blank rows left out)" data={t.data} onpick={pick('custom.' + t.c.key)} />{/each}
  </div>
</div>

<style>
  .wrap{padding:20px var(--page) 36px;display:flex;flex-direction:column;gap:16px}.grow{flex:1}
  .grid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:34px 40px;align-items:start;margin-top:8px}
  .grid>:global(*){min-width:0;grid-column:span 2}.grid>:global(.half){grid-column:span 3}
  @media (max-width:1150px){.grid>:global(*),.grid>:global(.half){grid-column:span 3}.grid>:global(:nth-child(3)){grid-column:1/-1}}
  @media (max-width:760px){.grid>:global(*),.grid>:global(.half){grid-column:1/-1}}
  .grid>.wide{grid-column:1/-1}
  .heat{border-collapse:separate;border-spacing:2px;width:calc(100% + 4px);margin:0 -2px;table-layout:fixed}
  .heat th{font-weight:600;color:var(--mut);font-size:14px;text-align:left;overflow-wrap:anywhere}
  .heat button{width:100%;overflow:hidden;padding:7px 2px;border-radius:0;font-weight:500;font-variant-numeric:tabular-nums}
  @media (max-width:600px){.heat tr>:nth-child(n+5){display:none}}
  .grid>.span{grid-column:1/-1}
  .scale{margin:0 0 8px}
  .multiples{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(190px,100%),1fr));gap:var(--g)}
  .small{display:flex;flex-direction:column;text-align:left;padding:8px;margin:-4px;border-radius:4px;min-width:0}
  .small:hover{background:var(--soft)}
  .spark{display:flex;align-items:flex-end;gap:2px;height:64px;margin-top:6px}
  .spark i{flex:1;background:var(--mid);min-height:1px}
  .ends{display:flex;justify-content:space-between;font-weight:500}
  .pl{display:grid;grid-template-columns:minmax(0,240px) 60px minmax(40px,1fr) 90px 120px;gap:8px;width:100%;box-sizing:content-box;margin:0 -8px;padding:3px 8px;border-radius:6px;align-items:center;text-align:left}
  button.pl:hover{background:var(--soft)}
  .head{font-weight:600}
  .stack{display:flex;gap:2px;height:12px}.l{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.n,.v{text-align:right}
  @media (max-width:600px){.pl{grid-template-columns:minmax(0,1fr) 44px minmax(30px,.6fr) 44px 0;gap:4px}.pl .v{visibility:hidden;overflow:hidden}}
</style>
