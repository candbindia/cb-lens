<script>
  import { onMount } from 'svelte'
  import { api, signedIn, signOut } from './lib/api.js'
  import { load, sync, forget } from './lib/store.js'
  import { app, go, back, resetTrail, toast } from './lib/state.svelte.js'
  import Login from './views/Login.svelte'
  import Market from './views/Market.svelte'
  import Area from './views/Area.svelte'
  import Companies from './views/Companies.svelte'
  import Company from './views/Company.svelte'
  import Ipo from './views/Ipo.svelte'
  import Listed from './views/Listed.svelte'
  import Compare from './views/Compare.svelte'
  import Admin from './views/Admin.svelte'
  import More from './views/More.svelte'
  import Search from './parts/Search.svelte'
  import Skeleton from './parts/Skeleton.svelte'

  let ready = $state(false), authed = $state(signedIn()), error = $state(''), menu = $state(false), search = $state()

  async function start() {
    error = ''
    try {
      app.me = await api('/me')
      await load()
      app.rev++; ready = true; authed = true
    } catch (e) {
      if (e.status === 401 || e.status === 403) { if (e.status === 403) toast(e.message); signOut(); await forget(); authed = false }
      else error = e.message
    }
  }
  async function leave() { menu = false; app.dirty = false; signOut(); await forget(); ready = false; authed = false; app.me = null; app.view = 'market'; resetTrail() }

  let busy = false
  async function poll() {
    if (!ready || busy || document.hidden) return
    busy = true
    try { if (await sync()) app.rev++ }
    catch (e) { if (e.status === 401 || e.status === 403) { toast(e.message); leave() } }
    busy = false
  }
  onMount(() => {
    if (authed) start()
    const t = setInterval(poll, 5000)
    const key = e => {
      if (((e.ctrlKey || e.metaKey) && e.key === 'k') || (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))) { e.preventDefault(); search?.focus() }
      if (e.key !== 'Escape' || e.defaultPrevented || !ready) return
      if (menu) menu = false
      else if (app.dirty) return
      else if (app.view === 'compare' && app.versus) app.versus = null
      else if (['company', 'compare', 'area'].includes(app.view)) back()
      else if (app.view === 'ipo') app.cards.pop()
    }
    const warn = e => { if (app.dirty) e.preventDefault() }
    addEventListener('keydown', key); addEventListener('beforeunload', warn)
    return () => { clearInterval(t); removeEventListener('keydown', key); removeEventListener('beforeunload', warn) }
  })
  const ICON = { market: 'M3 3h10v11H3zM15 3h6v6h-6zM15 11h6v10h-6zM3 16h10v5H3z', companies: 'M4 21V5l9-2v18M13 9h7v12M2 21h20M7 8h3M7 12h3M7 16h3M16 13h1M16 17h1',
    ipo: 'M3 17l6-6 4 4 8-9M15 6h6v6', admin: 'M4 7h10M18 7h2M4 17h2M10 17h10M18 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0M10 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0', more: 'M4 7h16M4 12h16M4 17h16' }
  const nav = [['market', 'Market'], ['companies', 'Companies'], ['ipo', 'IPO'], ['admin', 'Admin'], ['more', 'More']]
  // a company or sector page belongs to the menu it is found under
  let on = $derived({ area: 'market', company: 'companies', compare: 'companies' }[app.view] || app.view)
  let old = $derived(['ipo', 'compare', 'admin'].includes(app.view))
</script>

{#if !authed}
  <Login onsignin={start} />
{:else if !ready}
  {#if error}<div class="fail box"><b>Couldn't load the companies</b><p>{error}. Check that the app is running, then try again.</p><div class="row"><button class="btn primary" onclick={start}>Try again</button><button class="btn" onclick={leave}>Sign out</button></div></div>
  {:else}<div style="padding:18px"><Skeleton tiles={4} rows={12} /></div>{/if}
{:else}
  <div class="shell">
    <nav aria-label="Main">
      <b class="logo">C&amp;B</b>
      {#each nav as [id, label] (id)}
        {#if id !== 'admin' || app.me.role === 'admin'}
          <button class="{id}" class:on={on === id} aria-current={on === id ? 'page' : undefined} onclick={() => go(id)}>
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d={ICON[id]}></path></svg>{label}
            {#if id === 'admin' && app.me.conflicts}<em title="Differences to review">{app.me.conflicts}</em>{/if}</button>
        {/if}
      {/each}
    </nav>
    <div class="side">
      <header>
        <Search bind:this={search} />
        <div class="me">
          <button aria-expanded={menu} title={app.me.email} onclick={() => menu = !menu}>{app.me.name || app.me.email}</button>
          {#if menu}<div class="pop fade-in"><b>{app.me.email}</b><span class="mut">{app.me.role === 'admin' ? 'Admin' : 'Member'}</span><button class="btn" onclick={leave}>Sign out</button></div>{/if}
        </div>
      </header>
      <main class:old class:fill={app.view === 'companies' || (app.view === 'ipo' && app.ipoTab === 'listed')}>
        {#if app.view === 'market'}<Market />
        {:else if app.view === 'area'}{#key JSON.stringify(app.area)}<Area />{/key}
        {:else if app.view === 'companies'}<Companies />
        {:else if app.view === 'company'}{#key JSON.stringify(app.company)}<Company />{/key}
        {:else if app.view === 'ipo'}
          <div class="subnav">{#each [['pipeline', 'Pipeline'], ['listed', 'Listed IPOs']] as [k, l]}<button aria-pressed={app.ipoTab === k} onclick={() => app.ipoTab = k}>{l}</button>{/each}</div>
          {#if app.ipoTab === 'listed'}<Listed />{:else}<Ipo />{/if}
        {:else if app.view === 'compare'}{#key app.compare}<Compare />{/key}
        {:else if app.view === 'more'}<More onleave={leave} />
        {:else}<Admin />{/if}
      </main>
    </div>
  </div>
{/if}
{#if app.toast}<div class="toast fade-in" role="status">{app.toast}</div>{/if}

<style>
  .fail{max-width:480px;margin:26svh auto 0}.fail b{font-size:17px}.fail p{margin:5px 0 13px}
  .shell{height:100svh;display:flex}
  .side{flex:1;min-width:0;display:flex;flex-direction:column}
  nav{width:78px;flex:none;background:var(--rail);overflow:hidden auto;padding-top:8px}
  .logo{display:block;text-align:center;color:#fff;font-size:17px;font-weight:700;padding:8px 0 14px}
  nav button{position:relative;width:100%;display:flex;flex-direction:column;align-items:center;gap:4px;padding:10px 0;color:#C9D3DE;font-size:13px;font-weight:500}
  nav button:hover{color:#fff}nav .on{color:#fff;background:#2C3A4A;box-shadow:inset 3px 0 var(--hot)}
  nav :focus-visible{outline-color:#fff;outline-offset:-3px}
  nav em{position:absolute;top:5px;right:13px;font-style:normal;font-size:13px;line-height:17px;font-weight:600;background:var(--hot);color:#1C1206;border-radius:9px;padding:0 6px}
  nav .more{display:none}
  header{display:flex;gap:16px;align-items:center;background:var(--card);border-bottom:1px solid var(--edge);padding:9px var(--page)}
  .me{position:relative;margin-left:auto;min-width:0}.me>button{font-weight:500;max-width:200px;overflow:hidden;text-overflow:ellipsis;padding:6px 0}.me>button:hover{color:var(--acc)}
  .pop{position:absolute;right:0;top:calc(100% + 8px);z-index:30;display:grid;gap:3px;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:14px 16px;width:max-content;max-width:80vw}
  .pop .btn{margin-top:10px;justify-self:start}
  main{flex:1;min-height:0;overflow:hidden auto}
  main.old{background:var(--card);--page:24px}
  main.fill{display:flex;flex-direction:column;overflow:hidden}
  .subnav{display:flex;gap:26px;padding:0 var(--page);border-bottom:1px solid var(--edge)}
  .subnav button{font-weight:500;padding:11px 0}.subnav button:hover{color:var(--acc)}
  .subnav [aria-pressed=true]{color:#134A9C;font-weight:600;box-shadow:inset 0 -3px var(--acc)}
  .toast{position:fixed;bottom:22px;left:50%;transform:translateX(-50%);background:var(--rail);color:#fff;padding:11px 15px;border-radius:4px;z-index:50;width:max-content;max-width:90vw;box-shadow:var(--shadow)}
  @media (max-width:800px){
    .shell{flex-direction:column-reverse}.logo,nav .admin{display:none}nav .more{display:flex}
    nav{width:100%;display:flex;padding:0;overflow:hidden}nav button{padding:8px 0 9px}nav .on{box-shadow:inset 0 3px var(--hot)}
    .side{min-height:0}.me{display:none}.toast{bottom:76px}main.old{--page:14px}
  }
</style>
