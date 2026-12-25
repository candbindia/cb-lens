<script>
  // the phone's fourth tab: what doesn't fit in the bar
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { app, go, toast } from '../lib/state.svelte.js'
  let { onleave } = $props(), views = $state([])
  onMount(() => api('/views').then(v => views = v).catch(e => toast(e.message)))
</script>

<div class="wrap"><section class="box"><h1>More</h1><p class="mut">Signed in as {app.me.email}</p>
  {#if views.length}<h3>Saved views</h3>{#each views as v (v.id)}<button class="line" onclick={() => go('companies', v.state)}>{v.name}<span>›</span></button>{/each}{/if}
  {#if app.me.role === 'admin'}<h3>Admin</h3><button class="line" onclick={() => go('admin')}>Uploads, people, columns and rules<span>›</span></button>{/if}
  <button class="btn" onclick={onleave}>Sign out</button></section></div>

<style>
  .wrap{padding:var(--page)}p{margin:2px 0 16px}h3{margin:14px 0 2px}.btn{margin-top:20px}
  .line{display:flex;justify-content:space-between;gap:10px;width:100%;padding:14px 0;border-bottom:1px solid var(--line);font-weight:500;white-space:normal;text-align:left}
</style>
