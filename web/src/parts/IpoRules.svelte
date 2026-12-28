<script>
  import { untrack } from 'svelte'
  import { api } from '../lib/api.js'
  import { toast } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  let { data, call } = $props()
  const GROUPS = [['Mainboard', 'var(--strong)', [['mb_avg_ebitda', '3-year average EBITDA, at least', '₹ Cr'], ['mb_networth', 'Net worth each year, at least', '₹ Cr'], ['mb_nta', 'Net tangible assets each year, at least', '₹ Cr']]],
    ['BSE SME', 'var(--hot)', [['bse_networth', 'Net worth in the last 2 years, at least', '₹ Cr'], ['bse_nta', 'Net tangible assets, at least', '₹ Cr'], ['bse_leverage', 'Debt to net worth, at most', 'times']]],
    ['Both SME routes', '#F6BE92', [['sme_ebitda', 'EBITDA in 2 of 3 years, at least', '₹ Cr'], ['sme_capital_cap', 'Paid-up capital, at most', '₹ Cr']]]]
  let t = $state(untrack(() => ({ ...data.thresholds }))), busy = $state(false), land = $state.raw(null)
  const keys = Object.keys(untrack(() => data.defaults))
  let changed = $derived(keys.some(k => t[k] !== data.thresholds[k])), usual = $derived(keys.every(k => t[k] === data.defaults[k]))
  const count = () => api('/ipo').then(r => {
    const n = v => r.filter(x => x.verdict.startsWith(v)).length, a = [n('Mainboard'), n('BSE'), n('NSE')], have = r.filter(x => x.verdict).length
    land = have ? [['Mainboard', a[0], 'var(--strong)'], ['BSE SME', a[1], 'var(--hot)'], ['NSE Emerge', a[2], '#F6BE92'], ['No route', have - a[0] - a[1] - a[2], '#C9D3DE']] : []
  }).catch(e => toast(e.message))
  $effect(() => { count() })
  async function save(e) { e.preventDefault(); busy = true; if (await call('/admin/thresholds', 'POST', { ...t }, 'Rules saved. Companies are screened again.')) await count(); busy = false }
</script>

<form onsubmit={save}>
  <div class="top"><h1>IPO rules</h1><span class="mut">Saving screens every company again</span><span class="grow"></span>
    <button type="button" class="btn" disabled={usual} onclick={() => t = { ...data.defaults }}>Put back the defaults</button><button class="btn primary" disabled={!changed || busy}>{busy ? 'Saving…' : 'Save rules'}</button></div>
  <div class="cards">{#each GROUPS as [name, color, rules]}<section class="box"><h3><i style="background:{color}"></i>{name}</h3>
    {#each rules as [k, l, unit]}<label class:changed={t[k] !== data.thresholds[k]}><span>{l}{#if t[k] !== data.thresholds[k]}<small>Was {data.thresholds[k]}</small>{/if}</span><input type="number" step="any" min="0" aria-label="{name}: {l}" bind:value={t[k]} required><span class="mut">{unit}</span></label>{/each}</section>{/each}</div>
</form>
{#if land?.length}<section class="box"><h3>Where companies land with the {changed ? 'saved ' : ''}rules</h3>
  <div class="bar" role="img" aria-label={land.map(x => `${x[0]} ${x[1]}`).join(', ')}>{#each land as [l, n, c]}{#if n}<span style="flex:{n};background:{c}"></span>{/if}{/each}</div>
  <div class="key">{#each land as [l, n, c]}<span><i style="background:{c}"></i>{l} {num(n)}</span>{/each}</div>
  {#if changed}<p class="mut">These counts change when you save.</p>{/if}</section>{/if}
<p class="mut">These mirror your workbook. Check them against current SEBI and exchange rules before advising a client.</p>

<style>
  form{display:grid;gap:14px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:14px}
  h3 i,.key i{display:inline-block;width:12px;height:12px;margin-right:8px}
  label{display:grid;grid-template-columns:minmax(0,1fr) 92px 40px;gap:10px;align-items:center;padding:8px 0;border-top:1px solid var(--line)}label input{width:100%;text-align:right}label small{display:block;color:var(--hot-ink);font-weight:600}.changed input{border-color:var(--hot);background:#FEF7F1}
  .bar{display:flex;gap:2px;height:30px}.bar span{min-width:3px}.key{display:flex;flex-wrap:wrap;gap:6px 22px;margin-top:9px}p{margin:0}section p{margin-top:8px}
</style>
