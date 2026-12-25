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
  const nav = [['home', 'Home', '⌂'], ['companies', 'Companies', '▤'], ['insights', 'Insights', '▥'], ['ipo', 'IPO', '◎'], ['admin', 'Admin', '⚙']]
</script>

{#if !authed}
  <Login onsignin={start} />
{:else if !ready}
  {#if error}<p class="loading">{error} <button class="btn" onclick={start}>Try again</button> <button class="btn" onclick={leave}>Sign out</button></p>
  {:else}<Skeleton tiles={4} rows={12} />{/if}
{:else}
  <nav>
    <div class="logo">C&amp;B</div>
    {#each nav as [id, label, icon]}
      {#if id !== 'admin' || app.me.role === 'admin'}
        <button class:on={app.view === id} onclick={() => go(id)}><i>{icon}</i>{label}{#if id === 'admin' && app.me.conflicts}<em>{app.me.conflicts}</em>{/if}</button>
      {/if}
    {/each}
    <button class="out" onclick={leave} title={app.me.email}><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v9M7 6.5a8 8 0 1 0 10 0"/></svg>Sign out</button>
  </nav>
  <div class="shell">
    <header>
      <b>C&amp;B Lens</b>
      <input bind:this={search} type="search" placeholder="Search company name or CIN  (Ctrl + K or /)" bind:value={app.filters.q}
        oninput={() => { if (app.view !== 'companies' && app.view !== 'insights') app.view = 'companies' }}>
      <span class="who">{app.me.name || app.me.email}</span>
    </header>
    <main>
      {#if app.view === 'home'}<Home />
      {:else if app.view === 'companies'}<Companies />
      {:else if app.view === 'insights'}<Insights />
      {:else if app.view === 'ipo'}
        <div class="subnav">{#each [['pipeline', 'Pipeline'], ['listed', 'Listed IPOs']] as [k, l]}<button class="btn" class:primary={app.ipoTab === k} aria-pressed={app.ipoTab === k} onclick={() => app.ipoTab = k}>{l}</button>{/each}</div>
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
  nav{position:fixed;inset:0 auto auto 0;height:100svh;overflow:hidden auto;width:76px;background:linear-gradient(to bottom,var(--strong),var(--rail) 45%);color:oklch(90% .03 var(--h));display:flex;flex-direction:column;align-items:center;padding-top:10px;gap:4px}
  nav button{width:100%;padding:9px 0;display:flex;flex-direction:column;align-items:center;font-size:12px;font-weight:600;position:relative}
  nav :focus-visible,header :focus-visible{outline-color:#fff;outline-offset:-2px}
  nav i{font-style:normal;font-size:20px;line-height:1.2}
  nav button.on{background:var(--card);color:var(--strong)}
  nav em{position:absolute;top:4px;right:14px;background:var(--light);color:var(--ink);border-radius:9px;padding:0 5px;font-style:normal}
  .logo{font-weight:800;color:#fff;font-size:17px;margin-bottom:10px}.out{margin-top:auto;margin-bottom:8px}
  .shell{margin-left:76px;height:100svh;display:flex;flex-direction:column}
  header{background:var(--rail);color:#fff;display:flex;gap:var(--g);align-items:center;padding:9px var(--g);white-space:nowrap}
  header input{color:var(--ink);flex:1;width:0;max-width:720px;padding:9px 12px;border-radius:9px}
  .who{margin-left:auto;color:oklch(90% .03 var(--h));overflow:hidden;text-overflow:ellipsis}
  @media (max-width:800px){header b,.who{display:none}}
  .subnav{display:flex;gap:8px;align-items:center;height:46px;padding:0 var(--g)}
  main{flex:1;min-height:0;overflow:hidden auto}
  .toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);background:var(--ink);color:#fff;padding:10px var(--g);border-radius:8px;z-index:50;width:max-content;max-width:90vw;box-shadow:var(--shadow)}
</style>
