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
      <div class="row mut"><span class="tag {r.board === 'SME' ? 'hot' : 'blue'}">{r.board}</span>{#if r.exchange}<span>{r.exchange}</span>{/if}<span>Listed {date(r.listed_on)}</span></div></div>
    <div class="row" style="flex:none;flex-wrap:nowrap">{#if app.cards.length > 1}<button class="btn" title="Esc" onclick={() => app.cards.pop()}>‹ Back</button>{/if}<button class="btn" onclick={close}>Close</button></div>
  </div>
  <div class="content">
    <div>{#each [['size', 'Issue size', cr], ['pe', 'P/E ratio', n1]] as [k, label, show]}
      {@const s = stats(k)}{@const both = s.n >= 5 && s.mid !== null}
      <div class="cmp"><div class="hd"><b>{label}</b>{#if both && s.rank}<span class="mut">{num(s.rank)} of {num(s.n)}, largest first</span>{/if}</div>
        <span>This IPO</span><span><i class="a" style="width:{r[k] > 0 ? r[k] / s.top * 100 : 0}%"></i></span><b>{show(r[k])}</b>
        {#if both}<span class="mut">Median</span><span><i class="b" style="width:{s.mid / s.top * 100}%"></i></span><span class="v">{show(s.mid)}</span>{:else}<p class="mut">Too few similar listings to compare.</p>{/if}</div>{/each}</div>
    {#if key}<p class="mut">Compared with {num(group.length)} {r.board} listings in {r[key]}, from the same file.</p>{/if}

    <h3>About the listing</h3>
    <dl>
      {#each [['Sector', r.industry], ['Our sector', r.sector], ['Our sub-sector', r.subsector], ['City', r.location], ['State', r.state], ['Merchant banker', r.banker]].filter(x => x[1]) as [l, v]}
        <dt>{l}</dt><dd>{v}{#if l === 'Merchant banker' && banked > 0}<span class="mut">, {num(banked)} other listing{banked === 1 ? '' : 's'} in this file</span>{/if}</dd>
      {/each}
    </dl>

    <h3>Company record</h3>
    {#if !r.company_id}<p class="mut">This listing isn't linked to a company in the database, so there are no financials for it.</p>
    {:else if error}<p>Could not load the company: {error}</p>
    {:else if !company}<p class="mut">Loading…</p>
    {:else}
      <div class="keys">
        {#each [['Revenue', money(company.revenue)], ['Net profit', money(company.profit)], ['EBITDA', money(company.ebitda)], ['Employees', company.employees ? num(company.employees) : 'n/a']] as [l, v]}
          <div><span class="mut">{l}</span><b>{v}</b></div>
        {/each}
      </div>
      <div class="row"><button class="btn primary" onclick={() => openProfile({ id: company.id })}>Open full profile</button>
        <button class="btn" onclick={() => openCompare(company.id)}>Compare</button></div>
    {/if}

    {#if near.length}
      <h3>Similar-sized listings in this sector</h3>
      <div class="near">
        {#each near as x (id(x))}<button onclick={() => go(x)}><span>{x.name}</span><span class="mut">{cr(x.size)}, {x.listed_on?.slice(0, 4) ?? 'n/a'}</span></button>{/each}
      </div>
    {/if}
  </div>
</aside>
</div>

<style>
  .shade{position:fixed;inset:0;height:100svh;z-index:35;--fade:rgb(28 39 51 / .5);background:linear-gradient(to left,var(--fade) var(--ease),rgb(28 39 51 / .14))}
  aside{position:fixed;inset:0 0 auto auto;height:100svh;width:min(560px,94vw);background:var(--card);z-index:36;display:flex;flex-direction:column;box-shadow:var(--shadow)}
  .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:16px 20px 13px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.top .row{margin-top:4px}
  h2,h3,p{margin:0}h3{margin-top:14px}
  .content{overflow:hidden auto;padding:4px 20px 28px;display:flex;flex-direction:column;gap:8px}.content>*{flex-shrink:0;min-width:0}
  .cmp{display:grid;grid-template-columns:78px minmax(0,1fr) auto;gap:5px 10px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}
  .cmp .hd,.cmp p{grid-column:1/-1;display:flex;justify-content:space-between;gap:12px}.cmp i{display:block;height:12px;min-width:2px}.cmp>b,.cmp>.v{text-align:right}
  i.a{background:var(--hot)}i.b{background:var(--light)}
  dl{display:grid;grid-template-columns:minmax(0,140px) minmax(0,1fr);margin:0}
  dt,dd{margin:0;padding:5px 12px 5px 0;min-width:0;overflow-wrap:anywhere}dt{color:var(--mut)}
  .keys{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin-bottom:6px}
  .keys div{display:flex;flex-direction:column;min-width:0}.keys b{font-size:17px;overflow-wrap:anywhere}
  .near button{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 12px;width:calc(100% + 16px);margin:0 -8px;padding:7px 8px;border-radius:4px;font-weight:500;text-align:left;white-space:normal}
  .near button:hover{background:var(--soft)}
</style>
