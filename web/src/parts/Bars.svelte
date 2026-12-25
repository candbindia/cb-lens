<script>
  // horizontal bars (ranked) or columns (ordered). One series, one hue.
  import { num } from '../lib/format.js'
  import { tip } from '../lib/tip.js'
  let { title, note = '', data, onpick, columns = false, half = false } = $props()
  let table = $state(false)
  const short = v => v >= 1000 ? (v / 1000).toFixed(v >= 10000 ? 0 : 1) + 'k' : v
  let max = $derived(Math.max(1, ...data.map(d => d[1])))
</script>

<div class="card pad" class:half>
  <div class="row head"><h3>{title}</h3><button class="link" onclick={() => table = !table}>{table ? 'Chart' : 'Table'}</button></div>
  {#if note}<div class="mut note">{note}</div>{/if}
  {#if !data.length}<p class="mut">No data for these filters.</p>
  {:else if table}
    <table class="plain"><tbody>{#each data as [label, v]}<tr><td>{label}</td><td class="r">{num(v)}</td></tr>{/each}</tbody></table>
  {:else if columns}
    <div class="cols">
      {#each data as [label, v] (label)}
        <button class="col" disabled={!onpick} onclick={() => onpick(label)} use:tip={`${label}: ${num(v)}`} aria-label="{label}: {v}">
          <span class="plot"><span class="val">{short(v)}</span><span class="bar" style="height:{v / max * 85}%"></span></span><span class="x">{label}</span>
        </button>
      {/each}
    </div>
  {:else}
    {#each data as [label, v] (label)}
      <button class="line" disabled={!onpick} onclick={() => onpick(label)} use:tip={`${label}: ${num(v)}`}>
        <span class="l">{label}</span><span class="track"><span class="bar" style="width:{v / max * 100}%"></span></span><span class="v">{num(v)}</span>
      </button>
    {/each}
  {/if}
</div>

<style>
  .head{justify-content:space-between}.head h3{margin:0}.note{margin:0 0 6px}
  button:disabled{cursor:default;color:inherit}
  .line{display:grid;grid-template-columns:minmax(90px,38%) 1fr 56px;gap:8px;width:100%;align-items:center;padding:3px 8px;margin:0 -8px;box-sizing:content-box;border-radius:4px;text-align:left}
  .line:hover:not(:disabled),.col:hover:not(:disabled){background:var(--soft)}
  .l{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.v{text-align:right;font-variant-numeric:tabular-nums}
  .track{height:12px}.track .bar{display:block;height:100%;background:var(--mid);border-radius:0 2px 2px 0;min-width:2px}
  .cols{display:flex;gap:2px;align-items:stretch;margin-top:8px}
  .col{flex:1;display:flex;flex-direction:column;gap:4px;min-width:0}
  .val{font-size:13px;font-weight:600}
  @media (max-width:600px){.col:nth-child(even) .val,.cols:has(.col:nth-child(12)) .col:nth-child(even) .x{visibility:hidden}}
  .plot{height:150px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;border-bottom:1px solid var(--strong)}
  .plot .bar{width:100%;max-width:56px;background:var(--mid);border-radius:2px 2px 0 0;min-height:1px}
  .x{font-size:14px;font-weight:550;font-stretch:88%;line-height:1.2;color:var(--mut);white-space:normal;text-align:center}
</style>
