<script>
  // horizontal bars (ranked) or columns (ordered). One series, one colour; the newest column can stand out.
  import { num } from '../lib/format.js'
  import { tip } from '../lib/tip.js'
  let { title = '', note = '', data, onpick, columns = false, last = false, tall = 130, none = 'No data here.' } = $props()
  let table = $state(false)
  let max = $derived(Math.max(1, ...data.map(d => d[1])))
</script>

<section class="box">
  <div class="head"><h3>{title}</h3>{#if note}<span class="mut">{note}</span>{/if}<button class="link" onclick={() => table = !table} aria-label="{table ? 'Chart' : 'Table'}: {title}">{table ? 'Chart' : 'Table'}</button></div>
  {#if !data.length}<p class="mut">{none}</p>
  {:else if table}
    <table class="plain"><tbody>{#each data as [label, v]}<tr><td>{label}</td><td class="r">{num(v)}</td></tr>{/each}</tbody></table>
  {:else if columns}
    <div class="cols" class:many={data.length > 8}>
      {#each data as [label, v], i (label)}
        <button disabled={!onpick} onclick={() => onpick(String(label))} use:tip={`${label}: ${num(v)}`} aria-label="{label}: {num(v)}">
          <b>{num(v)}</b><span class="bar" style="height:{v / max * tall}px;{last && i === data.length - 1 ? 'background:var(--hot)' : ''}"></span><span class="x mut">{label}</span>
        </button>
      {/each}
    </div>
  {:else}
    {#each data as [label, v] (label)}
      <button class="line" disabled={!onpick} onclick={() => onpick(label)} use:tip={`${label}: ${num(v)}`}>
        <span class="l">{label}</span><span><span class="bar" style="width:{v / max * 100}%"></span></span><b>{num(v)}</b>
      </button>
    {/each}
  {/if}
</section>

<style>
  .head{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:baseline;margin-bottom:8px}.head h3{margin:0}.head .link{margin-left:auto}
  p{margin:0}button:disabled{cursor:default;color:inherit}
  .line{display:grid;grid-template-columns:minmax(90px,40%) minmax(0,1fr) auto;gap:10px;width:calc(100% + 16px);margin:0 -8px;padding:4px 8px;border-radius:4px;align-items:center;text-align:left}
  .line:hover:not(:disabled),.cols button:hover:not(:disabled){background:var(--soft)}
  .l{white-space:normal;line-height:1.25;overflow-wrap:anywhere}.line b{min-width:44px;text-align:right}
  .line .bar{display:block;height:13px;background:var(--mid);min-width:2px}
  .cols{display:flex;gap:5px;align-items:flex-end;margin-top:12px}
  .cols button{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;font-size:13px;border-radius:3px}
  .cols b{font-stretch:88%}.cols .bar{width:100%;background:var(--mid);min-height:1px}
  .x{height:36px;padding-top:5px;line-height:1.2;white-space:normal;text-align:center;font-stretch:88%}.many .x{height:22px}
  @media (max-width:620px){.many button:not(:last-child) b,.many button:nth-child(even) .x{visibility:hidden}.many b,.many .x{white-space:nowrap}}
</style>
