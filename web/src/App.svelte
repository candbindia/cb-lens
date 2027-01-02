<script>
  import { onMount, untrack } from 'svelte'
  import { api, warm, signedIn, signOut, canChangePassword } from './lib/api.js'
  import { load, sync, forget } from './lib/store.js'
  import { app, go, back, moved, resetTrail, toast, openIpo, openPlay, openAdmin, refreshMe } from './lib/state.svelte.js'
  import Login from './views/Login.svelte'
  import Companies from './views/Companies.svelte'
  import Company from './views/Company.svelte'
  import Ipo from './views/Ipo.svelte'
  import Listed from './views/Listed.svelte'
  import Compare from './views/Compare.svelte'
  import Admin from './views/Admin.svelte'
  import PlayHome from './views/PlayHome.svelte'
  import PlayList from './views/PlayList.svelte'
  import More from './views/More.svelte'
  import Search from './parts/Search.svelte'
  import Skeleton from './parts/Skeleton.svelte'
  import ChangePassword from './parts/ChangePassword.svelte'
  import { wait } from './lib/wait.svelte.js'
  import Status from './parts/Status.svelte'
  import { D } from './lib/store.js'
  import { num } from './lib/format.js'

  let ready = $state(false), authed = $state(signedIn()), error = $state(''), menu = $state(false), ownPassword = $state(false), choose = $state(false), changing = $state(false), search = $state(), link = $state('live'), room = $state(innerWidth)
  // wide or icons only: the person's choice is remembered, and a big screen starts wide
  let choice = $state((() => { try { return localStorage.getItem('cbci-side') } catch { return null } })())
  let wide = $derived(room > 1100 && (choice ? choice === 'wide' : room >= 1600))
  function flip() { choice = wide ? 'thin' : 'wide'; try { localStorage.setItem('cbci-side', choice) } catch {} }

  async function start() {
    error = ''
    try {
      await Promise.all([api('/me').then(me => app.me = me), load()])
      app.rev++; ready = true; authed = true; choose = false; link = 'live'; ownPassword = await canChangePassword()
    } catch (e) {
      if (e.status === 428) { choose = true; authed = false }
      else if (e.status === 401 || e.status === 403) { if (e.status === 403) toast(e.message); signOut(); await forget(); authed = false }
      else error = e.message
    }
  }
  async function leave() { menu = choose = false; app.dirty = false; signOut(); await forget(); ready = false; authed = false; app.me = null; app.view = 'companies'; app.views = []; app.part = 'upload'; resetTrail() }

  let busy = false, missed = 0, beat = 0
  async function poll() {
    if (!ready || busy || document.hidden) return
    busy = true
    try {
      if (await sync()) app.rev++; missed = 0; link = 'live'
      // an Admin hears about a password request within a minute
      if (app.me.role === 'admin' && ++beat % 12 === 0) { const n = app.me.asks; await refreshMe(); if (app.me.asks > n) toast('Someone needs a new password. See Admin, People.') }
    }
    catch (e) { if (e.status === 401 || e.status === 403) { toast(e.message); leave() } else link = ++missed > 2 ? 'off' : 'slow' }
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
      else if (['company', 'compare'].includes(app.view)) back()
      else if (app.view === 'ipo') app.cards.pop()
    }
    const warn = e => { if (app.dirty) e.preventDefault() }
    addEventListener('keydown', key); addEventListener('beforeunload', warn)
    return () => { clearInterval(t); removeEventListener('keydown', key); removeEventListener('beforeunload', warn) }
  })
  const ICON = { companies: 'M4 21V5l9-2v18M13 9h7v12M2 21h20M7 8h3M7 12h3M7 16h3M16 13h1M16 17h1',
    ipo: 'M3 17l6-6 4 4 8-9M15 6h6v6', admin: 'M4 7h10M18 7h2M4 17h2M10 17h10M18 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0M10 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0', more: 'M4 7h16M4 12h16M4 17h16' }
  Object.assign(ICON, { insights: 'M3 21h18M6 21v-8M11 21V5M16 21v-11M21 21V8', pipeline: 'M3 5h18l-7 8v6l-4 2v-8z', listed: ICON.ipo, play: 'M6 3h9l4 4v14H6zM9 12h7M9 16h7', view: 'M6 3h12v18l-6-5-6 5z', thin: 'M4 4h16v16H4zM10 4v16M17 9l-3 3 3 3', wide: 'M4 4h16v16H4zM10 4v16M14 9l3 3-3 3' })
  // a company page belongs to the list it is found in
  const AHEAD = { pipeline: '/ipo', listed: '/listings', play: '/play', admin: '/admin' }
  let on = $derived(app.view === 'ipo' ? app.ipoTab : { company: 'companies', compare: 'companies' }[app.view] || app.view)
  // on a phone, Listed IPOs and Admin live under More
  let lit = $derived(room <= 800 && ['listed', 'admin'].includes(on) ? 'more' : on)
  // differences to settle and people who need a new password
  let waiting = $derived((app.me?.conflicts || 0) + (app.me?.asks || 0))
  const to = part => { menu = false; openAdmin(part) }

  // ---- moving between pages. Opening something slides in from the right, going back from the left, another menu page rises.
  // Only a change of page moves. Filters, sorting, typing and tabs inside a page never do, and a click works at once.
  let stage = $state(), last = null
  const DEEP = { company: () => JSON.stringify(app.company), compare: () => app.compare, play: () => app.play }
  let page = $derived.by(() => { const inside = DEEP[app.view]?.(); return { id: [app.view, app.view === 'ipo' ? app.ipoTab : '', inside || ''].join('|'), deep: !!inside } })
  const calm = matchMedia('(prefers-reduced-motion: reduce)')
  $effect(() => {
    const now = page, el = stage
    untrack(() => {
      if (!el) { last = null; return }
      const was = last; last = now
      if (!was || was.id === now.id || calm.matches) return
      // a side panel that is open hangs on to the window, so then the page only fades
      const from = app.cards.length ? 'none' : moved.back && (was.deep || now.deep) ? 'translateX(-28px)' : now.deep && !moved.back ? 'translateX(28px)' : 'translateY(10px)'
      el.getAnimations().forEach(a => a.cancel())
      el.animate([{ opacity: 0, transform: from }, { opacity: 1, transform: 'none' }], { duration: 240, easing: 'cubic-bezier(.2,.7,.3,1)' })
    })
  })
</script>

{#snippet icon(id)}<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d={ICON[id]}></path></svg>{/snippet}
{#snippet fold()}<button class="fold" aria-label={wide ? 'Close sidebar' : 'Open sidebar'} title={wide ? 'Close sidebar' : 'Open sidebar'} onclick={flip}>{@render icon(wide ? 'thin' : 'wide')}</button>{/snippet}
{#snippet item(id, label, count, open)}
  <button class={id} onpointerenter={() => AHEAD[id] && warm(AHEAD[id])} class:on={lit === id} aria-current={lit === id ? 'page' : undefined} onclick={open}>{@render icon(id)}<span>{label}</span>
    {#if wide && count}<small>{count}</small>{/if}{#if id === 'admin' && waiting}<em title="Waiting for you">{waiting}</em>{/if}</button>
{/snippet}
<svelte:window bind:innerWidth={room} />

{#if wait.on}<div class="wait" aria-hidden="true"><i></i></div>{/if}
{#if !authed}
  <Login onsignin={start} {choose} onleave={leave} />
{:else if !ready}
  {#if error}<div class="fail box"><b>Couldn't load the companies</b><p>{error}. Check that the app is running, then try again.</p><div class="row"><button class="btn primary" onclick={start}>Try again</button><button class="btn" onclick={leave}>Sign out</button></div></div>
  {:else}<div style="padding:18px"><Skeleton tiles={4} rows={12} /></div>{/if}
{:else}
  <div class="shell">
    <nav aria-label="Main" class:wide>
      <div class="logo"><b>C&amp;B</b>{#if wide}<span>Lens</span>{@render fold()}{/if}</div>
      {@render item('companies', 'Companies', (app.rev, num(D.n)), () => go('companies'))}
      {@render item('insights', 'Insights', '', () => go('insights'))}
      {#if wide}<h2>IPO</h2>{:else}<hr>{/if}
      {@render item('pipeline', 'Pipeline', num(app.me.pipeline), () => openIpo('pipeline'))}
      {@render item('listed', 'Listed IPOs', num(app.me.listed), () => openIpo('listed'))}
      {#if wide}<h2>Yours</h2>{:else}<hr class="mine">{/if}
      {@render item('play', 'Playground', app.me.lists ? num(app.me.lists) : '', () => openPlay())}
      {#if wide && app.views.length}<h2>Saved views</h2>
        {#each app.views.slice(0, 6) as v (v.id)}<button class="view" title={v.name} onclick={() => go('companies', v.state)}>{@render icon('view')}<span>{v.name}</span></button>{/each}{/if}
      <div class="foot">
        {#if app.me.role === 'admin'}{@render item('admin', 'Admin', '', () => go('admin'))}{/if}
        {#if !wide && room > 1100}{@render fold()}{/if}
      </div>
      {@render item('more', 'More', '', () => go('more'))}
    </nav>
    <div class="side">
      <header>
        <Search bind:this={search} />
        <span class="gap"></span>
        {#if app.me.role === 'admin' && app.me.asks}<button class="review" onclick={() => to('people')}>{num(app.me.asks)} password {app.me.asks === 1 ? 'request' : 'requests'}</button>{/if}
        {#if app.me.role === 'admin' && app.me.conflicts}<button class="review" onclick={() => to('differences')}>{num(app.me.conflicts)} {app.me.conflicts === 1 ? 'change' : 'changes'} to review</button>{/if}
        <div class="me">
          <button aria-expanded={menu} title={app.me.email} onclick={() => menu = !menu}><i aria-hidden="true">{(app.me.name || app.me.email)[0].toUpperCase()}</i><span>{app.me.name || app.me.email.split('@')[0]}</span></button>
          {#if menu}<div class="pop fade-in"><div class="who"><b>{app.me.email}</b><span class="mut">{app.me.role === 'admin' ? 'Admin' : 'Member'}{app.me.can_export ? ', can export' : ''}</span></div>
            {#if app.me.role === 'admin'}<button onclick={() => to('people')}>People and roles</button><button onclick={() => to('rules')}>IPO rules</button>{/if}
            {#if ownPassword}<button onclick={() => { menu = false; changing = true }}>Change password</button>{/if}
            <button class="out" onclick={leave}>Sign out</button></div>{/if}
        </div>
      </header>
      <main bind:this={stage} class:fill={['companies', 'insights'].includes(app.view) || (app.view === 'ipo' && app.ipoTab === 'listed') || (app.view === 'play' && app.play)}>
        {#if app.view === 'companies' || app.view === 'insights'}<Companies />
        {:else if app.view === 'company'}{#key JSON.stringify(app.company)}<Company />{/key}
        {:else if app.view === 'ipo'}
          {#if app.ipoTab === 'listed'}<Listed />{:else}<Ipo />{/if}
        {:else if app.view === 'compare'}{#key app.compare}<Compare />{/key}
        {:else if app.view === 'play'}{#if app.play}{#key app.play}<PlayList />{/key}{:else}<PlayHome />{/if}
        {:else if app.view === 'more'}<More onleave={leave} {link} onpassword={ownPassword ? () => changing = true : null} />
        {:else}<Admin />{/if}
      </main>
      <footer class={link}><Status {link} /></footer>
    </div>
  </div>
{/if}
{#if changing && app.me}<ChangePassword onclose={() => changing = false} />{/if}
{#if app.toast}<div class="toast fade-in" role="status">{app.toast}</div>{/if}

<style>
  .fail{max-width:480px;margin:26svh auto 0}.fail b{font-size:17px}.fail p{margin:5px 0 13px}
  .shell{height:100svh;display:flex}
  .side{flex:1;min-width:0;display:flex;flex-direction:column;overflow:clip}
  nav{width:86px;flex:none;display:flex;flex-direction:column;gap:2px;background:var(--rail);color:#C9D3DE;overflow:hidden auto;scrollbar-width:thin}
  .logo{display:flex;align-items:center;justify-content:center;gap:5px;height:57px;flex:none;margin-bottom:4px;color:#fff;font-size:18px}
  nav button{position:relative;flex:none;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;height:56px;margin:0 5px;border-radius:5px;font-size:13px;font-weight:500}
  nav button:hover{background:#263342;color:#fff}nav button.on{background:#34465A;color:#fff;font-weight:600}
  nav :focus-visible{outline-color:var(--hot);outline-offset:-2px}
  nav em{position:absolute;top:4px;right:9px;font-style:normal;font-size:13px;line-height:17px;font-weight:600;background:var(--hot);color:#1C1206;border-radius:9px;padding:0 6px}
  nav hr{width:100%;border:0;border-top:1px solid #34465A;margin:6px 0}
  nav .foot{display:grid;gap:2px;margin-top:auto;padding:8px 0;border-top:1px solid #34465A}nav .more{display:none}
  nav .fold{height:40px}
  nav.wide{width:224px}.wide .logo{justify-content:flex-start;padding:0 8px 0 22px}.wide .fold{margin:0 0 0 auto;padding:0 9px}
  .wide button:not(.fold){flex-direction:row;justify-content:flex-start;gap:12px;height:40px;margin:0 8px;padding:0 14px;font-size:14px}.wide button span{min-width:0;overflow:hidden;text-overflow:ellipsis}
  .wide small{margin-left:auto;color:#A9B6C4;font-weight:400}.wide .on small{color:#fff}.wide em{position:static;margin-left:auto}
  nav h2{margin:16px 22px 4px;font-size:13px;font-weight:400;color:#A9B6C4}
  footer{display:flex;flex-wrap:wrap;gap:2px 24px;align-items:center;min-height:35px;padding:7px var(--page);background:var(--card);border-top:1px solid var(--edge);color:var(--mut);font-size:13px}footer.slow{background:#FEF4EC}footer.off{background:#FBEDE8}
  header{display:flex;gap:16px;align-items:center;background:var(--card);border-bottom:1px solid var(--edge);padding:9px var(--page)}
  .gap{flex:1}.review{border-radius:4px;padding:6px 12px;background:var(--hot-bg);color:#7A3608;font-weight:600}.review:hover{background:#F9D9BF}
  .me{position:relative;flex:none}.me>button{display:flex;gap:9px;align-items:center;font-weight:500;border-radius:5px;padding:3px 8px 3px 3px}.me>button:hover{background:var(--panel)}.me>button span{max-width:160px;overflow:hidden;text-overflow:ellipsis}
  .me i{width:32px;height:32px;border-radius:50%;background:var(--acc);color:#fff;font-style:normal;font-weight:600;display:grid;place-items:center}
  .pop{position:absolute;right:0;top:calc(100% + 8px);z-index:30;display:grid;background:var(--card);border-radius:6px;box-shadow:var(--shadow);padding:6px 0;min-width:230px;max-width:80vw}
  .who{display:grid;padding:8px 16px 11px;border-bottom:1px solid var(--line);margin-bottom:6px;overflow-wrap:anywhere}.pop button{text-align:left;padding:9px 16px}.pop button:hover{background:var(--panel)}.out:not(:nth-child(2)){border-top:1px solid var(--line);margin-top:6px}
  main{flex:1;min-height:0;overflow:hidden auto}
  .wait{position:fixed;inset:0 0 auto;height:3px;z-index:70;overflow:hidden;background:#C6D6EE}
  .wait i{position:absolute;inset:0;width:40%;background:var(--acc);animation:along 1.1s cubic-bezier(.45,.05,.55,.95) infinite}
  @keyframes along{from{transform:translateX(-100%)}to{transform:translateX(250%)}}
  @media (prefers-reduced-motion:reduce){.wait i{width:100%;animation:none}}
  main.fill{display:flex;flex-direction:column;overflow:hidden}
  .toast{position:fixed;bottom:22px;left:50%;transform:translateX(-50%);background:var(--rail);color:#fff;padding:11px 15px;border-radius:4px;z-index:50;width:max-content;max-width:90vw;box-shadow:var(--shadow)}
  @media (max-width:800px){
    .shell{flex-direction:column-reverse}.logo,nav hr,nav .foot,nav .listed,footer{display:none}
    nav{width:100%;flex-direction:row;gap:0;overflow:hidden}nav button{flex:1;margin:0;border-radius:0}nav .more{display:flex}
    .side{min-height:0}.me,.review,.gap{display:none}.toast{bottom:76px}
  }
</style>
