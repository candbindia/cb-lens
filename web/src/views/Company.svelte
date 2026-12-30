<script>
  import { onMount, tick } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { D, sync, rowOf, tags } from '../lib/store.js'
  import { app, toast, go, back, canGoBack, openProfile, openCompare, companyPaths, rest } from '../lib/state.svelte.js'
  import { money, pct, date, num, link, fy } from '../lib/format.js'
  import { STAGE } from '../lib/look.js'
  import Mono from '../parts/Mono.svelte'
  import Skeleton from '../parts/Skeleton.svelte'
  import YearPick from '../parts/YearPick.svelte'

  const target = $state.snapshot(app.company)
  const GROUPS = [['Business', ['name', 'status', 'entity_type', 'sectors', 'subsectors']], ['Location and contact', ['district', 'city', 'pin', 'address', 'emails', 'website']],
    ['Money, latest year', ['revenue', 'profit', 'ebitda', 'fin_date', 'cap', 'employees']]]
  const LABEL = { name: 'Legal name', status: 'Status at registrar', entity_type: 'Entity type', sectors: 'Sectors, separated by commas', subsectors: 'Sub-sectors, separated by commas', district: 'District', city: 'City',
    pin: 'PIN code', address: 'Address', emails: 'Email', website: 'Website', revenue: 'Revenue, ₹ Cr', profit: 'Net profit, ₹ Cr', ebitda: 'EBITDA, ₹ Cr', cap: 'Paid-up capital, ₹ Cr', employees: 'Employees', fin_date: 'Year of figures' }
  const SAID = { ...LABEL, sectors: 'Sectors', subsectors: 'Sub-sectors', revenue: 'Revenue', profit: 'Net profit', ebitda: 'EBITDA', cap: 'Paid-up capital' }
  const CRORES = ['revenue', 'profit', 'ebitda', 'cap'], CHOICES = { status: 'status', district: 'district', entity_type: 'entity_type', city: 'city' }
  const METRICS = [['revenue', 'Revenue'], ['ebitda', 'EBITDA'], ['pat', 'Profit after tax'], ['networth', 'Net worth'], ['nta', 'Net tangible assets'], ['debt', 'Total debt']], YEARS = [2026, 2025, 2024]

  let data = $state.raw(null), sector = $state.raw(null), error = $state(''), saving = $state(false)
  let editing = $state(false), form = $state({}), base = $state.raw({}), others = $state.raw([]), notes = $state({}), noteBase = $state.raw({}), cin = $state(''), basis = $state(''), route = $state('')
  let c = $derived(data?.company), cod = $derived(data?.codissia[0]), cols = $derived.by(() => { app.rev; return [...D.columns] })
  const text = v => v === null || v === undefined ? '' : Array.isArray(v) ? v.join(', ') : String(v)
  const cr = v => v === null || v === undefined ? '' : String(+(v / 1e7).toFixed(7))
  const crore = v => v === null || v === undefined ? 'n/a' : '₹' + v.toLocaleString('en-IN', { maximumFractionDigits: 1 }) + ' Cr'

  const [main, side] = target.cod ? ['/codissia/' + target.cod] : companyPaths(target.id)
  let turn = 0
  const known = rowOf.get(target.id)   // the list already has the name, so it shows while the rest arrives
  let saved = false
  async function load() {
    const mine = ++turn, mineOnly = f => d => { if (mine === turn) f(d) }
    if (side) page(side, mineOnly(d => sector = d)).catch(() => {})
    try { await page(main + (basis ? '?basis=' + encodeURIComponent(basis) : ''), mineOnly(d => { if (editing && !saved) merge(d); else take(d) })) } catch (e) { if (mine === turn) error = e.message }
  }
  function take(d) {
    const first = !data
    data = d; error = ''
    if (first && target.part) setTimeout(() => jump(target.part))
    const now = Object.fromEntries(cols.map(x => [x.key, text(data.company?.custom[x.key])]))
    // a colleague's change shows up, but never over something typed here
    for (const k in now) if (!(k in notes) || notes[k] === (noteBase[k] ?? '')) notes[k] = now[k]
    noteBase = now
  }
  onMount(load)
  let seen = app.rev
  $effect(() => { if (app.rev !== seen) { seen = app.rev; load() } })
  const reload = async () => { const [, moved] = await Promise.all([load(), sync()]); if (moved) { app.rev++; seen = app.rev } }

  // ---- editing
  const values = () => ({ ...Object.fromEntries(c ? GROUPS.flatMap(g => g[1]).map(k => [k, CRORES.includes(k) ? cr(c[k]) : text(c[k])]) : []),
    ...Object.fromEntries(METRICS.flatMap(([m]) => YEARS.map((_, y) => [`fin.${m}.${y}`, text(cod?.fin[m]?.[y])]))) })
  function startEdit() { base = values(); form = { ...base }; others = []; settled = ''; asking = false; editing = true; scrollTo() }
  const changed = k => text(form[k]).trim() !== base[k]
  let edits = $derived(editing ? Object.keys(form).filter(changed) : [])
  let noteEdits = $derived(cols.filter(x => text(notes[x.key]).trim() !== (noteBase[x.key] ?? '')))
  $effect(() => { app.dirty = edits.length > 0 || noteEdits.length > 0 })
  onMount(() => () => { app.dirty = false })
  const top = () => document.querySelector('.page')?.parentElement
  const scrollTo = () => top()?.scrollTo({ top: 0 })
  const said = k => k === 'created' ? 'Company added' : k.startsWith('fin.') ? `${METRICS.find(m => m[0] === k.split('.')[1])[1]} FY${YEARS[k.split('.')[2]]}` : k.startsWith('custom.') ? cols.find(x => x.key === k.slice(7))?.label || k.slice(7) : SAID[k] || k

  // someone else saved while this form was open: take in what they changed, keep what was typed here, and say so
  function merge(d) {
    const was = base, last = data.history[0]?.id || 0
    take(d)
    const now = values(), theirs = Object.keys(now).filter(k => now[k] !== was[k])
    for (const k of theirs) if (text(form[k]).trim() === was[k]) form[k] = now[k]
    base = now
    const who = [...new Set(data.history.filter(h => h.id > last).map(h => h.user_email))].filter(w => w !== app.me.email)
    if (theirs.length) others = [...others, ...theirs.map(k => ({ k, who: who.join(', ') || 'Someone', to: (k === 'fin_date' ? fy(now[k]) : now[k]) || 'blank', both: text(form[k]).trim() !== now[k] }))]
  }
  // revenue, profit and EBITDA belong to one year, so a change to one raises a question about the rest
  const YEARLY = ['revenue', 'profit', 'ebitda']
  let settled = $state(''), asking = $state(false), yearBox = $state()
  let stamp = $derived([...YEARLY, 'fin_date'].map(k => form[k]).join('|'))
  let doubt = $derived.by(() => {
    if (!editing || !c || settled === stamp) return null
    const moved = YEARLY.filter(k => changed(k) && text(form[k]).trim()), left = YEARLY.filter(k => !changed(k) && base[k])
    if (moved.length && !changed('fin_date')) return { kind: 'year', what: moved }
    if (changed('fin_date') && base.fin_date && form.fin_date && left.length) return { kind: 'rest', what: left }
    return null
  })
  const names = ks => ks.map(k => SAID[k]).join(' and ')
  const sure = () => { settled = stamp; save() }
  function wipe() { for (const k of doubt.what) form[k] = ''; settled = stamp; save() }
  async function save(e) {
    e?.preventDefault()
    if (!edits.length) { editing = false; return }
    if (doubt) { asking = true; await tick(); document.querySelector('.ask')?.scrollIntoView({ block: 'center' }); return }
    saving = true
    const own = edits.filter(k => !k.startsWith('fin.')), fin = edits.filter(k => k.startsWith('fin.')).map(k => { const [, metric, year] = k.split('.'); return { metric, year: +year, value: text(form[k]).trim() } })
    try {
      for (const k of [...own.filter(k => CRORES.includes(k)), ...edits.filter(k => k.startsWith('fin.'))]) if (text(form[k]).trim() && !isFinite(+text(form[k]).replace(/,/g, ''))) throw new Error(`${said(k)}: enter a number`)
      const clean = v => text(v).trim().replace(/,/g, '')
      if (own.length) await api('/companies/' + c.id, 'PATCH', { version: c.version, changes: Object.fromEntries(own.map(k => { const v = text(form[k]).trim(); return [k, CRORES.includes(k) ? (v ? Math.round(+clean(v) * 1e7) : '') : k === 'employees' ? clean(v) : v] })) })
      if (fin.length) {
        const figures = fin.map(f => ({ ...f, value: clean(f.value) }))
        if (cod) await api(`/codissia/${cod.id}/fin`, 'PATCH', { version: cod.version, figures })
        else await api(`/companies/${c.id}/figures`, 'POST', { figures })
      }
      // the form closes once the new values are here, so the old ones never show again for a moment
      saved = true; app.dirty = false; await reload().catch(() => {}); editing = saved = false; toast('Saved'); scrollTo()
    } catch (x) {
      if (x.status === 409) { toast('Someone else changed this company while you were editing. Check the note at the top, then save again.'); await load(); scrollTo() }
      else { toast(x.message); if (own.length) await load() }
    }
    saving = false
  }
  async function saveNotes(e) {
    e.preventDefault()
    const changes = Object.fromEntries(noteEdits.map(x => ['custom.' + x.key, text(notes[x.key]).trim()]))
    try { await api('/companies/' + c.id, 'PATCH', { version: c.version, changes }); noteBase = { ...noteBase, ...Object.fromEntries(noteEdits.map(x => [x.key, text(notes[x.key]).trim()])) }; toast('Saved'); await reload() }
    catch (x) { toast(x.status === 409 ? 'Someone else changed this company just now. Your notes are still here; save again.' : x.message); await load() }
  }
  async function undo(h) { try { await api(`/history/${h.id}/undo`, 'POST'); toast('Change undone') } catch (x) { toast(x.message) } await reload() }
  async function remove() {
    if (!confirm(`Remove ${c.name} for everyone? Its notes and figures go with it.`)) return
    try { await api('/companies/' + c.id, 'DELETE'); app.dirty = false; if (await sync()) { app.rev++; seen = app.rev } toast('Company removed'); go('companies') } catch (x) { toast(x.message) }
  }
  async function linkCin(e) { e.preventDefault(); try { await api(`/codissia/${cod.id}/link`, 'POST', { cin }); toast('Linked'); await reload(); back() } catch (x) { toast(x.message) } }
  async function exportOne() {
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(await api('/export', 'POST', { ids: [c.id] }, true)); a.download = c.name.replace(/[^\w ]/g, '').trim() + '.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000) } catch (x) { toast(x.message) }
  }

  // ---- what the page shows
  let margin = $derived(c?.revenue > 0 && c.profit !== null ? c.profit / c.revenue : null)
  let em = $derived(c?.revenue > 0 && c.ebitda !== null ? c.ebitda / c.revenue : null)
  let figures = $derived(!c ? [] : [['Revenue', money(c.revenue)], ['Net profit', money(c.profit)], ['EBITDA', money(c.ebitda)], ['Profit margin', pct(margin)], ['EBITDA margin', pct(em)],
    ...(cod?.ratios.growth[0] != null ? [['Revenue growth', pct(cod.ratios.growth[0])]] : []), ...(cod?.fin.networth?.[0] != null ? [['Net worth', crore(cod.fin.networth[0])]] : []), ...(cod?.ratios.leverage[0] != null ? [['Debt to net worth', cod.ratios.leverage[0].toFixed(2)]] : []),
    ['Paid-up capital', money(c.cap)], ['Employees', c.employees ? num(c.employees) : 'n/a'], ['Equity raised', money(c.equity)], ['Figures as on', c.fin_date ? new Date(c.fin_date).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' }) : 'n/a']])
  let measures = $derived(sector?.by ? sector.measures : [])
  let good = $derived.by(() => {
    const out = [], m = n => measures.find(x => x.label === n)?.beats, r = cod?.fin.revenue || []
    if (m('Revenue') >= .75) out.push(`Bigger than ${Math.floor(m('Revenue') * 100)}% of its sector`)
    if (m('Profit margin') >= .75 && margin > 0) out.push(`Margin is higher than ${Math.floor(m('Profit margin') * 100)}% of its sector`)
    if (r[0] != null && r[1] != null && r[2] != null && r[0] > r[1] && r[1] > r[2]) out.push('Revenue up two years in a row')
    if (cod?.status.startsWith('Eligible')) out.push(`Fits the ${STAGE[cod.verdict]?.[0] || cod.verdict} route on the figures we have`)
    else if (!cod?.verdict && data.screen) out.push(`Looks big enough for ${data.screen === 'SME-scale' ? 'an SME' : 'a Mainboard'} listing, on one year of figures`)
    return out
  })
  let watch = $derived.by(() => {
    const out = [...(data?.flags || [])], m = n => measures.find(x => x.label === n)?.beats, r = cod?.fin.revenue || []
    if (m('Profit margin') != null && m('Profit margin') <= .25) out.push(`Margin is in the lowest quarter of its sector`)
    if (r[0] != null && r[1] != null && r[0] < r[1]) out.push('Revenue fell in FY2026')
    if (cod?.verdict && cod.fin.nta?.[0] == null) out.push('Net tangible assets not on record')
    if (cod?.capital.startsWith('Above')) out.push('Paid-up capital is ' + cod.capital.toLowerCase().replace('₹', '₹').replace(' cr ', ' Cr '))
    return out
  })
  let fit = $derived(cod?.routes.find(r => r.route === route) || cod?.routes.find(r => r.route === cod.verdict) || cod?.routes[0])
  const blankNta = t => /^Net tangible assets/.test(t) && cod.fin.nta?.[0] == null
  let chart = $derived.by(() => { const r = cod?.fin.revenue, p = cod?.fin.pat; if (!r?.some(v => v != null)) return null
    const all = [...r, ...(p || [])].filter(v => v != null), hi = Math.max(...all, .01), lo = Math.min(0, ...all); return { hi, lo, years: [2, 1, 0].map(i => ({ y: YEARS[i], r: r[i], p: p?.[i] ?? null })) } })
  const bar = v => { const span = chart.hi - chart.lo; return `height:${Math.abs(v ?? 0) / span * 150}px;margin-top:${v >= 0 ? (chart.hi - v) / span * 150 : chart.hi / span * 150}px` }
  let fund = $derived(data?.funding), equity = $derived(fund?.rounds.filter(r => r.equity) || []), debt = $derived(fund?.rounds.filter(r => !r.equity) || [])
  let topRound = $derived(Math.max(1e-9, ...equity.map(r => r.amount_cr || 0)))
  const people = v => (v || '').split(',').map(x => x.replace(/^[\s.]+|[\s.]+$/g, '')).filter(Boolean).join(', ')
  let contacts = $derived(data?.codissia.flatMap(x => x.contacts) || [])
  let parts = $derived([['figures', 'Figures'], ...(c ? [['sector', 'Against the sector']] : []), ['ipo', 'IPO check'], ...(c ? [['peers', 'Peers']] : []), ...(fund ? [['funding', 'Funding']] : []), ['contacts', 'Contacts'], ...(c ? [['notes', 'Team notes']] : []), ['history', 'History']])
  let here = $state('figures')
  function jump(k) { document.getElementById('p-' + k)?.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); here = k }
  function watchScroll(node) {
    const box = node.parentElement, on = () => { const line = box.getBoundingClientRect().top + 130; let k = parts[0][0]; for (const [p] of parts) { const el = document.getElementById('p-' + p); if (el && el.getBoundingClientRect().top <= line) k = p } if (box.scrollTop + box.clientHeight >= box.scrollHeight - 4 && box.scrollTop > 0) k = parts.at(-1)[0]; here = k }
    box.addEventListener('scroll', on, { passive: true }); return { destroy: () => box.removeEventListener('scroll', on) }
  }
  const show = (v, kind) => v === null || v === undefined ? 'n/a' : kind === 'money' ? money(v) : kind === 'pct' ? pct(v) : v.toLocaleString('en-IN', { maximumFractionDigits: 1 })
</script>

<div class="page" use:watchScroll>
{#if error && !data}<div class="box fail"><b>Couldn't load this company</b><p>{error}</p><div class="row"><button class="btn primary" onclick={load}>Try again</button><button class="btn" onclick={back}>Go back</button></div></div>
{:else if !data}
  {#if known !== undefined}<header><div class="crumb"><button class="link" title="Esc" onclick={back}>‹ {canGoBack() ? 'Back' : 'Companies'}</button></div>
    <div class="who"><Mono name={D.name[known]} sector={tags('sectors', known)[0]} size={52} /><div class="names"><h1>{D.name[known]}</h1><div class="facts"><code>{D.cin[known]}</code></div></div></div></header>{/if}
  <div style="padding:18px"><Skeleton tiles={4} rows={12} /></div>
{:else}
  <header>
    <div class="crumb"><button class="link" title="Esc" onclick={back}>‹ {canGoBack() ? 'Back' : 'Companies'}</button>{#if c?.sectors[0]}<span class="mut">/</span><button class="link" onclick={() => go('companies', { sel: { sectors: [c.sectors[0]] } })}>{c.sectors[0]}</button>{/if}</div>
    <div class="who"><Mono name={c?.name || cod.name} sector={c?.sectors[0]} size={52} />
      <div class="names"><h1>{c?.name || cod.name}</h1>
        {#if c}<div class="facts"><code>{c.cin}</code><b class:live={c.status === 'Active'} class:off={c.status && c.status !== 'Active' && c.status !== 'Not known'}>{c.status && c.status !== 'Not known' ? c.status : 'Status not on record'}</b>{#if c.district}<span>{c.district}</span>{/if}{#if c.subsectors[0]}<span>{c.subsectors[0]}</span>{/if}{#if c.inc}<span>Since {c.inc.slice(0, 4)}</span>{/if}{#if c.source === 'team'}<span class="tag blue" title="Typed in by hand, not from a file">Added by your team</span>{:else if c.source === 'list'}<span class="tag blue" title="It came in with a list, and isn't in the master file">Added from a list</span>{/if}
          {#if link(c.website)}<a href={link(c.website)} target="_blank" rel="noreferrer">Website</a>{/if}{#if link(c.tracxn_url)}<a href={link(c.tracxn_url)} target="_blank" rel="noreferrer">Tracxn</a>{/if}</div>
        {:else}<div class="facts"><b class="off">Not matched to the master database</b></div>{/if}</div>
      <div class="row acts">{#if editing}<button class="btn primary" disabled={saving || !edits.length} onclick={save}>{saving ? 'Saving…' : edits.length ? `Save ${edits.length} ${edits.length === 1 ? 'change' : 'changes'}` : 'No changes yet'}</button><button class="btn" onclick={() => { editing = false; load() }}>Cancel</button>
        {:else}<button class="btn" onclick={startEdit}>Edit</button>{#if c}{#if ['team', 'list'].includes(c.source) && app.me.role === 'admin'}<button class="btn danger" onclick={remove}>Remove</button>{/if}{#if app.me.can_export}<button class="btn" onclick={exportOne}>Export</button>{/if}<button class="btn primary" onclick={() => openCompare(c.id, 'one')}>Compare with a company</button>{/if}{/if}</div></div>
    {#if !editing}<nav aria-label="On this page">{#each parts as [k, l]}<button class:on={here === k} aria-current={here === k ? 'true' : undefined} onclick={() => jump(k)}>{l}</button>{/each}</nav>{/if}
  </header>

  {#if editing}
    <form class="body" onsubmit={save}>
      {#if others.length}<div class="note" role="alert"><span><b>{others[0].who} changed this company while you were editing.</b> {others.map(o => `${said(o.k)} is now ${o.to}`).join('; ')}. {others.some(o => o.both) ? `You typed something else for ${others.filter(o => o.both).map(o => said(o.k)).join(', ')}, and saving will replace theirs.` : 'What you typed is still here.'}</span><button type="button" class="btn" onclick={() => others = []}>Got it</button></div>{/if}
      {#if c}{#each GROUPS as [g, keys]}<section class="box"><h3>{g}</h3><div class="fields">
        {#each keys as k (k)}{#if k === 'fin_date'}<label class:changed={changed(k)} bind:this={yearBox}>{LABEL[k]}<YearPick bind:value={form[k]} had={base[k]} />{#if changed(k)}<small>Was {fy(base[k]) || 'not known'}</small>{/if}</label>{:else}<label class:changed={changed(k)}>{LABEL[k]}<input aria-label={SAID[k]} list={CHOICES[k] ? 'd-' + k : undefined} inputmode={CRORES.includes(k) || k === 'employees' ? 'decimal' : undefined} bind:value={form[k]}>{#if changed(k)}<small>Was {base[k] || 'blank'}</small>{/if}</label>{/if}{/each}</div>
        {#if doubt && asking && keys.includes('fin_date')}<div class="note ask" role="alert">
          {#if doubt.kind === 'year'}<span><b>{base.fin_date ? `Are these still the ${fy(base.fin_date)} figures?` : 'Which year are these figures for?'}</b> {base.fin_date ? `You changed ${names(doubt.what)} but not the year.` : 'The rough IPO check needs the year.'}</span>
            <button type="button" class="btn" onclick={() => yearBox.querySelector('select').focus()}>Choose the year</button><button type="button" class="btn" onclick={sure}>{base.fin_date ? `Yes, still ${fy(base.fin_date)}` : 'Save without a year'}</button>
          {:else}<span><b>{names(doubt.what)} still {doubt.what.length > 1 ? 'hold' : 'holds'} the {fy(base.fin_date)} {doubt.what.length > 1 ? 'numbers' : 'number'}.</b> Type the {fy(form.fin_date)} {doubt.what.length > 1 ? 'ones' : 'one'}, or leave {doubt.what.length > 1 ? 'them' : 'it'} blank until you know.</span>
            <button type="button" class="btn" onclick={wipe}>Blank {doubt.what.length > 1 ? 'them' : 'it'} and save</button><button type="button" class="btn" onclick={sure}>{doubt.what.length > 1 ? 'They are' : 'It is'} right, save</button>{/if}</div>{/if}</section>{/each}
        {#each Object.keys(CHOICES) as k}<datalist id="d-{k}">{#each D[k].d.filter(Boolean) as o}<option value={o}></option>{/each}</datalist>{/each}{/if}
      <section class="box"><h3>Three-year figures for the IPO check, ₹ Cr</h3><p class="mut">{cod ? 'The check updates when you save.' : 'Adding figures puts this company in the IPO pipeline.'} Leave a box empty if you don't have the figure.</p>
        <table class="plain"><thead><tr><th>Figure</th>{#each [2, 1, 0] as y}<th class="r">FY{YEARS[y]}</th>{/each}</tr></thead><tbody>
          {#each METRICS as [m, l]}<tr><td>{l}</td>{#each [2, 1, 0] as y}{@const k = `fin.${m}.${y}`}<td><input class="fig" class:changed={changed(k)} inputmode="decimal" aria-label="{l} FY{YEARS[y]}" bind:value={form[k]}></td>{/each}</tr>{/each}</tbody></table></section>
      <button class="btn primary" style="justify-self:start" disabled={saving || !edits.length}>Save changes</button>
    </form>
  {:else}
    <div class="body">
      <div class="duo" id="p-figures">
        <section class="box"><h3>Key figures</h3>
          {#if c}<div class="figs">{#each figures as [l, v]}<div><span>{l}</span><b>{v}</b></div>{/each}</div>
            {#if good.length || watch.length}<div class="sides">{#if good.length}<div><b class="g">Going for it</b>{#each good as t}<p>{t}</p>{/each}</div>{/if}{#if watch.length}<div><b class="w">Look into</b>{#each watch as t}<p>{t}</p>{/each}</div>{/if}</div>{/if}
          {:else}<p class="mut">This company is in the CODISSIA file but not matched to the master database, so only its three-year figures are shown.</p>
            {#if app.me.role === 'admin'}<form class="row" onsubmit={linkCin}><input aria-label="CIN" placeholder="CIN in the master database" bind:value={cin} required><button class="btn">Link company</button></form>{/if}{/if}</section>
        <section class="box"><h3>Three years</h3>
          {#if chart}<div class="key"><span><i style="background:var(--mid)"></i>Revenue</span><span><i style="background:var(--good)"></i>Profit after tax</span><span class="mut">₹ Cr</span></div>
            <div class="years">{#each chart.years as y}<div><div class="pair"><div><b>{y.r == null ? 'n/a' : num(+y.r.toFixed(1))}</b><i style="{bar(y.r)};background:var(--mid)"></i></div><div><b>{y.p == null ? 'n/a' : num(+y.p.toFixed(1)).replace('-', '−')}</b><i style="{bar(y.p)};background:{y.p < 0 ? 'var(--bad)' : 'var(--good)'}"></i></div></div><span class="mut">FY{y.y}</span></div>{/each}</div>
          {:else}<p>Only one year of figures is on record.</p><p class="mut">Add revenue, EBITDA and net worth for three years to see the trend and run the full IPO check.</p><button class="btn" onclick={startEdit}>Add three years of figures</button>{/if}</section>
      </div>

      <div class="duo">
        {#if c}<section class="box" id="p-sector"><div class="hd"><h3>Against the sector</h3>{#if sector?.by}<span class="mut">{num(sector.companies)} active in {sector.tag}</span><span class="key"><span><i class="dot"></i>This company</span><span><i class="mid"></i>Median</span><span><i class="mh"></i>Middle half</span></span>{/if}</div>
          {#if !sector}<Skeleton rows={5} />
          {:else if !sector.by}<p>No sector is on record, so there is nothing to compare with yet.</p><button class="btn" onclick={startEdit}>Add a sector</button>
          {:else}{#each measures as m (m.label)}
            <div class="strip"><b>{m.label}</b><span class="v">{show(m.mine, m.kind)}</span>
              {#if m.chart?.strip}{@const s = m.chart.strip}<span class="track" title="Median {show(m.median, m.kind)}. Middle half {show(m.low, m.kind)} to {show(m.high, m.kind)}"><i class="half" style="left:{s.low * 100}%;width:{(s.high - s.low) * 100}%"></i><i class="med" style="left:{s.mid * 100}%"></i>{#if s.mine !== null}<i class="me" style="left:{s.mine * 100}%"></i>{/if}</span>
                <span class="mut">{#if m.beats !== null}Above <b>{Math.floor(m.beats * 100)}%</b> of peers{:else}Median {show(m.median, m.kind)}{/if}</span>
              {:else}<span class="mut few">{m.n < 5 ? 'Too few peers have this figure' : `Median ${show(m.median, m.kind)}`}</span>{/if}</div>{/each}
            <button class="link more" onclick={() => openCompare(c.id)}>Compare with the sector in detail</button>{/if}</section>{/if}

        <section class="box" id="p-ipo"><h3>IPO check</h3>
          {#if cod?.verdict && fit}
            {@const t = STAGE[cod.verdict]}{@const met = fit.checks.filter(k => k.ok && !blankNta(k.text)).length}
            <div class="verdict {t?.[1] || ''}"><b>{t?.[0] || cod.verdict}</b><span>{cod.status === cod.verdict ? '' : cod.status}</span></div>
            <div class="seg">{#each cod.routes as r}<button aria-pressed={fit.route === r.route} onclick={() => route = r.route}>{STAGE[r.route][0]}</button>{/each}</div>
            <p class="mut">{met} of {fit.checks.length} checks met for {STAGE[fit.route][0]}</p>
            {#each fit.checks as k}{@const q = blankNta(k.text)}<div class="chk"><b class={q ? 'q' : k.ok ? 'y' : 'n'} aria-label={q ? 'Not on record' : k.ok ? 'Met' : 'Not met'}>{q ? '?' : k.ok ? '✓' : '✕'}</b><span>{k.text.replace(' (blank is let through)', '')}{q ? ': not on record' : ''}</span></div>{/each}
            {#if cod.capital}<div class="chk"><b class={cod.capital.startsWith('Above') ? 'n' : cod.capital === 'Not checked' ? 'q' : 'y'}>{cod.capital.startsWith('Above') ? '✕' : cod.capital === 'Not checked' ? '?' : '✓'}</b><span>Paid-up capital: {cod.capital === 'Not checked' ? 'not on record' : cod.capital.startsWith('Above') ? 'above' + cod.capital.slice(5) : 'within the cap'}</span></div>{/if}
          {:else if cod}<p>This company is in the CODISSIA file, but its three-year figures haven't been filled in.</p><button class="btn" onclick={startEdit}>Add three years of figures</button>
          {:else}{#if data.screen}<span class="tag {STAGE[data.screen][1]}">{data.screen}</span><p>Looks big enough for {data.screen === 'SME-scale' ? 'an SME' : 'a Mainboard'} listing, going by one year of figures. The full check needs three.</p>{:else}{#if c.cap == null && c.ebitda > 0 && c.fin_date}<p>The rough screen needs the paid-up capital too. Add it with Edit.</p>{:else}<p>It doesn't pass the rough screen, which looks for active, unlisted companies at least three years old with recent EBITDA.</p>{/if}{/if}
            <div class="figs one"><div><span>EBITDA</span><b>{money(c.ebitda)}</b></div><div><span>Paid-up capital</span><b>{money(c.cap)}</b></div></div><button class="btn" onclick={startEdit}>Add three years of figures</button>{/if}
          <p class="mut small">A screen, not advice. Confirm against current SEBI and exchange rules.</p></section>
      </div>

      {#if cod && METRICS.some(([m]) => cod.fin[m]?.some(v => v != null))}<section class="box"><div class="hd"><h3>Three-year figures</h3><span class="mut">₹ Cr</span><button class="link end" onclick={startEdit}>Edit figures</button></div>
        <table class="plain"><thead><tr><th style="width:34%"></th>{#each [2, 1, 0] as y}<th class="r">FY{YEARS[y]}</th>{/each}</tr></thead><tbody>
          {#each METRICS as [m, l]}<tr><td>{l}</td>{#each [2, 1, 0] as y}{@const v = cod.fin[m]?.[y]}<td class="r">{v == null ? 'n/a' : v.toLocaleString('en-IN', { maximumFractionDigits: 2 }).replace('-', '−')}</td>{/each}</tr>{/each}
          {#each [['growth', 'Revenue growth'], ['ebitda_margin', 'EBITDA margin'], ['pat_margin', 'Profit margin'], ['leverage', 'Debt to net worth']] as [k, l]}<tr class="mut"><td>{l}</td>{#each [2, 1, 0] as y}{@const v = cod.ratios[k][y]}<td class="r">{v == null ? 'n/a' : k === 'leverage' ? v.toFixed(2) : pct(v)}</td>{/each}</tr>{/each}</tbody></table></section>{/if}

      {#if c}<section class="box" id="p-peers"><div class="hd"><h3>Closest peers</h3>{#if data.peers}{#if data.peers.options.length > 1}<label class="by">Compare by <select value={data.peers.basis} onchange={e => { basis = e.target.value; load() }}>{#each data.peers.options as o}<option>{o}</option>{/each}</select></label>{:else}<span class="mut">{data.peers.basis}</span>{/if}{/if}</div>
        {#if data.peers}{@const p = data.peers.stats}<div class="facts4"><span><b>{num(p.companies)}</b> active companies</span><span><b>{num(p.new3)}</b> new in 3 years, {num(p.prev3)} in the 3 before</span><span><b>{pct(p.median_margin)}</b> median margin</span><span><b>{p.with_fin ? pct(p.profitable / p.with_fin) : 'n/a'}</b> in profit</span></div>
          {#if data.peers.rank.length}<p>{#each data.peers.rank as r, i}{i ? ' ' : ''}{r.metric}: higher than <b>{pct(r.beats)}</b> of {num(r.of)} peers.{/each}</p>{/if}
          <p class="mut">Similar revenue, same district first. Likely competitors, not confirmed ones.</p>{/if}
        {#if data.peers?.close.length}{@const hi = Math.max(c.revenue || 0, ...data.peers.close.map(x => x.revenue))}
          <table class="plain peers"><thead><tr><th style="width:36%">Company</th><th>District</th><th style="width:28%">Revenue</th><th class="r">Net profit</th></tr></thead><tbody>
            <tr class="self"><td><b>{c.name}</b></td><td>{c.district || 'n/a'}</td><td><span class="rv"><span>{money(c.revenue)}</span><i style="width:{Math.max(0, c.revenue || 0) / hi * 100}%;background:var(--hot)"></i></span></td><td class="r">{money(c.profit)}</td></tr>
            {#each data.peers.close as x (x.id)}<tr><td><button class="link" onpointerenter={() => rest(x.id)} onpointerleave={() => rest()} onclick={() => openProfile({ id: x.id })}>{x.name}</button></td><td>{x.district || 'n/a'}</td><td><span class="rv"><span>{money(x.revenue)}</span><i style="width:{x.revenue / hi * 100}%;background:var(--mid)"></i></span></td><td class="r">{money(x.profit)}</td></tr>{/each}</tbody></table>
        {:else}<p class="mut">{data.peers ? 'No peers with revenue on record.' : 'No sector is on record for this company, so peers can’t be worked out.'}</p>{/if}</section>{/if}

      {#if fund}<section class="box" id="p-funding"><div class="hd"><h3>Funding</h3>{#if fund.about?.equity_cr != null}<span><b>{crore(fund.about.equity_cr)}</b> equity raised</span>{/if}{#if fund.about?.stage}<span>Stage <b>{fund.about.stage}</b></span>{/if}{#if fund.about?.valuation_cr != null}<span>Valued at <b>{crore(fund.about.valuation_cr)}</b></span>{/if}</div>
        {#if fund.about?.description || people(fund.about?.founders)}<p>{#if fund.about.description}<span>{fund.about.description.replace(/\.?\s*$/, '.')}</span> {/if}{#if people(fund.about.founders)}<span class="who2"><span class="mut">Founders:</span> {people(fund.about.founders)}</span>{/if}</p>{/if}
        {#if equity.length}<table class="plain fund"><thead><tr><th style="width:12%">Date</th><th style="width:15%">Round</th><th style="width:24%">Amount</th><th>Investors</th><th class="r" style="width:15%">Value after round</th><th style="width:8%"></th></tr></thead><tbody>
          {#each equity as r}<tr><td>{r.on_date ? date(r.on_date) : 'n/a'}</td><td><b>{r.round || 'n/a'}</b></td><td><span class="rv"><span>{crore(r.amount_cr)}</span><i style="width:{(r.amount_cr || 0) / topRound * 100}%;background:var(--mid)"></i></span></td><td>{r.investors || 'n/a'}</td><td class="r">{crore(r.post_money_cr)}</td><td>{#if link(r.source_link)}<a href={link(r.source_link)} target="_blank" rel="noreferrer">Source</a>{/if}</td></tr>{/each}</tbody></table>
        {:else}<p class="mut">No equity rounds in the funding file for 2024 to 2026.</p>{/if}
        {#if debt.length}<h4>{debt.some(r => /grant/i.test(r.round || '')) ? 'Debt and grants' : 'Debt'}, listed separately from equity</h4><div class="debt">{#each debt as r}<span>{r.on_date ? date(r.on_date) : 'n/a'}</span><b>{crore(r.amount_cr)}</b><span>{r.round || 'Debt'}</span><span>{r.investors || 'n/a'}</span>{/each}</div>{/if}</section>{/if}

      <div class="duo even">
        <section class="box" id="p-contacts"><h3>Contacts</h3>
          {#if c}<dl><dt>Company email</dt><dd>{#if c.emails}{#each c.emails.split(/[,;\s]+/).filter(Boolean) as e, i}{i ? ', ' : ''}{#if e.includes('@')}<a href="mailto:{e}">{e}</a>{:else}{e}{/if}{/each}{:else}n/a{/if}</dd><dt>Address</dt><dd>{[c.address, c.city, c.pin].filter(Boolean).join(', ') || 'n/a'}</dd></dl>{/if}
          {#if contacts.length}<table class="plain"><thead><tr><th>Name</th><th>Email</th><th style="width:20%"></th></tr></thead><tbody>{#each contacts as p}<tr><td>{p.name}</td><td>{p.email || 'n/a'}</td><td>{#if link(p.linkedin)}<a href={link(p.linkedin)} target="_blank" rel="noreferrer">LinkedIn</a>{/if}</td></tr>{/each}</tbody></table>
          {:else}<p class="mut">No named contacts on record.</p>{/if}</section>
        {#if c}<section class="box" id="p-notes"><h3>Team notes</h3>
          {#if cols.length}<form class="notes" onsubmit={saveNotes}>{#each cols as x (x.key)}
            <label class:long={x.type === 'notes'}>{x.label}{#if x.type === 'notes'}<textarea rows="4" aria-label={x.label} bind:value={notes[x.key]}></textarea>
              {:else if x.type === 'dropdown' || x.type === 'yesno'}<select aria-label={x.label} bind:value={notes[x.key]}><option value="">(blank)</option>{#each x.type === 'yesno' ? ['Yes', 'No'] : x.options as o}<option>{o}</option>{/each}</select>
              {:else}<input type={x.type === 'date' ? 'date' : x.type === 'number' ? 'number' : 'text'} step="any" aria-label={x.label} bind:value={() => notes[x.key] ?? '', v => notes[x.key] = v == null ? '' : String(v)}>{/if}</label>{/each}
            <button class="btn primary" disabled={!noteEdits.length}>Save notes</button></form>
          {:else}<p class="mut">Your team has no columns of its own yet, such as Lead status or Notes.</p><button class="btn" onclick={() => go('companies')}>Add one under Columns</button>{/if}</section>{/if}
      </div>

      {#if c}<section class="box"><details><summary>All registration details</summary><dl class="all">
        {#each [['Legal name', c.name], ['CIN', c.cin], ['Entity type', c.entity_type], ['Listed', c.listed], ['Incorporated', c.inc && date(c.inc)], ['Sectors', c.sectors.join(', ')], ['Sub-sectors', c.subsectors.join(', ')], ['Industry classification', c.nic], ['Authorised capital', money(c.auth_cap)], ['Loans outstanding', money(c.loans)], ['Credit rating', c.rating], ['Auditors', text(c.auditors)], ['Record from', c.source === 'funding' ? 'Funding file (not in the master database)' : 'Master database'],
          ...(cod ? [['Auditor (CODISSIA)', [cod.auditor, cod.auditor_firm].filter(Boolean).join(', ')], ['Promoter holding', cod.promoter_holding === null ? '' : cod.promoter_holding + '%'], ['Shareholders', text(cod.shareholders)]] : [])] as [l, v]}<dt>{l}</dt><dd>{v || 'n/a'}</dd>{/each}</dl></details></section>{/if}

      <section class="box" id="p-history"><h3>History</h3>
        {#if data.history.length}<table class="plain hist"><thead><tr><th style="width:17%">When</th><th style="width:20%">Who</th><th style="width:18%">What</th><th>Before</th><th>After</th><th style="width:90px"></th></tr></thead><tbody>
          {#each data.history as h (h.id)}<tr><td>{new Date(h.at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}</td><td>{h.user_email}</td><td>{said(h.field)}</td><td>{h.field === 'created' ? '' : h.field === 'fin_date' ? fy(h.old) || 'blank' : CRORES.includes(h.field) ? money(h.old) : text(h.old) || 'blank'}</td><td><b>{h.field === 'fin_date' ? fy(h.new) || 'blank' : CRORES.includes(h.field) ? money(h.new) : text(h.new) || 'blank'}</b></td><td>{#if h.field !== 'created'}<button class="btn" onclick={() => undo(h)}>Undo</button>{/if}</td></tr>{/each}</tbody></table>
        {:else}<p class="mut">No changes yet. Every edit your team makes is listed here and can be undone.</p>{/if}</section>
    </div>
  {/if}
{/if}
</div>

<style>
  .fail{max-width:480px;margin:10svh auto}p{margin:4px 0 8px}h4{margin:14px 0 6px;font-size:14px}
  header{position:sticky;top:0;z-index:8;background:var(--card);border-bottom:1px solid var(--edge);padding:9px var(--page) 0}
  .crumb{display:flex;gap:6px;font-size:13px}.who{display:flex;flex-wrap:wrap;gap:12px 14px;align-items:center;padding:8px 0 9px}.names{flex:1 1 380px;min-width:0}h1{font-size:23px;overflow-wrap:anywhere}
  .facts{display:flex;flex-wrap:wrap;gap:2px 16px;color:var(--mut);margin-top:2px}.live{color:var(--good-ink)}.off{color:var(--bad-ink)}
  header nav{display:flex;flex-wrap:wrap;gap:0 24px}header nav button{padding:7px 0 9px;font-weight:500}header nav button:hover{color:var(--acc)}header nav .on{color:#134A9C;box-shadow:inset 0 -3px var(--acc)}
  .body{padding:14px var(--page) 40px;display:grid;gap:14px}.body>*{min-width:0}[id^=p-]{scroll-margin-top:148px}
  .duo{display:grid;grid-template-columns:minmax(0,2.3fr) minmax(0,1fr);gap:14px}.duo.even{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)}.duo>:only-child{grid-column:1/-1}
  .figs{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:0 28px}.figs div{display:flex;justify-content:space-between;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}.figs span{color:var(--mut)}.figs.one{grid-template-columns:minmax(0,1fr);margin-bottom:12px}
  .sides{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:8px 30px;margin-top:14px}.sides p{margin:4px 0 0}.g{color:var(--good-ink)}.w{color:var(--bad-ink)}
  .key{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px}.key i{display:inline-block;width:11px;height:11px;margin-right:6px}.key .mut:last-child{margin-left:auto}
  .years{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin-top:8px;text-align:center}.pair{display:grid;grid-template-columns:1fr 1fr;gap:4px;height:178px;overflow:hidden}.pair b{display:block;font-size:13px;height:20px}.pair i{display:block;min-height:1px}
  .hd{display:flex;flex-wrap:wrap;gap:4px 18px;align-items:baseline;margin-bottom:8px}.hd h3{margin:0}.hd .key{margin-left:auto}.key .dot{border-radius:50%;background:var(--hot)}.key .mid{width:3px;height:13px;background:var(--ink);vertical-align:-2px}.key .mh{width:22px;background:var(--light)}
  .strip{display:grid;grid-template-columns:112px 86px minmax(70px,1fr) 148px;gap:14px;align-items:center;padding:9px 0;border-top:1px solid var(--line)}.strip b{font-size:14px;margin:0}.v{text-align:right;font-weight:500}.few{grid-column:span 2}
  .track{position:relative;height:18px;background:var(--bg)}.track i{position:absolute}.half{top:0;bottom:0;background:var(--light)}.med{top:-2px;bottom:-2px;width:3px;margin-left:-1px;background:var(--ink)}.me{top:1px;width:16px;height:16px;margin-left:-8px;border-radius:50%;background:var(--hot);box-shadow:0 0 0 2px #fff}
  .more{margin-top:8px}
  .verdict{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:center;border-radius:4px;padding:9px 13px;background:#E9EDF1;margin-bottom:10px}.verdict b{font-size:17px}.verdict.blue{background:var(--s1);color:var(--strong)}.verdict.hot{background:var(--hot-bg);color:var(--hot-ink)}
  .chk{display:grid;grid-template-columns:18px 1fr;gap:8px;padding:6px 0;border-top:1px solid var(--line)}.y{color:var(--good-ink)}.n{color:var(--bad-ink)}.q{color:var(--hot-ink)}.small{font-size:13px;margin:10px 0 0}
  .rv{display:grid;grid-template-columns:86px minmax(0,1fr);gap:9px;align-items:center}.rv span{text-align:right}.rv i{height:10px}.self td{background:#FEF4EC}
  .by{display:flex;gap:8px;align-items:center;color:var(--mut)}.end{margin-left:auto}.facts4{display:flex;flex-wrap:wrap;gap:4px 26px;margin-bottom:6px}
  .who2{margin-left:6px}
  .debt{display:grid;grid-template-columns:auto auto auto minmax(0,1fr);gap:5px 20px;background:var(--panel);border-radius:4px;padding:10px 13px}
  dl{display:grid;grid-template-columns:minmax(0,130px) minmax(0,1fr);gap:6px 12px;margin:0 0 12px}dt{color:var(--mut)}dd{margin:0;overflow-wrap:anywhere}.all{grid-template-columns:minmax(0,190px) minmax(0,1fr);margin:12px 0 0}
  .notes{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(180px,100%),1fr));gap:12px}.notes label,.fields label{display:grid;gap:4px;font-weight:500;align-content:start}.notes :is(input,select,textarea),.fields input{width:100%;font-weight:400}.long{grid-column:1/-1}.notes .btn{justify-self:start;grid-column:1/-1}textarea{resize:vertical}
  .note{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;background:var(--hot-bg);color:#5E2C0A;border-radius:4px;padding:11px 15px}.note span{flex:1 1 380px}.ask{margin-top:14px}
  .fields{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(220px,100%),1fr));gap:13px 18px}.changed input,input.changed{border-color:var(--hot);box-shadow:0 0 0 1px var(--hot)}.changed small{color:var(--hot-ink)}.fig{width:100%;text-align:right}
  @media (max-width:1080px){.duo,.duo.even{grid-template-columns:minmax(0,1fr)}}
  @media (max-width:800px){header{position:static}header nav{display:none}.acts{width:100%}.acts .btn{flex:1;text-align:center;padding:9px}[id^=p-]{scroll-margin-top:12px}
    .strip{grid-template-columns:minmax(0,1fr) auto;gap:5px 12px}.track{grid-column:1/-1;order:3}.strip>.mut{grid-column:1/-1;order:4}.few{order:3}
    .hist :is(th,td):nth-child(2),.hist :is(th,td):nth-child(4),.peers :is(th,td):nth-child(2),.fund :is(th,td):nth-child(5){display:none}.hist th:first-child{width:26%!important}.hist th:nth-child(3){width:24%!important}.rv{grid-template-columns:minmax(0,1fr)}.rv span{text-align:left}.debt{grid-template-columns:auto 1fr}.names{flex-basis:200px}h1{font-size:19px}
    .fund th{width:auto!important}.peers th:first-child{width:46%!important}.peers th:nth-child(3){width:28%!important}}
</style>
