<script>
  import { api } from '../lib/api.js'
  import { app, openProfile, leaveCompare } from '../lib/state.svelte.js'
  import { D, lower } from '../lib/store.js'
  import { num, money, pct } from '../lib/format.js'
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
    api(`/companies/${app.compare}/compare?${p}`).then(r => { if (mine === latest) { data = r; error = '' } })
      .catch(e => { if (mine === latest) error = e.message }).finally(() => { if (mine === latest) busy = false })
  })
  const show = (v, kind) => v === null || v === undefined ? 'n/a' : kind === 'money' ? money(v) : kind === 'pct' ? pct(v) : v.toLocaleString('en-IN', { maximumFractionDigits: kind === 'count' ? 0 : 1 })
  const range = (m, i) => `${show(m.chart.edges[i], m.kind)} to ${show(m.chart.edges[i + 1], m.kind)}: ${num(m.chart.bars[i])} companies`
  function choose(k) { by = k; tag = null }
  $effect(() => {
    app.rev; tries
    const other = app.versus
    if (!other) { pair = null; return }
    api(`/companies/${app.compare}/versus/${other}`).then(r => { if (app.versus === other) { pair = r; error = '' } })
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
  // bars start at zero: figures below it run to the left, so a loss never looks like a gain
  function place(v, all) {
    const low = Math.min(0, ...all.map(x => x ?? 0)), span = Math.max(0, ...all.map(x => x ?? 0)) - low || 1, x = v ?? 0
    return { zero: -low / span * 100, left: (Math.min(x, 0) - low) / span * 100, width: Math.abs(x) / span * 100 }
  }
</script>

<div class="wrap">
  <div class="row"><button class="btn" title="Esc" onclick={leaveCompare}>‹ Back</button>
    {#if data}<h2>{data.name}</h2><button class="link" onclick={() => openProfile({ id: data.id })}>Open profile</button>{/if}</div>
  {#if error}<p class="panel">Could not load the comparison: {error}. <button class="btn" onclick={() => { error = ''; tries++ }}>Try again</button></p>
  {:else if !data}<Skeleton tiles={4} rows={8} />
  {:else}
    <div><div class="seg" role="group" aria-label="Compare with">
      <button aria-pressed={mode === 'sector'} onclick={toSector}>Whole sector</button>
      <button aria-pressed={mode === 'one'} onclick={() => mode = 'one'}>One company</button>
    </div></div>
    {#if mode === 'one'}
      <div class="panel finder">
        <input type="search" placeholder="Type a company name or CIN to compare against" aria-label="Company to compare against" bind:value={q}>
        {#each matches as x (x.id)}<button class="hit" onclick={() => pick(x.id)}><span>{x.name}</span><small class="mut">{x.district}</small></button>{/each}
        {#if q.trim().length > 1 && !matches.length}<p class="mut">No company matches.</p>{/if}
        {#if !app.versus && !q && data.by && data.close.length}
          <p class="mut">Or pick a close peer:</p>
          {#each data.close as p (p.id)}<button class="hit" onclick={() => pick(p.id)}><span>{p.name}</span><small class="mut">{p.district}</small></button>{/each}
        {/if}
      </div>
      {#if app.versus && !pair}<Skeleton tiles={4} rows={4} />
      {:else if pair}
        <div class="who2">
          {#each [[pair.mine, 'a'], [pair.other, 'b']] as [c, k]}
            <div><i class={k}></i><button class="link name" onclick={() => openProfile({ id: c.id })}>{c.name}</button>
              <div class="mut">{c.district || 'No district'}, {c.status}. {c.sectors.join(', ') || 'No sector'}</div></div>
          {/each}
        </div>
        {#if data.by && !pair.other.sectors.some(t => pair.mine.sectors.includes(t))}<p class="mut">These two don't share a sector. The median below is for {data.tag}.</p>{/if}
        <div class="grid versus">
          {#each pair.mine.values as a, i}
            {@const m = data.measures[i]}
            {@const all = [a, pair.other.values[i], data.by ? m.median : null]}
            <section>
              <h3>{m.label}</h3>
              {#each [['a', pair.mine.name, a], ['b', pair.other.name, pair.other.values[i]], ...(data.by && m.median !== undefined ? [['mid', 'Sector median', m.median]] : [])] as [k, label, v]}
                {@const at = place(v, all)}
                <div class="line"><span class="mut" title={label}>{label}</span><b>{show(v, m.kind)}</b><div class="track">{#if at.zero > 0}<em style="left:{at.zero}%"></em>{/if}<i class={k} style="margin-left:{at.left}%;width:{at.width}%"></i></div></div>
              {/each}
            </section>
          {/each}
        </div>
      {/if}
    {:else if !data.by}<p class="panel">No sector is recorded for this company, so there is nothing to compare it with. Add one in its profile, with Edit, or compare it with one company.</p>
    {:else}
    <div class="panel controls">
      <div class="row"><div class="seg" role="group" aria-label="Compare by">{#each [['sector', 'Sector'], ['sub', 'Sub-sector']] as [k, l]}<button aria-pressed={data.by === k} disabled={!data.options[k].length} onclick={() => choose(k)}>{l}</button>{/each}</div>
        {#if data.options[data.by].length > 1}<select aria-label="Which one" value={data.tag} onchange={e => tag = e.target.value}>{#each data.options[data.by] as o}<option>{o}</option>{/each}</select>{/if}
      </div>
      <label class="tick"><input type="checkbox" bind:checked={district} disabled={!data.district}> Only {data.district || 'its district'}</label>
      <label class="tick"><input type="checkbox" bind:checked={similar} disabled={!data.has_revenue}> Only similar revenue (half to double)</label>
    </div>
    <p aria-live="polite"><b class="count">{num(data.companies)}</b> active companies in <b>{data.tag}</b>{district ? ` in ${data.district}` : ''}{similar ? ' with similar revenue' : ''}, not counting this one.{busy ? ' Updating…' : ''}</p>

    <div class="grid sector">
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

    <div class="card pad">
      <h3>Closest peers side by side</h3>
      {#if data.close.length}
        <p class="mut">Similar revenue, same district first. Likely competitors, not confirmed ones.</p>
        <div class="side" style="--cols:{data.close.length + 1}">
          <table class="plain"><thead><tr><th></th><th class="r">This company</th>{#each data.close as p}<th class="r"><button class="link" title={p.name} onclick={() => openProfile({ id: p.id })}>{p.name}</button></th>{/each}</tr></thead>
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
  .wrap{padding:20px var(--page) 36px;display:flex;flex-direction:column;gap:16px;max-width:1720px}
  h2{min-width:0;overflow-wrap:anywhere}p{margin:0}
  .wrap>.row{gap:8px 14px}
  .controls{display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center}select{max-width:100%}
  .tick{display:flex;gap:8px;align-items:center}
  .count{font-size:19px}
  i.me,i.a{background:var(--strong)}i.mid,i.b{background:var(--mid)}
  .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  /* every measure is a row, so the eye runs down one column to compare */
  section,.cap{display:grid;gap:4px 24px;padding:12px 0;border-bottom:1px solid var(--line);min-width:0}
  .sector section,.cap{grid-template-columns:minmax(0,130px) minmax(0,120px) minmax(0,110px) minmax(0,1fr) minmax(0,270px)}
  .cap{padding:0 0 7px;font-weight:600;border-bottom:2px solid var(--strong)}.cap span{display:flex;gap:7px;align-items:center}.cap i{width:11px;height:11px}
  section h3{margin:0;overflow-wrap:anywhere}section>*{min-width:0}
  .v{font-size:19px;line-height:1.25}.few{grid-column:span 2}
  .chart{display:flex;align-items:flex-end;gap:1px;height:44px;border-bottom:1px solid var(--strong)}
  .chart i{flex:1;min-width:0}.chart i:not(.me,.mid){background:var(--light)}
  .axis{display:flex;justify-content:space-between;gap:8px}
  .side table{width:100%;table-layout:fixed}.side th,.side td{overflow-wrap:anywhere;vertical-align:top}
  .side th .link{text-align:right;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;line-clamp:3;overflow:hidden;margin-left:auto}
  td.me{font-weight:650}
  .finder{display:flex;flex-direction:column;gap:3px;max-width:640px}.finder input{width:100%}.finder p{margin:7px 0 0}
  .hit{display:flex;justify-content:space-between;gap:12px;padding:5px 8px;margin:0 -8px;border-radius:4px;text-align:left;white-space:normal;font-weight:550}.hit:hover{background:var(--soft)}
  .hit small{font-size:14px;font-weight:450}
  .who2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:16px 40px}
  .name{font-size:19px;font-weight:650;white-space:normal;text-align:left;overflow-wrap:anywhere;color:var(--ink)}
  .who2 i{display:block;height:6px;margin-bottom:8px}
  .versus section{grid-template-columns:minmax(0,130px) minmax(0,1fr)}.versus h3{grid-row:1/span 3}
  .line{grid-column:2;display:grid;grid-template-columns:minmax(0,250px) minmax(0,1fr) 110px;gap:4px 16px;align-items:center}
  .line span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.line b{order:2;text-align:right}
  .track{height:10px;position:relative}.track em{position:absolute;top:-8px;bottom:-8px;width:1px;background:var(--mut)}.track i{display:block;height:100%}.track i.mid{background:var(--light)}
  /* on a narrow screen, keep this company and the closest few */
  @media (max-width:1000px){.cap{display:none}.sector section{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.sector h3,.spread,section>p,.few{grid-column:1/-1}
    .sector .sr{position:static;clip-path:none;width:auto;height:auto;display:block;font-size:15px;font-weight:450;color:var(--mut)}}
  @media (max-width:900px){.side tr>:nth-child(n+5){display:none}}
  @media (max-width:700px){.versus section{grid-template-columns:minmax(0,1fr)}.versus h3{grid-row:auto}.line{grid-column:1;grid-template-columns:minmax(0,1fr) auto}.track{order:3;grid-column:1/-1}}
  @media (max-width:560px){.side tr>:nth-child(n+4){display:none}}
</style>
