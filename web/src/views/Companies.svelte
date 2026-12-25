<script>
  import { api } from '../lib/api.js'
  import { D, str, tags, custom, sync } from '../lib/store.js'
  import { run, blankFilters, BLANK } from '../lib/engine.js'
  import { app, toggle, toast, go, openProfile } from '../lib/state.svelte.js'
  import { money, date, num, pct } from '../lib/format.js'
  import Facet from '../parts/Facet.svelte'

  const H = 48, NAME = 288
  // third value: the narrowest the column may get, in px. The CIN sits under the company name.
  const BASE = [['district', 'District', 108], ['city', 'City', 100], ['status', 'Status', 84], ['entity_type', 'Type', 130],
    ['sectors', 'Sector', 130], ['subsectors', 'Sub-sector', 130], ['inc', 'Incorporated', 108], ['cap', 'Paid-up capital', 126],
    ['revenue', 'Revenue', 92], ['profit', 'Net profit', 104], ['ebitda', 'EBITDA', 92], ['equity', 'Equity raised', 112], ['ipo', 'IPO verdict', 130], ['screen', 'Rough screen', 112]]
  const DEFAULT = ['district', 'status', 'sectors', 'inc', 'cap', 'revenue', 'profit']
  const stored = () => { try { return JSON.parse(localStorage.getItem('cbci-cols')) } catch { return null } }

  let shown = $state(stored() || DEFAULT), hidden = $state((() => { try { return JSON.parse(localStorage.getItem('cbci-hide')) || [] } catch { return [] } })())
  let sortKey = $state('name'), desc = $state(false), menu = $state(false), saving = $state(false)
  let viewName = $state(''), viewShared = $state(false)
  let col = $state({ label: '', type: 'text', options: '' })
  let editing = $state(null), draft = $state('')
  let top = $state(0), height = $state(600), room = $state(1000), box = $state()

  let result = $derived.by(() => {
    app.rev
    const t = performance.now(), r = run($state.snapshot(app.filters), sortKey, desc)
    r.ms = performance.now() - t
    return r
  })
  let overview = $derived.by(() => {
    let active = 0, known = 0, good = 0
    const revenue = []
    for (const i of result.rows) {
      if (str('status', i) === 'Active') active++
      if (D.revenue[i] > 0) revenue.push(D.revenue[i])
      const p = D.profit[i]
      if (p !== null && p !== 0) { known++; if (p > 0) good++ }
    }
    revenue.sort((a, b) => a - b)
    return { active: result.total ? active / result.total : null, median: revenue.length ? revenue[revenue.length >> 1] : null, withRevenue: revenue.length, profitable: known ? good / known : null, known }
  })
  let facet = $derived(Object.fromEntries(result.facets.map(x => [x.key, x])))
  const has = k => app.filters.sel[k]?.length
  let moreOn = $derived(!!(has('subsectors') || has('entity_type') || has('city') || app.filters.y0 || app.filters.y1 || app.filters.pin))
  // back to the top when the question changes, not when a colleague's edit arrives
  $effect(() => { JSON.stringify(app.filters); sortKey; desc; if (box) box.scrollTop = 0 })

  let wanted = $derived.by(() => {
    app.rev
    const mine = D.columns.filter(c => c.type !== 'notes' && !hidden.includes(c.key)).map(c => ['custom.' + c.key, c.label, 110, c])
    return [...BASE.filter(c => shown.includes(c[0])), ...mine]
  })
  // only as many columns as fit, so the table never scrolls sideways. Team columns get a place first.
  let columns = $derived.by(() => {
    let left = room - NAME
    const fits = new Set()
    for (const c of [...wanted.filter(c => c[3]), ...wanted.filter(c => !c[3])]) if (c[2] <= left) { left -= c[2]; fits.add(c[0]) }
    return wanted.filter(c => fits.has(c[0]))
  })
  let grid = $derived(`minmax(0,${NAME}fr) ${columns.map(c => `minmax(0,${c[2]}fr)`).join(' ')}`)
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

  function cell(k, i) {
    if (k.startsWith('custom.')) return custom(k.slice(7), i)
    if (k === 'inc') return date(D.inc[i])
    if (k === 'sectors' || k === 'subsectors') return tags(k, i).join(', ') || 'n/a'
    if (['cap', 'revenue', 'profit', 'ebitda', 'equity'].includes(k)) return money(D[k][i])
    return str(k, i)
  }
  const sort = k => { if (sortKey === k) desc = !desc; else { sortKey = k; desc = ['inc', 'cap', 'revenue', 'profit', 'ebitda', 'equity'].includes(k) } }
  const remember = () => { localStorage.setItem('cbci-cols', JSON.stringify(shown)); localStorage.setItem('cbci-hide', JSON.stringify(hidden)) }
  const flip = (list, k) => list.includes(k) ? list.filter(x => x !== k) : [...list, k]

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
      if (sortKey === 'custom.' + c.key) sortKey = 'name'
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
    try { await api('/views', 'POST', { name: viewName, shared: viewShared, state: $state.snapshot(app.filters) }); saving = false; viewName = ''; toast('View saved. Find it on Home.') }
    catch (x) { toast(x.message) }
  }
  async function download() {
    try {
      const blob = await api('/export', 'POST', { ids: Array.from(result.rows, i => D.id[i]) }, true)
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'companies.xlsx'; a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    } catch (x) { toast(x.message) }
  }
  const setRange = (key, part, v) => app.filters.range[key] = { ...app.filters.range[key], [part]: v }
</script>

<div class="layout">
  {#snippet pickList(key, open = false)}
    {#if facet[key]}<Facet label={facet[key].label} values={facet[key].values} counts={facet[key].counts} selected={app.filters.sel[key] || []} {open} ontoggle={v => toggle(key, v)} />{/if}
  {/snippet}
  {#snippet between(label, a, b, blank)}
    <div class="range"><strong>{label}</strong>
      <input inputmode="decimal" placeholder="From" aria-label="{label} from" bind:value={app.filters[a]}>
      <input inputmode="decimal" placeholder="To" aria-label="{label} to" bind:value={app.filters[b]}>
      {#if blank}<label class="blank"><input type="checkbox" aria-label="{label} blank" bind:checked={app.filters[blank]}> Blank (no figure)</label>{/if}
    </div>
  {/snippet}
  <aside>
    <h4>Company</h4>
    {@render pickList('district', true)}
    {@render pickList('sectors')}
    {@render pickList('status')}
    <details open={moreOn}>
      <summary>More company filters</summary>
      {@render pickList('subsectors')}
      {@render pickList('entity_type')}
      {@render pickList('city')}
      {@render between('Incorporation year', 'y0', 'y1')}
      <div class="range"><strong>PIN code</strong><input class="wide" inputmode="numeric" placeholder="Starts with" aria-label="PIN code" bind:value={app.filters.pin}></div>
    </details>
    <h4>Money</h4>
    {@render between('Revenue (₹ Cr)', 'rev0', 'rev1', 'revBlank')}
    {@render between('Equity raised (₹ Cr)', 'eq0', 'eq1', 'eqBlank')}
    {@render between('Paid-up capital (₹ Cr)', 'cap0', 'cap1')}
    <div class="range"><strong>Profit or loss</strong>
      <select class="wide" aria-label="Profit or loss" bind:value={app.filters.result}><option value="">Any</option><option value="profit">Made a profit</option><option value="loss">Made a loss</option></select>
    </div>
    <h4>IPO</h4>
    {@render pickList('ipo')}
    {@render pickList('screen')}
    {#if ranged.length || result.facets.some(x => x.key.startsWith('custom.'))}<h4>Team columns</h4>{/if}
    {#each result.facets.filter(x => x.key.startsWith('custom.')) as x (x.key)}{@render pickList(x.key)}{/each}
    {#each ranged as c (c.key)}
      <div class="range"><strong>{c.label}</strong>
        {#if c.type === 'text'}
          <input class="wide" placeholder="Contains" aria-label={c.label} value={app.filters.range[c.key]?.text || ''} oninput={e => setRange(c.key, 'text', e.target.value)}>
        {:else}
          {#each ['from', 'to'] as part}<input type={c.type === 'date' ? 'date' : 'number'} placeholder={part} aria-label="{c.label} {part}" value={app.filters.range[c.key]?.[part] || ''} oninput={e => setRange(c.key, part, e.target.value)}>{/each}
        {/if}
      </div>
    {/each}
  </aside>

  <section class="main">
    <div class="tools">
    <div class="row bar">
      <h2 class="count" data-ms={Math.round(result.ms)}><b>{num(result.total)}</b> {result.total === 1 ? 'company' : 'companies'}</h2>
      <span class="grow"></span>
      {#if wanted.length > columns.length}<span class="mut" title="Widen the window or untick some under Columns">{wanted.length - columns.length} more {wanted.length - columns.length === 1 ? 'column needs' : 'columns need'} a wider window</span>{/if}
      <button class="btn" onclick={() => { saving = !saving; menu = false }}>Save view</button>
      <button class="btn" onclick={() => { menu = !menu; saving = false }}>Columns</button>
      <button class="btn" disabled={!app.me.can_export || !result.total} title={app.me.can_export ? '' : 'Ask your Admin to switch export on'} onclick={download}>Export to Excel</button>
    </div>
    {#if saving}
      <form class="pop row fade-in" onsubmit={saveView}>
        <input placeholder="Name this view" bind:value={viewName} required>
        <label class="row"><input type="checkbox" bind:checked={viewShared}> Share with the team</label>
        <button class="btn primary">Save</button>
      </form>
    {/if}
    {#if menu}
      <div class="pop menu fade-in">
        <div class="picks">
          {#each BASE as [k, label]}<label><input type="checkbox" checked={shown.includes(k)} onchange={() => { shown = flip(shown, k); remember() }}> {label}</label>{/each}
          {#each (app.rev, [...D.columns]) as c (c.key)}
            <div class="team">
              {#if c.type === 'notes'}<span>{c.label}</span>{:else}<label><input type="checkbox" checked={!hidden.includes(c.key)} onchange={() => { hidden = flip(hidden, c.key); remember() }}> {c.label}</label>{/if}
              <span class="badge">team</span>
              {#if app.me.role === 'admin'}<button class="btn danger" aria-label="Delete column {c.label}" onclick={() => dropColumn(c)}>Delete</button>{/if}
            </div>
          {/each}
        </div>
        <form onsubmit={addColumn}>
          <h3>Add a team column</h3>
          <input placeholder="Column name, e.g. Lead status" bind:value={col.label} required maxlength="40">
          <select bind:value={col.type} aria-label="Column type"><option value="text">Text</option><option value="number">Number</option><option value="date">Date</option><option value="dropdown">Dropdown</option><option value="yesno">Yes / No</option><option value="notes">Long notes (profile only)</option></select>
          {#if col.type === 'dropdown'}<input placeholder="Options, separated by commas" bind:value={col.options} required>{/if}
          <button class="btn primary">Add column</button>
        </form>
      </div>
    {/if}
    </div>
    {#if chips.length || limits.length}
      <div class="row chips">
        {#each chips as c (c.k + c.x)}<button class="badge" onclick={() => toggle(c.k, c.x)}>{c.x === BLANK ? 'blank' : c.x} ×</button>{/each}
        {#each limits as l (l.text)}<button class="badge" aria-label="Remove filter {l.text}" onclick={l.clear}>{l.text} ×</button>{/each}
        <button class="link" onclick={() => app.filters = blankFilters()}>Clear all</button>
      </div>
    {/if}
    <div class="row summary">
      <span><b>{pct(overview.active)}</b> active</span>
      <span><b>{money(overview.median)}</b> median revenue of {num(overview.withRevenue)}</span>
      <span><b>{pct(overview.profitable)}</b> of {num(overview.known)} with a figure made a profit</span>
      <button class="link" onclick={() => go('insights')}>See charts</button>
    </div>
    <div class="scroll" bind:this={box} bind:clientHeight={height} bind:clientWidth={room} onscroll={() => top = box.scrollTop}>
      <div class="tr th" style="grid-template-columns:{grid}">
        <div class="name both"><button class:sorted={sortKey === 'name'} onclick={() => sort('name')}>Company{sortKey === 'name' ? (desc ? ' ↓' : ' ↑') : ''}</button><button class:sorted={sortKey === 'cin'} onclick={() => sort('cin')}>CIN{sortKey === 'cin' ? (desc ? ' ↓' : ' ↑') : ''}</button></div>
        {#each columns as c (c[0])}<button class:sorted={sortKey === c[0]} class:r={['cap', 'revenue', 'profit', 'ebitda', 'equity'].includes(c[0])} title={c[1]} onclick={() => sort(c[0])}>{c[1]}{sortKey === c[0] ? (desc ? ' ↓' : ' ↑') : ''}</button>{/each}
      </div>
      <div class="body" style="height:{result.total * H}px">
        {#each visible as i, n (i)}
          <div class="tr" style="top:{(first + n) * H}px;grid-template-columns:{grid}">
            <button class="name link" title={D.name[i]} onclick={() => openProfile({ id: D.id[i] })}><span>{(app.rev, D.name[i])}</span><code>{D.cin[i]}</code></button>
            {#each columns as c (c[0])}
              {#if c[3]}
                {#if editing && editing.id === D.id[i] && editing.key === c[3].key}
                  <div>
                    {#if c[3].type === 'dropdown' || c[3].type === 'yesno'}
                      <select use:focus bind:value={draft} onchange={saveCell} onblur={saveCell}><option value="">(blank)</option>{#each c[3].type === 'yesno' ? ['Yes', 'No'] : c[3].options as o}<option>{o}</option>{/each}</select>
                    {:else}
                      <input use:focus type={c[3].type === 'date' ? 'date' : c[3].type === 'number' ? 'number' : 'text'} bind:value={() => draft, v => draft = v == null ? '' : String(v)} onblur={saveCell}
                        onkeydown={e => { if (e.key === 'Enter') saveCell(); if (e.key === 'Escape') { e.stopPropagation(); editing = null } }}>
                    {/if}
                  </div>
                {:else}
                  <button class="editable" title="Click to edit" onclick={() => startEdit(i, c[3])}>{(app.rev, cell(c[0], i)) || '+'}</button>
                {/if}
              {:else}
                <div class:r={['cap', 'revenue', 'profit', 'ebitda', 'equity'].includes(c[0])} class:none={(app.rev, cell(c[0], i)) === 'n/a'} title={String((app.rev, cell(c[0], i)))}>{(app.rev, cell(c[0], i))}</div>
              {/if}
            {/each}
          </div>
        {/each}
      </div>
      {#if !result.total}<p class="mut empty">No companies match these filters.</p>{/if}
    </div>
  </section>
</div>

<style>
  .layout{display:grid;grid-template-columns:240px minmax(0,1fr);grid-template-rows:minmax(0,1fr);height:100%}
  aside{overflow:hidden auto;background:var(--panel);min-height:0;padding:14px 0 24px}
  .range{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px;padding:7px 20px 7px var(--page)}
  .range strong,.wide{grid-column:1/-1}.range strong{font-weight:550}
  .main{display:flex;flex-direction:column;min-width:0;min-height:0;padding:16px var(--page) 0 24px;gap:8px;position:relative}
  .count b{font-weight:inherit}.grow{flex:1}
  .tools{position:relative}
  .pop{position:absolute;right:0;top:calc(100% + 6px);z-index:5;padding:var(--g);background:var(--card);border-radius:6px;box-shadow:var(--shadow);max-width:100%}
  .menu{display:flex;flex-wrap:wrap;gap:28px;max-height:60svh;overflow:hidden auto}
  .picks{display:flex;flex-direction:column;gap:5px;min-width:180px}.picks label{display:flex;gap:8px;align-items:center}
  .team{display:flex;gap:8px;align-items:center}.team .btn{margin-left:auto;padding:1px 8px}
  .menu form{display:flex;flex-direction:column;align-items:stretch;gap:8px;width:240px}
  .chips button.badge{max-width:100%;overflow:hidden;text-overflow:ellipsis;font-size:14px;padding:3px 9px;background:var(--acc);color:#fff}.chips button.badge:hover{background:var(--strong)}
  .scroll{flex:1;min-height:0;overflow:hidden auto}
  .tr{display:grid;height:48px;align-items:center;border-bottom:1px solid var(--line)}
  .tr>*{padding:0 8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left;min-width:0}
  .tr>:first-child{padding-left:0}
  .tr button:focus-visible,.tr>button:focus-visible{outline-offset:-2px}
  .tr input,.tr select{width:100%;padding:3px 5px}
  .th{position:sticky;top:0;z-index:2;background:var(--card);color:var(--mut);font-weight:600;height:38px;border-bottom:2px solid var(--strong)}
  /* rows soften as they pass under the header */
  .th::after{content:"";position:absolute;left:0;right:0;top:calc(100% + 2px);height:10px;pointer-events:none;--fade:oklch(33% .06 var(--h) / .12);background:linear-gradient(to bottom,var(--fade) var(--ease),transparent)}
  .th button{font-weight:600}.th button:hover,.th .sorted{color:var(--ink)}
  .both{display:flex;gap:14px;align-items:center;height:100%}
  .name{display:flex;flex-direction:column;justify-content:center;line-height:1.25}
  .both.name{flex-direction:row;justify-content:flex-start}
  .name span,.name code{overflow:hidden;text-overflow:ellipsis;max-width:100%}
  button.name{color:var(--ink);font-weight:600;font-stretch:92%}button.name:hover{text-decoration:none}button.name:hover span{color:var(--acc);text-decoration:underline;text-underline-offset:3px}
  .name code{font-size:13px;font-weight:500;color:var(--mut);font-stretch:100%}
  .body{position:relative}.body .tr{position:absolute;left:0;right:0}
  .body .tr:hover{background:var(--head);box-shadow:-8px 0 var(--head)}
  .r{text-align:right!important}
  .none{color:oklch(62% .02 var(--h))}
  .editable{height:100%;color:inherit;cursor:text}.editable:hover{background:var(--soft)}
  .empty{padding:30px 0}
  .blank{grid-column:1/-1;display:flex;gap:8px;align-items:center}
  h4{margin:22px 0 3px;padding:0 20px 0 var(--page);font-size:17px;font-weight:680}
  h4:first-child{margin-top:0}
  summary{padding:7px 20px 7px var(--page);color:var(--acc);justify-content:space-between}
  .summary{gap:4px 28px;color:var(--mut)}.summary b{color:var(--ink)}
  @media (max-width:800px){.layout{grid-template-columns:minmax(0,1fr);grid-template-rows:30svh minmax(0,1fr)}.main{padding-left:var(--page)}}
</style>
