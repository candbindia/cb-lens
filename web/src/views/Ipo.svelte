<script module>
  // kept while a company page is open, so Back finds the same rows
  const kept = $state({ q: '', pick: '', sector: '', unmatched: false, sort: ['revenue', true], top: 0 })
</script>

<script>
  import { tick } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { D } from '../lib/store.js'
  import { app, toast, openProfile, rest, openAdmin } from '../lib/state.svelte.js'
  import { num, pct } from '../lib/format.js'
  import { STAGE } from '../lib/look.js'
  import { tip } from '../lib/tip.js'
  import Skeleton from '../parts/Skeleton.svelte'

  let rows = $state.raw([]), loaded = $state(false), wrap = $state()
  // reload when anyone's edit arrives
  $effect(() => { app.rev; page('/ipo', r => { rows = r; if (!loaded) { loaded = true; tick().then(() => { if (kept.top) wrap?.closest('main').scrollTo(0, kept.top); kept.top = 0 }) } }).catch(e => toast(e.message)) })
  const ROUTES = ['Mainboard – Profitability Route', 'BSE SME', 'NSE Emerge (SME)'], REST = ['Not Eligible', 'Insufficient Data', '']
  const label = v => v ? STAGE[v]?.[0] || v : 'No figures yet'
  let count = $derived(Object.fromEntries([...ROUTES, ...REST].map(v => [v, rows.filter(r => r.verdict === v).length])))
  let have = $derived(rows.length - count['']), fit = $derived(ROUTES.reduce((a, v) => a + count[v], 0))
  const choose = v => kept.pick = kept.pick === v ? '' : v
  // '' already means "all", so companies without figures get their own word
  const word = v => v || 'none'
  let shown = $derived.by(() => {
    const [k, desc] = kept.sort, s = desc ? -1 : 1, t = kept.q.trim().toLowerCase()
    return rows.filter(r => (!kept.pick || word(r.verdict) === kept.pick) && (!kept.sector || r.sector === kept.sector) && (!kept.unmatched || !r.company_id) && (r.name + ' ' + (r.cin || '')).toLowerCase().includes(t))
      .sort((a, b) => a[k] === null ? (b[k] === null ? 0 : 1) : b[k] === null ? -1 : a[k] < b[k] ? -s : a[k] > b[k] ? s : 0)
  })
  let sectors = $derived([...new Set(rows.map(r => r.sector).filter(Boolean))].sort())
  let team = $derived.by(() => { app.rev; return D.columns.filter(c => c.type !== 'notes') })
  const by = k => kept.sort = [k, kept.sort[0] === k ? !kept.sort[1] : !['name', 'verdict'].includes(k)]
  const cr = v => v === null ? 'n/a' : '₹' + v.toLocaleString('en-IN', { maximumFractionDigits: 1 }) + ' Cr'
  const CHECKS = [['ebitda', 'EBITDA'], ['networth', 'Net worth'], ['assets', 'Assets'], ['capital', 'Capital']]
  const MARK = { yes: ['✓', 'met'], no: ['✕', 'not met'], '?': ['?', 'not on record'], '': ['–', 'not needed for this route'] }
  // the one thing a phone shows about the checks: what fails, else what is missing
  function note(r) {
    if (!r.marks) return 'No figures yet'
    const names = s => CHECKS.filter(c => r.marks[c[0]] === s).map(c => c[1])
    const no = names('no'), q = names('?')
    return no.length ? no.join(' and ') + ' not met' : q.length ? q.join(' and ') + ' not on record' : 'All checks met'
  }
  const open = r => { kept.top = wrap.closest('main').scrollTop; openProfile(r.company_id ? { id: r.company_id, part: 'ipo' } : { cod: r.id }) }
  async function download() {
    try {
      const blob = await api('/ipo/export', 'POST', { ids: shown.map(r => r.id) }, true), a = document.createElement('a')
      a.href = URL.createObjectURL(blob); a.download = 'ipo-pipeline.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    } catch (e) { toast(e.message) }
  }
</script>

<div class="wrap" bind:this={wrap}>
  <div class="tools"><h1>IPO pipeline</h1><span class="mut">CODISSIA companies, screened on three years of figures with your team's rules</span><span class="grow"></span>
    {#if app.me.role === 'admin'}<button class="btn" onclick={() => openAdmin('rules')}>IPO rules</button>{/if}
    <button class="btn" disabled={!app.me.can_export || !shown.length} title={app.me.can_export ? 'The rows below, as an Excel file' : 'Ask your Admin to turn on export for you'} onclick={download}>Export {num(shown.length)}</button></div>
  {#if !loaded}<div class="box"><Skeleton tiles={0} rows={12} /></div>
  {:else if !rows.length}<div class="box"><b>No companies in the pipeline yet</b><p>They appear once the CODISSIA file is loaded, or when someone adds three-year figures on a company page.</p></div>
  {:else}
  <section class="box funnel"><h3>How far the {num(rows.length)} companies get</h3>
    <div class="step"><span>In the pipeline</span><div><i class="all" style="width:100%"></i></div><b>{num(rows.length)}</b><span class="mut say"></span></div>
    <div class="step"><span>Have figures</span><div><i class="have" style="width:{have / rows.length * 100}%"></i></div><b>{num(have)}</b><span class="mut say">{num(count[''])} need figures before they can be screened</span></div>
    <div class="step"><span>Fit a route</span><div>{#each ROUTES as v, i}{#if count[v]}<button class="r{i}" style="width:{count[v] / rows.length * 100}%" aria-label="{label(v)}: {count[v]}" onclick={() => choose(v)} use:tip={`${label(v)}: ${count[v]}`}></button>{/if}{/each}</div><b>{num(fit)}</b>
      <span class="say key">{#each ROUTES as v, i}<span><i class="r{i}"></i>{label(v)} {num(count[v])}</span>{/each}</span></div>
  </section>

  <section class="box list">
    <div class="tabs">{#each [['', 'All', rows.length], ...[...ROUTES, ...REST].map(v => [word(v), label(v), count[v]])].filter(x => x[2] || x[0] === kept.pick) as [v, l, n] (v)}<button class:on={kept.pick === v} aria-pressed={kept.pick === v} onclick={() => kept.pick = v}>{l} <small>{num(n)}</small></button>{/each}</div>
    <div class="find"><input type="search" placeholder="Find a company" aria-label="Find a company" bind:value={kept.q}>
      <select bind:value={kept.sector} aria-label="Sector"><option value="">All sectors</option>{#each sectors as x}<option>{x}</option>{/each}</select>
      <label title="Not found in the main company list, so there is no capital or district for them"><input type="checkbox" bind:checked={kept.unmatched}> Not linked to a company page ({num(rows.filter(r => !r.company_id).length)})</label>
      <span class="grow"></span><span class="key mut">{#each ['yes', '?', 'no', ''] as m}<span><b class="m{m === '?' ? 'q' : m}">{MARK[m][0]}</b>{m ? MARK[m][1] : 'not needed'}</span>{/each}</span></div>
    <table class="plain" class:mine={team.length}><thead><tr>
      {#snippet head(k, l, cls)}<th class={cls}><button class:sorted={kept.sort[0] === k} onclick={() => by(k)}>{l}{kept.sort[0] === k ? (kept.sort[1] ? ' ↓' : ' ↑') : ''}</button></th>{/snippet}
      {@render head('name', 'Company', 'c-name')}{@render head('verdict', 'Route', 'c-route')}{#each CHECKS as [k, l]}<th class="mark">{l}</th>{/each}
      {@render head('revenue', 'Revenue, 3 years', 'c-rev')}{@render head('growth', 'Growth', 'r num growth')}{@render head('ebitda_margin', 'EBITDA margin', 'r num em')}{@render head('pat_margin', 'Profit margin', 'r num pm')}
      {#each team as c (c.key)}<th class="team">{c.label}</th>{/each}</tr></thead>
      <tbody>{#each shown as r (r.id)}
        {@const hi = Math.max(...r.years.map(v => v || 0), 1e-9)}
        <tr><td class="c-name"><button class="link" onpointerenter={() => rest(r.company_id)} onpointerleave={() => rest()} onclick={() => open(r)}>{r.name}</button><small class="mut">{r.sector || ''}{!r.company_id ? (r.sector ? ', not linked' : 'Not linked') : ''}</small><small class="mut ph">{note(r)}</small></td>
          <td class="c-route"><span class="tag {STAGE[r.verdict]?.[1] || ''}">{label(r.verdict)}</span><b class="ph">{r.revenue === null ? '' : cr(r.revenue)}</b></td>
          {#each CHECKS as [k, l]}{@const m = r.marks?.[k]}<td class="mark">{#if r.marks}<b class="m{m === '?' ? 'q' : m}" aria-label="{l}: {MARK[m][1]}" use:tip={k === 'capital' && r.capital ? `Capital: ${r.capital}` : `${l}: ${MARK[m][1]}`}>{MARK[m][0]}</b>{/if}</td>{/each}
          <td class="c-rev">{#if r.revenue !== null || r.years.some(v => v)}<div class="years" use:tip={['FY24', 'FY25', 'FY26'].map((y, i) => `${y} ${cr(r.years[2 - i])}`).join(', ')}><i style="height:{(r.years[2] || 0) / hi * 26}px"></i><i style="height:{(r.years[1] || 0) / hi * 26}px"></i><i style="height:{(r.years[0] || 0) / hi * 26}px"></i><span>{cr(r.revenue)}</span></div>{:else}<span class="mut">n/a</span>{/if}</td>
          {#each [['growth', 'growth'], ['ebitda_margin', 'em'], ['pat_margin', 'pm']] as [k, cls]}<td class="r num {cls}" class:mut={r[k] === null} class:down={r[k] < 0}>{pct(r[k])}</td>{/each}
          {#each team as c (c.key)}<td class="team">{r.custom[c.key] ?? ''}</td>{/each}</tr>
      {:else}<tr><td colspan={10 + team.length} class="none"><b>No companies match</b> <button class="link" onclick={() => Object.assign(kept, { q: '', pick: '', sector: '', unmatched: false })}>Clear all</button></td></tr>{/each}</tbody></table>
  </section>{/if}
</div>

<style>
  .wrap{container-type:inline-size;padding:13px var(--page) 26px;display:grid;gap:14px}p{margin:4px 0 0}
  .tools{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}.grow{flex:1}
  .funnel{display:grid;gap:9px}.funnel h3{margin:0 0 3px}
  .step{display:grid;grid-template-columns:112px minmax(0,1fr) 44px minmax(0,380px);gap:14px;align-items:center}.step>span:first-child{font-weight:500}.step b{font-size:17px}
  .step div{display:flex;gap:2px;height:26px}.step div>*{height:100%;min-width:3px}.all{background:#C9D3DE}.have{background:var(--mid)}
  .r0{background:var(--strong)}.r1{background:var(--hot)}.r2{background:#F6BE92}.step button:hover{box-shadow:inset 0 0 0 2px var(--ink)}
  .key{display:flex;flex-wrap:wrap;gap:2px 14px}.key i{display:inline-block;width:11px;height:11px;margin-right:6px}.key b{margin-right:6px;font-size:14px;padding:0 6px}
  .list{padding:0;overflow:clip}.tabs{display:flex;flex-wrap:wrap;gap:4px 6px;padding:10px 12px 0}.tabs button{padding:5px 11px;border-radius:4px;font-weight:500}.tabs button:hover{background:var(--soft)}.tabs small{color:var(--mut);font-weight:400;margin-left:3px}.tabs .on{background:var(--strong);color:#fff}.tabs .on small{color:#fff}
  .find{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;padding:10px 12px}.find label{display:flex;gap:8px;align-items:center}.find input[type=search]{width:240px}.find .key{font-size:13px}
  thead th{border-top:1px solid var(--line);position:sticky;top:0;z-index:1}.sorted{color:var(--ink)}
  td{vertical-align:middle!important}.c-name small{display:block}.c-name .link{overflow-wrap:anywhere}.c-route{width:136px}.mark{width:92px;text-align:center!important}.c-rev{width:180px}
  .mark b,.key b{display:inline-block;min-width:26px;text-align:center;border-radius:3px;font-weight:700}
  .myes{background:var(--good-bg);color:var(--good-ink)}.mno{background:var(--bad-bg);color:var(--bad-ink)}.mq{background:var(--hot-bg);color:var(--hot-ink)}.m{color:var(--mut)}
  .years{display:flex;align-items:flex-end;gap:3px;height:26px;white-space:nowrap}.years i{width:14px;background:var(--mid)}.years i:first-child{background:var(--light)}.years i:nth-child(3){background:var(--strong)}.years span{margin-left:7px;align-self:center;font-weight:500}
  .num{width:122px;white-space:nowrap}.growth{width:92px}.down{color:var(--bad-ink)}.none{padding:26px 14px!important}.c-name .ph,.ph{display:none}
  /* team columns take the room of two others before anything gets squeezed */
  @container (max-width:1500px){.mine .em,.mine .growth{display:none}}
  @container (max-width:1180px){.team,.em,.growth{display:none}.mark{width:84px}}
  @container (max-width:1000px){.num{display:none}}
  @container (max-width:900px){.mark{width:66px;padding-left:4px!important;padding-right:4px!important}.c-rev{width:162px}.step{grid-template-columns:108px minmax(0,1fr) 40px}.say{grid-column:2/-1;margin-top:-4px}.say:empty{display:none}}
  @container (max-width:720px){.c-route{width:118px}}
  @container (max-width:600px){.mark,.c-rev{display:none}.c-name{width:auto}.c-route{width:128px;text-align:right!important}.ph,.c-name .ph{display:block}.ph{margin-top:4px;font-weight:500}.find input[type=search],.find select{width:100%}.find .key{display:none}.tools .mut{order:9}}
</style>
