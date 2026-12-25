<script>
  import { onMount } from 'svelte'
  import { api, signedIn, signOut } from './lib/api.js'
  import { load, sync, forget } from './lib/store.js'
  import { app, go, toast, backProfile, closeProfile, leaveCompare } from './lib/state.svelte.js'
  import Login from './views/Login.svelte'
  import Home from './views/Home.svelte'
  import Companies from './views/Companies.svelte'
  import Insights from './views/Insights.svelte'
  import Ipo from './views/Ipo.svelte'
  import Listed from './views/Listed.svelte'
  import Compare from './views/Compare.svelte'
  import Admin from './views/Admin.svelte'
  import Profile from './views/Profile.svelte'
  import Skeleton from './parts/Skeleton.svelte'

  let ready = $state(false), authed = $state(signedIn()), error = $state(''), search = $state()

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
  async function leave() { signOut(); await forget(); ready = false; authed = false; app.me = null; closeProfile(); app.view = 'home' }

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
      if (e.key === 'Escape') {
        if (app.profile) backProfile()
        else if (app.view === 'compare') { if (app.versus) app.versus = null; else leaveCompare() }
        else if (app.view === 'ipo') app.cards.pop()
      }
    }
    addEventListener('keydown', key)
    return () => { clearInterval(t); removeEventListener('keydown', key) }
  })
  const nav = [['home', 'Home'], ['companies', 'Companies'], ['insights', 'Insights'], ['ipo', 'IPO'], ['admin', 'Admin']]
</script>

{#if !authed}
  <Login onsignin={start} />
{:else if !ready}
  {#if error}<p class="loading">{error} <button class="btn" onclick={start}>Try again</button> <button class="btn" onclick={leave}>Sign out</button></p>
  {:else}<Skeleton tiles={4} rows={12} />{/if}
{:else}
  <div class="shell">
    <header>
      <b class="brand">C&amp;B Lens</b>
      <nav>
        {#each nav as [id, label]}
          {#if id !== 'admin' || app.me.role === 'admin'}
            <button class:on={app.view === id} aria-current={app.view === id ? 'page' : undefined} onclick={() => go(id)}>{label}{#if id === 'admin' && app.me.conflicts}<em title="Differences to review">{app.me.conflicts}</em>{/if}</button>
          {/if}
        {/each}
      </nav>
      <input bind:this={search} type="search" placeholder="Search company name or CIN (Ctrl + K)" aria-label="Search company name or CIN" bind:value={app.filters.q}
        oninput={() => { if (app.view !== 'companies' && app.view !== 'insights') app.view = 'companies' }}>
      <span class="who" title={app.me.email}>{app.me.name || app.me.email}</span>
      <button class="out" onclick={leave}>Sign out</button>
    </header>
    <main class:fill={app.view === 'ipo' && app.ipoTab === 'listed'}>
      {#if app.view === 'home'}<Home />
      {:else if app.view === 'companies'}<Companies />
      {:else if app.view === 'insights'}<Insights />
      {:else if app.view === 'ipo'}
        <div class="subnav">{#each [['pipeline', 'Pipeline'], ['listed', 'Listed IPOs']] as [k, l]}<button aria-pressed={app.ipoTab === k} onclick={() => app.ipoTab = k}>{l}</button>{/each}</div>
        {#if app.ipoTab === 'listed'}<Listed />{:else}<Ipo />{/if}
      {:else if app.view === 'compare'}{#key app.compare}<Compare />{/key}
      {:else}<Admin />{/if}
    </main>
  </div>
  {#if app.profile}{#key JSON.stringify(app.profile)}<Profile />{/key}{/if}
{/if}
{#if app.toast}<div class="toast fade-in" role="status">{app.toast}</div>{/if}

<style>
  .loading{text-align:center;margin-top:30svh;color:var(--mut)}
  .shell{height:100svh;display:flex;flex-direction:column}
  header{background:var(--strong);color:#fff;display:flex;gap:0 24px;align-items:center;padding:0 var(--page);min-height:52px}
  header :focus-visible{outline-color:#fff}
  .brand{font-size:20px;font-weight:700;font-stretch:110%;white-space:nowrap}
  nav{display:flex;gap:22px;align-self:stretch}
  nav button{font-weight:550;color:oklch(90% .025 var(--h));border-bottom:3px solid transparent;border-top:3px solid transparent}
  nav button:hover{color:#fff}nav button.on{color:#fff;font-weight:650;border-bottom-color:#fff}
  nav em{font-style:normal;font-size:13px;font-weight:650;background:#fff;color:var(--strong);border-radius:3px;padding:0 5px;margin-left:6px}
  header input{color:var(--ink);flex:1;width:0;max-width:520px;margin-left:auto;padding:7px 11px;border-color:transparent}
  .who{max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .out{font-weight:600}.out:hover{text-decoration:underline;text-underline-offset:3px}
  @media (max-width:1100px){.who{display:none}}
  @media (max-width:800px){header{flex-wrap:wrap;gap:0 14px;padding-top:8px;padding-bottom:10px}.out{margin-left:auto}.brand{order:0}.out{order:1}nav{order:2;width:100%;justify-content:space-between;gap:8px;height:42px}header input{order:3;margin-top:8px;width:100%;flex:none;max-width:none}}
  .subnav{display:flex;gap:24px;padding:10px var(--page) 0}
  .subnav button{font-size:17px;font-weight:600;color:var(--mut);padding:3px 0 5px;border-bottom:3px solid transparent}
  .subnav button:hover{color:var(--ink)}.subnav [aria-pressed=true]{color:var(--ink);border-color:var(--acc)}
  main{flex:1;min-height:0;overflow:hidden auto}
  main.fill{display:flex;flex-direction:column;overflow:hidden}
  .toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);background:var(--ink);color:#fff;padding:10px var(--g);border-radius:4px;z-index:50;width:max-content;max-width:90vw;box-shadow:var(--shadow)}
</style>
