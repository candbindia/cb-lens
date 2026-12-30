<script>
  import { page } from '../lib/api.js'
  import { app, openProfile, rest, leaveCompare, swapCompare } from '../lib/state.svelte.js'
  import { D, lower } from '../lib/store.js'
  import { num, money, pct } from '../lib/format.js'
  import { STAGE } from '../lib/look.js'
  import Mono from '../parts/Mono.svelte'
  import Skeleton from '../parts/Skeleton.svelte'

  let data = $state.raw(null), busy = $state(false), error = $state(''), tries = $state(0)
  let mode = $state(app.versus || app.compareMode === 'one' ? 'one' : 'sector'), pair = $state.raw(null), q = $state('')
  let by = $state(null), tag = $state(null), district = $state(false), similar = $state(false), latest = 0
  $effect(() => {
    app.rev; tries
    const p = new URLSearchParams({ district, similar })
    if (by) p.set('by', by)
    if (tag) p.set('tag', tag)
    const mine = ++latest; busy = true
    page(`/companies/${app.compare}/compare?${p}`, r => { if (mine === latest) { data = r; error = '' } })
      .catch(e => { if (mine === latest) error = e.message }).finally(() => { if (mine === latest) busy = false })
  })
  const show = (v, kind) => v === null || v === undefined ? 'n/a' : kind === 'money' ? money(v) : kind === 'pct' ? pct(v) : v.toLocaleString('en-IN', { maximumFractionDigits: kind === 'count' ? 0 : 1 })
  const range = (m, i) => `${show(m.chart.edges[i], m.kind)} to ${show(m.chart.edges[i + 1], m.kind)}: ${num(m.chart.bars[i])} companies`
  function choose(k) { by = k; tag = null }
  $effect(() => {
    app.rev; tries
    const other = app.versus
    if (!other) { pair = null; return }
    page(`/companies/${app.compare}/versus/${other}`, r => { if (app.versus === other) { pair = r; error = '' } })
      .catch(e => error = e.message)
  })
  // names that match what's typed, those starting with it first
  let matches = $derived.by(() => {
    const t = q.trim().toLowerCase()
    if (t.length < 2) return []
    const start = [], inside = []
    for (let i = 0; i < lower.length && start.length < 8; i++) {
      if (D.id[i] === app.compare) continue
      const at = lower[i].indexOf(t)
      if (at === 0) start.push(i); else if (at > 0 && inside.length < 8) inside.push(i)
    }
    return start.concat(inside).slice(0, 8).map(i => ({ id: D.id[i], name: D.name[i], district: D.district.d[D.district.i[i]] }))
  })
  function pick(id) { app.versus = id; mode = 'one'; q = ''; pair = null }
  function toSector() { mode = 'sector'; app.versus = null; q = '' }
  $effect(() => { if (!app.versus) pair = null })
  // both bars of a row share one scale, by size: a loss shows its size in the loss colour
  const wide = (v, a, b) => v ? Math.abs(v) / Math.max(Math.abs(a ?? 0), Math.abs(b ?? 0)) * 100 : 0
  const val = (side, name) => side.values[pair.measures.findIndex(m => m.label === name)] ?? null
  // two or three sentences a person would say after reading the chart
  let brief = $derived.by(() => {
    if (!pair) return []
    const { mine: a, other: b } = pair, out = [], both = n => [val(a, n), val(b, n)]
    const [ra, rb] = both('Revenue'), [ma, mb] = both('Profit margin'), [ya, yb] = both('Age in years')
    if (ra && rb) { const k = Math.max(ra, rb) / Math.min(ra, rb); out.push(k < 1.05 ? ['', 'Their revenue is about the same.'] : [(ra > rb ? a : b).name, k >= 2 ? `is bigger, with ${show(k, 'num')} times the revenue.` : `is bigger, with ${show(Math.round((k - 1) * 100), 'count')}% more revenue.`]) }
    if (ma !== null && mb !== null) out.push(Math.abs(ma - mb) < .01 ? ['', `Their profit margins are about the same: ${pct(ma)} and ${pct(mb)}.`] : [(ma > mb ? a : b).name, `keeps more of what it earns: a profit margin of ${pct(Math.max(ma, mb))} against ${pct(Math.min(ma, mb))}.`])
    if (ya !== null && yb !== null && Math.abs(ya - yb) >= 1) out.push([(ya > yb ? a : b).name, `is ${show(Math.abs(ya - yb), 'count')} years older.`])
    const mid = data.by ? data.measures.find(m => m.label === 'Revenue').median : null
    if (ra && rb && mid) out.push(['', ra > mid && rb > mid ? `Both earn more than the median in ${data.tag}, ${money(mid)}.` : ra < mid && rb < mid ? `Both earn less than the median in ${data.tag}, ${money(mid)}.` : `The median in ${data.tag}, ${money(mid)}, lies between them.`])
    return out
  })
  const CHECKS = [['ebitda', 'EBITDA'], ['networth', 'Net worth'], ['assets', 'Net tangible assets'], ['capital', 'Capital within limit']]
  const SAY = { yes: ['Met', 'y'], no: ['Not met', 'n'], '?': ['Not on record', 'q'], '': ['Not needed', ''] }
</script>

<div class="wrap">
  <div class="tools"><button class="btn" title="Esc" onclick={leaveCompare}>‹ Back</button>
    {#if data}<h2>{pair ? 'Compare' : data.name}</h2>{#if !pair}<button class="link" onclick={() => openProfile({ id: data.id })}>Open company</button>{/if}<span class="grow"></span>
    {#if pair}<button class="btn" onclick={swapCompare}>Swap sides</button><button class="btn" onclick={() => app.versus = null}>Change company</button>{/if}
    <div class="seg" role="group" aria-label="Compare with"><button aria-pressed={mode === 'sector'} onclick={toSector}>Whole sector</button><button aria-pressed={mode === 'one'} onclick={() => mode = 'one'}>One company</button></div>{/if}</div>
  {#if error}<p class="box">Could not load the comparison: {error}. <button class="btn" onclick={() => { error = ''; tries++ }}>Try again</button></p>
  {:else if !data}<Skeleton tiles={4} rows={8} />
  {:else}
    {#if mode === 'one'}
      {#if !app.versus}<div class="box finder"><h3>Compare {data.name} with</h3>
        <input type="search" placeholder="Type a company name or CIN to compare against" aria-label="Company to compare against" bind:value={q}>
        {#each matches as x (x.id)}<button class="hit" onclick={() => pick(x.id)}><span>{x.name}</span><small class="mut">{x.district}</small></button>{/each}
        {#if q.trim().length > 1 && !matches.length}<p class="mut">No company matches.</p>{/if}
        {#if !app.versus && !q && data.by && data.close.length}
          <p class="mut">Or pick a close peer:</p>
          {#each data.close as p (p.id)}<button class="hit" onclick={() => pick(p.id)}><span>{p.name}</span><small class="mut">{p.district}</small></button>{/each}
        {/if}
      </div>{:else if !pair}<div class="box"><Skeleton rows={9} /></div>
      {:else}
        <section class="box pair"><div class="who2">
          {#each [pair.mine, pair.other] as c, i}{#if i}<b class="mut">against</b>{/if}<div class:right={i}><Mono name={c.name} sector={c.sectors[0]} size={50} /><div><button class="link name" onclick={() => openProfile({ id: c.id })}>{c.name}</button>
            <div class="mut">{[c.district, c.sectors[0]].filter(Boolean).join(', ') || 'No sector or district on record'}{c.status === 'Active' ? '' : `. ${c.status || 'Status not known'}`}</div></div></div>{/each}</div>
          <div class="grid versus">{#each pair.measures as m, i (m.label)}{@const a = pair.mine.values[i]}{@const b = pair.other.values[i]}{@const mid = data.by ? data.measures.find(x => x.label === m.label)?.median : undefined}
            <section><span class="v left" class:top={a !== null && a > b} class:none={a === null}>{show(a, m.kind)}</span>
              <span class="track flip"><i class="a" class:top={a !== null && a >= b} class:neg={a < 0} style="width:{wide(a, a, b)}%"></i></span>
              <span class="what"><b>{m.label}</b>{#if mid !== undefined}<small class="mut">sector {show(mid, m.kind)}</small>{/if}</span>
              <span class="track"><i class="b" class:top={b !== null && b >= a} class:neg={b < 0} style="width:{wide(b, a, b)}%"></i></span>
              <span class="v" class:top={b !== null && b > a} class:none={b === null}>{show(b, m.kind)}</span></section>{/each}</div>
          {#if data.by}<p class="mut small">“Sector” is the median of active companies in {data.tag}.{pair.other.sectors.some(t => pair.mine.sectors.includes(t)) ? '' : ' These two don’t share a sector.'}</p>{/if}</section>
        <div class="two">
          {#if brief.length}<section class="box"><h3>In short</h3>{#each brief as [who, text]}<p>{#if who}<b>{who}</b>{' '}{/if}{text}</p>{/each}</section>{/if}
          <section class="box"><h3>IPO check</h3>
            {#if pair.mine.ipo?.marks || pair.other.ipo?.marks}<table class="plain ipo"><thead><tr><th></th><th>{pair.mine.name}</th><th>{pair.other.name}</th></tr></thead><tbody>
              <tr><td>Route</td>{#each [pair.mine, pair.other] as c}<td>{#if c.ipo?.verdict}<span class="tag {STAGE[c.ipo.verdict]?.[1] || ''}">{STAGE[c.ipo.verdict]?.[0] || c.ipo.verdict}</span>{:else}<span class="mut">No three-year figures</span>{/if}</td>{/each}</tr>
              {#each CHECKS as [k, l]}<tr><td>{l}</td>{#each [pair.mine, pair.other] as c}{@const s = c.ipo?.marks ? SAY[c.ipo.marks[k]] : null}<td class="ck {s?.[1] || ''}">{s ? s[0] : ''}</td>{/each}</tr>{/each}</tbody></table>
            {:else}<p class="mut">Neither company has three years of figures, so they can't be screened yet. Add them on a company page, with Edit.</p>{/if}</section></div>
      {/if}
    {:else if !data.by}<p class="box">No sector is recorded for this company, so there is nothing to compare it with. Add one in its profile, with Edit, or compare it with one company.</p>
    {:else}
    <div class="box controls">
      <div class="row"><div class="seg" role="group" aria-label="Compare by">{#each [['sector', 'Sector'], ['sub', 'Sub-sector']] as [k, l]}<button aria-pressed={data.by === k} disabled={!data.options[k].length} onclick={() => choose(k)}>{l}</button>{/each}</div>
        {#if data.options[data.by].length > 1}<select aria-label="Which one" value={data.tag} onchange={e => tag = e.target.value}>{#each data.options[data.by] as o}<option>{o}</option>{/each}</select>{/if}
      </div>
      <label class="tick"><input type="checkbox" bind:checked={district} disabled={!data.district}> Only {data.district || 'its district'}</label>
      <label class="tick"><input type="checkbox" bind:checked={similar} disabled={!data.has_revenue}> Only similar revenue (half to double)</label>
    </div>
    <p aria-live="polite"><b class="count">{num(data.companies)}</b> active companies in <b>{data.tag}</b>{district ? ` in ${data.district}` : ''}{similar ? ' with similar revenue' : ''}, not counting this one.{busy ? ' Updating…' : ''}</p>

    <div class="grid sector box">
      <div class="cap mut" aria-hidden="true"><span></span><span><i class="me"></i>This company</span><span><i class="mid"></i>Median</span><span>How the others are spread</span><span>Standing</span></div>
      {#each data.measures as m (m.label)}
        <section>
          <h3>{m.label}</h3>
          <b class="v"><span class="sr">This company </span>{show(m.mine, m.kind)}</b>
          <span class="v"><span class="sr">Median </span>{m.median === undefined ? 'n/a' : show(m.median, m.kind)}</span>
          {#if m.median === undefined}<p class="mut few">{m.n === 0 ? 'No company here has this figure.' : `Only ${m.n} ${m.n === 1 ? 'company has' : 'companies have'} this figure, too few to compare.`}</p>
          {:else}
            <div class="spread">{#if m.chart}
              <div class="chart" role="img" aria-label="{m.label} across {m.n} companies. Median {show(m.median, m.kind)}. This company {show(m.mine, m.kind)}.">
                {#each m.chart.bars as h, i}<i title={range(m, i)} class:me={i === m.chart.mine} class:mid={i === m.chart.median} style="height:{h ? Math.max(5, h / Math.max(...m.chart.bars) * 100) : 0}%"></i>{/each}
              </div>
              <div class="axis mut"><span>≤ {show(m.chart.edges[0], m.kind)}</span><span>≥ {show(m.chart.edges.at(-1), m.kind)}</span></div>
            {/if}</div>
            <p>{#if m.mine !== null}Higher than <b>{pct(m.beats)}</b> of {num(m.n)}{:else}No figure for this company; {num(m.n)} others have one{/if}<br>
              <span class="mut">Middle half {show(m.low, m.kind)} to {show(m.high, m.kind)}</span></p>
          {/if}
        </section>
      {/each}
    </div>

    <div class="box">
      <h3>Closest peers side by side</h3>
      {#if data.close.length}
        <p class="mut">Similar revenue, same district first. Likely competitors, not confirmed ones.</p>
        <div class="side" style="--cols:{data.close.length + 1}">
          <table class="plain"><thead><tr><th></th><th class="r">This company</th>{#each data.close as p}<th class="r"><button class="link" title={p.name} onpointerenter={() => rest(p.id)} onpointerleave={() => rest()} onclick={() => openProfile({ id: p.id })}>{p.name}</button></th>{/each}</tr></thead>
            <tbody>
              <tr><td>District</td><td class="r">{data.mine.district || 'n/a'}</td>{#each data.close as p}<td class="r">{p.district || 'n/a'}</td>{/each}</tr>
              {#each data.measures as m, i}<tr><td>{m.label}</td><td class="r me">{show(data.mine.values[i], m.kind)}</td>{#each data.close as p}<td class="r">{show(p.values[i], m.kind)}</td>{/each}</tr>{/each}
            </tbody></table>
        </div>
      {:else}<p class="mut">No peers with revenue on record under these choices.</p>{/if}
    </div>
    {/if}
  {/if}
</div>

<style>
  .wrap{container-type:inline-size;padding:13px var(--page) 26px;display:flex;flex-direction:column;gap:14px;max-width:1720px}
  .tools{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;min-height:34px}.grow{flex:1}
  h2{min-width:0;overflow-wrap:anywhere}p{margin:0}
  .controls{display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center}select{max-width:100%}
  .tick{display:flex;gap:8px;align-items:center}
  .count{font-size:19px}
  i.me{background:var(--hot)}i.mid{background:var(--strong)}
  .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  /* every measure is a row, so the eye runs down one column to compare */
  .grid section,.cap{display:grid;gap:4px 24px;padding:12px 0;border-bottom:1px solid var(--line);min-width:0}
  .sector section,.cap{grid-template-columns:minmax(0,130px) minmax(0,120px) minmax(0,110px) minmax(0,1fr) minmax(0,270px)}
  .cap{padding:0 0 7px;font-weight:600;border-bottom:1px solid #CFD7DF;color:var(--mut)}.cap span{display:flex;gap:7px;align-items:center}.cap i{width:11px;height:11px}
  .grid>section:last-child{border-bottom:0}.grid h3{margin:0;font-size:14px;overflow-wrap:anywhere}.grid section>*{min-width:0}
  .v{font-size:17px;line-height:1.25}.few{grid-column:span 2}
  .chart{display:flex;align-items:flex-end;gap:1px;height:44px;border-bottom:1px solid var(--strong)}
  .chart i{flex:1;min-width:0}.chart i:not(.me,.mid){background:#C9D3DE}
  .axis{display:flex;justify-content:space-between;gap:8px}
  .side table{width:100%;table-layout:fixed}.side th,.side td{overflow-wrap:anywhere;vertical-align:top}
  .side th .link{text-align:right;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;line-clamp:3;overflow:hidden;margin-left:auto}
  td.me{font-weight:600}
  .finder{display:flex;flex-direction:column;gap:3px;max-width:640px}.finder input{width:100%}.finder p{margin:7px 0 0}
  .hit{display:flex;justify-content:space-between;gap:12px;padding:5px 8px;margin:0 -8px;border-radius:4px;text-align:left;white-space:normal;font-weight:500}.hit:hover{background:var(--soft)}
  .hit small{font-size:14px;font-weight:400}
  .pair{padding:18px 22px}.who2{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:14px;align-items:center;padding-bottom:16px}.who2>div{display:flex;gap:13px;align-items:center}.who2>div>div{min-width:0}.right{flex-direction:row-reverse;text-align:right}
  .name{font-size:19px;line-height:1.25;white-space:normal;text-align:inherit;overflow-wrap:anywhere;color:var(--ink)}.name:hover{color:var(--acc)}
  .versus section{grid-template-columns:112px minmax(0,1fr) 148px minmax(0,1fr) 112px;gap:14px;align-items:center;padding:10px 0;border-bottom:0;border-top:1px solid var(--line)}
  .versus .left{text-align:right}.versus .top{font-weight:700}.what{text-align:center}.what small{display:block}.none{color:#5F6D7C}
  .track{background:#F3F5F8;height:24px;display:flex}.flip{justify-content:flex-end}.track i{min-width:0}.track i.a{background:#F6CDAE}.track i.a.top{background:var(--hot)}.track i.b{background:var(--light)}.track i.b.top{background:var(--strong)}.track i.neg{background:repeating-linear-gradient(135deg,var(--bad) 0 5px,#E9A48F 5px 9px)}
  .small{font-size:13px;margin-top:10px}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:14px}.two p{padding:4px 0}.ipo{margin-top:4px}.ck{font-weight:600}.y{color:var(--good-ink)}.n{color:var(--bad-ink)}.q{color:var(--hot-ink)}.ck:not(.y,.n,.q){color:var(--mut);font-weight:400}
  /* on a narrow screen, keep this company and the closest few */
  @container (max-width:900px){.cap{display:none}.sector section{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.sector h3,.spread,.sector section>p,.few{grid-column:1/-1}
    .sector .sr{position:static;clip-path:none;width:auto;height:auto;display:block;font-size:15px;font-weight:400;color:var(--mut)}}
  @media (max-width:900px){.side tr>:nth-child(n+5){display:none}}
  @container (max-width:760px){.pair{padding:14px}.versus section{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:5px 3px}.what{grid-column:1/-1;grid-row:1;display:flex;gap:8px;justify-content:center;align-items:baseline}.versus .left{text-align:left;grid-area:2/1}.versus .v:last-child{text-align:right;grid-area:2/2}.track{height:14px}.who2{gap:10px;align-items:start}.who2>div{flex-direction:column;align-items:flex-start}.who2 .right{align-items:flex-end}.name{font-size:15px}}
  @media (max-width:560px){.side tr>:nth-child(n+4){display:none}}
</style>
