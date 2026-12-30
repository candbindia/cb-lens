<script>
  // Any other list, first step: match its columns to ours and see how each value is read. Nothing is saved here.
  import { untrack } from 'svelte'
  import { api } from '../lib/api.js'
  import { toast, openPlay } from '../lib/state.svelte.js'
  import { num, money, fy, date } from '../lib/format.js'
  import ImportFind from './ImportFind.svelte'
  import ImportWhere from './ImportWhere.svelte'
  import ImportSave from './ImportSave.svelte'
  import YearPick from './YearPick.svelte'
  let { open = $bindable(false), title = 'Any other list', onsaved, onkept } = $props()

  let file = $state.raw(null), match = $state([]), year = $state(''), result = $state.raw(null), error = $state(''), working = $state(''), input = $state(), at = $state(0), finding = $state(false), choosing = $state(false), saving = $state(false), stale = $state(false), turn = 0, timer
  const YEARLY = ['revenue', 'profit', 'ebitda']
  function take(f) {
    file = f; open = true; at = 0; result = null; year = f.year
    match = f.columns.map(c => ({ i: c.i, field: c.field, unit: c.unit, mine: false }))
  }
  async function run(words, f) {
    working = words; error = ''
    try { await f() } catch (e) { error = e.message; if (e.status === 410) shut() }
    working = ''; if (input) input.value = ''
  }
  const choose = f => f && run(`Reading ${f.name}. Nothing is saved.`, async () => take(await api('/admin/import?name=' + encodeURIComponent(f.name), 'POST', f)))
  const look = how => run('Reading again.', async () => take(await api(`/admin/import/${file.token}/look`, 'POST', { sheet: file.sheet, ...how })))
  function shut() { finding = choosing = saving = false; file = null; result = null; open = false }
  function close() { api('/admin/import/' + file.token, 'DELETE').catch(() => {}); shut() }
  async function template() {
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(await api('/admin/import/template', 'GET', null, true)); a.download = 'company-list-template.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000) } catch (e) { toast(e.message) }
  }

  const up = () => document.querySelector('main')?.scrollTo(0, 0)
  const info = key => file.fields.find(f => f.key === key)
  let used = $derived(new Set(match.map(m => m.field).filter(Boolean)))
  let asksYear = $derived(YEARLY.some(k => used.has(k)) && !used.has('fin_date'))
  // every change is read again a moment later, so the sample below always shows what would really happen
  $effect(() => {
    if (!file) return
    const body = { match: match.filter(m => m.field).map(({ i, field, unit }) => ({ i, field, unit })), year: asksYear ? year : '' }, token = file.token
    clearTimeout(timer); stale = true
    timer = setTimeout(async () => {
      const mine = ++turn
      try { const r = await api(`/admin/import/${token}/read`, 'POST', body); if (mine === turn && file?.token === token) { result = r; stale = false; error = ''; if (untrack(() => at) >= (r.preview?.length ?? 0)) at = 0 } }
      catch (e) { if (mine === turn) { error = e.message; if (e.status === 410) shut() } }
    }, 250)
    return () => clearTimeout(timer)
  })
  const say = (f, v) => v === undefined || v === null || v === '' ? 'n/a' : f.money ? money(v) : f.key === 'fin_date' ? fy(v) : f.key === 'inc' ? (v.endsWith('-01-01') ? v.slice(0, 4) : date(v)) : Array.isArray(v) ? v.join(', ') : typeof v === 'number' ? num(v) : v
  const rows = n => `${num(n)} ${n === 1 ? 'row' : 'rows'}`
  let sample = $derived(result?.preview?.slice(at, at + 3) ?? [])
  let bad = $derived(result?.problems?.reduce((a, p) => a + p.count, 0) ?? 0)
</script>

{#if !file}
  <section class="box"><h3>{title}</h3>
    <div class="pickrow"><label class="btn file" class:off={!!working}>Choose a list<input type="file" accept=".xlsx,.xlsm,.csv" aria-label="Any other list" bind:this={input} disabled={!!working} onchange={e => choose(e.target.files[0])}></label>
      <span class="mut">Any Excel or CSV file of companies, such as an event or client list. You match its columns to ours.</span>
      <button class="link end" onclick={template}>Download a blank template</button></div>
    {#if working}<p role="status" class="say">{working}</p>{/if}{#if error}<p class="note bad" role="alert">{error}</p>{/if}</section>
{:else if saving}
  <ImportSave {file} {say} onback={() => saving = false} onclose={close} onlost={m => { shut(); error = m }} onsaved={() => { shut(); onsaved?.() }} />
{:else if choosing}
  <ImportWhere {file} onback={() => choosing = false} onsave={() => { saving = true; up() }} onclose={close} onlost={m => { shut(); error = m }} onkept={id => { shut(); (onkept ?? openPlay)(id) }} />
{:else if finding}
  <ImportFind {file} fields={result.fields} {say} onback={() => finding = false} onnext={() => { choosing = true; up() }} onclose={close} onlost={m => { shut(); error = m }} />
{:else}
  <div class="top"><h1>Match columns</h1><span class="mut nm">{file.filename}, {rows(file.rows)}</span><span class="grow"></span><button class="btn" onclick={close}>Close this file</button><button class="btn primary" disabled={!result?.ready || stale} onclick={() => { finding = true; up() }}>Next: find the companies</button></div>
  <div class="pickrow">
    {#if file.sheets.length > 1}<label>Sheet <select value={file.sheet} disabled={!!working} onchange={e => look({ sheet: e.target.value })}>{#each file.sheets as s}<option>{s}</option>{/each}</select></label>{/if}
    <label class="heads">Column names are in <select value={file.heading} disabled={!!working} onchange={e => look({ heading: +e.target.value })}>
      {#each file.tops as t, i}<option value={i + 1}>Row {i + 1}{t ? ': ' + t : ' (empty)'}</option>{/each}<option value={0}>No row, the list has no column names</option></select></label></div>
  {#if error}<p class="note bad" role="alert">{error}</p>{/if}
  {#if file.last}<p class="note">A list with these columns was saved before, so they are matched the way they were on {date(file.last.at)}. Check the units.</p>{/if}
  {#if file.left_out.length}<p class="note hot">Only the first 60 columns are shown. Not shown: {file.left_out.slice(0, 5).join(', ')}{file.left_out.length > 5 ? ` and ${file.left_out.length - 5} more` : ''}.</p>{/if}

  <section class="box flush"><table class="plain match"><thead><tr><th>In your file</th><th>Example</th><th>Goes to</th><th>Check</th></tr></thead><tbody>
    {#each file.columns as c, n (file.sheet + file.heading + ':' + c.i)}{@const m = match[n]}{#if m}{@const cash = m.field && info(m.field)?.money}<tr class:unused={!m.field}>
      <td><b>{c.head}</b><small class="mut">{c.filled ? `${num(c.filled)} of ${num(file.rows)} filled` : 'Empty'}</small></td>
      <td class="ex">{#each c.examples as x}<span>{x}</span>{/each}</td>
      <td><select aria-label="{c.head} goes to" bind:value={m.field} onchange={() => m.mine = true} disabled={!c.filled}><option value="">Don’t use</option>
        <optgroup label="Company details">{#each file.fields.filter(f => !f.team) as f (f.key)}<option value={f.key}>{f.label}</option>{/each}</optgroup>
        {#if file.fields.some(f => f.team)}<optgroup label="Your team columns">{#each file.fields.filter(f => f.team) as f (f.key)}<option value={f.key}>{f.label}</option>{/each}</optgroup>{/if}</select></td>
      <td><div class="chk">{#if m.field && match.some(o => o !== m && o.field === m.field)}<span class="tag bad">Used twice</span>{:else if m.field && !m.mine}{#if file.last}<span class="tag blue">As last time</span>{:else if c.sure}<span class="tag good">Sure</span>{:else}<span class="tag hot">Please check</span>{/if}{/if}
        {#if cash && c.plain}<label>Amounts in <select aria-label="Unit for {c.head}" class:want={!m.unit} bind:value={m.unit}><option value={null}>Choose unit</option>{#each file.units as u}<option value={u.size}>{u.label}</option>{/each}</select></label>{/if}
        {#if cash && result?.medians?.[c.i] !== undefined}<span>Middle value {money(result.medians[c.i])}</span>{/if}
        {#if !m.field && !m.mine && c.note}<span class="mut">{c.note}</span>{/if}</div></td></tr>{/if}{/each}</tbody></table></section>

  {#if asksYear}<section class="box yr"><b>Which year are these figures for?</b><div><YearPick bind:value={year} had={file.year} /></div><span class="mut">{file.year && year === file.year ? 'Taken from the column name' : 'The rough IPO check needs the year'}</span></section>{/if}

  {#if result?.needs.length}<div class="note hot" role="status"><b>Before the list can be read</b><ul>{#each result.needs as n}<li>{n}</li>{/each}</ul></div>
  {:else if result}
    <section class="box"><div class="hd"><h3>How the app reads it</h3>
        {#if result.preview.length > 3}<span class="row"><button class="btn" disabled={!at} onclick={() => at -= 3}>‹ Earlier</button><button class="btn" disabled={at + 3 >= result.preview.length} onclick={() => at += 3}>Next rows ›</button></span>{/if}</div>
      <p class="sum" role="status"><span><b>{num(result.ready)}</b> {result.ready === 1 ? 'company' : 'companies'} can be read</span>{#if result.unusable.count}<span><b>{num(result.unusable.count)}</b> {result.unusable.count === 1 ? 'row' : 'rows'} can’t be used</span>{/if}{#if bad}<span><b>{num(bad)}</b> {bad === 1 ? 'cell needs' : 'cells need'} a look</span>{/if}{#if result.twice.count}<span><b>{num(result.twice.count)}</b> listed twice</span>{/if}</p>
      {#if sample.length}<table class="plain read"><thead><tr><th></th>{#each sample as r (r.row)}<th>Row {num(r.row)}</th>{/each}</tr></thead><tbody>
        {#each result.fields as f (f.key)}<tr><th scope="row">{f.label}</th>{#each sample as r (r.row)}<td class:mut={r[f.key] === undefined}>{say(f, r[f.key])}</td>{/each}</tr>{/each}</tbody></table>{/if}</section>

    {#if result.read_as.length || result.problems.length || result.unusable.count || result.twice.count}<section class="box"><h3>Worth a look</h3><div class="look">
      {#each result.problems as p}<details><summary><span><b>{p.head}</b>: {p.why}, {num(p.count)} {p.count === 1 ? 'cell' : 'cells'}</span></summary><p class="mut">{p.why.includes('used') || p.why.includes('left out') ? 'The rest of the cell is ignored.' : `These are left blank under ${p.label}.`}</p><ul>{#each p.cells as x}<li>Row {num(x.row)}: {x.text}</li>{/each}</ul>{#if p.count > p.cells.length}<p class="mut">First {p.cells.length} shown.</p>{/if}</details>{/each}
      {#if result.unusable.count}<details><summary><span><b>{rows(result.unusable.count)}</b> can’t be used</span></summary><ul>{#each result.unusable.rows as x}<li>Row {num(x.row)}: {x.why}</li>{/each}</ul>{#if result.unusable.count > result.unusable.rows.length}<p class="mut">First {result.unusable.rows.length} shown.</p>{/if}</details>{/if}
      {#if result.twice.count}<details><summary><span><b>{num(result.twice.count)} {result.twice.count === 1 ? 'company' : 'companies'}</b> listed more than once</span></summary><ul>{#each result.twice.rows as x}<li>{x.name}: rows {x.rows.map(num).join(', ')}</li>{/each}</ul></details>{/if}
      {#if result.read_as.length}<details><summary><span><b>Other spellings</b> the app understood, {num(result.read_as.reduce((a, x) => a + x.count, 0))} cells</span></summary><ul>{#each result.read_as as x}<li>{x.head}: {x.from.join(', ')} → <b>{x.to}</b></li>{/each}</ul></details>{/if}</div></section>{/if}
    <p class="mut">Nothing from this file has been saved.</p>
  {:else if !error}<p class="mut" role="status">Reading the list…</p>{/if}
{/if}

<style>
  h3{margin:0 0 8px}.pickrow{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}.pickrow label:not(.btn){display:flex;gap:8px;align-items:center;min-width:0}.heads{max-width:100%}.heads select{width:min(420px,100%)}
  .file{position:relative;cursor:pointer}.file input{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer;padding:0}.file:focus-within{outline:2px solid var(--acc);outline-offset:2px}.off{opacity:.5}.end{margin-left:auto}
  p{max-width:80ch;margin:10px 0 0}ul{padding-left:18px;margin:4px 0 0}.say{font-weight:600}.nm{overflow-wrap:anywhere}
  .note{border-radius:4px;padding:11px 14px;overflow-wrap:anywhere;margin:0;max-width:none}.note{background:var(--soft)}.note.hot{background:var(--hot-bg);color:#5E2C0A}.note.bad{background:var(--bad-bg);color:#6B2412;font-weight:600}.box .note{margin-top:10px}
  .flush{padding:0;overflow:clip}.match td{vertical-align:top}.match th:nth-child(1){width:22%}.match th:nth-child(2){width:23%}.match th:nth-child(3){width:23%}.match small,.ex span{display:block}.match b,.ex span{overflow-wrap:anywhere}.match select{width:100%}
  .unused b{font-weight:500;color:var(--mut)}.ex{color:var(--mut)}.chk{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;min-height:36px}.chk label{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;min-width:0;max-width:100%}.chk select{width:auto;max-width:100%}.want{border-color:#B5541C;box-shadow:0 0 0 1px #B5541C}.tag.bad{background:var(--bad-bg);color:#8A2E16}
  .yr{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
  .hd{display:flex;justify-content:space-between;align-items:center;gap:8px 14px;flex-wrap:wrap}.sum{display:flex;flex-wrap:wrap;gap:4px 24px;margin:4px 0 10px;max-width:none}.sum b{font-size:17px}
  .read{table-layout:fixed}.read th:first-child{width:22%}.read tbody th{font-weight:500;color:var(--mut);background:none;border-bottom:1px solid var(--line);vertical-align:top;padding:8px 10px}.read td{overflow-wrap:anywhere}
  .look{display:grid;gap:0}.look details{border-top:1px solid var(--line)}.look summary{padding:9px 0;font-weight:400;justify-content:space-between;overflow-wrap:anywhere}.look details p{margin:0 0 6px}.look ul{margin:0 0 12px}.look li{overflow-wrap:anywhere}
  @media (max-width:760px){.match thead{display:none}.match tr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);border-bottom:1px solid var(--edge);padding:6px 0}.match td{border:0;padding:5px 12px}.chk{min-height:0}.end{margin-left:0}
    .read tr>:nth-child(n+3){display:none}.read th:first-child{width:38%}}
</style>
