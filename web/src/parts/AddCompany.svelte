<script>
  // a company that isn't in any file yet. The CIN decides whether it is new; the name only warns.
  import { tick, untrack } from 'svelte'
  import YearPick from './YearPick.svelte'
  import { api } from '../lib/api.js'
  import { D, str, sync } from '../lib/store.js'
  import { app, toast, openProfile } from '../lib/state.svelte.js'
  let { start = '', onclose } = $props()

  const CIN = /^([LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}|[A-Z]{3}-\d{4}|F\d{5})$/   // the same rule as the uploads
  const tidy = v => v.replace(/\s/g, '').toUpperCase()
  const given = untrack(() => start), isCin = CIN.test(tidy(given))
  const blank = { name: isCin ? '' : given, cin: isCin ? tidy(given) : '', year: '', entity_type: '', status: 'Active', sectors: '', subsectors: '', district: '', city: '', revenue: '', profit: '', ebitda: '', cap: '', website: '', emails: '', fin_date: '' }
  let f = $state({ ...blank }), touched = $state({}), error = $state(''), saving = $state(false), asked = $state(false), yearless = $state('')
  let cin = $derived(tidy(f.cin)), valid = $derived(CIN.test(cin))
  let same = $derived(valid ? D.cin.indexOf(cin) : -1)

  // what the CIN itself says, until someone types something else
  const KIND = { PTC: 'Private Limited Company', FTC: 'Private Limited Company', OPC: 'Private Limited Company', PLC: 'Public Limited Company', NPL: 'Non-Profit' }
  let read = $derived(!valid ? {} : cin.length === 21 ? { year: cin.slice(8, 12), entity_type: KIND[cin.slice(12, 15)] || '' } : cin.includes('-') ? { entity_type: 'Limited Liability Partnership' } : {})
  const value = k => touched[k] ? f[k] : read[k] || f[k]
  const set = (k, v) => { touched[k] = true; f[k] = v }

  // names are compared without the words every company has
  const core = s => s.toUpperCase().replace(/\([^)]*\)/g, ' ').replace(/&/g, ' AND ').replace(/\b(PRIVATE|PVT|LIMITED|LTD|LLP|P|THE)\b/g, ' ').replace(/[^A-Z0-9]/g, '')
  let cores
  let alike = $derived.by(() => {
    app.rev
    const t = core(f.name), out = []
    if (t.length < 5) return out
    if (cores?.length !== D.n) cores = D.name.map(core)
    for (let i = 0; i < D.n; i++) {
      const o = cores[i]
      if (i !== same && o.length >= 5 && (o === t || o.startsWith(t) || (t.startsWith(o) && o.length >= 8))) { if (o === t) out.unshift(i); else out.push(i) }
      if (out.length > 60) break
    }
    return out.slice(0, 3)
  })
  const options = k => D[k].d.filter(Boolean).toSorted((a, b) => a.localeCompare(b))
  const MONEY = [['revenue', 'Revenue'], ['profit', 'Net profit'], ['ebitda', 'EBITDA'], ['cap', 'Paid-up capital']]
  const plain = v => String(v).trim().replace(/,/g, '')
  let typed = $derived(Object.keys(blank).some(k => f[k] !== blank[k]))

  let dialog = $state()
  $effect(() => { dialog.showModal(); return () => dialog?.close() })
  function leave(e) { e?.preventDefault(); if (!saving && (!typed || confirm('Close without adding this company?'))) onclose() }
  function open(i) { if (typed && !confirm('Open that company and leave this form?')) return; onclose(); openProfile({ id: D.id[i] }) }
  async function save(e) {
    e.preventDefault(); asked = true; error = ''
    if (!valid) return dialog.querySelector('#add-cin').focus()
    if (same >= 0) return
    for (const [k, l] of MONEY) if (f[k] && !isFinite(+plain(f[k]))) { error = `${l}: enter a number`; return }
    // a number without a year can't be compared or checked, so ask once
    if (MONEY.slice(0, 3).some(([k]) => plain(f[k])) && !f.fin_date && yearless !== 'fine') { yearless = 'ask'; await tick(); dialog.querySelector('.ask').scrollIntoView({ block: 'center' }); return }
    saving = true
    const fields = Object.fromEntries(['name', 'entity_type', 'status', 'sectors', 'subsectors', 'district', 'city', 'website', 'emails', 'fin_date'].map(k => [k, String(value(k)).trim()]))
    for (const [k] of MONEY) if (plain(f[k])) fields[k] = Math.round(+plain(f[k]) * 1e7)
    try {
      const { id } = await api('/companies', 'POST', { cin, year: String(value('year')).trim(), fields })
      if (await sync()) app.rev++
      onclose(); toast('Company added. Your team can see it now.'); openProfile({ id })
    } catch (x) { error = x.message; if (x.status === 409 && await sync()) app.rev++ }
    saving = false
  }
</script>

{#snippet pick(k, label, none = 'Not known')}<label>{label}<select aria-label={label} value={value(k)} onchange={e => set(k, e.target.value)}><option value="">{none}</option>{#each options(k) as o}<option>{o}</option>{/each}</select></label>{/snippet}

<dialog bind:this={dialog} aria-labelledby="add-title" oncancel={leave} onkeydown={e => { if (e.key === 'Escape') e.stopPropagation() }}>
  <form onsubmit={save} novalidate={false}>
    <header><h2 id="add-title">Add company</h2><button type="button" class="btn" onclick={leave}>Close</button></header>
    <div class="body">
      <label>Company name<input bind:value={f.name} required maxlength="300" autocomplete="off"></label>
      {#if alike.length && same < 0}<div class="note"><b>Is it one of these?</b>{#each alike as i (D.id[i])}<button type="button" class="hit" onclick={() => open(i)}><span class="link">{D.name[i]}</span><small>{[str('district', i), D.cin[i]].filter(Boolean).join(', ')}</small></button>{/each}</div>{/if}
      <label>CIN<input id="add-cin" class="code" bind:value={f.cin} required maxlength="30" autocomplete="off" spellcheck="false" placeholder="U29120TZ1987PTC002149" aria-describedby="add-cin-say" aria-invalid={asked && !valid}></label>
      <div id="add-cin-say" aria-live="polite">
        {#if same >= 0}<div class="note bad"><b>This company is already in the list</b><button type="button" class="hit" onclick={() => open(same)}><span class="link">{D.name[same]}</span></button></div>
        {:else if valid}<p class="ok">✓ New CIN{read.year ? `. The year and type below come from it.` : ''}</p>
        {:else if asked || cin.length >= 21}<p class="wrong">That isn't a valid CIN. It has 21 letters and numbers. An LLP number looks like AAB-1234.</p>
        {:else}<p class="mut">21 letters and numbers. For an LLP, its number, like AAB-1234.</p>{/if}</div>

      <h3>Business <span class="mut">optional</span></h3>
      <div class="two"><label>Year started<input inputmode="numeric" maxlength="4" value={value('year')} oninput={e => set('year', e.target.value)}></label>{@render pick('entity_type', 'Type')}{@render pick('status', 'Status')}{@render pick('sectors', 'Sector')}
        <label>Sub-sector<input list="add-subs" bind:value={f.subsectors}></label><datalist id="add-subs">{#each options('subsectors') as o}<option value={o}></option>{/each}</datalist></div>
      <h3>Place and contact <span class="mut">optional</span></h3>
      <div class="two">{@render pick('district', 'District')}<label>City<input bind:value={f.city}></label><label>Website<input bind:value={f.website}></label><label>Email<input bind:value={f.emails}></label></div>
      <h3>Money, latest year, ₹ Cr <span class="mut">optional</span></h3>
      <div class="two">{#each MONEY as [k, l]}<label>{l}<input inputmode="decimal" bind:value={f[k]}></label>{/each}<label>Year of figures<YearPick bind:value={f.fin_date} /></label></div>
      {#if yearless === 'ask' && !f.fin_date}<div class="note ask" role="alert"><b>Which year are these figures for?</b><span>Choose it above. The rough IPO check needs the year.</span><button type="button" class="btn" onclick={() => { yearless = 'fine'; dialog.querySelector('form').requestSubmit() }}>Add without a year</button></div>{/if}
    </div>
    <footer>{#if error}<p class="wrong" role="alert">{error}</p>{/if}<button class="btn primary" disabled={saving || same >= 0}>{saving ? 'Adding…' : 'Add company'}</button><span class="mut">Everyone on the team will see it.</span></footer>
  </form>
</dialog>

<style>
  dialog{position:fixed;inset:0 0 0 auto;margin:0;height:100svh;max-height:none;width:min(520px,100vw);max-width:none;border:0;padding:0;background:var(--card);color:inherit;box-shadow:var(--shadow)}
  dialog::backdrop{background:rgb(28 39 51 / .42)}
  form{height:100%;display:flex;flex-direction:column}header{display:flex;justify-content:space-between;align-items:center;padding:13px 20px;border-bottom:1px solid var(--line)}
  .body{flex:1;min-height:0;overflow:hidden auto;padding:16px 20px 24px;display:grid;gap:11px;align-content:start}.body>*{min-width:0}
  label{display:grid;gap:4px;font-weight:500;min-width:0}label>*{font-weight:400;width:100%}.code{text-transform:uppercase}.code::placeholder{text-transform:none}
  h3{margin:12px 0 -3px;font-size:15px}h3 .mut{font-weight:400;font-size:13px;margin-left:5px}.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px 14px}
  p{margin:0}.ok{color:var(--good-ink)}.wrong{color:var(--bad-ink);font-weight:600}
  .note{background:var(--hot-bg);color:#5E2C0A;border-radius:4px;padding:10px 12px;display:grid;gap:6px}.note.bad{background:var(--bad-bg);color:#6B2412}
  .hit{text-align:left;white-space:normal}.hit span{overflow-wrap:anywhere}.hit small{display:block}
  footer{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;padding:12px 20px;border-top:1px solid var(--line)}footer p{width:100%}
</style>
