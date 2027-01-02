<script>
  // the phone's fourth tab: what doesn't fit in the bar, and what the footer says on a computer
  import { app, go, openIpo } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  import Status from '../parts/Status.svelte'
  let { onleave, link, onpassword } = $props()
</script>

<div class="wrap"><section class="box"><h1>More</h1><p class="mut">Signed in as {app.me.email}</p>
  <button class="line" onclick={() => openIpo('listed')}>Listed IPOs<span class="mut">{num(app.me.listed)}</span></button>
  {#if app.me.role === 'admin'}<button class="line" onclick={() => go('admin')}>Admin<span class="mut">{app.me.asks ? `${num(app.me.asks)} password ${app.me.asks === 1 ? 'request' : 'requests'}` : app.me.conflicts ? `${num(app.me.conflicts)} to review` : 'Uploads, people and rules'}</span></button>{/if}
  {#if app.views.length}<h3>Saved views</h3>{#each app.views as v (v.id)}<button class="line" onclick={() => go('companies', v.state)}>{v.name}<span class="mut">›</span></button>{/each}{/if}
  {#if onpassword}<button class="btn" onclick={onpassword}>Change password</button>{/if}
  <button class="btn" onclick={onleave}>Sign out</button>
  <div class="foot"><Status {link} /></div></section></div>

<style>
  .wrap{padding:var(--page)}p{margin:2px 0 10px}h3{margin:18px 0 2px}.btn{margin:20px 6px 0 0}
  .line{display:flex;justify-content:space-between;gap:10px;width:100%;padding:14px 0;border-bottom:1px solid var(--line);font-weight:500;white-space:normal;text-align:left}.line span{font-weight:400}
  .foot{display:grid;gap:5px;margin-top:20px;font-size:13px;color:var(--mut)}
</style>
