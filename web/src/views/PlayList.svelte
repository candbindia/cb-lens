<script>
  // One private list: the file's columns beside what the app has today, and a note on each company.
  import { onMount, tick, untrack } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { D, rowOf, str, stage } from '../lib/store.js'
  import { app, toast, openPlay, openProfile, refreshMe, rest } from '../lib/state.svelte.js'
  import { num, money, fy, date } from '../lib/format.js'
  import { STAGE } from '../lib/look.js'
  import FindCompany from '../parts/FindCompany.svelte'
  import Skeleton from '../parts/Skeleton.svelte'

  const id = app.play, PER = 50, STATE = { have: ['In the app', 'good'], unsure: ['Not sure', 'hot'], none: ['Not in the app', ''], noname: ['No name', ''] }
  const TABS = [['', 'All'], ['have', 'In the app'], ['unsure', 'Not sure'], ['none', 'Not in the app'], ['noname', 'No name'], ['note', 'With a note']]
  let list = $state.raw(null), rows = $state.raw([]), error = $state(''), tab = $state(''), at = $state(0), picked = $state(null), menu = $state(false), naming = $state(null), finding = $state(false), busy = $state(false), room = $state(1200)
  const load = () => page('/play/' + id, r => { list = r; rows = r.rows; error = '' }).catch(e => error = e.message)
  onMount(load)

  // ---- which of the file's columns the table shows; the rest are in the panel
  const mark = 'cbci-play-' + id
  let shown = $state([])
  $effect(() => { if (list && !untrack(() => shown.length)) shown = start() })
  function start() {
    try { const s = JSON.parse(localStorage.getItem(mark)); if (Array.isArray(s) && s.every(i => i < list.columns.length)) return s } catch {}
    // what the app doesn't have says most, above all a column with few different answers
    const score = i => { const v = rows.map(r => r.cells[i]).filter(x => x !== null), kinds = new Set(v).size; return (list.columns[i].field ? 0 : 2) + (v.length > rows.length / 4 ? 1 : 0) + (kinds > 1 && kinds <= 12 && kinds < v.length ? 3 : 0) + (list.columns[i].money ? 2.5 : 0) }
    return list.columns.map((c, i) => i).filter(i => !['name', 'cin', 'district', 'city'].includes(list.columns[i].field) && score(i) > 0).sort((a, b) => score(b) - score(a)).slice(0, 3).sort((a, b) => a - b)
  }
  function flip(i) { shown = shown.includes(i) ? shown.filter(x => x !== i) : [...shown, i].sort((a, b) => a - b); try { localStorage.setItem(mark, JSON.stringify(shown)) } catch {} }
  let cols = $derived(shown.slice(0, picked ? 1 : room > 1250 ? 4 : room > 1000 ? 3 : room > 760 ? 2 : 1))

  // ---- each row beside the app's figures, as they are now
  const col = f => list.columns.findIndex(c => c.field === f)
  const cell = (r, f) => { const i = col(f); return i < 0 ? null : r.cells[i] }
  const ours = r => { app.rev; return r.company ? rowOf.get(r.company) : undefined }
  const kind = r => r.state === 'have' && ours(r) === undefined ? 'none' : r.state
  const title = r => cell(r, 'name') || (ours(r) !== undefined ? D.name[ours(r)] : cell(r, 'cin') || 'No name given')
  const place = r => cell(r, 'district') || cell(r, 'city') || (ours(r) !== undefined ? str('district', ours(r)) : '')
  const val = (c, v) => v === null || v === undefined || v === '' ? 'n/a' : c.money && typeof v === 'number' ? money(v) : typeof v === 'number' ? num(v) : v
  let counts = $derived(rows.reduce((a, r) => { a['']++; a[kind(r)]++; if (r.note) a.note++; return a }, { '': 0, have: 0, unsure: 0, none: 0, noname: 0, note: 0 }))
  let found = $derived.by(() => {
    const big = r => { const i = ours(r); return i === undefined ? null : D.revenue[i] }
    return rows.filter(r => !tab || (tab === 'note' ? r.note : kind(r) === tab)).map(r => [r, big(r)]).sort((a, b) => a[1] === null ? (b[1] === null ? a[0].row - b[0].row : 1) : b[1] === null ? -1 : b[1] - a[1]).map(x => x[0])
  })
  let view = $derived(found.slice(at, at + PER))
  function look(k) { tab = k; at = 0 }

  // ---- one company
  let p = $derived(picked === null ? null : rows.find(r => r.row === picked)), i = $derived(p ? ours(p) : undefined)
  const PAIRS = [['name', 'Name', i => D.name[i]], ['district', 'District', i => str('district', i)], ['city', 'City', i => str('city', i)], ['cin', 'CIN', i => D.cin[i]], ['revenue', 'Revenue', i => D.revenue[i], 1], ['profit', 'Net profit', i => D.profit[i], 1], ['ebitda', 'EBITDA', i => D.ebitda[i], 1], ['cap', 'Paid-up capital', i => D.cap[i], 1], ['entity_type', 'Type', i => str('entity_type', i)], ['status', 'Status', i => str('status', i)]]
  // always these, and any other that the file has too
  let pairs = $derived(p ? PAIRS.filter(([f]) => ['name', 'district', 'cin', 'revenue', 'profit', 'ebitda'].includes(f) || col(f) >= 0) : [])
  let extra = $derived(p ? list.columns.map((c, n) => [c, p.cells[n]]).filter(([c, v]) => !PAIRS.some(([f]) => f === c.field) && v !== null) : [])
  // on a small screen the company takes the whole page, so closing it goes back to the same place in the table
  let spot = 0, tall = $state(0)
  const fit = () => tall = page1()?.clientHeight ?? 0
  const page1 = () => document.querySelector('main'), small = () => innerWidth <= 1000
  function open(r) { flush(); fit(); if (picked === null) spot = page1()?.scrollTop ?? 0; picked = r.row; finding = false; note = r.note; said = ''; if (small()) page1()?.scrollTo(0, 0) }
  async function shut() { flush(); picked = null; if (small()) { await tick(); page1()?.scrollTo(0, spot) } }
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

  async function rename(e) { e.preventDefault(); try { await api('/play/' + id, 'PATCH', { name: naming }); list = { ...list, name: naming.trim() }; naming = null } catch (x) { toast(x.message) } }
  async function remove() {
    menu = false
    if (!confirm(`Delete “${list.name}”?${counts.note ? ` Your ${num(counts.note)} ${counts.note === 1 ? 'note goes' : 'notes go'} with it.` : ''} This can’t be undone.`)) return
    try { await api('/play/' + id, 'DELETE'); toast('List deleted'); refreshMe(); openPlay() } catch (x) { toast(x.message) }
  }
</script>

<svelte:window onresize={fit} onkeydown={e => { if (e.key === 'Escape' && !e.defaultPrevented) { if (menu) { menu = false; e.preventDefault() } else if (picked !== null) { shut(); e.preventDefault() } } }} />
{#if error}<div class="box fail"><b>Couldn’t open this list</b><p>{error}</p><button class="btn" onclick={() => openPlay()}>Go to your lists</button></div>
{:else if !list}<div style="padding:18px"><Skeleton tiles={0} rows={12} /></div>
{:else}<div class="both" class:open={!!p}><div class="wrap" bind:clientWidth={room}>
  <div class="top">{#if naming === null}<button class="link" onclick={() => openPlay()}>‹ Playground</button><h1>{list.name}</h1><span class="tag blue">Only you see it</span><span class="grow"></span>
      <div class="more"><button class="btn" aria-expanded={menu} onclick={() => menu = !menu}>More</button>{#if menu}<div class="pop fade-in">
        <h3>Columns in the table</h3>{#each list.columns as c, n}{#if !['name', 'cin', 'district', 'city'].includes(c.field)}<label><input type="checkbox" checked={shown.includes(n)} onchange={() => flip(n)}><span>{c.head}</span></label>{/if}{/each}
        <hr><button onclick={() => { menu = false; naming = list.name }}>Rename</button><button class="del" onclick={remove}>Delete list</button></div>{/if}</div>
    {:else}<form class="row" onsubmit={rename}><input aria-label="List name" bind:value={naming} maxlength="80" required><button class="btn primary">Save name</button><button type="button" class="btn" onclick={() => naming = null}>Cancel</button></form>{/if}</div>
  <div class="tabs" role="group" aria-label="Show">{#each TABS as [k, l]}{#if counts[k] || !k}<button aria-pressed={tab === k} onclick={() => look(k)}>{l} <span>{num(counts[k])}</span></button>{/if}{/each}</div>
  <section class="box flush"><table class="plain"><thead><tr class="from"><th colspan={1 + cols.length} class="file">From your list</th><th colspan={p || room <= 560 ? 1 : 3}>From the app</th></tr>
    <tr><th>Company</th>{#each cols as n}<th class:r={list.columns[n].money}>{list.columns[n].head}</th>{/each}{#if !p && room > 560}<th class="f">Found</th>{/if}{#if !p || room > 560}<th class="r v">Revenue</th>{/if}{#if !p && room > 560}<th class="s">IPO screen</th>{/if}</tr></thead><tbody>
    {#each view as r (r.row)}{@const o = ours(r)}{@const s = o === undefined ? '' : stage(o)}<tr class:on={picked === r.row}>
      <td><button class="link" onpointerenter={() => rest(r.company)} onpointerleave={() => rest()} onclick={() => open(r)}>{title(r)}</button><small class="mut">{place(r) || 'No place given'}</small>{#if r.note}<small class="note1">{r.note}</small>{/if}</td>
      {#each cols as n}<td class:r={list.columns[n].money}>{val(list.columns[n], r.cells[n])}</td>{/each}
      {#if !p && room > 560}<td><span class="tag {STATE[kind(r)][1]}">{STATE[kind(r)][0]}</span></td>{/if}
      {#if !p || room > 560}<td class="r">{o === undefined || D.revenue[o] === null ? 'n/a' : money(D.revenue[o])}{#if room <= 560}<small class="mut">{STATE[kind(r)][0]}</small>{/if}</td>{/if}
      {#if !p && room > 560}<td>{#if s}<span class="tag {STAGE[s]?.[1] ?? ''}">{STAGE[s]?.[0] ?? s}</span>{:else}<span class="mut">{o === undefined ? 'n/a' : 'Neither'}</span>{/if}</td>{/if}</tr>
    {:else}<tr><td colspan="9">No rows here.</td></tr>{/each}</tbody></table>
    <div class="pages"><span class="mut">{found.length > PER ? `${num(at + 1)} to ${num(at + view.length)} of ${num(found.length)}` : `${num(found.length)} ${found.length === 1 ? 'row' : 'rows'}`}, largest first</span>{#if found.length > PER}<button class="btn" disabled={!at} onclick={() => at -= PER}>‹ Earlier</button><button class="btn" disabled={at + PER >= found.length} onclick={() => at += PER}>Next ›</button>{/if}</div></section>
</div>
{#if p}{#key p.row}<aside aria-label="One company" style="--tall:{tall}px"><div class="ph"><div><h2>{title(p)}</h2><span class="mut">Row {num(p.row)} of your list</span></div><button class="btn" onclick={shut}>Close</button></div>
  <label class="nt"><span><b>Your note</b><small class="mut" role="status">{said}</small></span><textarea rows="3" maxlength="2000" placeholder="Called, ring back Monday" bind:value={note} oninput={typed} onblur={flush}></textarea></label>
  {#if p.state === 'unsure' && !finding}<div class="q"><h3>Which company is it?</h3>{#if p.why}<p class="mut">{p.why}</p>{/if}
      {#each p.options.map(x => rowOf.get(x)).filter(x => x !== undefined) as o (D.id[o])}<button class="opt" disabled={busy} onclick={() => pick(D.id[o])}><span><b>{D.name[o]}</b><small class="mut">{[str('district', o), D.cin[o]].filter(Boolean).join(', ')}</small></span><span>{D.revenue[o] === null ? '' : money(D.revenue[o])}</span></button>{/each}
      <div class="row"><button class="link" onclick={() => finding = true}>Find another</button><button class="link" disabled={busy} onclick={() => pick(null)}>None of these</button></div></div>{/if}
  {#if finding}<div class="q"><h3>Find it in the app</h3><FindCompany onpick={pick} {busy} /><div class="row"><button class="link" onclick={() => finding = false}>Cancel</button></div></div>{/if}
  <table class="pair"><thead><tr><td></td><th scope="col" class="file">Your list</th><th scope="col">The app</th></tr></thead><tbody>
    {#each pairs as [f, l, get, cash]}{@const a = cell(p, f)}{@const b = i === undefined ? null : get(i)}<tr><th scope="row">{l}</th><td class="file">{a === null ? 'n/a' : cash && typeof a === 'number' ? money(a) : a}</td><td>{b === null || b === undefined || b === '' ? 'n/a' : cash ? money(b) : b}</td></tr>{/each}
    <tr><th scope="row">IPO screen</th><td class="file"></td><td>{i === undefined ? 'n/a' : STAGE[stage(i)]?.[0] ?? (stage(i) || 'Neither')}</td></tr></tbody></table>
  {#if extra.length}<div><h3>Only in your list</h3><dl>{#each extra as [c, v]}<dt>{c.head}</dt><dd>{val(c, v)}</dd>{/each}</dl></div>{/if}
  <div class="row">{#if i !== undefined}<button class="btn" onclick={() => { flush(); openProfile({ id: p.company }) }}>Open company page</button>{#if !finding}<button class="link" onclick={() => finding = true}>Wrong company?</button>{/if}
    {:else if p.state !== 'unsure' && !finding}<button class="btn" onclick={() => finding = true}>Find it in the app</button>{/if}</div></aside>{/key}{/if}</div>{/if}

<style>
  .fail{max-width:480px;margin:10svh auto}.fail p{margin:4px 0 12px}
  .both{display:flex;min-height:100%}.wrap{flex:1;min-width:0;padding:13px var(--page) 26px;display:grid;gap:12px;align-content:start}
  .top{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;min-height:34px}.top h1{overflow-wrap:anywhere;min-width:0}.grow{flex:1}
  .more{position:relative}.pop{position:absolute;right:0;top:calc(100% + 6px);z-index:12;width:min(270px,80vw);max-height:60svh;overflow:hidden auto;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:12px 0 6px}.pop h3{font-size:14px;margin:0 16px 4px}.pop label{display:flex;gap:9px;align-items:center;padding:5px 16px}.pop label span{overflow-wrap:anywhere;min-width:0}.pop button{display:block;width:100%;text-align:left;padding:8px 16px}.pop button:hover,.pop label:hover{background:var(--panel)}.pop hr{border:0;border-top:1px solid var(--line);margin:8px 0}.del{color:var(--bad-ink)}
  .tabs{display:flex;flex-wrap:wrap;gap:4px 6px}.tabs button{border-radius:4px;padding:6px 11px;font-weight:500}.tabs button:hover:not([aria-pressed=true]){background:#DDE5EC}.tabs span{color:var(--mut);margin-left:3px;font-weight:400}.tabs [aria-pressed=true],.tabs [aria-pressed=true] span{color:#fff}.tabs [aria-pressed=true]{background:var(--strong)}
  .flush{padding:0;overflow:clip}.from th{background:#E9EDF1;border:0;padding:7px 10px}.from .file{background:var(--soft);color:#134A9C}
  td{vertical-align:middle!important}td .link{white-space:normal;text-align:left;overflow-wrap:anywhere}small{display:block}.note1{color:#5E2C0A;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}tr.on td{background:var(--soft)}
  .f{width:132px}.v{width:112px}.s{width:148px}thead tr:nth-child(2) th:first-child{width:28%}.open thead tr:nth-child(2) th:first-child{width:46%}
  .pages{display:flex;gap:8px;align-items:center;padding:10px 14px}.pages .mut{margin-right:auto}
  aside{flex:none;width:372px;background:var(--card);border-left:1px solid var(--edge);padding:15px 18px 26px;display:flex;flex-direction:column;gap:16px;position:sticky;top:0;align-self:flex-start;height:var(--tall);overflow:hidden auto}aside h2{font-size:17px;overflow-wrap:anywhere}aside h3{font-size:14px;margin:0 0 6px}
  .ph{display:flex;gap:10px;justify-content:space-between;align-items:flex-start}.nt{display:grid;gap:5px}.nt>span{display:flex;justify-content:space-between;gap:10px;align-items:baseline;min-height:20px}.nt b{font-weight:600}textarea{width:100%;resize:vertical}
  .q{display:grid;gap:7px}.q h3,.q p{margin:0}.opt{display:flex;justify-content:space-between;gap:12px;align-items:center;width:100%;text-align:left;white-space:normal;border:1px solid var(--edge);border-radius:4px;padding:8px 12px}.opt:hover:not(:disabled){border-color:var(--acc);background:var(--soft)}.opt>span{min-width:0;overflow-wrap:anywhere}.opt>span:last-child{flex:none}.row{gap:6px 18px}
  .pair{border-collapse:collapse;table-layout:fixed;width:100%}.pair td,.pair th{padding:7px 9px;text-align:left;overflow-wrap:anywhere;vertical-align:top!important;font-weight:400}.pair thead th{font-weight:600;background:#E9EDF1}.pair thead .file{background:var(--soft);color:#134A9C}.pair tbody th{color:var(--mut);padding-left:0}.pair tbody .file{background:#F4F8FE}.pair th[scope=row]{width:94px}.pair thead td{width:94px;padding:0}
  dl{display:grid;grid-template-columns:minmax(0,120px) minmax(0,1fr);gap:6px 10px;margin:0}dt{color:var(--mut)}dt,dd{overflow-wrap:anywhere}dd{margin:0}
  @media (max-width:1000px){.open .wrap{display:none}aside{width:100%;border:0;position:static;height:auto;max-height:none;min-height:100%}}
  @media (max-width:560px){.plain td,.plain th{padding:8px 9px}.v{width:104px}thead tr:nth-child(2) th:first-child{width:auto}}
</style>
