<script>
  // two pages over one set of filters: the company list, and Insights with the charts
  import { onMount, untrack } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, str, tags, custom, stage, sync } from '../lib/store.js'
  import { run, blankFilters, BLANK } from '../lib/engine.js'
  import { hits, byName } from '../lib/topics.js'
  import { app, ask as askFor, toggle, toast, go, openProfile, rest, loadViews } from '../lib/state.svelte.js'
  import { money, num, pct } from '../lib/format.js'
  import { median } from '../lib/stats.js'
  import { STAGE, sectorColor } from '../lib/look.js'
  import Filters from '../parts/Filters.svelte'
  import AddCompany from '../parts/AddCompany.svelte'
  import Charts from './Charts.svelte'
  import Mono from '../parts/Mono.svelte'
  import Answer from '../parts/Answer.svelte'
  import { answerFor } from '../lib/answer.js'

  const NAME = 280
  // third value: the narrowest the column may get, in px. The CIN sits under the company name.
  const BASE = [['sectors', 'Sector', 132], ['subsectors', 'Sub-sector', 140], ['district', 'District', 104], ['city', 'City', 104], ['status', 'Status', 92], ['entity_type', 'Type', 140],
    ['inc', 'Since', 60], ['revenue', 'Revenue', 104], ['margin', 'Profit margin', 124], ['profit', 'Net profit', 108], ['ebitda', 'EBITDA', 98], ['equity', 'Equity raised', 116], ['cap', 'Paid-up capital', 126], ['auth_cap', 'Authorised capital', 146],
    ['stage', 'IPO screen', 134], ['ipo', 'IPO verdict (3 years)', 170], ['screen', 'Rough screen (1 year)', 160]]
  const DEFAULT = ['sectors', 'district', 'inc', 'revenue', 'margin', 'stage']
  const MONEY = ['cap', 'auth_cap', 'revenue', 'profit', 'ebitda', 'equity'], RIGHT = MONEY
  const saved = k => { try { return JSON.parse(localStorage.getItem(k)) } catch { return null } }
  const keep = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} }

  let shown = $state(saved('cbci-cols2') || DEFAULT), hidden = $state(saved('cbci-hide') || [])
  let pop = $state(''), panel = $state(false), adding = $state(null)
  let sortKey = $derived(app.sort[0]), desc = $derived(app.sort[1])
  let viewName = $state(''), viewShared = $state(false), col = $state({ label: '', type: 'text', options: '' }), editing = $state(null), draft = $state('')
  let top = $state(app.listTop), height = $state(600), room = $state(1000), box = $state()
  let charts = $derived(app.view === 'insights')
  $effect(() => { app.view; pop = ''; panel = false })
  onMount(loadViews)
  // the table comes back where it was left, after a company page or the charts
  $effect(() => { if (box) box.scrollTop = untrack(() => app.listTop) })
  async function removeView(v) { if (confirm(`Delete the view “${v.name}”?`)) { await api('/views/' + v.id, 'DELETE').catch(e => toast(e.message)); loadViews() } }

  let result = $derived.by(() => {
    app.rev
    const t = performance.now(), r = run($state.snapshot(app.filters), sortKey, desc)
    r.ms = performance.now() - t
    return r
  })
  let overview = $derived.by(() => {
    let active = 0, good = 0, known = 0, recent = 0
    const revenue = [], now = new Date(), since = (now.getFullYear() - 1) * 10000 + (now.getMonth() + 1) * 100 + now.getDate()
    for (const i of result.rows) {
      if (str('status', i) === 'Active') active++
      if (D.inc[i] >= since) recent++
      if (D.revenue[i] > 0) revenue.push(D.revenue[i])
      const p = D.profit[i]; if (p !== null && p !== 0) { known++; if (p > 0) good++ }
    }
    return { active, recent, median: median(revenue), withRevenue: revenue.length, good, known }
  })
  const plain = f => JSON.stringify({ ...blankFilters(), ...f, sel: Object.fromEntries(Object.entries(f.sel || {}).filter(x => x[1].length).sort()) })
  let current = $derived(plain($state.snapshot(app.filters)))
  const same = f => plain($state.snapshot(f)) === current
  const use = f => { app.filters = { ...blankFilters(), ...f }; app.asked = null; pop = '' }
  const clear = () => { app.filters = blankFilters(); app.asked = null }
  // the question stays above the list while its filters are on; one that could not be read goes at the next change
  $effect(() => { const a = app.asked; if (a && (a.ok ? !on && !a.answer && !/\ball\b/i.test(a.q) : a.start !== JSON.stringify(app.filters))) app.asked = null })
  const again = () => { const i = document.querySelector('header input'); i?.focus(); i?.select() }
  const NOTE = { used: 'Today’s free AI questions are used up. Try again tomorrow.', busy: 'The AI didn’t answer just now.', long: 'This is too long for the AI. Ask in up to 300 letters.', moved: 'You changed the filters while the AI was reading, so its answer was not used.' }
  const noteOf = a => a.note === 'limit' ? `You have used your ${a.each} AI questions for today.` : NOTE[a.note] || ''
  // found by a word in the name only, and those that match but have no revenue figure
  let named = $derived.by(() => { app.rev; const h = app.filters.does ? hits(app.filters.does, $state.snapshot(app.filters.skip)) : null; return h ? result.rows.reduce((a, i) => a + (h.at[i] === 2), 0) : 0 })
  let unknown = $derived.by(() => { app.rev; const f = app.filters; return app.asked?.ok && (f.rev0 || f.rev1) && !f.revBlank ? run({ ...$state.snapshot(f), revBlank: true }, 'name', false).total - result.total : 0 })

  // an answer above the list, worked out from the companies the filters leave right now
  let answer = $derived.by(() => { app.rev; const a = app.asked; return !charts && a?.ok && a.answer ? answerFor($state.snapshot(a.answer), $state.snapshot(app.filters), result.rows) : null })
  const justList = () => app.asked = null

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
    add('Incorporated', 'y0', 'y1'); add('Revenue ₹ Cr', 'rev0', 'rev1', 'revBlank'); add('Net profit ₹ Cr', 'pr0', 'pr1'); add('Equity raised ₹ Cr', 'eq0', 'eq1', 'eqBlank'); add('Paid-up capital ₹ Cr', 'cap0', 'cap1'); add('Authorised capital ₹ Cr', 'auth0', 'auth1')
    if (f.does && hits(f.does, $state.snapshot(f.skip))) out.unshift({ first: true, text: `What they do: ${f.does.trim()}${f.skip.length ? `, ${f.skip.length} off` : ''}`, clear: () => { f.does = ''; f.skip = [] } })
    if (f.pin) out.push({ text: `PIN code ${f.pin}`, clear: () => f.pin = '' })
    if (f.result) out.push({ text: f.result === 'profit' ? 'Made a profit' : 'Made a loss', clear: () => f.result = '' })
    if (f.q.trim()) out.push({ text: `“${f.q.trim()}”`, clear: () => f.q = '' })
    for (const [k, r] of Object.entries(f.range)) {
      const c = D.columns.find(x => x.key === k)
      if (c && (r.text || r.from || r.to)) out.push({ text: `${c.label} ${r.text ? `contains “${r.text}”` : span(r.from, r.to)}`, clear: () => delete f.range[k] })
    }
    return out
  })
  let on = $derived(chips.length + limits.length)

  // when nothing matches: which one filter, taken off, brings back the most
  let hint = $derived.by(() => {
    if (result.total || !on) return null
    const f = $state.snapshot(app.filters), tries = []
    for (const k of Object.keys(f.sel)) if (f.sel[k].length) tries.push([(facet[k]?.label || k).toLowerCase(), g => { g.sel[k] = [] }])
    const range = (label, ...keys) => { if (keys.some(k => f[k]?.length || f[k] === true)) tries.push([label, g => { for (const k of keys) g[k] = blankFilters()[k] }]) }
    range('what they do', 'does', 'skip'); range('incorporation year', 'y0', 'y1'); range('revenue', 'rev0', 'rev1', 'revBlank'); range('equity raised', 'eq0', 'eq1', 'eqBlank'); range('net profit', 'pr0', 'pr1'); range('paid-up capital', 'cap0', 'cap1'); range('authorised capital', 'auth0', 'auth1'); range('PIN code', 'pin'); range('profit or loss', 'result'); range('search', 'q')
    for (const k of Object.keys(f.range)) tries.push([D.columns.find(c => c.key === k)?.label || k, g => { delete g.range[k] }])
    let best = null
    for (const [label, off] of tries) { const g = structuredClone(f); off(g); const n = run(g, 'name', false).total; if (n && (!best || n > best.n)) best = { label, n, off } }
    return best
  })
  const QUICK = [['All', []], ['Mainboard-scale', ['Mainboard-scale']], ['SME-scale', ['SME-scale']]]
  let quick = $derived(app.filters.result === 'loss' && !app.filters.sel.screen?.length ? 'Loss-making' : app.filters.sel.screen?.length === 1 ? app.filters.sel.screen[0] : app.filters.sel.screen?.length || app.filters.result ? '' : 'All')
  function setQuick(n, screen) { app.filters.sel.screen = screen; app.filters.result = n === 'Loss-making' ? 'loss' : app.filters.result === 'loss' || n === 'All' ? '' : app.filters.result }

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
  const open = i => { openProfile({ id: D.id[i] }) }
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
    try { await api('/views', 'POST', { name: viewName, shared: viewShared, state: $state.snapshot(app.filters) }); pop = ''; viewName = ''; toast('View saved. Find it under Saved views.'); loadViews() }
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
</script>

<svelte:window onkeydown={e => { if (e.key === 'Escape' && !e.defaultPrevented) { if (pop) { pop = ''; e.preventDefault() } else if (panel) { panel = false; e.preventDefault() } } }} />

{#snippet question()}
    {#if app.asked?.busy && !app.asked.ok}<div class="asked" role="status"><div class="q"><b>“{app.asked.q}”</b><span class="tag blue">AI is reading this…</span></div></div>
    {:else if app.asked && !app.asked.ok}<div class="asked bad" role="status"><div><b>“{app.asked.q}”</b><p>{#if app.asked.note}{noteOf(app.asked)} Questions with a business, a place or an amount still work, and so do the filters. Your list was not changed.{:else if app.asked.why}{app.asked.why === 'growth' ? 'Each company has figures for one year only, so growth and trends can’t be worked out.' : 'Ask can list, count and compare, but it can’t explain or advise.'} To look into one company, search its name and open its page. Your list was not changed.{:else}{app.asked.left.length ? `The app can’t filter by “${app.asked.left.join('”, “')}”.` : 'This can’t be turned into a list.'} Try a business, a place, an amount or a year. Your list was not changed.{/if}</p></div><span class="row">{#if app.asked.note === 'busy'}<button class="btn" onclick={() => askFor(app.asked.q)}>Try again</button>{/if}<button class="btn" onclick={again}>Change question</button></span></div>{/if}
    {#if on || app.asked?.ok}<div class={app.asked?.ok ? 'asked' : ''}>{#if app.asked?.ok}<div class={['q', answer && 'small']}><span class="who"><b>“{app.asked.q}”</b>{#if app.asked.busy}<span class="tag" role="status">AI is reading the rest…</span>{:else if app.asked.by === 'ai'}<span class="tag" role="status">Read by AI, please check</span>{/if}</span><button class="btn" onclick={again}>Change question</button></div>{/if}
      {#if answer}<h2 class="answer">{#each answer.head as t}<span>{t}</span>{/each}</h2>{#each answer.says as t}<p>{t}</p>{/each}{/if}
      <div class="chips">{#if app.asked?.ok && on}<span>Filters set:</span>{/if}
      {#each limits.filter(l => l.first) as l (l.text)}<button class="chip" aria-label="Remove filter {l.text}" onclick={l.clear}>{l.text} ×</button>{/each}
      {#each chips as c (c.k + c.x)}<button class="chip" aria-label="Remove filter {c.x}" onclick={() => toggle(c.k, c.x)}>{c.x === BLANK ? (facet[c.k]?.label || '') + ' blank' : c.x} ×</button>{/each}
      {#each limits.filter(l => !l.first) as l (l.text)}<button class="chip" aria-label="Remove filter {l.text}" onclick={l.clear}>{l.text} ×</button>{/each}
      {#if on}<button class="link" onclick={clear}>Clear all</button>{/if}</div>
      {#if app.asked?.ok}{#each app.asked.says as m}<p>{m}</p>{/each}
        {#if named}<p>{num(named)} of these {named === 1 ? 'was' : 'were'} found by a word in the name, because the tags say something else or are missing.</p>{/if}
        {#if unknown}<p>{num(unknown)} more {unknown === 1 ? 'matches but has' : 'match but have'} no revenue figure. <button class="link" onclick={() => app.filters.revBlank = true}>Show {unknown === 1 ? 'it' : 'them'} too</button></p>{/if}
        {#if app.asked.note}<p>{noteOf(app.asked)} This list uses only what the app could read by itself. {#if app.asked.note === 'busy'}<button class="link" onclick={() => askFor(app.asked.q)}>Try again</button>{/if}</p>{/if}
        {#if app.asked.left.length && !app.asked.busy}<p class="left"><b>Left out:</b> “{app.asked.left.join('”, “')}”. The app can’t filter by this.</p>{/if}{/if}</div>{/if}
{/snippet}
{#snippet nothing()}
  <div class="empty"><b>No companies match</b>{#if app.filters.q.trim() && !hint?.n || hint?.label === 'search'}<p>Not in the list yet? <button class="link" onclick={() => adding = app.filters.q.trim()}>Add “{app.filters.q.trim()}”</button></p>{/if}
            {#if hint}<p>The {hint.label} filter removes the most. Without it, {num(hint.n)} {hint.n === 1 ? 'company matches' : 'companies match'}.</p><div class="row"><button class="btn primary" onclick={() => { const f = $state.snapshot(app.filters); hint.off(f); app.filters = f }}>Remove the {hint.label} filter</button><button class="btn" onclick={clear}>Clear all</button></div>
            {:else}<p>Taking off any one filter still leaves nothing.</p><button class="btn primary" onclick={clear}>Clear all</button>{/if}</div>
{/snippet}

<div class="layout" class:open={panel}>
  <Filters facets={result.facets} total={result.total} {on} open={panel} onclose={() => panel = false} />

  <section class={['main', answer && 'answers']}>
    {#if answer}{@render question()}<Answer a={answer} />
      <button class="btn onlist" onclick={justList}>List {result.total === 1 ? 'this company' : `all ${num(result.total)} companies`}</button>{/if}
    <div class="tools">
      {#if charts}<h1>Insights</h1><span class="mut hintline">Set filters on the left, or click any bar</span>
      {:else}<h1 class="count" data-ms={Math.round(result.ms)}><b>{num(result.total)}</b> {result.total === 1 ? 'company' : 'companies'}</h1><button class="link see" onclick={() => go('insights')}>See insights</button>{/if}
      <span class="grow"></span>
      <button class="btn filt" onclick={() => { pop = ''; panel = true }}>{on ? `Filters, ${on} on` : 'Filters'}</button>
      <button class="btn" aria-expanded={pop === 'views'} onclick={() => ask('views')}>Saved views</button>
      {#if !charts}<button class="btn" aria-expanded={pop === 'cols'} onclick={() => ask('cols')}>Columns</button>{/if}
      {#if charts}<button class="btn primary" disabled={!result.total} onclick={() => go('companies')}>See {on ? 'these' : 'all'} {num(result.total)} {result.total === 1 ? 'company' : 'companies'}</button>
      {:else}<button class="btn" aria-expanded={pop === 'export'} disabled={!app.me.can_export || !result.total} title={app.me.can_export ? '' : 'Ask your Admin to turn on export for you'} onclick={() => ask('export')}>Export</button>{/if}
      {#if !charts}<button class="btn primary" onclick={() => { pop = ''; adding = '' }}>Add company</button>{/if}
      {#if pop === 'views'}
        <div class="pop fade-in"><h3>Saved views</h3>
          <div class="views">{#each app.views as v (v.id)}<div class="view"><button class:on={same(v.state)} onclick={() => use(v.state)}><span>{v.name}</span>{#if v.shared}<span class="mut">Shared</span>{/if}</button>
            {#if v.owner === app.me.email || app.me.role === 'admin'}<button class="x" aria-label="Delete {v.name}" onclick={() => removeView(v)}>×</button>{/if}</div>
            {:else}<p class="mut">Nothing saved yet.</p>{/each}</div>
          <form onsubmit={saveView}><label class="f">Save the filters that are on now<input placeholder="Name this view" bind:value={viewName} required maxlength="60"></label>
            <p class="mut">{on ? 'Keeps: ' + [...chips.map(c => c.x === BLANK ? 'blank' : c.x), ...limits.map(l => l.text)].join(', ') : 'No filters are on, so this keeps the whole list.'}</p>
            <label class="t"><input type="checkbox" bind:checked={viewShared}> Share with the team</label>
            <button class="btn primary">Save view</button></form></div>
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

    {#if !charts && !answer}<div class="quick">
      {#each QUICK as [n, s]}<button class:on={quick === n} aria-pressed={quick === n} onclick={() => setQuick(n, s)}>{n}</button>{/each}
      <button class:on={quick === 'Loss-making'} aria-pressed={quick === 'Loss-making'} onclick={() => setQuick('Loss-making', [])}>Loss-making</button>
      {#if result.total}<p class="mut"><span><b>{pct(overview.active / result.total)}</b> active</span><span><b>{money(overview.median)}</b> median revenue of {num(overview.withRevenue)}</span><span><b>{overview.known ? pct(overview.good / overview.known) : 'n/a'}</b> of {num(overview.known)} made a profit</span></p>{/if}
    </div>{/if}
    {#if !answer}{@render question()}{/if}

    {#if charts}
      <div class="chartbox">{#if result.total}
        <div class="stats box">{#each [[num(result.total), result.total === 1 ? 'company' : 'companies'], [pct(overview.active / result.total), 'active'], [num(overview.recent), 'new in the last 12 months'], [money(overview.median), `median revenue of ${num(overview.withRevenue)}`], [overview.known ? pct(overview.good / overview.known) : 'n/a', `of ${num(overview.known)} made a profit`]] as [v, l]}<div><b>{v}</b><span class="mut">{l}</span></div>{/each}</div>
        <Charts rows={result.rows} />{:else}<div class="box">{@render nothing()}</div>{/if}</div>
    {:else}
      <div class="table box">
        {#if wanted.length > columns.length && !phone}<p class="wider mut">{wanted.length - columns.length} more {wanted.length - columns.length === 1 ? 'column needs' : 'columns need'} a wider window</p>{/if}
        <div class="scroll" bind:this={box} bind:clientHeight={height} bind:clientWidth={room} onscroll={() => { top = box.scrollTop; app.listTop = top }}>
          {#if !phone}<div class="tr th" style="grid-template-columns:{grid}">
            <div class="both"><button class:sorted={sortKey === 'name'} onclick={() => sort('name')}>Company{sortKey === 'name' ? (desc ? ' ↓' : ' ↑') : ''}</button><button class:sorted={sortKey === 'cin'} onclick={() => sort('cin')}>CIN{sortKey === 'cin' ? (desc ? ' ↓' : ' ↑') : ''}</button></div>
            {#each columns as c (c[0])}<button class:sorted={sortKey === c[0]} class:r={RIGHT.includes(c[0])} title={c[0] === 'margin' ? 'Net profit as a share of revenue. Bars stop at 30% either way.' : c[0] === 'stage' ? 'The three-year verdict where there is one, else a rough screen on one year (“-scale”)' : c[1]} onclick={() => sort(c[0])}>{c[1]}{sortKey === c[0] ? (desc ? ' ↓' : ' ↑') : ''}</button>{/each}
          </div>{/if}
          <div class="body" style="height:{result.total * H}px">
            {#each visible as i, n (i)}
              {@const t = (app.rev, STAGE[stage(i)])}
              {@const w = named ? byName(app.filters.does, app.filters.skip, i) : ''}
              <div class="tr" style="top:{(first + n) * H}px;height:{H}px;grid-template-columns:{grid}">
                <button class="name" title={D.name[i]} onpointerenter={() => rest(D.id[i])} onpointerleave={() => rest()} onclick={() => open(i)}><Mono name={D.name[i]} sector={tags('sectors', i)[0]} size={phone ? 36 : 29} /><span class="nm"><span>{(app.rev, D.name[i])}</span>{#if phone}<small class="mut">{[str('district', i), tags('sectors', i)[0]].filter(Boolean).join(', ')}</small>{:else if w}<small class="mut">Found by “{w}” in the name</small>{:else}<code>{D.cin[i]}</code>{/if}</span></button>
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
          {#if !result.total}{@render nothing()}{/if}
        </div>
      </div>
    {/if}
  </section>
</div>

{#if adding !== null}<AddCompany start={adding} onclose={() => adding = null} />{/if}

<style>
  .layout{flex:1;min-height:0;display:flex}
  .main{flex:1;display:flex;flex-direction:column;gap:11px;min-width:0;min-height:0;padding:13px var(--page) 14px}.main>*{flex:none}
  .tools{position:relative;display:flex;flex-wrap:wrap;gap:8px;align-items:center}.count{margin-right:10px}.count b{font-weight:inherit}.grow{flex:1}.filt{display:none}
  .views{display:grid;gap:2px;max-height:32svh;overflow:hidden auto;margin:0 -8px}.views p{margin:0 8px}.view{display:flex}.view button{padding:6px 8px;border-radius:4px;text-align:left}.view button:first-child{flex:1;min-width:0;display:flex;justify-content:space-between;gap:10px;font-weight:500}.view span:first-child{overflow:hidden;text-overflow:ellipsis}.view button:hover,.view .on{background:var(--soft)}.x{color:var(--mut)}.x:hover{color:var(--bad-ink)}
  .pop form{display:grid;gap:10px;justify-items:start}.views+form{border-top:1px solid var(--line);padding-top:14px}.f{width:100%}.pop p{margin:0}
  .quick{display:flex;flex-wrap:wrap;gap:4px 6px;align-items:center}.quick button{padding:5px 11px;border-radius:4px;font-weight:500}.quick button:hover{background:#DDE5EC}.quick button.on{background:var(--strong);color:#fff}
  .quick p{display:flex;flex-wrap:wrap;gap:0 20px;margin:0 0 0 auto}.quick b{color:var(--ink)}
  .asked{background:var(--soft);border-radius:4px;padding:11px 14px;display:grid;gap:7px}.asked p{margin:0}.asked .chip{background:var(--card)}.q{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;justify-content:space-between}.who{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;min-width:0}.asked .tag{background:var(--card);color:var(--strong)}.bad .row{display:flex;flex-wrap:wrap;gap:8px}.q b,.bad b{font-size:16px;overflow-wrap:anywhere;min-width:0}
  .left,.bad{background:var(--hot-bg);color:#5E2C0A}.left{border-radius:4px;padding:7px 10px}.bad{grid-template-columns:minmax(0,1fr) auto;align-items:center}.bad p{margin-top:3px}
  .chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.chip{background:#D9E6F8;color:#134A9C;border-radius:4px;padding:4px 9px;font-weight:500;max-width:100%;overflow:hidden;text-overflow:ellipsis}.chip:hover{background:#C7DAF4}
  .table{flex:1;display:flex;flex-direction:column;padding:0;min-height:0}.wider{margin:0;padding:6px 12px;border-bottom:1px solid var(--line);font-size:13px}
  .answer{font-size:22px;line-height:1.3;margin:0}.answer span{display:block}.small b{font-size:inherit;color:var(--strong)}.onlist{display:none}
  .answers{overflow:hidden auto}.answers .table{flex:none;height:max(330px,56svh)}
  .hintline{margin-left:6px}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:8px 18px;margin-bottom:14px}.stats b{display:block;font-size:23px;line-height:1.25}
  .chartbox{container-type:inline-size;flex:1;min-height:0;overflow:hidden auto;margin:0 calc(-1 * var(--page)) -14px;padding:0 var(--page) 30px}
  .btn[aria-expanded=true]{border-color:var(--acc);color:var(--acc)}
  .pop{position:absolute;right:0;top:calc(100% + 6px);z-index:12;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:16px 18px;width:min(360px,100%);display:grid;gap:12px}
  .pop h3,.pop p{margin:0}.pop p{overflow-wrap:anywhere}h4{margin:14px 0 4px;font-size:14px}.f{display:grid;gap:4px;font-weight:500}.t{display:flex;gap:9px;align-items:center;padding:4px 0}
  .pop.cols{width:min(690px,100%);grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:24px;max-height:66svh;overflow:hidden auto}.pop.cols>div{grid-column:span 1}.picks{margin-top:6px}
  .pop form,.cols form{align-content:start}.cols form{display:grid;gap:9px}.cols form .btn{justify-self:start}.team{display:flex;gap:8px;align-items:center;justify-content:space-between}.team .btn{padding:2px 9px}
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
  .r{text-align:right!important}.none{color:#5B6876}
  .mar{display:grid;grid-template-columns:58px minmax(0,1fr);gap:8px;align-items:center}.mar i{position:relative;height:15px;background:linear-gradient(#8895A3,#8895A3) center/1px 100% no-repeat}.mar u{position:absolute;top:3px;height:9px;background:var(--good)}.mar.loss{color:var(--bad-ink)}.mar.loss u{background:var(--bad)}
  .sect i{display:inline-block;width:9px;height:9px;margin-right:7px}
  .editable{height:100%;color:inherit;cursor:text}.editable:hover{background:var(--soft)}
  .ph{display:grid;justify-items:end;gap:3px;padding-right:12px!important}
  .empty{padding:34px 20px;max-width:34em}.empty b{font-size:17px}.empty p{margin:5px 0 13px}
  @media (max-width:800px){.layout.open .main{display:none}.filt{display:block}.main{padding:10px 0 0;gap:8px}.tools,.quick,.chips{padding:0 var(--page)}.pop{left:var(--page);right:var(--page);width:auto!important}.table{border-width:1px 0 0;border-radius:0}.chartbox{margin:0}}
  @media (max-width:800px){.asked{margin:0 var(--page)}.asked .chips{padding:0}.q b,.q .btn,.q:not(:has(.tag)){display:none}}
  @media (max-width:800px){.answers{padding-bottom:16px}.answers>:global(.box){margin:0 var(--page)}}
  @media (max-width:560px){.answer{font-size:19px}.answers .tools,.answers .table{display:none}.onlist{display:block;margin:0 var(--page);padding:11px}.bad{grid-template-columns:minmax(0,1fr);justify-items:start}.quick p,.see,.hintline{display:none}.quick button{padding:5px 8px}.tools .grow{display:none}.count{width:100%;margin:0}}
</style>
