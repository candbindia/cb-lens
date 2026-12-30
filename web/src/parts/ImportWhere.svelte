<script>
  // After the companies are found: keep the list private, or save it for everyone.
  import { onMount } from 'svelte'
  import { api } from '../lib/api.js'
  import { app, toast, refreshMe } from '../lib/state.svelte.js'
  import { num } from '../lib/format.js'
  let { file, onback, onsave, onclose, onlost, onkept } = $props()
  let name = $state(file.filename.replace(/\.\w+$/, '').slice(0, 80)), n = $state.raw(null), busy = $state(false), error = $state('')
  onMount(async () => { try { n = (await api(`/admin/import/${file.token}/find`, 'POST', {})).counts } catch (e) { if (e.status === 410) onlost(e.message); else error = e.message } })
  let admin = $derived(app.me.role === 'admin'), can = $derived(n ? n.have + n.new : 0)
  // more things to say about what stays out of the main data
  let out = $derived(n ? [[n.unsure + n.twice, 'not settled'], [n.nocin, 'with no CIN'], [n.outside, 'outside Tamil Nadu'], [n.skipped, 'left out by you']].filter(x => x[0]).map(([v, t]) => `${num(v)} ${t}`) : [])
  async function keep(e) {
    e.preventDefault(); busy = true; error = ''
    try { const r = await api(`/admin/import/${file.token}/keep`, 'POST', { name }); refreshMe(); toast('Kept in your Playground'); app.dirty = false; onkept(r.id) }
    catch (x) { if (x.status === 410) onlost(x.message); else error = x.message }
    busy = false
  }
</script>

<div class="top"><h1>Where should this list go?</h1><span class="mut nm">{file.filename}</span><span class="grow"></span><button class="btn" onclick={onback}>‹ Find the companies</button><button class="btn" onclick={onclose}>Close this file</button></div>
{#if error}<p class="note bad" role="alert">{error}</p>{/if}
<div class="two" class:one={!admin}>
  <form class="box" onsubmit={keep}><div class="hd"><h2>Keep it in your Playground</h2><span class="tag blue">Only you see it</span></div>
    <p class="mut">A private copy to go through, with your own notes.</p>
    <ul><li>Every company, also those with no CIN</li><li>Every column of your file</li><li>Nothing in the main data changes</li></ul>
    <label>Name<input bind:value={name} maxlength="80" required></label>
    <button class="btn primary" disabled={busy}>Keep in Playground</button></form>
  {#if admin}<section class="box"><div class="hd"><h2>Save it to the main data</h2><span class="tag hot">Everyone sees it</span></div>
    <p class="mut">You check every change first, and can undo it.</p>
    <ul>{#if n}<li>{num(n.have)} {n.have === 1 ? 'company' : 'companies'} you already have{n.new ? `, and ${num(n.new)} new` : ''}</li>{/if}<li>Only columns that fit, such as email and revenue</li>{#if out.length}<li>Stay out: {out.join(', ')}</li>{/if}</ul>
    <button class="btn end" disabled={!can} onclick={onsave}>Next: check and save</button></section>{/if}</div>
{#if !admin}<p class="mut">Only Admins can save a list to the main data.</p>{/if}

<style>
  .nm{overflow-wrap:anywhere}p{margin:0}h2{font-size:17px}.note.bad{border-radius:4px;padding:11px 14px;background:var(--bad-bg);color:#6B2412;font-weight:600}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:14px}.one{max-width:620px}
  .two>*{display:flex;flex-direction:column;gap:10px;align-items:flex-start;padding:18px 20px}.hd{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}
  ul{margin:0;padding-left:18px;display:grid;gap:5px}label{display:grid;gap:4px;font-weight:500;width:100%;max-width:340px}label input{font-weight:400}.end{margin-top:auto}
</style>
