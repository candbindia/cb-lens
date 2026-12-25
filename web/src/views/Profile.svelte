<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, sync } from '../lib/store.js'
  import { app, toast, openProfile, backProfile, closeProfile, openCompare } from '../lib/state.svelte.js'
  import { money, pct, date, num, link } from '../lib/format.js'
  import Skeleton from '../parts/Skeleton.svelte'

  const target = app.profile
  const FIELDS = [['name', 'Legal name'], ['status', 'Status at registrar'], ['entity_type', 'Entity type'], ['district', 'District'], ['city', 'City'],
    ['pin', 'PIN code'], ['address', 'Registered address'], ['emails', 'Email(s)'], ['website', 'Website'], ['sectors', 'Sector(s), comma separated'],
    ['subsectors', 'Sub-sector(s), comma separated'], ['cap', 'Paid-up capital (₹)'], ['revenue', 'Revenue (₹)'], ['profit', 'Net profit (₹)'],
    ['ebitda', 'EBITDA (₹)'], ['employees', 'Employees']]
  const READONLY = [['cin', 'CIN'], ['inc', 'Incorporated'], ['fin_date', 'Financials as on'], ['auth_cap', 'Authorised capital'], ['loans', 'Loans outstanding'],
    ['rating', 'Credit rating'], ['nic', 'Industry classification'], ['auditors', 'Auditor(s)'], ['listed', 'Listed'], ['equity', 'Equity raised'], ['source', 'Record from']]
  const GROUPS = [['Business', ['name', 'status', 'entity_type', 'sectors', 'subsectors', 'nic', 'listed']],
    ['Location and contact', ['district', 'city', 'pin', 'address', 'emails', 'website']],
    ['Money and registration', ['cap', 'auth_cap', 'revenue', 'profit', 'ebitda', 'equity', 'fin_date', 'loans', 'rating', 'employees', 'cin', 'inc', 'auditors', 'source']]]
  const HEADLINE = [['revenue', 'Revenue'], ['profit', 'Net profit'], ['ebitda', 'EBITDA'], ['cap', 'Paid-up capital'], ['employees', 'Employees'], ['inc', 'Incorporated'], ['equity', 'Equity raised']]
  const label = k => { const l = [...FIELDS, ...READONLY].find(x => x[0] === k)[1]; return editing ? l : l.replace('(s), comma separated', '').replace('(s)', '').replace(' (₹)', '') }
  const editable = k => FIELDS.some(x => x[0] === k)
  const MONEY = ['cap', 'revenue', 'profit', 'ebitda', 'auth_cap', 'loans', 'equity']
  const METRICS = [['revenue', 'Revenue'], ['ebitda', 'EBITDA'], ['pat', 'Profit after tax'], ['networth', 'Net worth'], ['nta', 'Net tangible assets'], ['debt', 'Total debt']]

  let data = $state.raw(null), tab = $state(target.tab || (target.cod ? 'IPO' : 'Overview'))
  let editing = $state(false), form = $state({}), base = {}, cin = $state(''), basis = '', error = $state('')
  let cols = $derived.by(() => { app.rev; return D.columns })

  async function fetchIt() {
    try { data = await api(target.cod ? '/codissia/' + target.cod : '/companies/' + target.id + (basis ? '?basis=' + encodeURIComponent(basis) : '')); error = '' } catch (e) { error = e.message; toast(e.message) }
  }
  onMount(fetchIt)
  // follow colleagues' edits, but never under someone's typing
  let seen = app.rev
  $effect(() => { if (app.rev !== seen && !editing) { seen = app.rev; fetchIt() } })

  let c = $derived(data?.company)
  const asText = v => v === null || v === undefined ? '' : Array.isArray(v) ? v.join(', ') : String(v)
  function startEdit() {
    base = Object.fromEntries([...FIELDS.map(([k]) => [k, asText(c[k])]), ...cols.map(x => ['custom.' + x.key, asText(c.custom[x.key])])])
    base._v = c.version
    form = { ...base }; editing = true
  }
  async function refresh() { await fetchIt(); if (await sync()) app.rev++ }
  async function save(e) {
    e.preventDefault()
    const changes = {}
    for (const k in form) if (k !== '_v' && asText(form[k]) !== base[k]) changes[k] = asText(form[k])
    if (!Object.keys(changes).length) { editing = false; return }
    try { await api('/companies/' + c.id, 'PATCH', { version: base._v, changes }); editing = false; toast('Saved') }
    catch (x) { toast(x.message); if (x.status === 409) editing = false }
    await refresh()
  }
  async function figure(cod, metric, year, input) {
    const value = input.value.trim()
    if (value === asText(cod.fin[metric]?.[year])) return
    try { await api(`/codissia/${cod.id}/fin`, 'PATCH', { metric, year, value, version: cod.version }) }
    catch (x) { toast(x.message) }
    await refresh()
  }
  async function undo(h) {
    try { await api(`/history/${h.id}/undo`, 'POST'); toast('Change undone') } catch (x) { toast(x.message) }
    await refresh()
  }
  async function linkCin(e, cod) {
    e.preventDefault()
    try { await api(`/codissia/${cod.id}/link`, 'POST', { cin }); toast('Linked'); closeProfile(); await refresh() } catch (x) { toast(x.message) }
  }
  const fieldName = f => f.startsWith('custom.') ? cols.find(x => x.key === f.slice(7))?.label || f.slice(7)
    : f.startsWith('fin.') ? `${METRICS.find(m => m[0] === f.split('.')[1])?.[1]} FY${2026 - f.split('.')[2]}`
    : FIELDS.find(x => x[0] === f)?.[1] || f
  const view = (k, v) => k === 'source' ? (v === 'funding' ? 'Funding file (not in the master database)' : 'Master database') : MONEY.includes(k) ? money(v) : k === 'inc' || k === 'fin_date' ? date(v) : asText(v) || 'n/a'
  let tabs = $derived(target.cod ? ['IPO', 'Contacts', 'History'] : ['Overview', 'IPO', 'Peers', 'Contacts', 'History'])
</script>

<div class="fade-in">
<button class="shade" aria-label="Close" onclick={closeProfile}></button>
<aside>
  {#if !data && error}<p>Could not load this company: {error}</p><div class="row"><button class="btn" onclick={fetchIt}>Try again</button><button class="btn" onclick={closeProfile}>Close</button></div>
  {:else if !data}<Skeleton tiles={4} rows={10} />
  {:else}
    <div class="top">
      <div style="min-width:0">
        <h2>{c ? c.name : data.codissia[0].name}</h2>
        {#if c}<div class="row mut"><code>{c.cin}</code><span class="badge" class:good={c.status === 'Active'}>{c.status}</span><span>{c.district}</span>
          {#if link(c.tracxn_url)}<a href={link(c.tracxn_url)} target="_blank" rel="noreferrer">Tracxn profile</a>{/if}</div>
          <button class="btn primary" style="margin-top:8px" onclick={() => openCompare(c.id)}>Compare with sector</button>
        {:else}<span class="badge warn">Not matched to the master database</span>{/if}
      </div>
      <div class="row" style="flex:none;flex-wrap:nowrap">{#if app.trail.length}<button class="btn" title="Esc" onclick={backProfile}>‹ Back</button>{/if}<button class="btn" onclick={closeProfile}>Close</button></div>
    </div>
    <div class="tabs">{#each tabs as t}<button class:on={tab === t} onclick={() => tab = t}>{t}</button>{/each}</div>
    <div class="content">
      {#if tab === 'Overview'}
        {#if data.flags.length}<div class="row">{#each data.flags as f}<span class="flag">{f}</span>{/each}</div>{/if}
        <form onsubmit={save}>
          <div class="row actions">
            {#if editing}<button class="btn primary">Save changes</button><button type="button" class="btn" onclick={() => editing = false}>Cancel</button>
            {:else}<button type="button" class="btn" onclick={startEdit}>Edit</button>{/if}
          </div>
          {#if !editing}<div class="keys panel">{#each HEADLINE.filter(h => h[0] !== 'equity' || c.equity !== null) as [k, l]}<div><span class="mut">{l}</span><b>{view(k, c[k])}</b></div>{/each}</div>{/if}
          {#if cols.length}
            <h3>Team columns</h3>
            <dl>{#each cols as x (x.key)}
              <dt>{x.label}</dt><dd>
                {#if !editing}<span class="wrap">{asText(c.custom[x.key]) || '—'}</span>
                {:else if x.type === 'notes'}<textarea rows="4" aria-label={x.label} bind:value={form['custom.' + x.key]}></textarea>
                {:else if x.type === 'dropdown' || x.type === 'yesno'}<select aria-label={x.label} bind:value={form['custom.' + x.key]}><option value="">(blank)</option>{#each x.type === 'yesno' ? ['Yes', 'No'] : x.options as o}<option>{o}</option>{/each}</select>
                {:else}<input type={x.type === 'date' ? 'date' : x.type === 'number' ? 'number' : 'text'} step="any" aria-label={x.label} bind:value={form['custom.' + x.key]}>{/if}
              </dd>{/each}</dl>
          {/if}
          {#each GROUPS as [group, keys], n (group)}
            <details open={editing || n === 0}>
              <summary>{group}</summary>
              <dl>
                {#each keys as k (k)}
                  <dt>{label(k)}</dt><dd class:code={k === 'cin' || k === 'pin'}>
                    {#if editing && editable(k)}<input aria-label={label(k)} bind:value={form[k]}>
                    {:else if k === 'website' && link(c[k])}<a href={link(c[k])} target="_blank" rel="noreferrer">{c[k]}</a>
                    {:else}{view(k, c[k])}{/if}
                  </dd>
                {/each}
              </dl>
            </details>
          {/each}
        </form>
      {:else if tab === 'IPO'}
        {#each data.codissia as cod (cod.id)}
          {#if !c && app.me.role === 'admin'}
            <form class="row" onsubmit={e => linkCin(e, cod)}><input placeholder="CIN in the master database" bind:value={cin} required><button class="btn">Link company</button></form>
          {/if}
          <div class="verdict panel">
            <b>{cod.verdict || 'No figures yet'}</b>
            {#if cod.status}<span class="badge" class:good={cod.status === 'Eligible'} class:warn={cod.status.includes('not verified')}>{cod.status}</span>{/if}
            {#if cod.capital}<span class="badge">{cod.capital}</span>{/if}
          </div>
          <h3>Three-year figures (₹ Crores)</h3>
          <p class="mut">Type a figure and leave the box to save. The verdict recalculates.</p>
          <table class="plain">
            <thead><tr><th>Figure</th><th class="r">FY2026</th><th class="r">FY2025</th><th class="r">FY2024</th></tr></thead>
            <tbody>
              {#each METRICS as [m, label]}
                <tr><td>{label}</td>{#each [0, 1, 2] as y}<td class="r"><input class="fig" inputmode="decimal" aria-label="{label} FY{2026 - y}" value={cod.fin[m]?.[y] ?? ''} onchange={e => figure(cod, m, y, e.target)}></td>{/each}</tr>
              {/each}
              {#each [['growth', 'Revenue growth'], ['ebitda_margin', 'EBITDA margin'], ['pat_margin', 'Profit margin']] as [k, label]}
                <tr class="mut"><td>{label}</td>{#each cod.ratios[k] as v}<td class="r">{pct(v)}</td>{/each}</tr>
              {/each}
              <tr class="mut"><td>Debt ÷ net worth</td>{#each cod.ratios.leverage as v}<td class="r">{v === null ? 'n/a' : v.toFixed(2)}</td>{/each}</tr>
            </tbody>
          </table>
          <h3>Why</h3>
          <div class="routes">{#each cod.routes as r}<div class="card pad"><b>{r.route}</b><ul>{#each r.checks as k}<li class={k.ok ? 'ok' : 'no'}>{k.ok ? '✓' : '✗'} {k.text}</li>{/each}</ul></div>{/each}</div>
          <p class="mut">A screen, not legal advice. Confirm eligibility against current SEBI and exchange rules.</p>
          <dl><dt>Auditor</dt><dd>{[cod.auditor, cod.auditor_firm].filter(Boolean).join(', ') || 'n/a'}</dd>
            <dt>Promoter holding</dt><dd>{cod.promoter_holding === null ? 'n/a' : cod.promoter_holding + '%'}</dd>
            <dt>Shareholders</dt><dd>{cod.shareholders ?? 'n/a'}</dd></dl>
        {:else}
          <div class="card pad"><b>{data.screen || 'No rough-screen match'}</b>
            <p class="mut">This company is not in the CODISSIA file, so only one year of figures is available. The rough screen looks at active, unlisted companies at least three years old with recent EBITDA. It is not an eligibility verdict.</p>
            <p>EBITDA {money(c.ebitda)}, paid-up capital {money(c.cap)}, as on {date(c.fin_date)}</p></div>
        {/each}
      {:else if tab === 'Peers'}
        {#if data.peers}
          {@const p = data.peers}
          <h3>{p.basis}: active companies</h3>
          {#if p.options.length > 1}<div class="row"><span class="mut">Compare by</span>{#each p.options as o}<button class="btn" disabled={o === p.basis} onclick={() => { basis = o; fetchIt() }}>{o}</button>{/each}</div>{/if}
          <div class="card strip">
            <div><b>{num(p.stats.companies)}</b>companies</div>
            <div><b>{num(p.stats.new3)}</b>new in 3 years (vs {num(p.stats.prev3)} in the 3 before)</div>
            <div><b>{pct(p.stats.median_margin)}</b>median margin</div>
            <div><b>{p.stats.with_fin ? pct(p.stats.profitable / p.stats.with_fin) : 'n/a'}</b>profitable</div>
          </div>
          {#if p.rank.length}<h3>Standing among peers</h3>
            {#each p.rank as r}<p>{r.metric}: higher than <b>{pct(r.beats)}</b> of {num(r.of)} peers with figures.</p>{/each}{/if}
          <h3>Closest peers</h3>
          <p class="mut">Same sub-sector, similar revenue, same district first. Likely competitors, not confirmed ones.</p>
          <table class="plain"><thead><tr><th>Company</th><th>District</th><th class="r">Revenue</th><th class="r">Net profit</th></tr></thead><tbody>
            {#each p.close as x}<tr><td><button class="link" onclick={() => openProfile({ id: x.id }, { tab: 'Peers' })}>{x.name}</button></td><td>{x.district}</td><td class="r">{money(x.revenue)}</td><td class="r">{money(x.profit)}</td></tr>{/each}
          </tbody></table>
        {:else}<p class="mut">No sector is recorded for this company, so peers cannot be worked out. Add one under Overview.</p>{/if}
      {:else if tab === 'Contacts'}
        {@const people = data.codissia.flatMap(x => x.contacts)}
        {#if c}<h3>Company email</h3><p class="wrap">{c.emails || 'n/a'}</p>{/if}
        <h3>People</h3>
        {#if people.length}
          <table class="plain"><thead><tr><th>Name</th><th>Email</th><th>LinkedIn</th></tr></thead><tbody>
            {#each people as p}<tr><td>{p.name}</td><td>{p.email || 'n/a'}</td><td>{#if link(p.linkedin)}<a href={link(p.linkedin)} target="_blank" rel="noreferrer">Open</a>{:else}n/a{/if}</td></tr>{/each}
          </tbody></table>
        {:else}<p class="mut">No named contacts in the CODISSIA file.</p>{/if}
      {:else}
        <table class="plain"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Before → after</th><th></th></tr></thead><tbody>
          {#each data.history as h (h.id)}
            <tr><td>{new Date(h.at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}</td><td>{h.user_email}</td><td>{fieldName(h.field)}</td>
              <td class="wrap">{asText(h.old) || '(blank)'} → {asText(h.new) || '(blank)'}</td><td><button class="link" onclick={() => undo(h)}>Undo</button></td></tr>
          {:else}<tr><td colspan="5" class="mut">No changes yet.</td></tr>{/each}
        </tbody></table>
      {/if}
    </div>
  {/if}
</aside>
</div>

<style>
  .shade{position:fixed;inset:0;height:100svh;z-index:20;--fade:oklch(25% .07 var(--h) / .55);background:linear-gradient(to left,var(--fade) var(--ease),oklch(25% .07 var(--h) / .12))}
  aside{position:fixed;inset:0 0 auto auto;height:100svh;width:min(880px,94vw);background:var(--card);z-index:21;display:flex;flex-direction:column;box-shadow:var(--shadow)}
  .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:18px 24px 12px}.top>div{min-width:0;overflow-wrap:anywhere}
  .tabs{display:flex;flex-wrap:wrap;gap:0 22px;padding:0 24px;border-bottom:1px solid var(--line)}
  .tabs button{padding:6px 0;border-bottom:3px solid transparent;font-weight:600;color:var(--mut)}.tabs button:hover{color:var(--ink)}
  .tabs .on{border-color:var(--acc);color:var(--ink)}.flag{font-weight:650;color:var(--strong)}
  .content{overflow:hidden auto;padding:16px 24px 28px;display:flex;flex-direction:column;gap:12px}
  .content>:global(*){flex-shrink:0;min-width:0}
  dl{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr);margin:0 0 12px}
  dt,dd{margin:0;padding:4px 12px 4px 0;min-width:0;overflow-wrap:anywhere}dt{color:var(--mut)}
  dd input,dd select,dd textarea{width:100%}.wrap{white-space:pre-wrap;overflow-wrap:anywhere}
  .keys{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:12px;margin-bottom:12px}
  .keys div{display:flex;flex-direction:column;min-width:0}.keys b{font-size:19px}
  summary{font-size:17px;font-weight:650;padding:8px 0;border-top:1px solid var(--line)}
  .actions{justify-content:flex-end}.actions{margin-bottom:10px}h3{margin:6px 0}p{margin:0}
  .verdict{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.verdict b{font-size:17px}
  .fig{width:100%;text-align:right;padding:3px 6px}
  .routes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:10px}.routes ul{list-style:none;padding:0;margin:6px 0 0}.routes li{padding:2px 0}
  .ok{color:var(--acc)}.no{color:var(--ink);font-weight:700}
  @media (max-width:600px){dl{grid-template-columns:minmax(0,38%) minmax(0,1fr)}}
</style>
