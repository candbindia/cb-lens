<script>
  // India's listings at a glance. Every bar sets the matching filter. A chart ignores its own filter, so the other bars stay to choose from.
  import { num } from '../lib/format.js'
  import { tip } from '../lib/tip.js'
  let { rows, maps, picked, onpick } = $props()
  const B = ['SME', 'Mainboard']
  const top = (key, n) => [...maps[key]].filter(d => d[0]).map(([k, x]) => ({ k, x, n: x[0] + x[1] })).sort((a, b) => picked[key].includes(b.k) - picked[key].includes(a.k) || b.n - a.n).slice(0, n)
  const dim = (key, k) => picked[key].length && !picked[key].includes(k)
  // every year in the range is drawn, so a year without listings shows as a gap
  let years = $derived.by(() => {
    const m = top('year', 99), by = Object.fromEntries(m.map(d => [d.k, d])), all = m.map(d => +d.k)
    return all.length ? Array.from({ length: Math.max(...all) - Math.min(...all) + 1 }, (_, i) => { const k = String(Math.min(...all) + i); return by[k] || { k, x: [0, 0], n: 0 } }) : []
  })
  let tallest = $derived(Math.max(1, ...years.map(d => d.n)))
  // P/E in steps of 5, everything from 60 up together. Zero or below means a loss at listing, so it is left out.
  let pe = $derived(B.map(b => {
    const v = rows.filter(r => r.board === b && r.pe > 0).map(r => r.pe).sort((a, b) => a - b), n = v.length, bins = Array(13).fill(0)
    for (const x of v) bins[Math.min(12, Math.floor(x / 5))]++
    return { b, n, bins, hi: Math.max(1, ...bins), mid: n ? (n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2) : null }
  }).filter(p => p.n))
  const say = d => `${d.k}: ${num(d.x[0])} SME, ${num(d.x[1])} Mainboard`
  const short = s => s.replace(/ (Private|Pvt\.?)? ?(Limited|Ltd\.?)$/i, '')
</script>

{#snippet key()}<span class="key"><span><i class="sme"></i>SME</span><span><i class="mb"></i>Mainboard</span></span>{/snippet}
{#snippet ranked(title, k)}
  {@const data = top(k, 7)}{@const hi = Math.max(1, ...data.map(d => d.n))}
  <section class="box"><div class="hd"><h3>{title}</h3>{@render key()}</div>
    {#each data as d (d.k)}<button class="line" class:dim={dim(k, d.k)} aria-pressed={picked[k].includes(d.k)} onclick={() => onpick(k, d.k)} use:tip={say(d)}><span class="l">{short(d.k)}</span><span class="bar">{#if d.x[0]}<i class="sme" style="width:{d.x[0] / hi * 100}%"></i>{/if}{#if d.x[1]}<i class="mb" style="width:{d.x[1] / hi * 100}%"></i>{/if}</span><b>{num(d.n)}</b></button>{/each}</section>
{/snippet}

<div class="grid">
  <section class="box wide"><div class="hd"><h3>Listings each year</h3>{@render key()}</div>
    <div class="cols">{#each years as d, i (d.k)}<button aria-pressed={picked.year.includes(d.k)} disabled={!d.n} class:dim={dim('year', d.k)} aria-label={say(d)} onclick={() => onpick('year', d.k)} use:tip={say(d)}><b class="v">{d.n ? num(d.n) : ''}</b>{#if d.x[1]}<i class="mb" style="height:{d.x[1] / tallest * 118}px"></i>{/if}{#if d.x[0]}<i class="sme" style="height:{d.x[0] / tallest * 118}px"></i>{/if}<span class="x" class:skip={(years.length - 1 - i) % 2} class:skip4={(years.length - 1 - i) % 4}>{d.k}</span></button>{/each}</div>
  </section>
  <section class="box"><div class="hd"><h3>P/E at listing</h3><span class="mut">Share of listings</span></div>
    {#each pe as p (p.b)}<div class="pe"><span><b>{p.b}</b><small class="mut">median {p.mid.toLocaleString('en-IN', { maximumFractionDigits: 1 })}</small></span>
      <div class="bins">{#each p.bins as v, i}<span use:tip={`P/E ${i === 12 ? '60 and over' : `${i * 5} to ${i * 5 + 5}`}: ${num(v)} listings, ${Math.round(v / p.n * 100)}%`}><i class={p.b === 'SME' ? 'sme' : 'mb'} style="height:{v / p.hi * 100}%"></i></span>{/each}</div></div>
    {:else}<p class="mut">No P/E on record here.</p>{/each}
    {#if pe.length}<div class="scale mut"><span>0</span><span>15</span><span>30</span><span>45</span><span>60+</span></div>{/if}
  </section>
  {@render ranked('Top cities', 'location')}{@render ranked('Top sectors', 'industry')}{@render ranked('Top bankers', 'banker')}
</div>

<style>
  .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.wide{grid-column:span 2}
  .hd{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:baseline;justify-content:space-between;margin-bottom:8px}.hd h3{margin:0}
  .key{display:flex;gap:12px;color:var(--mut);font-size:13px}.key i{display:inline-block;width:11px;height:11px;margin-right:6px}
  .sme{background:var(--hot)}.mb{background:var(--strong)}
  .cols{display:flex;gap:3px;align-items:flex-end;height:168px}
  .cols button{flex:1;min-width:0;display:flex;flex-direction:column;align-items:stretch;justify-content:flex-end;gap:2px;height:100%;border-radius:3px;color:inherit}
  .cols button:hover:not(:disabled),.line:hover,.cols [aria-pressed=true],.line[aria-pressed=true]{background:var(--soft)}.cols button:disabled{cursor:default}.dim i{opacity:.35}
  .v,.x{text-align:center;font-size:13px;font-stretch:80%}.x{color:var(--mut);padding-top:3px}
  .pe{display:grid;grid-template-columns:84px minmax(0,1fr);gap:12px;align-items:end;margin-top:6px}.pe small{display:block}
  .bins{display:flex;gap:2px;height:60px;border-bottom:1px solid #8895A3}.bins span{flex:1;display:flex;align-items:flex-end}.bins span:hover{background:var(--soft)}.bins i{width:100%}
  .scale{display:flex;justify-content:space-between;padding:4px 0 0 96px;font-size:13px}p{margin:0}
  .line{display:grid;grid-template-columns:minmax(0,42%) minmax(0,1fr) auto;gap:10px;width:calc(100% + 16px);margin:0 -8px;padding:4px 8px;border-radius:4px;align-items:center;text-align:left}
  .l{white-space:normal;line-height:1.25;overflow-wrap:anywhere}.line b{min-width:32px;text-align:right}.bar{display:flex;gap:2px;height:13px}
  @container (max-width:980px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.x.skip{visibility:hidden}}
  @container (max-width:760px){.v{display:none}}
  @container (max-width:600px){.grid{grid-template-columns:minmax(0,1fr)}.wide{grid-column:auto}.x.skip4{visibility:hidden}.x{overflow:visible;margin:0 -8px}.cols{height:150px}}
</style>
