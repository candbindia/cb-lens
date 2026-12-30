<script>
  // Second step of importing a list: which of its companies we already have. The unclear ones are settled here by a person.
  import { onMount, tick } from 'svelte'
  import { api } from '../lib/api.js'
  import { D, lower, str } from '../lib/store.js'
  import { toast } from '../lib/state.svelte.js'
  import { num, money } from '../lib/format.js'
  import Skeleton from './Skeleton.svelte'
  let { file, fields, say, onback, onnext, onclose, onlost } = $props()

  const TABS = [['unsure', 'Not sure'], ['twice', 'Rows disagree'], ['have', 'Already have'], ['new', 'New'], ['nocin', 'New, no CIN'], ['outside', 'Outside Tamil Nadu'], ['skipped', 'Left out']]
  const SAYS = { unsure: 'Pick the right company, or say it is none of these.', twice: 'The list has these companies more than once, with different values. Pick the row to use.', have: 'These are in the app already.',
    new: 'Not in the app yet. They have a CIN, so they can be added.', nocin: 'We couldn’t find these, and they have no CIN, so they can’t be added. If you know one is in the app, find it here.',
    outside: 'Their CIN says they are registered in another state, so they stay out.', skipped: 'You left these out.' }
  let r = $state.raw(null), error = $state(''), busy = $state(false), picking = $state(null), q = $state('')
  async function ask(body) {
    busy = true
    try { r = await api(`/admin/import/${file.token}/find`, 'POST', body); error = ''; picking = null }
    catch (e) { if (e.status === 410) onlost(e.message); else if (r) toast(e.message); else error = e.message }
    busy = false
  }
  onMount(() => ask({}))
  const here = () => ({ group: r.group, start: r.start })
  const pick = (row, to) => ask({ ...here(), choices: { [row]: to } })
  const undo = e => ask({ ...here(), choices: Object.fromEntries((e.rows ?? [e.rec.row]).map(x => [x, null])) })
  async function find(row) { picking = picking === row ? null : row; q = ''; await tick(); document.querySelector('.finder input')?.focus() }
  // names or CINs that match what is typed, those starting with it first
  let hits = $derived.by(() => {
    const t = q.trim().toLowerCase(), start = [], inside = []
    if (t.length < 2) return []
    for (let i = 0; i < lower.length && start.length < 6; i++) { const k = lower[i].indexOf(t); if (k === 0) start.push(i); else if (k > 0 && inside.length < 6) inside.push(i) }
    return start.concat(inside).slice(0, 6).map(i => ({ id: D.id[i], name: D.name[i], cin: D.cin[i], district: str('district', i), status: str('status', i), revenue: D.revenue[i] }))
  })
  const label = k => fields.find(f => f.key === k)?.label ?? k, field = k => fields.find(f => f.key === k) ?? { key: k }
  const place = c => [c.district || c.city, c.cin].filter(Boolean).join(', ')
  let total = $derived(r ? Object.values(r.counts).reduce((a, b) => a + b, 0) : 0)
  let open = $derived(r ? r.counts.unsure + r.counts.twice : 0)
</script>

{#snippet choice(c, row)}<button class="opt" disabled={busy} onclick={() => pick(row, c.id)}><span><b>{c.name}</b><small class="mut">{[c.district, c.cin, c.status !== 'Active' && c.status].filter(Boolean).join(', ')}</small></span><span class="rev">{c.revenue === null ? '' : money(c.revenue)}</span></button>{/snippet}
{#snippet finder(row)}<div class="finder"><input type="search" placeholder="Type a company name or CIN" aria-label="Find the company" bind:value={q}>
  {#each hits as c (c.id)}{@render choice(c, row)}{:else}{#if q.trim().length > 1}<p class="mut">No company matches.</p>{/if}{/each}</div>{/snippet}

<div class="top"><h1>Find the companies</h1><span class="mut nm">{file.filename}</span><span class="grow"></span><button class="btn" onclick={onback}>‹ Match columns</button><button class="btn" onclick={onclose}>Close this file</button><button class="btn primary" disabled={!r || busy || !(r.counts.have + r.counts.new)} onclick={onnext}>Next: check and save</button></div>
{#if error}<div class="note bad" role="alert"><p>{error}</p><button class="btn" onclick={() => ask({})}>Try again</button></div>
{:else if !r}<div class="box"><p role="status">Looking for each company in the app. A long list can take half a minute.</p><Skeleton rows={6} /></div>
{:else}
  <section class="box flush"><div class="tabs" role="group" aria-label="Groups">{#each TABS as [k, l]}{#if r.counts[k] || ['unsure', 'have', 'new'].includes(k)}<button aria-pressed={r.group === k} disabled={busy || !r.counts[k]} onclick={() => ask({ group: k })}>{l} <span class="n" class:hot={r.counts[k] && ['unsure', 'twice'].includes(k)}>{num(r.counts[k])}</span></button>{/if}{/each}</div>
    <div class="say"><p class="mut">{SAYS[r.group]}</p>
      {#if r.group === 'unsure' && r.almost > 1}<button class="btn" disabled={busy} title="Only for names that are the same apart from words like Private Limited" onclick={() => ask({ first: true, group: 'unsure' })}>Accept {num(r.almost)} with the same name</button>{/if}</div>

    {#if r.group === 'unsure'}
      {#each r.entries as e (e.rec.row)}<article class="case"><div class="mine"><small class="mut">In your file, row {num(e.rec.row)}</small><b>{e.rec.name || e.rec.cin}</b><small>{place(e.rec) || 'No place or CIN given'}</small><span class="tag hot">{e.why}</span></div>
        <div class="opts">{#each e.options as c (c.id)}{@render choice(c, e.rec.row)}{/each}
          {#if picking === e.rec.row}{@render finder(e.rec.row)}{/if}
          <div class="row"><button class="link" disabled={busy} onclick={() => find(e.rec.row)}>{picking === e.rec.row ? 'Close search' : 'Find another'}</button>{#if !e.options.some(o => o.cin === e.rec.cin)}<button class="link" disabled={busy} onclick={() => pick(e.rec.row, 'new')}>None of these</button>{/if}<button class="link" disabled={busy} onclick={() => pick(e.rec.row, 'skip')}>Leave out</button></div></div></article>{/each}
    {:else if r.group === 'twice'}
      {#each r.entries as e (e.key)}<article class="case tw"><div class="mine"><b>{e.company?.name || e.rec.name || e.rec.cin}</b><small class="mut">{e.company ? 'Already in the app' : 'New'}</small></div>
        <div class="opts">{#each e.rows as x (x.row)}<button class="opt" disabled={busy} onclick={() => ask({ ...here(), use: { [e.key]: x.row } })}><span><b>Use row {num(x.row)}</b>{#each e.differ as k}<small>{label(k)}: {say(field(k), x[k])}</small>{/each}</span></button>{/each}</div></article>{/each}
    {:else}
      {#each r.entries as e (e.rec.row)}<article class="line"><div class="mine"><b>{e.rec.name || e.rec.cin}</b><small class="mut">{place(e.rec) || 'No place or CIN given'}</small></div>
        <div class="to">{#if e.company}<b>{e.company.name}</b><small class="mut">{place(e.company)}</small>{/if}</div>
        <div class="how">{#if e.company}<span class="tag {e.chosen ? 'blue' : 'good'}">{e.how}</span>{/if}{#if e.rows?.length > 1}<small class="mut">Rows {e.rows.map(num).join(', ')}</small>{/if}</div>
        <div class="row">{#if e.chosen || e.key}<button class="link" disabled={busy} onclick={() => e.key ? ask({ ...here(), use: { [e.key]: null } }) : undo(e)}>Undo</button>
          {:else if r.group !== 'outside'}<button class="link" disabled={busy} onclick={() => find(e.rec.row)}>{picking === e.rec.row ? 'Close' : e.company ? 'Change' : 'Find it'}</button>{#if !(e.rows?.length > 1)}<button class="link" disabled={busy} onclick={() => pick(e.rec.row, 'skip')}>Leave out</button>{/if}{/if}</div>
        {#if picking === e.rec.row}{@render finder(e.rec.row)}{/if}</article>{/each}
    {/if}
    {#if r.counts[r.group] > r.page}<div class="pages"><span class="mut">{num(r.start + 1)} to {num(r.start + r.entries.length)} of {num(r.counts[r.group])}</span><button class="btn" disabled={busy || !r.start} onclick={() => ask({ group: r.group, start: r.start - r.page })}>‹ Earlier</button><button class="btn" disabled={busy || r.start + r.page >= r.counts[r.group]} onclick={() => ask({ group: r.group, start: r.start + r.page })}>Next ›</button></div>{/if}
    {#if !total}<p class="pad">No companies to show.</p>{/if}
  </section>
  <p class="mut" role="status">{open ? `${num(open)} still ${open === 1 ? 'needs' : 'need'} you.` : 'Everything is settled.'} {open ? 'You can go on without them, and they are left out.' : ''} Nothing from this file has been saved.</p>
{/if}

<style>
  .nm{overflow-wrap:anywhere}p{margin:0}.flush{padding:0;overflow:clip}.pad{padding:14px}
  .note.bad{display:flex;flex-wrap:wrap;gap:10px;align-items:center;border-radius:4px;padding:11px 14px;background:var(--bad-bg);color:#6B2412;font-weight:600}
  .tabs{display:flex;flex-wrap:wrap;gap:4px 6px;padding:10px 12px 0}.tabs button{border-radius:4px;padding:6px 11px;font-weight:500}.tabs button:hover:not(:disabled,[aria-pressed=true]){background:var(--soft)}.tabs button:disabled{color:var(--mut);cursor:default}.tabs [aria-pressed=true]{background:var(--strong);color:#fff!important}
  .n{margin-left:3px;color:var(--mut)}[aria-pressed=true] .n{color:#fff}.n.hot{background:var(--hot);color:#1C1206!important;font-weight:600;font-size:13px;line-height:18px;border-radius:9px;padding:0 7px;display:inline-block}
  .say{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;justify-content:space-between;padding:10px 14px;min-height:54px}
  article{border-top:1px solid var(--line);padding:12px 14px;display:grid;gap:8px 18px;align-items:start}article>*{min-width:0}.mine b,.to b,.opt b,small{overflow-wrap:anywhere}small{display:block}
  .case{grid-template-columns:minmax(0,1fr) minmax(0,2fr)}.mine{display:grid;gap:3px;justify-items:start}.opts{display:grid;gap:6px}
  .opt{display:flex;justify-content:space-between;gap:12px;align-items:center;width:100%;text-align:left;white-space:normal;border:1px solid var(--edge);border-radius:4px;padding:8px 12px;background:var(--card)}.opt:hover:not(:disabled){border-color:var(--acc);background:var(--soft)}.opt>span{min-width:0}.rev{flex:none;font-weight:500}
  .tw .opts{grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr))}
  .row{gap:4px 18px}.case .row{padding-top:3px}.finder{display:grid;gap:6px;grid-column:1/-1}.finder input{width:100%}
  .line{grid-template-columns:minmax(0,1.2fr) minmax(0,1.2fr) minmax(0,.8fr) 150px}.line .row{justify-content:flex-end}.how{display:grid;gap:3px;justify-items:start}.how .tag{white-space:normal}
  .pages{display:flex;gap:8px;align-items:center;justify-content:flex-end;padding:10px 14px;border-top:1px solid var(--line)}.pages .mut{margin-right:auto}
  @media (max-width:900px){.line{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.line .row{justify-content:flex-start}}
  @media (max-width:640px){.case,.line{grid-template-columns:minmax(0,1fr)}.to:empty,.how:empty{display:none}}
</style>
