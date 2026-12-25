<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, str } from '../lib/store.js'
  import { app, go, toast } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'

  let views = $state([])
  const refresh = () => api('/views').then(v => views = v).catch(e => toast(e.message))
  onMount(refresh)
  const FROM = 1975
  let s = $derived.by(() => {
    app.rev
    let active = 0, fin = 0, recent = 0, mb = 0, sme = 0, early = 0
    const d = new Date(), since = (d.getFullYear() - 1) * 10000 + (d.getMonth() + 1) * 100 + d.getDate()
    const years = Array.from({ length: d.getFullYear() - FROM + 1 }, (_, k) => [FROM + k, 0]), district = new Map()
    for (let i = 0; i < D.n; i++) {
      if (str('status', i) === 'Active') active++
      if (D.revenue[i] !== null) fin++
      if (D.inc[i] >= since) recent++
      const y = D.inc[i] / 10000 | 0
      if (y && y < FROM) early++; else if (years[y - FROM]) years[y - FROM][1]++
      const p = str('district', i); if (p) district.set(p, (district.get(p) || 0) + 1)
      const x = str('screen', i)
      if (x === 'Mainboard-scale') mb++; else if (x === 'SME-scale') sme++
    }
    return { total: D.n, active, fin, recent, mb, sme, early, years, peak: years.reduce((a, x) => x[1] > a[1] ? x : a),
      districts: [...district].sort((a, b) => b[1] - a[1]).slice(0, 8) }
  })
  let starts = $derived([
    ['Active companies', num(s.active), () => go('companies', { sel: { status: ['Active'] } })],
    ['Mainboard-scale', num(s.mb), () => go('companies', { sel: { screen: ['Mainboard-scale'] } })],
    ['SME-scale', num(s.sme), () => go('companies', { sel: { screen: ['SME-scale'] } })]])

  // the chart is one tab stop; arrow keys move between years
  let at = $state(null), spot = $state(null), plot = $state()
  let read = $derived(at === null ? s.peak : s.years[at])
  const open = y => go('companies', { y0: String(y), y1: String(y) })
  function move(e, i) {
    const to = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: s.years.length - 1 }[e.key]
    if (to === undefined || !s.years[to]) return
    e.preventDefault(); spot = to; plot.children[to].focus()
  }
  async function remove(v) { await api('/views/' + v.id, 'DELETE').catch(e => toast(e.message)); refresh() }
</script>

<div class="home">
  <header>
    <h2>{num(s.total)} Tamil Nadu companies</h2>
    <p>{num(s.active)} are active, {num(s.fin)} have financial figures, and {num(s.recent)} were incorporated in the last 12 months.</p>
  </header>

  <section class="years" aria-label="Companies by incorporation year">
    <p class="read"><b>{read[0]}</b> {num(read[1])} companies incorporated{at === null ? ', the most in any year' : read[0] === s.years.at(-1)[0] ? ' so far' : ''}</p>
    <div class="plot" bind:this={plot} role="group" aria-label="Choose a year" onpointerleave={() => at = null}>
      {#each s.years as [y, n], i (y)}
        <button class:peak={y === s.peak[0]} tabindex={i === (spot ?? s.years.length - 1) ? 0 : -1} aria-label="{y}: {num(n)} companies"
          onpointerenter={() => at = i} onfocus={() => at = i} onblur={() => at = null} onkeydown={e => move(e, i)} onclick={() => open(y)}><i style="height:{n / s.peak[1] * 100}%"></i></button>
      {/each}
    </div>
    <div class="axis mut">{#each s.years as [y] (y)}<span>{#if y % 10 === 0 || y === FROM}<em>{y}</em>{/if}</span>{/each}</div>
    <p class="mut">Choose a year to list its companies. {num(s.early)} from before {FROM} are not drawn.</p>
  </section>

  <div class="cols">
    <section class="card pad cards">
      <h3>Start with</h3>
      {#each starts as [title, n, act]}<button class="item" onclick={act}><span>{title}</span><span>{n}</span></button>{/each}
      <button class="item" onclick={() => go('ipo')}><span>IPO pipeline</span><span class="mut">CODISSIA</span></button>
      <p class="mut">Mainboard and SME scale are a rough screen on one year of figures.</p>
    </section>
    <section class="card pad">
      <h3>Largest districts</h3>
      {#each s.districts as [d, n] (d)}
        <button class="item bar" onclick={() => go('companies', { sel: { district: [d] } })}><span>{d}</span><span>{num(n)}</span><i style="width:{n / s.districts[0][1] * 100}%"></i></button>
      {/each}
      <p class="mut">Chennai data may be incomplete.</p>
    </section>
    <section class="card pad">
      <h3>Saved views</h3>
      {#each views as v (v.id)}
        <div class="view"><button class="link" onclick={() => go('companies', v.state)}>{v.name}</button>
          {#if v.shared}<span class="mut">shared</span>{/if}
          {#if v.owner === app.me.email || app.me.role === 'admin'}<button class="mut del" onclick={() => remove(v)} aria-label="Delete {v.name}">Delete</button>{/if}</div>
      {:else}<p class="mut">Filter the company list, then choose Save view to keep it here.</p>{/each}
    </section>
  </div>
</div>

<style>
  .home{padding:26px var(--page) 32px;display:flex;flex-direction:column;gap:26px;max-width:1920px}
  p{margin:0}
  h2{font-size:clamp(26px,3vw,38px);font-weight:700;font-stretch:112%}
  header p{font-size:17px;margin-top:5px;max-width:75ch}
  .read{font-size:17px;margin-bottom:8px}.read b{font-size:19px;margin-right:5px}
  .plot{display:flex;height:clamp(130px,24svh,220px)}
  .plot button{flex:1;min-width:0;height:100%;display:flex;align-items:flex-end;padding:0 1px}
  .plot i{display:block;width:100%;min-height:1px;background:var(--light)}
  .plot .peak i{background:var(--acc)}
  .plot button:hover i,.plot button:focus-visible i{background:var(--strong)}
  .axis{display:flex;border-top:1px solid var(--strong);height:24px;margin-bottom:4px}
  .axis span{flex:1;min-width:0;position:relative}.axis em{position:absolute;left:1px;top:3px;font-style:normal}
  .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:26px 40px}
  .item{display:flex;justify-content:space-between;gap:12px;width:calc(100% + 16px);margin:0 -8px;padding:5px 8px;border-radius:4px;font-weight:550}
  .item:hover{background:var(--soft)}.item span:first-child{overflow:hidden;text-overflow:ellipsis}
  .bar{position:relative;padding-bottom:9px}.bar i{position:absolute;left:8px;bottom:4px;height:4px;background:var(--mid);max-width:calc(100% - 16px)}
  .cols p{margin-top:8px}
  .view{display:flex;gap:12px;align-items:baseline;padding:4px 0}.view .link{overflow:hidden;text-overflow:ellipsis}.del{margin-left:auto}.del:hover{text-decoration:underline}
</style>
