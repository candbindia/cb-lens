<script>
  // the shell of a filter panel: on the left on a computer, full screen on a phone. Companies, Insights and Listed IPOs use it.
  import { num } from '../lib/format.js'
  let { on, total, onclear, open = false, onclose, children } = $props()
</script>

<aside class:open aria-label="Filters">
  <div class="top"><h2>Filters</h2>{#if on}<button class="link" onclick={onclear}>Clear all filters</button>{/if}<button class="btn primary done" onclick={onclose}>Show {num(total)}</button></div>
  <div class="groups">{@render children()}</div>
</aside>

<style>
  aside{width:262px;flex:none;min-height:0;display:flex;flex-direction:column;background:var(--card);border-right:1px solid var(--edge)}
  .top{display:flex;gap:10px;align-items:center;justify-content:space-between;padding:13px 16px 11px;border-bottom:1px solid var(--line)}h2{margin:0;font-size:17px}.done{display:none}
  .groups{flex:1;min-height:0;overflow:hidden auto;padding:0 16px 26px}
  .groups :global{
    h3{margin:18px 0 6px;font-size:14px;color:var(--mut)}
    details{border-top:1px solid var(--line)}summary{padding:11px 0;font-weight:600;cursor:pointer;color:var(--acc)}
    .range{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;padding:11px 0;border-top:1px solid var(--line)}
    .range strong,.full,.blank{grid-column:1/-1}.range input:not([type=checkbox]){width:100%}.blank{display:flex;gap:9px;align-items:center}.seg button{flex:1}
  }
  @media (max-width:800px){aside{display:none;width:100%;border:0}aside.open{display:flex}.done{display:block}}
</style>
