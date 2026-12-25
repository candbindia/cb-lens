<script>
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, str, tags, custom, stage, sync } from '../lib/store.js'
  import { run, blankFilters, BLANK } from '../lib/engine.js'
  import { app, toggle, toast, go, openProfile, openArea } from '../lib/state.svelte.js'
  import { money, date, num, pct } from '../lib/format.js'
  import { median, top as topOf, yearNow } from '../lib/stats.js'
  import { STAGE, sectorColor } from '../lib/look.js'
  import Facet from '../parts/Facet.svelte'
  import Mono from '../parts/Mono.svelte'

  const NAME = 250
  // third value: the narrowest the column may get, in px. The CIN sits under the company name.
  const BASE = [['sectors', 'Sector', 132], ['subsectors', 'Sub-sector', 140], ['district', 'District', 104], ['city', 'City', 104], ['status', 'Status', 92], ['entity_type', 'Type', 140],
    ['inc', 'Since', 60], ['revenue', 'Revenue', 158], ['margin', 'Profit margin', 124], ['profit', 'Net profit', 108], ['ebitda', 'EBITDA', 98], ['equity', 'Equity raised', 116], ['cap', 'Paid-up capital', 126],
    ['stage', 'IPO screen', 134], ['ipo', 'IPO verdict (3 years)', 170], ['screen', 'Rough screen (1 year)', 160]]
  const DEFAULT = ['sectors', 'district', 'inc', 'revenue', 'margin', 'stage']
  const MONEY = ['cap', 'revenue', 'profit', 'ebitda', 'equity'], RIGHT = ['cap', 'profit', 'ebitda', 'equity']
  const saved = k => { try { return JSON.parse(localStorage.getItem(k)) } catch { return null } }
  const keep = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} }

  let shown = $state(saved('cbci-cols2') || DEFAULT), hidden = $state(saved('cbci-hide') || [])
  let pop = $state(''), panel = $state(false), trends = $state(saved('cbci-trends') ?? innerHeight > 760), views = $state([])
  let sortKey = $derived(app.sort[0]), desc = $derived(app.sort[1])
  let viewName = $state(''), viewShared = $state(false), col = $state({ label: '', type: 'text', options: '' }), editing = $state(null), draft = $state('')
  let top = $state(app.listTop), height = $state(600), room = $state(1000), box = $state(), aside = $state()
  const loadViews = () => api('/views').then(v => views = v).catch(e => toast(e.message))
  onMount(() => { loadViews(); if (box) box.scrollTop = app.listTop })
  async function removeView(v) { if (confirm(`Delete the view “${v.name}”?`)) { await api('/views/' + v.id, 'DELETE').catch(e => toast(e.message)); loadViews() } }

  let result = $derived.by(() => {
    app.rev
    const t = performance.now(), r = run($state.snapshot(app.filters), sortKey, desc)
    r.ms = performance.now() - t
    return r
  })
  let overview = $derived.by(() => {
    let good = 0, known = 0
    const revenue = [], sector = new Map(), y = yearNow(), years = Array(15).fill(0)
    for (const i of result.rows) {
      if (D.revenue[i] > 0) revenue.push(D.revenue[i])
      const p = D.profit[i]; if (p !== null && p !== 0) { known++; if (p > 0) good++ }
      const k = (D.inc[i] / 10000 | 0) - y + 14; if (k >= 0 && k < 15) years[k]++
      for (const s of D.sectors.i[i]) sector.set(s, (sector.get(s) || 0) + 1)
    }
    return { median: median(revenue), withRevenue: revenue.length, good, known, years, sectors: topOf(new Map([...sector].map(([s, n]) => [D.sectors.d[s], n])), 3) }
  })
  let tree = $derived.by(() => {
    app.rev
    let active = 0, fig = 0, fresh = 0, mb = 0, sme = 0; const y = yearNow()
    for (let i = 0; i < D.n; i++) { if (str('status', i) === 'Active') active++; if (D.revenue[i] !== null && D.revenue[i] >= 0) fig++; if ((D.inc[i] / 10000 | 0) === y) fresh++; const s = str('screen', i); if (s === 'Mainboard-scale') mb++; else if (s === 'SME-scale') sme++ }
    return [['All', D.n, {}], ['Active', active, { sel: { status: ['Active'] } }], ['With figures', fig, { rev0: '0' }], ['New in ' + y, fresh, { y0: String(y), y1: String(y) }],
      ['Mainboard-scale', mb, { sel: { screen: ['Mainboard-scale'] } }], ['SME-scale', sme, { sel: { screen: ['SME-scale'] } }]]
  })
  const plain = f => JSON.stringify({ ...blankFilters(), ...f, sel: Object.fromEntries(Object.entries(f.sel || {}).filter(x => x[1].length).sort()) })
  let current = $derived(plain($state.snapshot(app.filters)))
  const same = f => plain($state.snapshot(f)) === current
  const use = f => { app.filters = { ...blankFilters(), ...f } }

  let facet = $derived(Object.fromEntries(result.facets.map(x => [x.key, x])))
  // back to the top when the question changes, not when a colleague's edit arrives or on coming back from a company
  let asked = JSON.stringify([app.filters, app.sort])
  $effect(() => { const now = JSON.stringify([app.filters, app.sort]); if (now !== asked) { asked = now; if (box) box.scrollTop = 0; app.listTop = 0 } })

  let phone = $derived(room < 560), H = $derived(phone ? 62 : 46)
  let wanted = $derived.by(() => {
    app.rev
    const mine = D.columns.filter(c => c.type !== 'notes' && !hidden.includes(c.key)).map(c => ['custom.' + c.key, c.label, 110, c])
    return [...BASE.filter(c => shown.includes(c[0])), ...mine]
  })
  // only as many columns as fit, so the table never scrolls sideways. Team columns get a place first.
  let columns = $derived.by(() => {
    if (phone) return []
    let left = room - NAME
    const fits = new Set()
    for (const c of [...wanted.filter(c => c[3]), ...wanted.filter(c => !c[3])]) if (c[2] <= left) { left -= c[2]; fits.add(c[0]) }
    return wanted.filter(c => fits.has(c[0]))
  })
  let grid = $derived(phone ? 'minmax(0,1fr) auto' : `minmax(0,${NAME}fr) ${columns.map(c => `minmax(0,${c[2]}fr)`).join(' ')}`)
  let first = $derived(Math.max(0, Math.floor(top / H) - 5))
  let visible = $derived.by(() => { app.rev; return Array.from(result.rows.subarray(first, first + Math.ceil(height / H) + 12)) })
  let chips = $derived(Object.entries(app.filters.sel).flatMap(([k, v]) => v.map(x => ({ k, x }))))
  // every filter that is on shows as a label that removes it, so nothing narrows the list unseen
  let limits = $derived.by(() => {
    app.rev
    const f = app.filters, out = [], span = (a, b) => a && b ? (a === b ? a : `${a} to ${b}`) : a ? `from ${a}` : `up to ${b}`
    const add = (label, a, b, blank) => {
      const said = [f[a] || f[b] ? span(f[a], f[b]) : '', blank && f[blank] ? 'blank' : ''].filter(Boolean).join(' or ')
      if (said) out.push({ text: `${label} ${said}`, clear: () => { f[a] = ''; f[b] = ''; if (blank) f[blank] = false } })
    }
    add('Incorporated', 'y0', 'y1'); add('Revenue ₹ Cr', 'rev0', 'rev1', 'revBlank'); add('Equity raised ₹ Cr', 'eq0', 'eq1', 'eqBlank'); add('Paid-up capital ₹ Cr', 'cap0', 'cap1')
    if (f.pin) out.push({ text: `PIN code ${f.pin}`, clear: () => f.pin = '' })
    if (f.result) out.push({ text: f.result === 'profit' ? 'Made a profit' : 'Made a loss', clear: () => f.result = '' })
    if (f.q.trim()) out.push({ text: `“${f.q.trim()}”`, clear: () => f.q = '' })
    for (const [k, r] of Object.entries(f.range)) {
      const c = D.columns.find(x => x.key === k)
      if (c && (r.text || r.from || r.to)) out.push({ text: `${c.label} ${r.text ? `contains “${r.text}”` : span(r.from, r.to)}`, clear: () => delete f.range[k] })
    }
    return out
  })
  let ranged = $derived.by(() => { app.rev; return D.columns.filter(c => ['text', 'number', 'date'].includes(c.type)) })
  let on = $derived(chips.length + limits.length)

  // when nothing matches: which one filter, taken off, brings back the most
  let hint = $derived.by(() => {
    if (result.total || !on) return null
    const f = $state.snapshot(app.filters), tries = []
    for (const k of Object.keys(f.sel)) if (f.sel[k].length) tries.push([(facet[k]?.label || k).toLowerCase(), g => { g.sel[k] = [] }])
    const range = (label, ...keys) => { if (keys.some(k => f[k])) tries.push([label, g => { for (const k of keys) g[k] = blankFilters()[k] }]) }
    range('incorporation year', 'y0', 'y1'); range('revenue', 'rev0', 'rev1', 'revBlank'); range('equity raised', 'eq0', 'eq1', 'eqBlank'); range('paid-up capital', 'cap0', 'cap1'); range('PIN code', 'pin'); range('profit or loss', 'result'); range('search', 'q')
    for (const k of Object.keys(f.range)) tries.push([D.columns.find(c => c.key === k)?.label || k, g => { delete g.range[k] }])
    let best = null
    for (const [label, off] of tries) { const g = structuredClone(f); off(g); const n = run(g, 'name', false).total; if (n && (!best || n > best.n)) best = { label, n, off } }
    return best
  })
  const QUICK = [['All', []], ['Mainboard-scale', ['Mainboard-scale']], ['SME-scale', ['SME-scale']]]
  let quick = $derived(app.filters.result === 'loss' && !app.filters.sel.screen?.length ? 'Loss-making' : app.filters.sel.screen?.length === 1 ? app.filters.sel.screen[0] : app.filters.sel.screen?.length || app.filters.result ? '' : 'All')
  function setQuick(n, screen) { app.filters.sel.screen = screen; app.filters.result = n === 'Loss-making' ? 'loss' : app.filters.result === 'loss' || n === 'All' ? '' : app.filters.result }

  // shape of all revenues on a log scale, so the range can be judged before it is typed
  let shape = $derived.by(() => { app.rev; const b = Array(24).fill(0); for (const r of D.revenue) if (r > 0) b[Math.max(0, Math.min(23, Math.floor((Math.log10(r / 1e7) + 3) * 3)))]++; return b })
  const inRange = k => { const lo = 10 ** (k / 3 - 3), a = +app.filters.rev0 || 0, b = app.filters.rev1 === '' ? Infinity : +app.filters.rev1; return lo * 2.15 > a && lo <= b }

  function cell(k, i) {
    if (k.startsWith('custom.')) return custom(k.slice(7), i)
    if (k === 'inc') return D.inc[i] ? String(D.inc[i] / 10000 | 0) : 'n/a'
    if (k === 'sectors' || k === 'subsectors') return tags(k, i).join(', ') || 'n/a'
    if (k === 'margin') return pct(D.margin[i])
    if (MONEY.includes(k)) return money(D[k][i])
    return str(k, i) || 'n/a'
  }
  const sort = k => app.sort = sortKey === k ? [k, !desc] : [k, ['inc', 'margin', ...MONEY].includes(k)]
  const remember = () => { keep('cbci-cols2', shown); keep('cbci-hide', hidden) }
  const flip = (list, k) => list.includes(k) ? list.filter(x => x !== k) : [...list, k]
  function show(key) { panel = true; pop = ''; setTimeout(() => { const el = aside?.querySelector(`[data-g="${key}"]`); el?.scrollIntoView({ block: 'start' }); el?.querySelector('input,button')?.focus() }) }
  const open = i => { app.listTop = box.scrollTop; openProfile({ id: D.id[i] }) }
  const ask = p => pop = pop === p ? '' : p

  function startEdit(i, c) { editing = { id: D.id[i], v: D.v[i], key: c.key, type: c.type, options: c.options }; draft = String(custom(c.key, i)) }
  async function saveCell() {
    const e = editing; editing = null
    if (!e) return
    const before = String(custom(e.key, D.id.indexOf(e.id)))
    if (draft === before) return
    try { await api('/companies/' + e.id, 'PATCH', { version: e.v, changes: { ['custom.' + e.key]: draft } }) }
    catch (x) { toast(x.message) }
    if (await sync()) app.rev++
  }
  const focus = el => el.focus()

  async function dropColumn(c) {
    if (!confirm(`Delete the column “${c.label}” for everyone?`)) return
    try {
      await api('/columns/' + c.key, 'DELETE')
      delete app.filters.sel['custom.' + c.key]; delete app.filters.range[c.key]
      if (app.sort[0] === 'custom.' + c.key) app.sort = ['revenue', true]
      if (await sync()) app.rev++
      toast('Column deleted')
    } catch (x) { toast(x.message) }
  }
  async function addColumn(ev) {
    ev.preventDefault()
    try {
      await api('/columns', 'POST', { label: col.label, type: col.type, options: col.options.split(',') })
      col = { label: '', type: 'text', options: '' }
      if (await sync()) app.rev++
    } catch (x) { toast(x.message) }
  }
  async function saveView(ev) {
    ev.preventDefault()
    try { await api('/views', 'POST', { name: viewName, shared: viewShared, state: $state.snapshot(app.filters) }); pop = ''; viewName = ''; toast('View saved. Find it under Team views.'); loadViews() }
    catch (x) { toast(x.message) }
  }
  async function download() {
    pop = ''
    try {
      const blob = await api('/export', 'POST', { ids: Array.from(result.rows, i => D.id[i]) }, true)
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'companies.xlsx'; a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    } catch (x) { toast(x.message) }
  }
  const setRange = (key, part, v) => app.filters.range[key] = { ...app.filters.range[key], [part]: v }
</script>

<svelte:window onkeydown={e => { if (e.key === 'Escape' && !e.defaultPrevented) { if (pop) { pop = ''; e.preventDefault() } else if (panel) { panel = false; e.preventDefault() } } }} />

{#snippet pickList(key, open = false)}
  {#if facet[key]}<div data-g={key}><Facet label={facet[key].label} values={facet[key].values} counts={facet[key].counts} selected={app.filters.sel[key] || []} {open} ontoggle={v => toggle(key, v)} /></div>{/if}
{/snippet}
{#snippet between(label, a, b, blank)}
  <div class="range" data-g={a}><strong>{label}</strong>
    {#if a === 'rev0'}<div class="shape" aria-hidden="true">{#each shape as v, k}<i class:in={inRange(k)} style="height:{v / Math.max(...shape) * 100}%"></i>{/each}</div>{/if}
    <input inputmode="decimal" placeholder="From" aria-label="{label} from" bind:value={app.filters[a]}>
    <input inputmode="decimal" placeholder="To" aria-label="{label} to" bind:value={app.filters[b]}>
    {#if blank}<label class="blank"><input type="checkbox" aria-label="{label} blank" bind:checked={app.filters[blank]}> {app.filters[a] || app.filters[b] ? 'Include companies with no figure' : 'Only companies with no figure'}</label>{/if}
  </div>
{/snippet}

<div class="layout" class:open={panel}>
  <nav class="tree" aria-label="Lists">
    <b>Companies</b>
    {#each tree.slice(0, 4) as [l, n, f]}<button class:on={same(f)} onclick={() => use(f)}><span>{l}</span><span>{num(n)}</span></button>{/each}
    <b>IPO</b>
    {#each tree.slice(4) as [l, n, f]}<button class:on={same(f)} onclick={() => use(f)}><span>{l}</span><span>{num(n)}</span></button>{/each}
    <button onclick={() => { app.ipoTab = 'pipeline'; go('ipo') }}><span>CODISSIA pipeline</span></button>
    <button onclick={() => { app.ipoTab = 'listed'; go('ipo') }}><span>Listed IPOs</span></button>
    <b>Browse by</b>
    <button onclick={() => go('market')}><span>Sector or district</span></button>
    <b>Team views</b>
    {#each views as v (v.id)}<div class="view"><button class:on={same(v.state)} title={v.shared ? 'Shared with the team' : 'Only you see this'} onclick={() => use(v.state)}><span>{v.name}</span></button>
      {#if v.owner === app.me.email || app.me.role === 'admin'}<button class="x" aria-label="Delete {v.name}" onclick={() => removeView(v)}>×</button>{/if}</div>
    {:else}<p class="mut">Set some filters and choose Save view to keep them here.</p>{/each}
  </nav>

  <section class="main">
    <div class="tools">
      <h1 class="count" data-ms={Math.round(result.ms)}><b>{num(result.total)}</b> {result.total === 1 ? 'company' : 'companies'}</h1>
      {#if on}<span class="mut">of {num(D.n)}</span>{/if}
      <span class="grow"></span>
      <button class="btn wide" aria-pressed={trends} onclick={() => { trends = !trends; keep('cbci-trends', trends) }}>{trends ? 'Hide trends' : 'Show trends'}</button>
      <button class="btn" aria-expanded={pop === 'save'} onclick={() => ask('save')}>Save view</button>
      <button class="btn" aria-expanded={pop === 'cols'} onclick={() => ask('cols')}>Columns</button>
      <button class="btn" aria-expanded={pop === 'export'} disabled={!app.me.can_export || !result.total} title={app.me.can_export ? '' : 'Ask your Admin to turn on export for you'} onclick={() => ask('export')}>Export</button>
      {#if pop === 'save'}
        <form class="pop fade-in" onsubmit={saveView}><h3>Save this view</h3>
          <label class="f">Name<input placeholder="Name this view" bind:value={viewName} required maxlength="60"></label>
          <p class="mut">{on ? 'Keeps these filters: ' + [...chips.map(c => c.x === BLANK ? 'blank' : c.x), ...limits.map(l => l.text)].join(', ') : 'No filters are on, so this keeps the whole list.'}</p>
          <label class="t"><input type="checkbox" bind:checked={viewShared}> Share with the team</label>
          <div class="row"><button class="btn primary">Save</button><button type="button" class="btn" onclick={() => pop = ''}>Cancel</button></div></form>
      {:else if pop === 'export'}
        <div class="pop fade-in"><h3>Export {num(result.total)} {result.total === 1 ? 'company' : 'companies'}</h3><p>You get an Excel file with the companies in this list and your team columns.</p>
          <div class="row"><button class="btn primary" onclick={download}>Download Excel file</button><button class="btn" onclick={() => pop = ''}>Cancel</button></div></div>
      {:else if pop === 'cols'}
        <div class="pop cols fade-in">
          <div><h3>Columns</h3><div class="picks">{#each BASE as [k, label]}<label class="t"><input type="checkbox" checked={shown.includes(k)} onchange={() => { shown = flip(shown, k); remember() }}> {label}</label>{/each}</div>
            {#if D.columns.length}<h4>Team columns</h4>{#each (app.rev, [...D.columns]) as c (c.key)}<div class="team">
              {#if c.type === 'notes'}<span>{c.label} <span class="mut">(company page only)</span></span>{:else}<label class="t"><input type="checkbox" checked={!hidden.includes(c.key)} onchange={() => { hidden = flip(hidden, c.key); remember() }}> {c.label}</label>{/if}
              {#if app.me.role === 'admin'}<button class="btn danger" aria-label="Delete column {c.label}" onclick={() => dropColumn(c)}>Delete</button>{/if}</div>{/each}{/if}
            <button class="btn" style="margin-top:12px" onclick={() => { shown = [...DEFAULT]; hidden = []; remember() }}>Put back the usual set</button></div>
          <form onsubmit={addColumn}><h3>Add a team column</h3>
            <input placeholder="Column name, e.g. Lead status" aria-label="New column name" bind:value={col.label} required maxlength="40">
            <select bind:value={col.type} aria-label="Column type"><option value="text">Text</option><option value="number">Number</option><option value="date">Date</option><option value="dropdown">Dropdown</option><option value="yesno">Yes / No</option><option value="notes">Long notes (company page only)</option></select>
            {#if col.type === 'dropdown'}<input placeholder="Options, separated by commas" aria-label="Options" bind:value={col.options} required>{/if}
            <button class="btn primary">Add column</button></form>
        </div>
      {/if}
    </div>

    {#if trends && !phone && result.total}
      <div class="trends box">
        <section><b>New companies a year</b><div class="spark">{#each overview.years as v, k}<i class:now={k === 14} title="{yearNow() - 14 + k}: {num(v)}" style="height:{v / Math.max(1, ...overview.years) * 100}%"></i>{/each}</div><div class="ends"><span>{yearNow() - 14}</span><span>{yearNow()}: {num(overview.years[14])}</span></div></section>
        <section><b>Largest sectors</b>{#each overview.sectors as [s, n]}<button class="sec" title="Open {s}" onclick={() => openArea('sectors', s)}><span>{s}</span><i style="width:{n / overview.sectors[0][1] * 100}%;background:{sectorColor(s)}"></i><span>{num(n)}</span></button>{/each}</section>
        <section><b>In profit</b><div class="big">{overview.known ? pct(overview.good / overview.known) : 'n/a'}</div><div class="split"><i style="flex:{overview.good};background:var(--good)"></i><i style="flex:{overview.known - overview.good};background:var(--bad)"></i></div><small class="mut">of {num(overview.known)} with a figure</small></section>
        <section><b>Median revenue</b><div class="big">{money(overview.median)}</div><small class="mut">of {num(overview.withRevenue)} with revenue</small><button class="link" onclick={() => openArea()}>See all charts</button></section>
      </div>
    {/if}

    <div class="split2">
      <div class="table box">
        <div class="quick">
          {#each QUICK as [n, s]}<button class:on={quick === n} aria-pressed={quick === n} onclick={() => setQuick(n, s)}>{n}</button>{/each}
          <button class:on={quick === 'Loss-making'} aria-pressed={quick === 'Loss-making'} onclick={() => setQuick('Loss-making', [])}>Loss-making</button>
          <span class="grow"></span>
          {#if wanted.length > columns.length && !phone && !panel}<span class="mut wide">{wanted.length - columns.length} more {wanted.length - columns.length === 1 ? 'column needs' : 'columns need'} a wider window</span>{/if}
          {#if !panel}<button class="btn wide" onclick={() => show('sectors')}>Sector</button><button class="btn wide" onclick={() => show('district')}>District</button><button class="btn wide" onclick={() => show('rev0')}>Revenue</button>{/if}
          {#if !panel}<button class="btn" onclick={() => show('district')}>{on ? `All filters, ${on} on` : 'All filters'}</button>{/if}
        </div>
        {#if on}<div class="chips">
          {#each chips as c (c.k + c.x)}<button class="chip" aria-label="Remove filter {c.x}" onclick={() => toggle(c.k, c.x)}>{c.x === BLANK ? (facet[c.k]?.label || '') + ' blank' : c.x} ×</button>{/each}
          {#each limits as l (l.text)}<button class="chip" aria-label="Remove filter {l.text}" onclick={l.clear}>{l.text} ×</button>{/each}
          <button class="link" onclick={() => app.filters = blankFilters()}>Clear all</button></div>{/if}
        <div class="scroll" bind:this={box} bind:clientHeight={height} bind:clientWidth={room} onscroll={() => { top = box.scrollTop; app.listTop = top }}>
          {#if !phone}<div class="tr th" style="grid-template-columns:{grid}">
            <div class="both"><button class:sorted={sortKey === 'name'} onclick={() => sort('name')}>Company{sortKey === 'name' ? (desc ? ' ↓' : ' ↑') : ''}</button><button class:sorted={sortKey === 'cin'} onclick={() => sort('cin')}>CIN{sortKey === 'cin' ? (desc ? ' ↓' : ' ↑') : ''}</button></div>
            {#each columns as c (c[0])}<button class:sorted={sortKey === c[0]} class:r={RIGHT.includes(c[0])} title={c[0] === 'revenue' ? 'Revenue. The bar shows where it ranks among all companies with revenue.' : c[0] === 'margin' ? 'Net profit as a share of revenue. Bars stop at 30% either way.' : c[0] === 'stage' ? 'The three-year verdict where there is one, else a rough screen on one year (“-scale”)' : c[1]} onclick={() => sort(c[0])}>{c[1]}{sortKey === c[0] ? (desc ? ' ↓' : ' ↑') : ''}</button>{/each}
          </div>{/if}
          <div class="body" style="height:{result.total * H}px">
            {#each visible as i, n (i)}
              {@const t = (app.rev, STAGE[stage(i)])}
              <div class="tr" style="top:{(first + n) * H}px;height:{H}px;grid-template-columns:{grid}">
                <button class="name" title={D.name[i]} onclick={() => open(i)}><Mono name={D.name[i]} sector={tags('sectors', i)[0]} size={phone ? 36 : 29} /><span class="nm"><span>{(app.rev, D.name[i])}</span>{#if phone}<small class="mut">{[str('district', i), tags('sectors', i)[0]].filter(Boolean).join(', ')}</small>{:else}<code>{D.cin[i]}</code>{/if}</span></button>
                {#if phone}<div class="ph"><b>{D.revenue[i] === null ? '' : money(D.revenue[i])}</b>{#if t}<span class="tag {t[1]}">{t[0]}</span>{/if}</div>{/if}
                {#each columns as c (c[0])}
                  {#if c[3]}
                    {#if editing && editing.id === D.id[i] && editing.key === c[3].key}
                      <div>
                        {#if c[3].type === 'dropdown' || c[3].type === 'yesno'}
                          <select use:focus bind:value={draft} onchange={saveCell} onblur={saveCell}><option value="">(blank)</option>{#each c[3].type === 'yesno' ? ['Yes', 'No'] : c[3].options as o}<option>{o}</option>{/each}</select>
                        {:else}
                          <input use:focus type={c[3].type === 'date' ? 'date' : c[3].type === 'number' ? 'number' : 'text'} bind:value={() => draft, v => draft = v == null ? '' : String(v)} onblur={saveCell}
                            onkeydown={e => { if (e.key === 'Enter') saveCell(); if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); editing = null } }}>
                        {/if}
                      </div>
                    {:else}
                      <button class="editable" title="Click to edit" onclick={() => startEdit(i, c[3])}>{(app.rev, cell(c[0], i)) || '+'}</button>
                    {/if}
                  {:else if c[0] === 'revenue'}
                    <div class="rev" class:none={D.revenue[i] === null} title={D.revenue[i] > 0 ? `${money(D.revenue[i])}. Larger than ${pct(D.rank[i])} of companies with revenue` : ''}><span>{(app.rev, cell('revenue', i))}</span><i style="width:{D.rank[i] * 100}%"></i></div>
                  {:else if c[0] === 'margin'}
                    {@const g = (app.rev, D.margin[i])}
                    <div class="mar" class:none={g === null} class:loss={g < 0} title={g === null ? '' : pct(g)}><span>{g === null ? 'n/a' : Math.abs(g) > 9.99 ? (g < 0 ? '< −999%' : '> 999%') : pct(g)}</span>{#if g !== null}<i><u style="left:{50 + Math.max(-.3, Math.min(0, g)) / .6 * 100}%;width:{Math.min(.3, Math.abs(g)) / .6 * 100}%"></u></i>{/if}</div>
                  {:else if c[0] === 'stage'}<div>{#if t}<span class="tag {t[1]}">{t[0]}</span>{:else}<span class="none">n/a</span>{/if}</div>
                  {:else if c[0] === 'sectors'}{@const s = (app.rev, tags('sectors', i))}<div class="sect" class:none={!s.length} title={s.join(', ')}>{#if s.length}<i style="background:{sectorColor(s[0])}"></i>{/if}{s.join(', ') || 'n/a'}</div>
                  {:else}{@const v = (app.rev, cell(c[0], i))}<div class:r={RIGHT.includes(c[0])} class:none={v === 'n/a'} title={String(v)}>{v}</div>{/if}
                {/each}
              </div>
            {/each}
          </div>
          {#if !result.total}<div class="empty"><b>No companies match</b>
            {#if hint}<p>The {hint.label} filter removes the most. Without it, {num(hint.n)} {hint.n === 1 ? 'company matches' : 'companies match'}.</p><div class="row"><button class="btn primary" onclick={() => { const f = $state.snapshot(app.filters); hint.off(f); app.filters = f }}>Remove the {hint.label} filter</button><button class="btn" onclick={() => app.filters = blankFilters()}>Clear all</button></div>
            {:else}<p>Taking off any one filter still leaves nothing.</p><button class="btn primary" onclick={() => app.filters = blankFilters()}>Clear all</button>{/if}</div>{/if}
        </div>
      </div>

      {#if panel}
        <aside class="box filters" bind:this={aside} aria-label="Filters">
          <div class="fh"><h3>All filters</h3>{#if on}<button class="link" onclick={() => app.filters = blankFilters()}>Clear all filters</button>{/if}<button class="btn" onclick={() => panel = false}>{phone || room < 420 ? `Show ${num(result.total)}` : 'Close'}</button></div>
          <div class="groups"><div>
            {@render pickList('district', true)}{@render pickList('sectors', true)}{@render pickList('subsectors')}{@render pickList('status')}{@render pickList('screen', true)}{@render pickList('ipo')}{@render pickList('entity_type')}{@render pickList('city')}
          </div><div>
            {@render between('Revenue (₹ Cr)', 'rev0', 'rev1', 'revBlank')}
            <div class="range" data-g="result"><strong>Profit or loss</strong><div class="seg">{#each [['', 'Any'], ['profit', 'Profit'], ['loss', 'Loss']] as [v, l]}<button aria-pressed={app.filters.result === v} onclick={() => app.filters.result = v}>{l}</button>{/each}</div></div>
            {@render between('Equity raised (₹ Cr)', 'eq0', 'eq1', 'eqBlank')}
            {@render between('Paid-up capital (₹ Cr)', 'cap0', 'cap1')}
            {@render between('Incorporation year', 'y0', 'y1')}
            <div class="range"><strong>PIN code</strong><input class="full" inputmode="numeric" placeholder="Starts with" aria-label="PIN code" bind:value={app.filters.pin}></div>
            {#each result.facets.filter(x => x.key.startsWith('custom.')) as x (x.key)}{@render pickList(x.key)}{/each}
            {#each ranged as c (c.key)}
              <div class="range"><strong>{c.label}</strong>
                {#if c.type === 'text'}<input class="full" placeholder="Contains" aria-label={c.label} value={app.filters.range[c.key]?.text || ''} oninput={e => setRange(c.key, 'text', e.target.value)}>
                {:else}{#each ['from', 'to'] as part}<input type={c.type === 'date' ? 'date' : 'number'} placeholder={part === 'from' ? 'From' : 'To'} aria-label="{c.label} {part}" value={app.filters.range[c.key]?.[part] || ''} oninput={e => setRange(c.key, part, e.target.value)}>{/each}{/if}</div>
            {/each}
          </div></div>
        </aside>
      {/if}
    </div>
  </section>
</div>

<style>
  .layout{flex:1;min-height:0;display:grid;grid-template-columns:216px minmax(0,1fr);grid-template-rows:minmax(0,1fr)}.layout.open{grid-template-columns:minmax(0,1fr)}.layout.open .tree{display:none}
  .tree{background:var(--card);border-right:1px solid var(--edge);overflow:hidden auto;padding-bottom:18px}
  .tree b{display:block;padding:13px 16px 4px}.tree p{margin:2px 16px;font-size:13px}
  .tree button{display:flex;justify-content:space-between;gap:8px;width:100%;padding:6px 16px 6px 26px;text-align:left}.tree button span:first-child{overflow:hidden;text-overflow:ellipsis}
  .tree button:hover{background:var(--panel)}.tree button.on{background:var(--soft);color:#134A9C;font-weight:600}
  .view{display:flex}.view .x{width:auto;padding:6px 14px 6px 8px;color:var(--mut)}.view .x:hover{color:var(--bad-ink)}
  .main{display:flex;flex-direction:column;gap:12px;min-width:0;min-height:0;padding:13px var(--page) 14px}.main>*{flex:none}
  .tools{position:relative;display:flex;flex-wrap:wrap;gap:8px;align-items:center}.count b{font-weight:inherit}.grow{flex:1}
  .btn[aria-expanded=true]{border-color:var(--acc);color:var(--acc)}
  .pop{position:absolute;right:0;top:calc(100% + 6px);z-index:12;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:16px 18px;width:min(360px,100%);display:grid;gap:12px}
  .pop h3,.pop p{margin:0}.pop p{overflow-wrap:anywhere}h4{margin:14px 0 4px;font-size:14px}.f{display:grid;gap:4px;font-weight:500}.t{display:flex;gap:9px;align-items:center;padding:4px 0}
  .pop.cols{width:min(690px,100%);grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:24px;max-height:66svh;overflow:hidden auto}.pop.cols>div{grid-column:span 1}.picks{margin-top:6px}
  .pop form,.cols form{align-content:start}.cols form{display:grid;gap:9px}.cols form .btn{justify-self:start}.team{display:flex;gap:8px;align-items:center;justify-content:space-between}.team .btn{padding:2px 9px}
  .trends{display:grid;grid-template-columns:1.1fr 1.5fr 1fr 1fr;padding:0}.trends section{padding:10px 16px;min-width:0}.trends section+section{border-left:1px solid var(--line)}
  .spark{display:flex;align-items:flex-end;gap:3px;height:42px;margin:5px 0 3px}.spark i{flex:1;background:var(--light);min-height:1px}.spark .now{background:var(--acc)}.ends{display:flex;justify-content:space-between;font-size:13px;color:var(--mut)}
  .sec{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 46px;gap:8px;align-items:center;width:100%;padding:2px 0;text-align:left;font-size:13px}.sec span{overflow:hidden;text-overflow:ellipsis}.sec span:last-child{text-align:right}.sec i{height:9px;min-width:2px}.sec:hover span:first-child{color:var(--acc);text-decoration:underline}
  .big{font-size:23px;font-weight:600;line-height:1.3}.split{display:flex;height:8px;margin:3px 0 4px}.trends .link{float:right}
  .split2{flex:1;min-height:0;display:flex;gap:14px}.table{flex:1;display:flex;flex-direction:column;padding:0;min-height:0}
  .quick{display:flex;flex-wrap:wrap;gap:7px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line)}.quick>button:not(.btn){padding:5px 10px;border-radius:4px;font-weight:500}.quick>button:not(.btn):hover{background:var(--soft)}.quick>button.on:not(.btn){background:var(--acc);color:#fff}
  .chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line)}.chip{background:var(--soft);color:#134A9C;border-radius:4px;padding:4px 9px;font-weight:500;max-width:100%;overflow:hidden;text-overflow:ellipsis}.chip:hover{background:#CFDFF6}
  .scroll{flex:1;min-height:0;overflow:hidden auto}
  .tr{display:grid;align-items:center;border-bottom:1px solid var(--line)}
  .tr>*{padding:0 8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left;min-width:0}.tr>:first-child{padding-left:12px}
  .tr button:focus-visible{outline-offset:-2px}.tr input,.tr select{width:100%;padding:4px 6px}
  .th{position:sticky;top:0;z-index:2;background:var(--head);color:var(--mut);font-weight:600;height:36px;border-bottom:1px solid #CFD7DF}.th button{font-weight:600}.th button:hover,.th .sorted{color:var(--ink)}
  /* rows soften as they pass under the header */
  .th::after{content:"";position:absolute;left:0;right:0;top:calc(100% + 1px);height:8px;padding:0;pointer-events:none;--fade:rgb(28 39 51 / .12);background:linear-gradient(to bottom,var(--fade) var(--ease),transparent)}
  .both{display:flex;gap:14px}
  .body{position:relative}.body .tr{position:absolute;left:0;right:0}.body .tr:hover{background:#F5F9FF}
  .name{display:flex;gap:10px;align-items:center;height:100%}.nm{display:block;min-width:0;line-height:1.25}.nm>*{display:block;overflow:hidden;text-overflow:ellipsis}.nm>span{color:var(--acc);font-weight:600;font-stretch:90%}.name:hover .nm>span{text-decoration:underline;text-underline-offset:2px}.name code{font-size:13px;color:var(--mut)}
  .r{text-align:right!important}.none{color:#6A7785}
  .rev{display:grid;grid-template-columns:86px minmax(0,1fr);gap:8px;align-items:center}.rev span,.mar span{text-align:right}.rev i{height:9px;background:var(--light)}
  .mar{display:grid;grid-template-columns:58px minmax(0,1fr);gap:8px;align-items:center}.mar i{position:relative;height:15px;background:linear-gradient(#8895A3,#8895A3) center/1px 100% no-repeat}.mar u{position:absolute;top:3px;height:9px;background:var(--good)}.mar.loss{color:var(--bad-ink)}.mar.loss u{background:var(--bad)}
  .sect i{display:inline-block;width:9px;height:9px;margin-right:7px}
  .editable{height:100%;color:inherit;cursor:text}.editable:hover{background:var(--soft)}
  .ph{display:grid;justify-items:end;gap:3px;padding-right:12px!important}
  .empty{padding:34px 20px;max-width:34em}.empty b{font-size:17px}.empty p{margin:5px 0 13px}
  .filters{width:min(540px,46%);flex:none;display:flex;flex-direction:column;padding:0;min-height:0}.fh{display:flex;gap:12px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line)}.fh h3{margin:0;flex:1}
  .groups{flex:1;min-height:0;overflow:hidden auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(215px,100%),1fr));gap:0 26px;padding:4px 16px 18px;align-content:start}
  .range{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;padding:11px 0;border-top:1px solid var(--line)}.groups>div>:first-child{border-top:0}.range strong,.full,.blank,.shape,.range .seg{grid-column:1/-1}.blank{display:flex;gap:9px;align-items:center}.seg button{flex:1}
  .shape{display:flex;align-items:flex-end;gap:2px;height:44px}.shape i{flex:1;background:#CBD4DD;min-height:1px}.shape .in{background:var(--acc)}
  @media (max-width:1240px){.trends{grid-template-columns:1fr 1.4fr 1fr}.trends section:last-child{display:none}}
  @media (max-width:1080px){.layout{grid-template-columns:minmax(0,1fr)}.tree{display:none}.quick .wide{display:none}}
  @media (max-width:800px){.trends{display:none}.tools .wide{display:none}.main{padding:10px 0 0;gap:8px}.tools{padding:0 var(--page)}.pop{left:var(--page);right:var(--page);width:auto!important}
    .split2{position:static}.table{border-width:1px 0 0;border-radius:0}.layout.open .table{display:none}.filters{width:100%;border-width:1px 0 0;border-radius:0}.quick{gap:4px}}
  @media (max-width:480px){.tools .count{width:100%}.tools .grow,.tools .mut{display:none}.quick>button:not(.btn){padding:5px 7px}}
</style>
