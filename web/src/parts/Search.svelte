<script>
  // On the company list and Insights, typing filters them. Everywhere else it suggests companies to open.
  // Something that is no company's name, such as “textile companies in Erode above ₹50 Cr”, can be asked: it becomes filters.
  import { D, lower } from '../lib/store.js'
  import { app, go, ask, openProfile, rest } from '../lib/state.svelte.js'
  import { blankFilters } from '../lib/engine.js'
  import { understand } from '../lib/answer.js'
  import { num } from '../lib/format.js'
  import Mono from './Mono.svelte'
  const EXAMPLES = ['textile companies in Erode above ₹50 Cr', 'loss-making hospitals in Chennai', 'biggest sector in Chennai', 'how many food companies in Salem'], HARDER = 'mid-size food makers near Salem'

  let box = $state(), text = $state(''), draft = $state(null), open = $state(false), at = $state(0)
  export function focus() { box?.focus(); box?.select() }
  let live = $derived(app.view === 'companies' || app.view === 'insights')
  // on the list, the box shows the name being looked for, or else the question that set the filters
  let typed = $derived(!live ? text : draft ?? (app.filters.q || app.asked?.q || ''))
  function search(t) {
    const start = [], inside = []; let total = 0
    if (t.length < 2) return { total: 0, rows: [] }
    for (let i = 0; i < lower.length; i++) {
      const k = lower[i].indexOf(t)
      if (k < 0) continue
      total++
      if (k === 0) { if (start.length < 7) start.push(i) } else if (inside.length < 7) inside.push(i)
    }
    return { total, rows: start.concat(inside).slice(0, 7).map(i => ({ id: D.id[i], name: D.name[i], sector: D.sectors.d[D.sectors.i[i][0]] || '', district: D.district.d[D.district.i[i]] })) }
  }
  const canAsk = (t, names) => { const r = understand(t); return r.sure || !names && (r.ok || t.split(/\s+/).length > 2) }
  let found = $derived.by(() => { app.rev; return open ? search(typed.trim().toLowerCase()) : { total: 0, rows: [] } })
  let asking = $derived.by(() => { app.rev; const t = typed.trim(); return open && t.length > 2 && (draft !== null || t !== app.asked?.q) && canAsk(t, found.total) })
  let rows = $derived(live ? [] : found.rows)
  // what the arrow keys walk through
  let steps = $derived([...rows.map(r => () => pick(r)), ...(!live && found.total > rows.length ? [all] : []), ...(asking ? [put] : [])])

  const done = () => { open = false; text = ''; draft = null; at = 0; box?.blur() }
  function pick(r) { done(); openProfile({ id: r.id }) }
  function all() { const q = text; done(); go('companies', { q }) }
  function put(q = typed) { if (ask(q)) done() }
  function type(v) {
    open = true
    if (!live) { text = v; at = 0; return }
    const t = v.trim().toLowerCase(), names = t.length < 2 || lower.some(x => x.includes(t))
    // a new name starts from the whole list, not from inside the last question
    if (app.asked && (names || !v)) { if (app.asked.ok) app.filters = blankFilters(); app.asked = null }
    if (names || !canAsk(v.trim(), 0)) { app.filters.q = v; draft = null } else { app.filters.q = ''; draft = v }
    at = names ? -1 : 0
  }
  function key(e) {
    const n = steps.length
    if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && n) { e.preventDefault(); at = e.key === 'ArrowDown' ? (at + 1) % n : at <= 0 ? n - 1 : at - 1 }
    else if (e.key === 'Enter' && steps[at]) { e.preventDefault(); steps[at]() }
    else if (e.key === 'Escape' && open && (shown || !live && text)) { e.preventDefault(); if (live) { open = false; draft = null } else done() }
  }
  let blank = $derived(open && !typed.trim()), shown = $derived(open && (blank || asking || !live && typed.trim().length > 1))
</script>

<div class="search" onfocusout={e => { if (!e.currentTarget.contains(e.relatedTarget)) open = false }}>
  <label><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M16.5 16.5L21 21"></path></svg>
    <input bind:this={box} type="search" aria-label="Search by name or CIN, or ask a question" placeholder={innerWidth < 560 ? 'Search, or ask a question' : `Search ${(app.rev, num(D.n))} companies by name or CIN, or ask a question`} title="Ctrl + K" autocomplete="off"
      bind:value={() => typed, type} onfocus={() => { open = true; at = live ? -1 : 0 }} onkeydown={key}><kbd>Ctrl K</kbd></label>
  {#if shown}
    <div class="list fade-in">
      {#if blank}<p class="mut">You can ask for a list or an answer, such as</p>
        {#each app.me?.ai ? [...EXAMPLES, HARDER] : EXAMPLES as x}<button class="all" onclick={() => put(x)}>{x}</button>{/each}
        {#if app.me?.ai}<p class="mut">Harder questions are read by AI. It gets only your question, never the companies.</p>{/if}
      {:else}
        {#each rows as r, i (r.id)}
          <button class:at={i === at} onpointerenter={() => rest(r.id)} onpointerleave={() => rest()} onclick={() => pick(r)}><Mono name={r.name} sector={r.sector} /><span><b>{r.name}</b><small class="mut">{[r.district, r.sector].filter(Boolean).join(', ')}</small></span></button>
        {/each}
        {#if !live && found.total > rows.length}<button class="all" class:at={at === rows.length} onclick={all}>List all {num(found.total)} matches</button>{/if}
        {#if asking}<button class="ask" class:at={at === steps.length - 1} onclick={() => put()}><span><b>Ask</b> “{typed.trim()}”</span>{#if at === steps.length - 1}<kbd>Enter</kbd>{/if}</button>{/if}
        {#if !found.total}<p class="mut">{asking ? 'No company has this in its name.' : `No company matches “${typed.trim()}”.`}</p>{/if}
      {/if}
    </div>
  {/if}
</div>

<style>
  .search{position:relative;flex:1;max-width:620px;min-width:0}
  label{display:flex;align-items:center;gap:9px;border:1px solid #A9B5C1;border-radius:4px;padding:0 11px;height:38px;color:var(--mut)}
  label:focus-within{outline:2px solid var(--acc);outline-offset:1px}
  input{flex:1;border:0;padding:0;outline:0;color:var(--ink);height:100%;text-overflow:ellipsis}
  kbd{font:inherit;font-size:13px;border:1px solid #CBD4DD;border-radius:3px;padding:0 6px;background:var(--panel);white-space:nowrap}label:focus-within kbd{display:none}@media (max-width:1200px){label kbd{display:none}}
  .list{position:absolute;left:0;right:0;top:calc(100% + 6px);z-index:30;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:6px}
  .list button{display:flex;gap:10px;align-items:center;width:100%;padding:7px 8px;border-radius:4px;text-align:left}
  .list button:hover,.list .at{background:var(--soft)}
  .list span{min-width:0}.list button:not(.ask) b,.list small{display:block;overflow:hidden;text-overflow:ellipsis}
  .all{font-weight:600;color:var(--acc);white-space:normal}.ask{justify-content:space-between;white-space:normal}.ask span{overflow-wrap:anywhere}.ask b{color:var(--acc)}p{margin:8px}
</style>
