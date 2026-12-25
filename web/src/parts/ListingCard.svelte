<script>
  import { api } from '../lib/api.js'
  import { app, openProfile, openCompare } from '../lib/state.svelte.js'
  import { money, num, date } from '../lib/format.js'

  let { r, rows } = $props()
  const id = x => x.board + x.sno
  const n1 = v => v === null || v === undefined ? 'n/a' : v.toLocaleString('en-IN', { maximumFractionDigits: 1 })
  const cr = v => v === null ? 'n/a' : `₹${n1(v)} Cr`
  const median = xs => { const v = xs.filter(x => x !== null && x > 0).sort((a, b) => a - b), n = v.length
    return n ? (n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2) : null }

  // others on the same board in the same Apollo sector, else in the same sector
  let key = $derived(r.industry ? 'industry' : r.sector ? 'sector' : null)
  let group = $derived(key ? rows.filter(x => x.board === r.board && x[key] === r[key]) : [])
  let others = $derived(group.filter(x => id(x) !== id(r)))
  let near = $derived([...others].filter(x => x.size !== null)
    .sort((a, b) => Math.abs(a.size - (r.size ?? 0)) - Math.abs(b.size - (r.size ?? 0))).slice(0, 5))
  let banked = $derived(r.banker ? rows.filter(x => x.banker === r.banker).length - 1 : 0)
  const stats = k => {
    const mid = median(group.map(x => x[k])), rank = r[k] === null ? null : 1 + group.filter(x => x[k] !== null && x[k] > r[k]).length
    return { mid, rank, n: group.filter(x => x[k] !== null).length, top: Math.max(r[k] ?? 0, mid ?? 0) || 1 }
  }

  let company = $state.raw(null), error = $state('')
  $effect(() => {
    app.rev
    if (r.company_id) api('/companies/' + r.company_id).then(x => { company = x.company; error = '' }).catch(e => error = e.message)
  })
  const go = x => app.cards.push(id(x))
  const close = () => app.cards = []
</script>

<div class="fade-in">
<button class="shade" aria-label="Close" onclick={close}></button>
<aside aria-label="Listing details">
  <div class="top">
    <div style="min-width:0"><h2>{r.name}</h2>
      <div class="row mut"><span class="badge">{r.board}</span>{#if r.exchange}<span>{r.exchange}</span>{/if}<span>Listed {date(r.listed_on)}</span></div></div>
    <div class="row" style="flex:none;flex-wrap:nowrap">{#if app.cards.length > 1}<button class="btn" title="Esc" onclick={() => app.cards.pop()}>‹ Back</button>{/if}<button class="btn" onclick={close}>Close</button></div>
  </div>
  <div class="content">
    <div class="tiles">
      {#each [['size', 'IPO size', cr], ['pe', 'P/E ratio', n1]] as [k, label, show]}
        {@const s = stats(k)}
        <section class="card pad">
          <span class="mut">{label}</span><b class="big">{show(r[k])}</b>
          {#if s.n >= 5 && s.mid !== null}
            {#each [['a', 'This IPO', r[k]], ['b', 'Median', s.mid]] as [c, l, v]}
              <div class="line"><span class="mut">{l}</span><span>{show(v)}</span><div class="track"><i class={c} style="width:{v > 0 ? v / s.top * 100 : 0}%"></i></div></div>
            {/each}
            {#if s.rank}<p class="mut">{num(s.rank)} of {num(s.n)} by {label === 'IPO size' ? 'size' : 'P/E'}, largest first</p>{/if}
          {:else}<p class="mut">Too few similar listings to compare.</p>{/if}
        </section>
      {/each}
    </div>
    {#if key}<p class="mut">Medians and ranks are among {num(group.length)} {r.board} listings in {r[key]}.</p>{/if}

    <h3>About the listing</h3>
    <dl>
      {#each [['Apollo sector', r.industry], ['Sector', r.sector], ['Sub sector', r.subsector], ['Location', r.location], ['State', r.state], ['Merchant banker', r.banker]] as [l, v]}
        <dt>{l}</dt><dd>{v || 'n/a'}{#if l === 'Merchant banker' && banked > 0}<span class="mut">{' · '}{num(banked)} other listing{banked === 1 ? '' : 's'} in this file</span>{/if}</dd>
      {/each}
    </dl>

    <h3>Company record</h3>
    {#if !r.company_id}<p class="card pad mut">This listing isn't linked to a company in the database, so there are no financials for it.</p>
    {:else if error}<p class="card pad">Could not load the company: {error}</p>
    {:else if !company}<p class="mut">Loading…</p>
    {:else}
      <div class="keys">
        {#each [['Revenue', money(company.revenue)], ['Net profit', money(company.profit)], ['EBITDA', money(company.ebitda)], ['Employees', company.employees ? num(company.employees) : 'n/a']] as [l, v]}
          <div class="card"><span class="mut">{l}</span><b>{v}</b></div>
        {/each}
      </div>
      <div class="row"><button class="btn primary" onclick={() => openProfile({ id: company.id })}>Open full profile</button>
        <button class="btn" onclick={() => openCompare(company.id)}>Compare</button></div>
    {/if}

    {#if near.length}
      <h3>Similar-sized listings in this sector</h3>
      <div class="card near">
        {#each near as x (id(x))}<button onclick={() => go(x)}><span>{x.name}</span><span class="mut">{cr(x.size)} · {x.listed_on?.slice(0, 4) ?? 'n/a'}</span></button>{/each}
      </div>
    {/if}
  </div>
</aside>
</div>

<style>
  .shade{position:fixed;inset:0;height:100svh;z-index:15;--fade:oklch(25% .07 var(--h) / .55);background:linear-gradient(to left,var(--fade) var(--ease),oklch(25% .07 var(--h) / .12))}
  aside{position:fixed;inset:0 0 auto auto;height:100svh;width:min(640px,94vw);background:var(--bg);z-index:16;display:flex;flex-direction:column;box-shadow:var(--shadow)}
  .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:14px var(--g);background:var(--card);border-bottom:1px solid var(--line);overflow-wrap:anywhere}
  h2,h3,p{margin:0}h3{margin-top:6px}
  .content{overflow:hidden auto;padding:14px var(--g);display:flex;flex-direction:column;gap:10px}.content>*{flex-shrink:0;min-width:0}
  .tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:10px}
  .big{display:block;font-size:21px}
  .line{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 8px;margin-top:8px}
  .track{grid-column:1/-1;height:8px;background:var(--head);border-radius:4px;overflow:hidden}.track i{display:block;height:100%;border-radius:4px}
  i.a{background:var(--strong)}i.b{background:oklch(82% .06 var(--h))}
  .tiles p{margin-top:8px}
  dl{display:grid;grid-template-columns:minmax(0,140px) minmax(0,1fr);margin:0;background:var(--card);border-radius:8px}
  dt,dd{margin:0;padding:6px var(--g);border-bottom:1px solid var(--line);min-width:0;overflow-wrap:anywhere}dt{color:var(--mut)}
  .keys{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:8px}
  .keys div{display:flex;flex-direction:column;padding:8px 12px;min-width:0}.keys b{font-size:17px;overflow-wrap:anywhere}
  .near button{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 12px;width:100%;padding:8px var(--g);text-align:left;white-space:normal}
  .near button:hover{background:var(--head)}
</style>
