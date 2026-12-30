<script>
  // A person's own lists. Nobody else sees them.
  import { onMount } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { app, toast, openPlay, refreshMe } from '../lib/state.svelte.js'
  import { num, date } from '../lib/format.js'
  import ImportList from '../parts/ImportList.svelte'
  import Skeleton from '../parts/Skeleton.svelte'
  let lists = $state.raw(null), error = $state(''), matching = $state(false), busy = $state(false)
  const load = () => page('/play', r => { lists = r; error = '' }).catch(e => error = e.message)
  onMount(() => { load(); return () => app.dirty = false })
  // a list half matched is lost by leaving, so leaving asks first
  $effect(() => { app.dirty = matching })
  async function remove(l) {
    if (!confirm(`Delete “${l.name}”?${l.notes ? ` Your ${num(l.notes)} ${l.notes === 1 ? 'note goes' : 'notes go'} with it.` : ''} This can’t be undone.`)) return
    busy = true
    try { await api('/play/' + l.id, 'DELETE'); toast('List deleted'); refreshMe(); await load() } catch (e) { toast(e.message) }
    busy = false
  }
</script>

<div class="wrap">
  {#if !matching}<div class="top"><h1>Playground</h1><span class="mut">Your own lists. Your team can’t see them, and nothing here changes the main data.</span></div>{/if}
  <ImportList bind:open={matching} title="Add a list" onsaved={() => { refreshMe(); load() }} onkept={id => { matching = false; app.dirty = false; openPlay(id) }} />
  {#if !matching}
    {#if error}<p class="note bad" role="alert">{error}</p>{:else if !lists}<div class="box"><Skeleton rows={4} /></div>
    {:else if !lists.length}<section class="box"><b>No lists yet</b><p class="mut">Add an expo or client list to see which companies are big enough for an IPO, and keep your own notes on each.</p></section>
    {:else}<section class="box flush"><table class="plain"><thead><tr><th>List</th><th class="r">Rows</th><th>Found in the app</th><th>To settle</th><th></th></tr></thead><tbody>
      {#each lists as l (l.id)}<tr><td><button class="link" onclick={() => openPlay(l.id)}>{l.name}</button><small class="mut">Added {date(l.at)}{l.notes ? `, ${num(l.notes)} ${l.notes === 1 ? 'note' : 'notes'}` : ''}</small></td><td class="r">{num(l.rows)}</td>
        <td><div class="bar"><span><b>{num(l.have)}</b> in the app</span><i aria-hidden="true"><u style="width:{l.rows ? l.have / l.rows * 100 : 0}%"></u></i></div></td>
        <td>{#if l.unsure}<span class="tag hot">{num(l.unsure)} not sure</span>{:else}<span class="tag good">All settled</span>{/if}</td>
        <td class="r"><button class="link del" disabled={busy} aria-label="Delete {l.name}" onclick={() => remove(l)}>Delete</button></td></tr>{/each}</tbody></table></section>
      <p class="mut">{num(lists.length)} of your 10 lists used.</p>{/if}
  {/if}
</div>

<style>
  .wrap{padding:13px var(--page) 26px;display:grid;gap:14px;align-content:start;max-width:1240px}.wrap>:global(*){min-width:0}
  .wrap :global(.top){display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;min-height:34px}.wrap :global(.grow){flex:1}
  p{margin:0;max-width:80ch}.box p{margin-top:4px}.note.bad{border-radius:4px;padding:11px 14px;background:var(--bad-bg);color:#6B2412;font-weight:600}
  .flush{padding:0;overflow:clip}td{vertical-align:middle!important}td small{display:block}.link{white-space:normal;text-align:left;overflow-wrap:anywhere}.del{color:var(--bad-ink)}
  th:nth-child(1){width:34%}th:nth-child(2){width:9%}th:nth-child(4){width:15%}th:nth-child(5){width:90px}
  .bar{display:grid;grid-template-columns:112px minmax(0,1fr);gap:12px;align-items:center}i{height:10px;background:var(--bg);border-radius:2px;overflow:hidden}u{display:block;height:100%;background:var(--mid)}
  @media (max-width:700px){.bar{grid-template-columns:1fr}i{display:none}th:nth-child(1){width:38%}th:nth-child(2),td:nth-child(2){display:none}th:nth-child(4){width:24%}th:nth-child(5){width:68px}.tag{white-space:normal}.plain td,.plain th{padding:8px 7px}}
</style>
