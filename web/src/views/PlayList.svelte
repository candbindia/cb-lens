<script module>
  const kept = new Map()
</script>

<script>
  // One private list: the file's columns beside what the app has today, and a note on each company.
  import { onMount, tick, untrack } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { D, rowOf, str, stage } from '../lib/store.js'
  import { app, toast, openPlay, openProfile, refreshMe, rest } from '../lib/state.svelte.js'
  import { num, money, fy, date } from '../lib/format.js'
  import { STAGE } from '../lib/look.js'
  import { blankPlay, columnFilters, runPlay } from '../lib/play.js'
  import Facet from '../parts/Facet.svelte'
  import Panel from '../parts/Panel.svelte'
  import ImportSave from '../parts/ImportSave.svelte'
  import FindCompany from '../parts/FindCompany.svelte'
  import Skeleton from '../parts/Skeleton.svelte'

  const id = app.play, PER = 50, STATE = { have: ['In the app', 'good'], unsure: ['Not sure', 'hot'], none: ['Not in the app', ''], noname: ['No name', ''] }
  let list = $state.raw(null), rows = $state.raw([]), error = $state(''), f = $state(kept.get(id)?.f ?? blankPlay()), at = $state(kept.get(id)?.at ?? 0), panel = $state(false), saving = $state.raw(null), picked = $state(null), menu = $state(false), naming = $state(null), finding = $state(false), busy = $state(false), room = $state(1200)
  const load = () => page('/play/' + id, r => { list = r; rows = r.rows; error = '' }).catch(e => error = e.message)
  onMount(load)

  // the filters are still there after a look at a company page
  $effect(() => { kept.set(id, { f: $state.snapshot(f), at }) })

  // ---- which of the file's columns the table shows; the rest are in the panel
  const mark = 'cbci-play-' + id
  let shown = $state([])
  $effect(() => { if (list && !untrack(() => shown.length)) shown = start() })
  function start() {
    try { const s = JSON.parse(localStorage.getItem(mark)); if (Array.isArray(s) && s.every(i => i < list.columns.length)) return s } catch {}
    // what the app doesn't have says most, above all a column with few different answers
    const score = i => { const v = rows.map(r => r.cells[i]).filter(x => x !== null), kinds = new Set(v).size; return (list.columns[i].field ? 0 : 2) + (v.length > rows.length / 4 ? 1 : 0) + (kinds > 1 && kinds <= 12 && kinds < v.length ? 3 : 0) + (list.columns[i].money ? 2.5 : 0) }
    return list.columns.map((c, i) => i).filter(i => !['name', 'cin', 'district', 'city'].includes(list.columns[i].field) && score(i) > 0).sort((a, b) => score(b) - score(a)).slice(0, 3)
  }
  function flip(i) { shown = shown.includes(i) ? shown.filter(x => x !== i) : [i, ...shown]; try { localStorage.setItem(mark, JSON.stringify(shown)) } catch {} }
  // the column ticked last comes first when there isn't room for all
  let fits = $derived(picked !== null ? 1 : room > 1250 ? 4 : room > 960 ? 3 : room > 700 ? 2 : 1)
  let cols = $derived(shown.slice(0, fits).sort((a, b) => a - b))

  // ---- each row beside the app's figures, as they are now
  const col = f => list.columns.findIndex(c => c.field === f)
  const cell = (r, f) => { const i = col(f); return i < 0 ? null : r.cells[i] }
  const ours = r => { app.rev; return r.company ? rowOf.get(r.company) : undefined }
  const kind = r => r.state === 'have' && ours(r) === undefined ? 'none' : r.state
  const title = r => cell(r, 'name') || (ours(r) !== undefined ? D.name[ours(r)] : cell(r, 'cin') || 'No name given')
  const place = r => cell(r, 'district') || cell(r, 'city') || (ours(r) !== undefined ? str('district', ours(r)) : '')
  const val = (c, v) => v === null || v === undefined || v === '' ? 'n/a' : c.money && typeof v === 'number' ? money(v) : typeof v === 'number' ? num(v) : v
  let notes = $derived(rows.reduce((a, r) => a + !!r.note, 0))
  const screen = o => STAGE[stage(o)]?.[0] ?? (stage(o) || NONE)
  const NONE = 'No result', UNKNOWN = 'Not known', NOTE = ['With a note', 'No note'], said1 = r => STATE[kind(r)][0]
  // what the app knows about a row, in the words of the filters
  const live = r => { const o = ours(r); return { name: o === undefined ? '' : D.name[o], revenue: o === undefined ? null : D.revenue[o], profit: o === undefined ? null : D.profit[o], found: [said1(r)], screen: [o === undefined ? UNKNOWN : screen(o)], note: [NOTE[r.note ? 0 : 1]] } }
  let cells = $derived(list ? columnFilters(list, list.rows) : [])
  let screens = $derived((app.rev, [...new Set(rows.map(r => live(r).screen[0]))]))
  let groups = $derived([...cells, { key: 'found', label: 'Found', values: Object.values(STATE).map(s => s[0]) }, { key: 'screen', label: 'IPO screen', values: screens }, { key: 'note', label: 'Your note', values: NOTE }])
  let result = $derived((app.rev, runPlay(rows, groups, f, live)))
  let found = $derived.by(() => {
    const big = r => { const i = ours(r); return i === undefined ? null : D.revenue[i] }
    return result.rows.map(r => [r, big(r)]).sort((a, b) => a[1] === null ? (b[1] === null ? a[0].row - b[0].row : 1) : b[1] === null ? -1 : b[1] - a[1]).map(x => x[0])
  })
  const flipSel = (k, v) => { const s = f.sel[k] ?? []; f.sel = { ...f.sel, [k]: s.includes(v) ? s.filter(x => x !== v) : [...s, v] }; at = 0 }
  const setRange = (k, n, v) => { const r = [...(f.range[k] ?? ['', ''])]; r[n] = v; f.range = { ...f.range, [k]: r }; at = 0 }
  const clear = () => { f = blankPlay(); at = 0 }
  const inCr = name => /\bcr(ore)?s?\b/i.test(name) ? '' : ', ₹ Cr'
  const label = k => k === 'revenue' ? 'Revenue in the app' : groups.find(g => g.key === k)?.label
  let chips = $derived([
    ...(f.q.trim() ? [[`“${f.q.trim()}”`, () => f.q = '']] : []),
    ...Object.entries(f.sel).flatMap(([k, v]) => v.map(x => [/^c\d/.test(k) || k === 'screen' ? `${label(k)}: ${x}` : x, () => flipSel(k, x)])),
    ...Object.entries(f.range).filter(([, r]) => r[0] || r[1]).map(([k, [a, b]]) => [`${label(k)} ${a && b ? `₹${a} to ₹${b}` : a ? `from ₹${a}` : `up to ₹${b}`} Cr`, () => { f.range = { ...f.range, [k]: ['', ''] } }]),
    ...(f.result ? [[f.result === 'loss' ? 'Loss' : 'Profit', () => f.result = '']] : [])])
  const opened = g => f.sel[g.key]?.length > 0 || g.key === cells.find(x => !x.money && !x.place)?.key || ['found', 'screen'].includes(g.key)
  let view = $derived(found.slice(at, at + PER))
  // removing rows, by a filter or by settling one, never leaves an empty page behind
  $effect(() => { if (at && at >= found.length) at = Math.max(0, Math.floor((found.length - 1) / PER) * PER) })

  // ---- one company
  let p = $derived(picked === null ? null : rows.find(r => r.row === picked)), i = $derived(p ? ours(p) : undefined)
  const PAIRS = [['name', 'Name', i => D.name[i]], ['district', 'District', i => str('district', i)], ['city', 'City', i => str('city', i)], ['cin', 'CIN', i => D.cin[i]], ['revenue', 'Revenue', i => D.revenue[i], 1], ['profit', 'Net profit', i => D.profit[i], 1], ['ebitda', 'EBITDA', i => D.ebitda[i], 1], ['cap', 'Paid-up capital', i => D.cap[i], 1], ['entity_type', 'Type', i => str('entity_type', i)], ['status', 'Status', i => str('status', i)]]
  // always these, and any other that the file has too
  let pairs = $derived(p ? PAIRS.filter(([f]) => ['name', 'district', 'cin', 'revenue', 'profit', 'ebitda'].includes(f) || col(f) >= 0) : [])
  let extra = $derived(p ? list.columns.map((c, n) => [c, p.cells[n]]).filter(([c, v]) => !PAIRS.some(([f]) => f === c.field) && v !== null) : [])
  // on a small screen the company takes the whole page, so closing it goes back to the same place in the table
  let spot = 0, pane = $state()
  const small = () => innerWidth <= 1000
  function open(r) { flush(); if (picked === null) spot = pane?.scrollTop ?? 0; picked = r.row; finding = false; note = r.note; said = ''; }
  async function shut() { flush(); picked = null; if (small()) { await tick(); pane?.scrollTo(0, spot) } }
  async function send(row, body) {
    const r = await api(`/play/${id}/rows/${row}`, 'PATCH', body)
    rows = rows.map(x => x.row === row ? { ...x, state: r.state, company: r.company, note: r.note } : x)
  }
  async function pick(company) { busy = true; try { await send(p.row, { company }); finding = false; if (company) toast('Saved') } catch (e) { toast(e.message) } busy = false }

  // ---- the note saves itself a moment after typing stops
  let note = $state(''), said = $state(''), timer
  const changed = () => p && note.trim() !== p.note
  async function keepNote(row, text) {
    said = 'Saving…'
    try { await send(row, { note: text }); if (picked === row) said = 'Saved' }
    catch (e) { if (picked === row) said = `Not saved: ${e.message}`; else toast(`A note was not saved: ${e.message}`) }
  }
  function typed() { said = ''; app.dirty = true; clearTimeout(timer); timer = setTimeout(flush, 800) }
  function flush() { clearTimeout(timer); app.dirty = false; if (changed()) keepNote(p.row, note.trim()) }
  onMount(() => () => flush())

  // ---- take it further
  async function download() {
    flush(); busy = true
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(await api(`/play/${id}/export`, 'POST', { rows: found.map(r => r.row) }, true)); a.download = list.name.replace(/[^\p{L}\p{N} _-]/gu, '').trim().slice(0, 60) + '.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000) } catch (x) { toast(x.message) }
    busy = false
  }
  async function toMain() { flush(); busy = true; try { saving = await api(`/play/${id}/main`, 'POST', {}); picked = null } catch (x) { toast(x.message) } busy = false }
  const say = (c, v) => v === undefined || v === null || v === '' ? 'n/a' : c.money ? money(v) : c.key === 'fin_date' ? fy(v) : c.key === 'inc' ? (v.endsWith('-01-01') ? v.slice(0, 4) : date(v)) : Array.isArray(v) ? v.join(', ') : typeof v === 'number' ? num(v) : v

  async function rename(e) { e.preventDefault(); try { await api('/play/' + id, 'PATCH', { name: naming }); list = { ...list, name: naming.trim() }; naming = null } catch (x) { toast(x.message) } }
  async function remove() {
    menu = false
    if (!confirm(`Delete “${list.name}”?${notes ? ` Your ${num(notes)} ${notes === 1 ? 'note goes' : 'notes go'} with it.` : ''} This can’t be undone.`)) return
    try { await api('/play/' + id, 'DELETE'); toast('List deleted'); refreshMe(); openPlay() } catch (x) { toast(x.message) }
  }
</script>

{#snippet between(name, k)}<div class="range"><strong>{name}{inCr(name)}</strong>{#each ['From', 'To'] as w, n}<input inputmode="decimal" placeholder={w} aria-label="{name} {w.toLowerCase()}" value={f.range[k]?.[n] ?? ''} oninput={e => setRange(k, n, e.target.value)}>{/each}</div>{/snippet}

<svelte:window onkeydown={e => { if (e.key === 'Escape' && !e.defaultPrevented) { if (menu) { menu = false; e.preventDefault() } else if (panel) { panel = false; e.preventDefault() } else if (picked !== null) { shut(); e.preventDefault() } } }} />
{#if error}<div class="box fail"><b>Couldn’t open this list</b><p>{error}</p><button class="btn" onclick={() => openPlay()}>Go to your lists</button></div>
{:else if !list}<div style="padding:18px"><Skeleton tiles={0} rows={12} /></div>
{:else if saving}<div class="alone"><ImportSave file={saving} {say} backto="Your list" onback={() => saving = null} onlost={m => { saving = null; toast(m) }} onsaved={() => { saving = null; load() }} /></div>
{:else}<div class="both" class:open={!!p} class:filtering={panel}>
  <Panel on={chips.length} total={found.length} open={panel} onclear={clear} onclose={() => panel = false}>
    <div class="range"><input class="full" type="search" placeholder="Find in this list" aria-label="Find in this list" value={f.q} oninput={e => { f.q = e.target.value; at = 0 }}></div>
    {#if cells.length}<h3>From your list</h3>{/if}
    {#each result.groups as g (g.key)}{#if g.key === 'found'}<h3>From the app</h3>{/if}{#if g.money}{@render between(g.label, g.key)}{:else if g.key !== 'note'}<Facet label={g.label} values={g.values} counts={g.counts} selected={f.sel[g.key] || []} open={opened(g)} ontoggle={v => flipSel(g.key, v)} />{/if}{/each}
    {@render between('Revenue', 'revenue')}
    <div class="range"><strong>Profit or loss</strong><div class="seg full">{#each [['', 'Any'], ['profit', 'Profit'], ['loss', 'Loss']] as [v, l]}<button aria-pressed={f.result === v} onclick={() => { f.result = v; at = 0 }}>{l}</button>{/each}</div></div>
    <h3>Yours</h3>{#each result.groups.filter(g => g.key === 'note') as g (g.key)}<Facet label={g.label} values={g.values} counts={g.counts} selected={f.sel.note || []} open={f.sel.note?.length > 0} ontoggle={v => flipSel('note', v)} />{/each}
  </Panel>
  <div class="wrap" bind:clientWidth={room} bind:this={pane}>
  <div class="top">{#if naming === null}<button class="link" onclick={() => openPlay()}>‹ Playground</button><h1>{list.name}</h1><span class="tag blue">Only you see it</span><span class="grow"></span>
      <div class="more"><button class="btn" aria-expanded={menu} onclick={() => menu = !menu}>More</button>{#if menu}<div class="pop fade-in">
        <h3>Columns in the table</h3>{#each list.columns as c, n}{#if !['name', 'cin', 'district', 'city'].includes(c.field)}<label><input type="checkbox" checked={shown.includes(n)} onchange={() => flip(n)}><span>{c.head}</span></label>{/if}{/each}
        {#if shown.length > fits}<p class="mut">This screen has room for {fits}. The ones you tick last are shown.</p>{/if}
        <hr><button onclick={() => { menu = false; naming = list.name }}>Rename</button><button class="del" onclick={remove}>Delete list</button></div>{/if}</div>
      <button class="btn" disabled={!app.me.can_export || !found.length || busy} title={app.me.can_export ? '' : 'Ask your Admin to turn on export for you'} onclick={download}>Export</button>
      {#if app.me.role === 'admin'}<button class="btn primary" disabled={busy} onclick={toMain}>Add to main data</button>{/if}
    {:else}<form class="row" onsubmit={rename}><input aria-label="List name" bind:value={naming} maxlength="80" required><button class="btn primary">Save name</button><button type="button" class="btn" onclick={() => naming = null}>Cancel</button></form>{/if}</div>
  <div class="sum"><b class="count" role="status">{chips.length ? `${num(found.length)} of ${num(rows.length)}` : num(rows.length)} {rows.length === 1 ? 'row' : 'rows'}</b><button class="btn filt" onclick={() => panel = true}>{chips.length ? `Filters, ${chips.length} on` : 'Filters'}</button>
    {#each chips as [t, off]}<button class="chip" aria-label="Remove filter {t}" onclick={() => { off(); at = 0 }}>{t} ×</button>{/each}{#if chips.length}<button class="link" onclick={clear}>Clear all</button>{/if}</div>
  <section class="box flush"><table class="plain"><thead><tr class="from"><th colspan={1 + cols.length} class="file">From your list</th><th colspan={p || room <= 560 ? 1 : 3}>From the app</th></tr>
    <tr><th>Company</th>{#each cols as n}<th class:r={list.columns[n].money}>{list.columns[n].head}</th>{/each}{#if !p && room > 560}<th class="f">Found</th>{/if}{#if !p || room > 560}<th class="r v">Revenue</th>{/if}{#if !p && room > 560}<th class="s">IPO screen</th>{/if}</tr></thead><tbody>
    {#each view as r (r.row)}{@const o = ours(r)}{@const s = o === undefined ? '' : stage(o)}<tr class:on={picked === r.row}>
      <td><button class="link" onpointerenter={() => rest(r.company)} onpointerleave={() => rest()} onclick={() => open(r)}>{title(r)}</button><small class="mut">{place(r) || 'No place given'}</small>{#if r.note}<small class="note1">{r.note}</small>{/if}</td>
      {#each cols as n}<td class:r={list.columns[n].money}>{val(list.columns[n], r.cells[n])}</td>{/each}
      {#if !p && room > 560}<td><span class="tag {STATE[kind(r)][1]}">{STATE[kind(r)][0]}</span></td>{/if}
      {#if !p || room > 560}<td class="r">{o === undefined || D.revenue[o] === null ? 'n/a' : money(D.revenue[o])}{#if room <= 560}<small class="mut">{STATE[kind(r)][0]}</small>{/if}</td>{/if}
      {#if !p && room > 560}<td>{#if s}<span class="tag {STAGE[s]?.[1] ?? ''}">{STAGE[s]?.[0] ?? s}</span>{:else}<span class="mut">{o === undefined ? 'n/a' : NONE}</span>{/if}</td>{/if}</tr>
    {:else}<tr><td colspan="9">No rows match these filters.</td></tr>{/each}</tbody></table>
    <div class="pages"><span class="mut">{found.length > PER ? `${num(at + 1)} to ${num(at + view.length)} of ${num(found.length)}` : `${num(found.length)} ${found.length === 1 ? 'row' : 'rows'}`}, largest first</span>{#if found.length > PER}<button class="btn" disabled={!at} onclick={() => at -= PER}>‹ Earlier</button><button class="btn" disabled={at + PER >= found.length} onclick={() => at += PER}>Next ›</button>{/if}</div></section>
</div>
{#if p}{#key p.row}<aside aria-label="One company"><div class="ph"><div><h2>{title(p)}</h2><span class="mut">Row {num(p.row)} of your list</span></div><button class="btn" onclick={shut}>Close</button></div>
  <label class="nt"><span><b>Your note</b><small class="mut" role="status">{said}</small></span><textarea rows="3" maxlength="2000" placeholder="Called, ring back Monday" bind:value={note} oninput={typed} onblur={flush}></textarea></label>
  {#if p.state === 'unsure' && !finding}<div class="q"><h3>Which company is it?</h3>{#if p.why}<p class="mut">{p.why}</p>{/if}
      {#each p.options.map(x => rowOf.get(x)).filter(x => x !== undefined) as o (D.id[o])}<button class="opt" disabled={busy} onclick={() => pick(D.id[o])}><span><b>{D.name[o]}</b><small class="mut">{[str('district', o), D.cin[o]].filter(Boolean).join(', ')}</small></span><span>{D.revenue[o] === null ? '' : money(D.revenue[o])}</span></button>{/each}
      <div class="row"><button class="link" onclick={() => finding = true}>Find another</button><button class="link" disabled={busy} onclick={() => pick(null)}>None of these</button></div></div>{/if}
  {#if finding}<div class="q"><h3>Find it in the app</h3><FindCompany onpick={pick} {busy} /><div class="row"><button class="link" onclick={() => finding = false}>Cancel</button></div></div>{/if}
  <table class="pair"><thead><tr><td></td><th scope="col" class="file">Your list</th><th scope="col">The app</th></tr></thead><tbody>
    {#each pairs as [f, l, get, cash]}{@const a = cell(p, f)}{@const b = i === undefined ? null : get(i)}<tr><th scope="row">{l}</th><td class="file">{a === null ? 'n/a' : cash && typeof a === 'number' ? money(a) : a}</td><td>{b === null || b === undefined || b === '' ? 'n/a' : cash ? money(b) : b}</td></tr>{/each}
    <tr><th scope="row">IPO screen</th><td class="file"></td><td>{i === undefined ? 'n/a' : screen(i)}</td></tr></tbody></table>
  {#if extra.length}<div><h3>Only in your list</h3><dl>{#each extra as [c, v]}<dt>{c.head}</dt><dd>{val(c, v)}</dd>{/each}</dl></div>{/if}
  <div class="row">{#if i !== undefined}<button class="btn" onclick={() => { flush(); openProfile({ id: p.company }) }}>Open company page</button>{#if !finding}<button class="link" onclick={() => finding = true}>Wrong company?</button>{/if}
    {:else if p.state !== 'unsure' && !finding}<button class="btn" onclick={() => finding = true}>Find it in the app</button>{/if}</div></aside>{/key}{/if}</div>{/if}

<style>
  .fail{max-width:480px;margin:10svh auto}.fail p{margin:4px 0 12px}
  .both{flex:1;min-height:0;display:flex}.alone{flex:1;min-height:0;overflow:hidden auto;padding:13px var(--page) 26px;display:flex;flex-direction:column;gap:14px}.alone>:global(*){min-width:0;flex:none}.alone :global(.top){display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}.alone :global(.grow){flex:1}
  .wrap{flex:1;min-width:0;min-height:0;overflow:hidden auto;padding:13px var(--page) 26px;display:flex;flex-direction:column;gap:12px}.wrap>*{flex:none}
  .top{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;min-height:34px}.top h1{overflow-wrap:anywhere;min-width:0}.grow{flex:1}
  .more{position:relative}.pop{position:absolute;right:0;top:calc(100% + 6px);z-index:12;width:min(270px,80vw);max-height:60svh;overflow:hidden auto;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:12px 0 6px}.pop p{margin:4px 16px 0}.pop h3{font-size:14px;margin:0 16px 4px}.pop label{display:flex;gap:9px;align-items:center;padding:5px 16px}.pop label span{overflow-wrap:anywhere;min-width:0}.pop button{display:block;width:100%;text-align:left;padding:8px 16px}.pop button:hover,.pop label:hover{background:var(--panel)}.pop hr{border:0;border-top:1px solid var(--line);margin:8px 0}.del{color:var(--bad-ink)}
  .sum{display:flex;flex-wrap:wrap;gap:6px;align-items:center;min-height:32px}.count{font-size:16px;margin-right:8px}.filt{display:none}.chip{background:#D9E6F8;color:#134A9C;border-radius:4px;padding:4px 9px;font-weight:500;max-width:100%;overflow:hidden;text-overflow:ellipsis}.chip:hover{background:#C7DAF4}
  .flush{padding:0;overflow:clip}.from th{background:#E9EDF1;border:0;padding:7px 10px}.from .file{background:var(--soft);color:#134A9C}
  td{vertical-align:middle!important}td .link{white-space:normal;text-align:left;overflow-wrap:anywhere}small{display:block}.note1{color:#5E2C0A;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}tr.on td{background:var(--soft)}
  .f{width:132px}.v{width:112px}.s{width:148px}thead tr:nth-child(2) th:first-child{width:28%}.open thead tr:nth-child(2) th:first-child{width:46%}
  .pages{display:flex;gap:8px;align-items:center;padding:10px 14px}.pages .mut{margin-right:auto}
  .both>aside{flex:none;width:372px;background:var(--card);border-left:1px solid var(--edge);padding:15px 18px 26px;display:flex;flex-direction:column;gap:16px;overflow:hidden auto}aside h2{font-size:17px;overflow-wrap:anywhere}aside h3{font-size:14px;margin:0 0 6px}
  .ph{display:flex;gap:10px;justify-content:space-between;align-items:flex-start}.nt{display:grid;gap:5px}.nt>span{display:flex;justify-content:space-between;gap:10px;align-items:baseline;min-height:20px}.nt b{font-weight:600}textarea{width:100%;resize:vertical}
  .q{display:grid;gap:7px}.q h3,.q p{margin:0}.opt{display:flex;justify-content:space-between;gap:12px;align-items:center;width:100%;text-align:left;white-space:normal;border:1px solid var(--edge);border-radius:4px;padding:8px 12px}.opt:hover:not(:disabled){border-color:var(--acc);background:var(--soft)}.opt>span{min-width:0;overflow-wrap:anywhere}.opt>span:last-child{flex:none}.row{gap:6px 18px}
  .pair{border-collapse:collapse;table-layout:fixed;width:100%}.pair td,.pair th{padding:7px 9px;text-align:left;overflow-wrap:anywhere;vertical-align:top!important;font-weight:400}.pair thead th{font-weight:600;background:#E9EDF1}.pair thead .file{background:var(--soft);color:#134A9C}.pair tbody th{color:var(--mut);padding-left:0}.pair tbody .file{background:#F4F8FE}.pair th[scope=row]{width:94px}.pair thead td{width:94px;padding:0}
  dl{display:grid;grid-template-columns:minmax(0,120px) minmax(0,1fr);gap:6px 10px;margin:0}dt{color:var(--mut)}dt,dd{overflow-wrap:anywhere}dd{margin:0}
  @media (max-width:1340px){.open>:global(aside[aria-label=Filters]){display:none}}
  @media (max-width:1000px){.open .wrap{display:none}.both>aside{width:100%;border:0}}
  @media (max-width:800px){.filtering .wrap{display:none}.filt{display:block}}
  @media (max-width:560px){.plain td,.plain th{padding:8px 9px}.v{width:104px}thead tr:nth-child(2) th:first-child{width:auto}}
</style>
