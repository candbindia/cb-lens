<script>
  // one page per job, with the list of jobs on the left
  import { onMount } from 'svelte'
  import { api, page } from '../lib/api.js'
  import { sync } from '../lib/store.js'
  import { app, toast, openAdmin } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  import Skeleton from '../parts/Skeleton.svelte'
  import Upload from '../parts/Upload.svelte'
  import Differences from '../parts/Differences.svelte'
  import People from '../parts/People.svelte'
  import TeamColumns from '../parts/TeamColumns.svelte'
  import IpoRules from '../parts/IpoRules.svelte'

  let data = $state.raw(null)
  async function load() { try { await page('/admin', d => { data = d; app.me.conflicts = d.conflict_count; app.me.asks = d.asks.length }) } catch (e) { toast(e.message) } }
  onMount(load)
  // every save goes through here: tell the person, bring in the change, read the page again
  async function call(path, method, body, done = 'Saved') {
    let ok = true
    try { await api(path, method, body); toast(done); if (await sync()) app.rev++ } catch (e) { ok = false; toast(e.message) }
    await load()
    return ok
  }
  let parts = $derived([['upload', 'Upload data', ''], ['differences', 'Differences', data?.conflict_count || ''], ['people', 'People', data?.asks.length || data?.users.length], ['columns', 'Team columns', data?.columns.length], ['rules', 'IPO rules', '']])
</script>

<div class="admin">
  <nav aria-label="Admin pages">{#each parts as [k, l, n]}<button class:on={app.part === k} aria-current={app.part === k ? 'page' : undefined} onclick={() => openAdmin(k)}><span>{l}</span>{#if n}<span class="n" class:hot={k === 'differences' || k === 'people' && data?.asks.length > 0}>{num(n)}</span>{/if}</button>{/each}</nav>
  <div class="page">
    <!-- stays alive behind the other pages, so a file being checked isn't lost by looking elsewhere -->
    <div class="part" hidden={app.part !== 'upload'}><Upload onloaded={load} /></div>
    {#if app.part !== 'upload'}<div class="part" id="a-{app.part}">
      {#if !data}<div class="box"><Skeleton rows={8} /></div>
      {:else if app.part === 'differences'}<Differences {data} {call} />
      {:else if app.part === 'people'}<People {data} {call} {load} />
      {:else if app.part === 'columns'}<TeamColumns {data} {call} />
      {:else}<IpoRules {data} {call} />{/if}</div>{/if}
  </div>
</div>

<style>
  .admin{min-height:100%;display:flex}
  nav{flex:none;width:212px;background:var(--card);border-right:1px solid var(--edge);padding:12px 0}
  nav button{display:flex;justify-content:space-between;align-items:center;gap:10px;width:100%;padding:9px 18px;text-align:left}nav button:hover{background:var(--panel)}nav .on,nav .on:hover{background:var(--soft);color:#134A9C;font-weight:600}
  nav :focus-visible{outline-offset:-2px}.n{color:var(--mut);font-weight:400}.n.hot{background:var(--hot);color:#1C1206;font-weight:600;font-size:13px;line-height:18px;border-radius:9px;padding:0 7px}
  .page{flex:1;min-width:0;max-width:1240px}.part{padding:13px var(--page) 26px;display:grid;gap:14px;align-content:start}.part[hidden]{display:none}
  .part>:global(*){min-width:0}
  .part :global(.top){display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;min-height:34px}.part :global(.grow){flex:1}
  .part :global(.fields){display:grid;grid-template-columns:repeat(auto-fit,minmax(min(180px,100%),1fr));gap:12px;align-items:end}.part :global(.fields label){display:grid;gap:4px;font-weight:500}.part :global(.fields label>*){font-weight:400;width:100%}.part :global(.fields .btn){justify-self:start}
  @media (max-width:900px){.admin{flex-direction:column}nav{width:auto;border-right:0;border-bottom:1px solid var(--edge);display:flex;flex-wrap:wrap;gap:4px;padding:8px var(--page)}nav button{width:auto;padding:6px 10px;border-radius:4px}}
</style>
