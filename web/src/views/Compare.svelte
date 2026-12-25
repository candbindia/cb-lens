<script>
  import { api } from '../lib/api.js'
  import { app, openProfile, leaveCompare } from '../lib/state.svelte.js'
  import { D, lower } from '../lib/store.js'
  import { num, money, pct } from '../lib/format.js'
  import Skeleton from '../parts/Skeleton.svelte'

  let data = $state.raw(null), busy = $state(false), error = $state(''), tries = $state(0)
  let mode = $state(app.versus ? 'one' : 'sector'), pair = $state.raw(null), q = $state('')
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
  const width = (v, all) => v === null || v === undefined ? 0 : Math.abs(v) / Math.max(...all.map(x => Math.abs(x ?? 0)), 1e-9) * 100
</script>

<div class="wrap">
  <div class="row"><button class="btn" title="Esc" onclick={leaveCompare}>‹ Back</button>
    {#if data}<h2>{data.name}</h2><button class="link" onclick={() => openProfile({ id: data.id })}>Open profile</button>{/if}</div>
  {#if error}<p class="card pad">Could not load the comparison: {error}. <button class="btn" onclick={() => { error = ''; tries++ }}>Try again</button></p>
  {:else if !data}<Skeleton tiles={4} rows={8} />
  {:else}
    <div class="row" role="group" aria-label="Compare with">
      <button class="btn" class:primary={mode === 'sector'} aria-pressed={mode === 'sector'} onclick={toSector}>Whole sector</button>
      <button class="btn" class:primary={mode === 'one'} aria-pressed={mode === 'one'} onclick={() => mode = 'one'}>One company</button>
    </div>
    {#if mode === 'one'}
      <div class="card pad finder">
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
            <div class="card pad"><i class={k}></i><button class="link name" onclick={() => openProfile({ id: c.id })}>{c.name}</button>
              <div class="mut">{c.district || 'No district'} · {c.status} · {c.sectors.join(', ') || 'No sector'}</div></div>
          {/each}
        </div>
        {#if data.by && !pair.other.sectors.some(t => pair.mine.sectors.includes(t))}<p class="mut">These two don't share a sector. The median below is for {data.tag}.</p>{/if}
        <div class="grid">
          {#each pair.mine.values as a, i}
            {@const m = data.measures[i]}
            {@const all = [a, pair.other.values[i], data.by ? m.median : null]}
            <section class="card pad">
              <h3>{m.label}</h3>
              {#each [['a', pair.mine.name, a], ['b', pair.other.name, pair.other.values[i]], ...(data.by && m.median !== undefined ? [['mid', 'Sector median', m.median]] : [])] as [k, label, v]}
                <div class="line"><span class="mut" title={label}>{label}</span><b>{show(v, m.kind)}</b><div class="track"><i class={k} style="width:{width(v, all)}%"></i></div></div>
              {/each}
            </section>
          {/each}
        </div>
      {/if}
    {:else if !data.by}<p class="card pad">No sector is recorded for this company, so there is nothing to compare it with. Add one in its profile, under Overview, or compare it with one company.</p>
    {:else}
    <div class="card pad controls">
      <div class="row" role="group" aria-label="Compare by"><span class="mut">Compare by</span>
        {#each [['sector', 'Sector'], ['sub', 'Sub-sector']] as [k, l]}<button class="btn" class:primary={data.by === k} aria-pressed={data.by === k} disabled={!data.options[k].length} onclick={() => choose(k)}>{l}</button>{/each}
        {#if data.options[data.by].length > 1}<select aria-label="Which one" value={data.tag} onchange={e => tag = e.target.value}>{#each data.options[data.by] as o}<option>{o}</option>{/each}</select>{/if}
      </div>
      <label class="tick"><input type="checkbox" bind:checked={district} disabled={!data.district}> Only {data.district || 'its district'}</label>
      <label class="tick"><input type="checkbox" bind:checked={similar} disabled={!data.has_revenue}> Only similar revenue (half to double)</label>
    </div>
    <p aria-live="polite"><b class="count">{num(data.companies)}</b> active companies in <b>{data.tag}</b>{district ? ` in ${data.district}` : ''}{similar ? ' with similar revenue' : ''}, not counting this one.{busy ? ' Updating…' : ''}</p>

    <div class="grid">
      {#each data.measures as m (m.label)}
        <section class="card pad">
          <h3>{m.label}</h3>
          <div class="pair"><div><b>{show(m.mine, m.kind)}</b><span class="mut">this company</span></div>
            <div><b>{m.median === undefined ? 'n/a' : show(m.median, m.kind)}</b><span class="mut">median</span></div></div>
          {#if m.median === undefined}<p class="mut">{m.n === 0 ? 'No company here has this figure.' : `Only ${m.n} ${m.n === 1 ? 'company has' : 'companies have'} this figure, too few to compare.`}</p>
          {:else}
            {#if m.chart}
              <div class="chart" role="img" aria-label="{m.label} across {m.n} companies. Median {show(m.median, m.kind)}. This company {show(m.mine, m.kind)}.">
                {#each m.chart.bars as h, i}<i title={range(m, i)} class:me={i === m.chart.mine} class:mid={i === m.chart.median} style="height:{h ? Math.max(4, h / Math.max(...m.chart.bars) * 100) : 0}%"></i>{/each}
              </div>
              <div class="axis mut"><span>≤ {show(m.chart.edges[0], m.kind)}</span><span>≥ {show(m.chart.edges.at(-1), m.kind)}</span></div>
            {/if}
            <p>{#if m.mine !== null}Higher than <b>{pct(m.beats)}</b> of {num(m.n)} with a figure.{:else}No figure for this company. {num(m.n)} others have one.{/if}<br>
              <span class="mut">Middle half: {show(m.low, m.kind)} to {show(m.high, m.kind)}</span></p>
          {/if}
        </section>
      {/each}
    </div>
    <p class="mut key"><i class="me"></i> This company's bar <i class="mid"></i> Median bar</p>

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
  .wrap{padding:var(--g);display:flex;flex-direction:column;gap:12px;max-width:1300px}
  h2{margin:0;min-width:0;overflow-wrap:anywhere}
  .controls{display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center}select{max-width:100%}
  .tick{display:flex;gap:8px;align-items:center}.tick input{flex:none}
  .count{font-size:21px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(290px,100%),1fr));gap:12px}
  section{min-width:0}h3{margin:0 0 6px}
  .pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.pair b{display:block;font-size:21px}
  .chart{display:flex;align-items:flex-end;gap:2px;height:72px;margin-top:10px;border-bottom:1px solid var(--line)}
  .chart i{flex:1;background:oklch(82% .06 var(--h));border-radius:3px 3px 0 0;min-width:0}
  .chart i.mid,.key i.mid{background:oklch(64% .11 var(--h))}
  .chart i.me,.key i.me{background:var(--strong)}
  .axis{display:flex;justify-content:space-between;gap:8px}
  .key{display:flex;gap:8px;align-items:center}.key i{width:12px;height:12px;border-radius:3px}
  .side table{width:100%;table-layout:fixed}.side th,.side td{overflow-wrap:anywhere;vertical-align:top}
  .side th .link{text-align:right;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;line-clamp:3;overflow:hidden}
  td.me{font-weight:700;background:var(--soft)}
  /* on a narrow screen, keep this company and the two closest */
  @media (max-width:900px){.side tr>:nth-child(n+5){display:none}}
  @media (max-width:560px){.side tr>:nth-child(n+4){display:none}}
  .finder{display:flex;flex-direction:column;gap:4px;max-width:640px}.finder input{width:100%}.finder p{margin:6px 0 0}
  .hit{display:flex;justify-content:space-between;gap:12px;padding:5px 6px;border-radius:6px;text-align:left;white-space:normal}.hit:hover{background:var(--head)}
  .who2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:12px}
  .name{font-size:17px;font-weight:700;white-space:normal;text-align:left;overflow-wrap:anywhere}
  .who2 i{display:block;width:28px;height:6px;border-radius:3px;margin-bottom:6px}
  .line{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 8px;margin-top:8px}
  .line span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .track{grid-column:1/-1;height:8px;background:var(--head);border-radius:4px;overflow:hidden}.track i{display:block;height:100%;border-radius:4px}
  i.a{background:var(--strong)}i.b{background:var(--acc)}.track i.b,.who2 i.b{background:oklch(64% .11 var(--h))}.track i.mid{background:oklch(82% .06 var(--h))}
</style>
