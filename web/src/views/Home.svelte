<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, str } from '../lib/store.js'
  import { app, go, toast } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'

  let views = $state([])
  const refresh = () => api('/views').then(v => views = v).catch(e => toast(e.message))
  onMount(refresh)
  let s = $derived.by(() => {
    app.rev
    let active = 0, fin = 0, recent = 0, mb = 0, sme = 0
    const d = new Date(), since = (d.getFullYear() - 1) * 10000 + (d.getMonth() + 1) * 100 + d.getDate()
    for (let i = 0; i < D.n; i++) {
      if (str('status', i) === 'Active') active++
      if (D.revenue[i] !== null) fin++
      if (D.inc[i] >= since) recent++
      const x = str('screen', i)
      if (x === 'Mainboard-scale') mb++; else if (x === 'SME-scale') sme++
    }
    return { total: D.n, active, fin, recent, mb, sme }
  })
  let cards = $derived([
    ['All companies', num(s.total), () => go('companies', {})],
    ['Active companies', num(s.active), () => go('companies', { sel: { status: ['Active'] } })],
    ['IPO pipeline', 'CODISSIA, 3 years of figures', () => go('ipo')],
    ['Mainboard-scale', num(s.mb) + ' on a one-year screen', () => go('companies', { sel: { screen: ['Mainboard-scale'] } })],
    ['SME-scale', num(s.sme) + ' on a one-year screen', () => go('companies', { sel: { screen: ['SME-scale'] } })],
    ['Insights', 'Charts and trends', () => go('insights', {})]])
  async function remove(v) { await api('/views/' + v.id, 'DELETE').catch(e => toast(e.message)); refresh() }
</script>

<div class="home">
  <h2>What are you looking for?</h2>
  <div class="card strip">
    <div><b>{num(s.total)}</b>companies</div><div><b>{num(s.active)}</b>active</div>
    <div><b>{num(s.fin)}</b>with financials</div><div><b>{num(s.recent)}</b>incorporated in the last 12 months</div>
  </div>
  <h3>Quick access</h3>
  <div class="cards">
    {#each cards as [title, sub, open]}<button class="card pad" onclick={open}><b>{title}</b><span class="mut">{sub}</span></button>{/each}
  </div>
  <h3>Saved views</h3>
  <div class="card pad">
    {#each views as v (v.id)}
      <div class="row view">
        <button class="link" onclick={() => go('companies', v.state)}>{v.name}</button>
        {#if v.shared}<span class="badge">shared</span>{/if}
        {#if v.owner === app.me.email || app.me.role === 'admin'}<button class="mut" onclick={() => remove(v)} aria-label="Delete {v.name}">Delete</button>{/if}
      </div>
    {:else}<span class="mut">None yet. Set some filters on Companies and choose “Save view”.</span>{/each}
  </div>
  <p class="mut">Chennai data may be incomplete. Financial figures are one year only unless a company is in the CODISSIA file.</p>
</div>

<style>
  .home{max-width:1000px;margin:0 auto;padding:var(--g);display:flex;flex-direction:column;gap:14px}
  h3{margin:8px 0 0}
  .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:12px}
  .cards button{text-align:left;display:flex;flex-direction:column;gap:2px;min-width:0}
  .cards button>*{overflow:hidden;text-overflow:ellipsis}
  .cards button:hover{background:var(--soft);border-color:var(--acc)}
  .view{justify-content:flex-start;padding:4px 0;gap:14px}
</style>
