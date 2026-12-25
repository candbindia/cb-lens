<script>
  import { api } from '../lib/api.js'
  import { D } from '../lib/store.js'
  import { app, toast, openProfile } from '../lib/state.svelte.js'
  import { num, pct } from '../lib/format.js'
  import Skeleton from '../parts/Skeleton.svelte'

  let rows = $state.raw([]), loaded = $state(false), q = $state(''), pick = $state(''), sector = $state(''), unmatched = $state(false), sort = $state(['pat_margin', true])
  // reload when anyone's edit arrives
  $effect(() => { app.rev; api('/ipo').then(r => { rows = r; loaded = true }).catch(e => toast(e.message)) })
  const ORDER = ['Mainboard – Profitability Route', 'BSE SME', 'NSE Emerge (SME)', 'Not Eligible', 'Insufficient Data', 'No figures yet']
  const label = r => r.verdict || 'No figures yet'
  let tally = $derived(ORDER.map(v => [v, rows.filter(r => label(r) === v).length]))
  let shown = $derived.by(() => {
    const [k, desc] = sort, s = desc ? -1 : 1, t = q.toLowerCase()
    return rows.filter(r => (!pick || label(r) === pick) && (!sector || r.sector === sector) && (!unmatched || !r.company_id) && (r.name + ' ' + (r.cin || '')).toLowerCase().includes(t))
      .sort((a, b) => a[k] === null ? 1 : b[k] === null ? -1 : a[k] < b[k] ? -s : a[k] > b[k] ? s : 0)
  })
  let sectors = $derived([...new Set(rows.map(r => r.sector).filter(Boolean))].sort())
  let team = $derived.by(() => { app.rev; return D.columns.filter(c => c.type !== 'notes') })
  const by = k => sort = [k, sort[0] === k ? !sort[1] : k !== 'name']
  const cr = v => v === null ? 'n/a' : '₹' + v.toLocaleString('en-IN') + ' Cr'
</script>

<div class="wrap">
  <div class="row"><h2>IPO pipeline</h2><span class="mut">CODISSIA companies, screened with your team's rules on three years of figures.</span></div>
  {#if !loaded}<Skeleton tiles={6} rows={10} />{:else}
  <div class="tiles">
    {#each tally as [v, n]}<button class="card pad" class:on={pick === v} onclick={() => pick = pick === v ? '' : v}><b>{num(n)}</b><span>{v}</span></button>{/each}
  </div>
  <div class="row"><input type="search" placeholder="Find a company" bind:value={q}>
    <select bind:value={sector} aria-label="CODISSIA sector"><option value="">All sectors</option>{#each sectors as x}<option>{x}</option>{/each}</select>
    <label class="row"><input type="checkbox" bind:checked={unmatched}> Unmatched only ({num(rows.filter(r => !r.company_id).length)})</label><span class="mut">{num(shown.length)} shown</span></div>
  <div class="card scroll">
    <table class="plain">
      <thead><tr>
        {#each [['name', 'Company'], ['verdict', 'Verdict'], ['status', 'Status'], ['revenue', 'Revenue FY26'], ['growth', 'Revenue growth'], ['ebitda_margin', 'EBITDA margin'], ['pat_margin', 'Profit margin']] as [k, l]}
          <th><button onclick={() => by(k)}>{l}{sort[0] === k ? (sort[1] ? ' ↓' : ' ↑') : ''}</button></th>{/each}
        {#each team as c}<th>{c.label}</th>{/each}
      </tr></thead>
      <tbody>
        {#each shown as r (r.id)}
          <tr>
            <td><button class="link" onclick={() => openProfile(r.company_id ? { id: r.company_id, tab: 'IPO' } : { cod: r.id })}>{r.name}</button>
              {#if !r.company_id}<span class="badge warn">unmatched</span>{/if}</td>
            <td>{label(r)}{#if r.capital.startsWith('Above')} <span class="badge warn">{r.capital}</span>{/if}</td>
            <td>{#if r.status}<span class="badge" class:good={r.status === 'Eligible'} class:warn={r.status.includes('not verified')}>{r.status}</span>{/if}</td>
            <td class="r">{cr(r.revenue)}</td><td class="r">{pct(r.growth)}</td><td class="r">{pct(r.ebitda_margin)}</td><td class="r">{pct(r.pat_margin)}</td>
            {#each team as c}<td>{r.custom[c.key] ?? ''}</td>{/each}
          </tr>
        {:else}<tr><td colspan="7" class="mut">{loaded ? 'Nothing matches.' : 'Loading…'}</td></tr>{/each}
      </tbody>
    </table>
  </div>
  {/if}
</div>

<style>
  .wrap{padding:var(--g);display:flex;flex-direction:column;gap:12px}
  .tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:12px}
  .tiles button{display:flex;flex-direction:column;text-align:left;min-width:0}.tiles span{overflow:hidden;text-overflow:ellipsis}.tiles b{font-size:21px}
  .tiles button:hover{background:var(--head)}
  .tiles .on{background:var(--acc);border-color:var(--acc);color:#fff}
  .scroll{overflow:hidden}
  th:first-child{width:24%}th:nth-child(2){width:18%}
  @media (max-width:700px){.scroll :global(tr>:nth-child(n+4):not([colspan])){display:none}th:first-child{width:40%}th:nth-child(2){width:32%}.scroll :global(.badge){white-space:normal}}
</style>
