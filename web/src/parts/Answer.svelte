<script>
  // the picture under an answer: ranked bars, a few figures, or two places side by side. Pressing a bar or a place lists its companies.
  import { app } from '../lib/state.svelte.js'
  import { ranked, shown, MEASURES } from '../lib/answer.js'
  let { a } = $props()
  let chosen = $state(null)
  let by = $derived(chosen || a.bars?.by)
  // the two that matter most, and the one that was asked for
  let choices = $derived(a.bars ? [...new Set(['n', 'rev', a.bars.by])] : [])
  let bars = $derived(a.bars ? ranked(a.bars.all, by, a.bars.low).slice(0, a.bars.most) : [])
  let max = $derived(Math.max(...bars.map(b => Math.abs(b[1])), 1e-9))
  const SHORT = { n: 'Companies', rev: 'Total revenue', med: 'Typical', pr: 'Net profit', good: 'In profit', mar: 'Margin' }
  function only(key, v) { if (key === 'does') { app.filters.does = v; app.filters.skip = [] } else app.filters.sel[key] = [v]; app.asked = null }
</script>

{#if a.bars}
  <section class="box">
    <div class="hd"><h2>{bars.length === a.bars.most ? `${a.bars.low ? 'Lowest' : 'Top'} ${bars.length} ` : ''}{bars.length === a.bars.most ? a.bars.plural : a.bars.plural[0].toUpperCase() + a.bars.plural.slice(1)}{a.bars.where}</h2>
      <div class="seg" role="group" aria-label="Measure by">{#each choices as k (k)}<button aria-pressed={by === k} onclick={() => chosen = k}><span class="long">{MEASURES[k]}</span><span class="tiny">{SHORT[k]}</span></button>{/each}</div></div>
    {#each bars as [name, v], i (name)}
      <button class={['line', !i && 'first', v < 0 && 'minus']} onclick={() => only(a.bars.group, name)} aria-label="{name}: {shown(by, v)}. List these companies"><span class="l">{name}</span><span class="track"><i style="width:{Math.max(.4, Math.abs(v) / max * 100)}%"></i></span><b>{shown(by, v)}</b></button>
    {:else}<p class="mut">Too few companies have this figure.</p>{/each}
    {#if bars.length}<p class="mut">Click a bar to list its companies.</p>{/if}
  </section>
{:else if a.two}
  <section class="box flat"><table class="plain" style="--n:{a.two.names.length}"><thead><tr><th>{a.two.title}</th>{#each a.two.names as n, i (n)}<th class="r"><button class="link" title="List these companies" onclick={() => only(a.two.col, a.two.keys[i])}>{n}</button></th>{/each}</tr></thead>
    <tbody>{#each a.two.lines as l (l.label)}<tr><td>{l.label}</td>{#each l.cells as c, i (i)}<td class="r"><span class={c.best ? 'best' : 'cell'}>{c.t}</span></td>{/each}</tr>{/each}</tbody></table>
    <p class="mut">The highest figure in each row is marked. Click a name to list its companies.</p></section>
{:else if a.stats?.length}
  <section class="box stats">{#each a.stats as [v, l] (l)}<div><b>{v}</b><span class="mut">{l}</span></div>{/each}</section>
{/if}

<style>
  .hd{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin-bottom:8px}h2{font-size:17px;margin:0;flex:1 1 240px;overflow-wrap:anywhere}.tiny{display:none}
  .seg button{white-space:nowrap}.seg button[aria-pressed=true]{background:var(--strong);color:#fff}
  .line{display:grid;grid-template-columns:minmax(90px,250px) minmax(0,1fr) auto;gap:12px;align-items:center;width:calc(100% + 16px);margin:0 -8px;padding:5px 8px;border-radius:4px;text-align:left}.line:hover{background:var(--soft)}
  .l{white-space:normal;line-height:1.25;overflow-wrap:anywhere}.line b{min-width:96px;text-align:right;font-weight:600}
  .track i{display:block;height:13px;border-radius:0 3px 3px 0;background:var(--mid)}.first i{background:var(--acc)}.first .l{font-weight:600}.minus i{background:var(--bad)}
  p{margin:9px 0 0}.flat{padding:0}.flat p{margin:0;padding:10px 14px}.flat th:first-child{width:36%}.flat .link{text-align:right!important}
  .cell,.best{display:inline-block;padding:2px 8px;margin:0 -8px 0 0;border-radius:3px}.best{background:var(--s1);font-weight:600}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px 22px}.stats b{display:block;font-size:23px;line-height:1.25}
  @media (max-width:560px){.seg{display:flex;width:100%}.seg button{flex:1;padding:9px 4px;text-align:center}.long{display:none}.tiny{display:inline}
    .line{grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:6px 8px}.track{grid-column:1/-1;grid-row:2}.line b{min-width:0}/* the name of each line goes above its figures, so three or four places still fit */
    table,thead,tbody{display:block}tr{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));border-bottom:1px solid var(--line)}th,td{border:0!important;padding:3px 2px 8px 10px!important;font-stretch:85%}th:first-child,td:first-child{grid-column:1/-1;width:auto!important;padding:8px 10px 0!important;color:var(--mut)}th.r,td.r{text-align:left}.flat .link{text-align:left!important}.cell,.best{margin:0;white-space:nowrap}.cell{padding-left:0}.stats{grid-template-columns:1fr 1fr}}
</style>
