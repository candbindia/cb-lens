<script>
  import { api } from '../lib/api.js'
  import { D } from '../lib/store.js'
  import { app, go, openArea, toast } from '../lib/state.svelte.js'
  import { num, money, pct } from '../lib/format.js'
  import { measure, everyRow, median, top, yearNow } from '../lib/stats.js'
  import { TILES, treemap } from '../lib/map.js'
  import { shades, shadeInk } from '../lib/look.js'
  import { tip } from '../lib/tip.js'
  import Bars from '../parts/Bars.svelte'

  const REV = [1, 2, 3, 8], SHARE = [.58, .63, .67, .71]   // where one shade ends and the next begins
  let mode = $state('rev'), pick = $state(''), place = $state('Coimbatore'), width = $state(0), ipos = $state.raw(null)
  $effect(() => { app.rev; api('/listings').then(r => ipos = r).catch(e => toast(e.message)) })

  let m = $derived.by(() => { app.rev; return measure(everyRow()) })
  let sectors = $derived(top(m.sector, 14).map(([n, v]) => { const pl = m.sectorPL.get(n) || [0, 0]
    return { n, v, med: median(m.sectorRev.get(n) || []), share: pl[0] + pl[1] ? pl[0] / (pl[0] + pl[1]) : null } }))
  let sel = $derived(sectors.find(s => s.n === pick) || sectors.reduce((a, s) => (s.med || 0) > (a?.med || 0) ? s : a, sectors[0]))
  const shade = s => mode === 'rev' ? (s.med === null ? 0 : REV.filter(x => s.med / 1e7 >= x).length) : (s.share === null ? 0 : SHARE.filter(x => s.share >= x).length)
  const figure = s => mode === 'rev' ? money(s.med) : s.share === null ? 'n/a' : Math.round(s.share * 100) + '%'
  let phone = $derived(width > 0 && width < 560)
  let cells = $derived(phone ? [] : treemap(sectors, width, 466))
  // the figure shrinks with its block, so nothing is cut off
  // counts a name's lines as a browser would wrap them; what is left over is for the figure
  const lines = c => { let n = 1, at = 0; for (const w of c.n.split(' ')) { const len = w.length * 7.4; if (at && at + len > c.w - 18) { n++; at = 0 } at += len + 4 } return n }
  function size(c) { const left = c.h - 18 - lines(c) * 17; return { count: left > 42, px: Math.min(25, Math.max(13, (c.w - 18) / 4.7), Math.max(13, left - (left > 42 ? 22 : 2))) } }
  const soft = n => n.replace('Environment', 'Environ\u00ADment').replace('Hospitality', 'Hospi\u00ADtality').replace('Infrastructure', 'Infra\u00ADstructure').replace('Manufacturing', 'Manufac\u00ADturing')
  let tiles = $derived(TILES.map(([n, short, c, r]) => { const v = m.district.get(n) || 0; return { n, short: short || n, c, r, v, k: [400, 1000, 2000, 5000].filter(x => v >= x).length } }))
  let at = $derived(m.district.get(place) || 0)
  let unplaced = $derived(m.n - tiles.reduce((a, t) => a + t.v, 0))
  let years = $derived.by(() => {
    if (!ipos) return []
    const y = yearNow(), out = Array.from({ length: 10 }, (_, k) => ({ y: y - 9 + k, SME: 0, Mainboard: 0 }))
    for (const r of ipos) { const x = out[+r.listed_on?.slice(0, 4) - y + 9]; if (x) x[r.board]++ }
    return out
  })
  let peak = $derived(Math.max(1, ...years.map(x => x.SME + x.Mainboard)))
  const year = v => go('companies', { y0: v, y1: v })
</script>

<div class="wrap">
  <div class="top"><h1>Tamil Nadu company market</h1>
    <button onclick={() => go('companies', {})}><b>{num(m.n)}</b> companies</button>
    <button onclick={() => go('companies', { sel: { status: ['Active'] } })}><b>{num(m.active)}</b> active</button>
    <button onclick={() => year(String(yearNow()))}><b>{num(m.fresh)}</b> new in {yearNow()}</button>
    <button title="A rough screen on one year of figures" onclick={() => go('companies', { sel: { screen: ['Mainboard-scale', 'SME-scale'] } })}><b>{num(m.mb + m.sme)}</b> at IPO scale</button></div>

  <div class="maps">
    <section class="box sectors">
      <div class="head"><h3>Sectors</h3><span class="mut">{phone ? 'Number of companies' : 'Size is number of companies'}</span>
        <div class="seg" role="group" aria-label="Shade by">{#each [['rev', 'Median revenue'], ['share', 'Share in profit']] as [k, l]}<button aria-pressed={mode === k} onclick={() => mode = k}>{l}</button>{/each}</div></div>
      <div class="blocks" bind:clientWidth={width} style={phone ? '' : 'height:466px'}>
        {#if phone}
          {#each sectors as s (s.n)}<button class="line" aria-pressed={sel.n === s.n} onclick={() => pick = s.n}><span>{s.n}</span><i style="width:{s.v / sectors[0].v * 100}%;background:{shades[shade(s)]}"></i><b>{num(s.v)}</b><small>{figure(s)}</small></button>{/each}
        {:else}
          {#each cells as c (c.n)}{@const z = size(c)}
            <button class="cell" class:on={sel.n === c.n} aria-pressed={sel.n === c.n} title="{c.n}: {num(c.v)} companies" onclick={() => pick = c.n} ondblclick={() => openArea('sectors', c.n)}
              style="left:{c.x}px;top:{c.y}px;width:{c.w}px;height:{c.h}px;background:{shades[shade(c)]};color:{shadeInk[shade(c)]}">
              <span class="n">{soft(c.n)}</span>{#if z.count}<span>{num(c.v)}</span>{/if}<b style="font-size:{z.px}px" class:two-line={c.w < 76}>{figure(c)}</b></button>
          {/each}
        {/if}
      </div>
      <div class="legend mut"><span>{mode === 'rev' ? 'Under ₹1 Cr' : 'Under 58%'}</span><span class="ramp">{#each shades as s}<i style="background:{s}"></i>{/each}</span><span>{mode === 'rev' ? '₹8 Cr and over' : '71% and over'}</span>
        <span class="end">Top 14 sectors. A company can be in more than one.</span></div>
      {#if sel}<div class="read" aria-live="polite"><b>{sel.n}</b><span><strong>{num(sel.v)}</strong> companies</span><span><strong>{money(sel.med)}</strong> median revenue</span><span><strong>{sel.share === null ? 'n/a' : Math.round(sel.share * 100) + '%'}</strong> in profit</span>
        <button class="link" onclick={() => openArea('sectors', sel.n)}>Open this sector</button></div>{/if}
    </section>

    <section class="box districts">
      <div class="head"><h3>Districts</h3><span class="mut">Each square is one district, roughly in place</span></div>
      <div class="tiles">
        {#each tiles as t (t.n)}<button class:on={place === t.n} aria-pressed={place === t.n} aria-label="{t.n}: {num(t.v)} companies" onclick={() => place = t.n} ondblclick={() => openArea('district', t.n)} use:tip={`${t.n}: ${num(t.v)}`}
          style="grid-column:{t.c};grid-row:{t.r};background:{shades[t.k]};color:{shadeInk[t.k]}"><span>{t.short}</span><b>{num(t.v)}</b></button>{/each}
      </div>
      <div class="legend mut"><span>Under 400</span><span class="ramp">{#each shades as s}<i style="background:{s}"></i>{/each}</span><span>5,000 and over</span>{#if unplaced > 0}<span class="end">{num(unplaced)} {unplaced === 1 ? 'company has' : 'companies have'} no district.</span>{/if}</div>
      <div class="read" aria-live="polite"><b>{place}</b><span><strong>{num(at)}</strong> companies</span><span><strong>{pct(at / m.n)}</strong> of the state</span><button class="link" onclick={() => openArea('district', place)}>Open this district</button></div>
    </section>
  </div>

  <div class="two">
    <section class="box">
      <div class="head"><h3>IPOs across India</h3><span class="mut">Listings a year</span><span class="key"><i style="background:var(--hot)"></i>SME <i style="background:var(--s5)"></i>Mainboard</span></div>
      {#if ipos && !ipos.length}<p class="mut">Load the IPO file and the listings appear here.</p>
      {:else}<div class="ipos">{#each years as x (x.y)}<div use:tip={`${x.y}: ${x.SME} SME, ${x.Mainboard} Mainboard`}><b>{x.SME + x.Mainboard}</b><i style="height:{x.SME / peak * 150}px;background:var(--hot)"></i><i style="height:{x.Mainboard / peak * 150}px;background:var(--s5)"></i><span class="mut">{x.y}</span></div>{/each}</div>{/if}
    </section>
    <Bars title="New companies in Tamil Nadu" note="Incorporated each year" data={m.years()} columns last tall={150} onpick={year} />
  </div>
  <p class="mut foot">Chennai data may be incomplete. Revenue and profit are one year only unless a company is in the CODISSIA file.</p>
</div>

<style>
  .wrap{padding:16px var(--page) 26px;display:grid;gap:14px}.wrap>*{min-width:0}p{margin:0}
  .top{display:flex;flex-wrap:wrap;gap:6px 30px;align-items:baseline}.top h1{font-size:25px}.top b{font-size:17px}.top button:hover{color:var(--acc);text-decoration:underline;text-underline-offset:4px}
  .maps{display:grid;grid-template-columns:minmax(0,1.27fr) minmax(0,1fr);gap:14px}.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
  .head{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;margin-bottom:12px}.head h3{margin:0}.seg{margin-left:auto}
  .blocks{position:relative}
  .cell{position:absolute;display:flex;flex-direction:column;padding:8px;border:1px solid #fff;overflow:hidden;text-align:left;white-space:normal}
  .cell .n{font-weight:600;line-height:1.2; overflow-wrap:break-word;font-stretch:94%}.cell b{margin-top:auto;line-height:1.1;white-space:nowrap}
  .cell:hover{outline:2px solid var(--ink);outline-offset:-2px;z-index:1}.cell.on,.tiles .on{box-shadow:inset 0 0 0 3px var(--hot)}
  .cell:focus-visible,.tiles button:focus-visible{outline:3px solid var(--ink);outline-offset:-3px;z-index:2}
  .legend{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center;font-size:13px;margin-top:10px}.ramp{display:flex}.ramp i{width:30px;height:11px}.end{margin-left:auto}
  .read{display:flex;flex-wrap:wrap;gap:6px 24px;align-items:baseline;background:var(--panel);border-radius:4px;padding:10px 13px;margin-top:12px}.read>b{font-size:17px}.read .link{margin-left:auto}
  .districts{display:flex;flex-direction:column}
  .cell .two-line{white-space:normal;line-height:1.2}
  .tiles{flex:1;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));grid-auto-rows:minmax(46px,1fr);gap:3px}
  .tiles button{padding:4px 3px;font-size:13px;line-height:1.25;letter-spacing:-.02em;text-align:left;overflow:hidden;font-stretch:75%;font-weight:500}.tiles span,.tiles b{display:block}
  .tiles button:hover{outline:2px solid var(--ink);z-index:1}
  .key{margin-left:auto;font-size:13px}.key i{display:inline-block;width:11px;height:11px;margin:0 6px 0 12px}
  .ipos{display:flex;gap:8px;align-items:flex-end;min-height:190px}.ipos div{flex:1;min-width:0;text-align:center;font-size:13px}.ipos i{display:block;margin-bottom:2px}.ipos b{display:block}
  .foot{font-size:13px}
  .line{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr) 46px 64px;gap:9px;align-items:center;width:100%;padding:7px 0;text-align:left;white-space:normal;line-height:1.25}.line i{height:14px;min-width:2px}.line b,.line small{text-align:right}.line[aria-pressed=true]{font-weight:600}
  @media (max-width:1180px){.maps,.two{grid-template-columns:minmax(0,1fr)}.tiles{max-width:640px}}
  @media (max-width:560px){.tiles button{height:42px;padding:3px;font-stretch:75%}.tiles span{display:none}.tiles b{font-size:13px;text-align:center;line-height:36px}.end{margin-left:0}.read .link{margin-left:0;width:100%;text-align:left}.ipos{gap:4px}.seg{margin-left:0}}
</style>
