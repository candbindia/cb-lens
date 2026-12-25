<script>
  let { label, values, counts, selected, ontoggle, open = false, newest = false } = $props()
  let q = $state(''), expanded = $state(open), all = $state(false)
  let shown = $derived.by(() => {
    if (!expanded) return []
    const s = q.toLowerCase(), list = []
    for (let i = 0; i < values.length; i++)
      if (values[i] && (counts[i] || selected.includes(values[i])) && values[i].toLowerCase().includes(s)) list.push(i)
    list.sort((a, b) => selected.includes(values[b]) - selected.includes(values[a]) || (newest ? values[b].localeCompare(values[a]) : counts[b] - counts[a]))
    return list.slice(0, all || q ? 100 : 7)
  })
</script>

<section>
  <button class="head" onclick={() => expanded = !expanded} aria-expanded={expanded}>
    <span>{label}{#if selected.length} <b>{selected.length}</b>{/if}</span><span>{expanded ? '−' : '+'}</span>
  </button>
  {#if expanded}
    {#if values.length > 8}<input type="search" placeholder="Find {label.toLowerCase()}" bind:value={q}>{/if}
    <ul>
      {#each shown as i (values[i])}
        <li><label><input type="checkbox" checked={selected.includes(values[i])} onchange={() => ontoggle(values[i])}><span class="t" title={values[i]}>{values[i]}</span><span class="mut">{counts[i].toLocaleString('en-IN')}</span></label></li>
      {:else}<li class="mut">Nothing to choose here yet</li>{/each}
    </ul>
    {#if !q && values.filter((v, i) => v && counts[i]).length > 7}<button class="link" onclick={() => all = !all}>{all ? 'Show fewer' : 'Show more'}</button>{/if}
    {#if shown.length === 100}<small class="mut">Top 100 shown. Type to find others.</small>{/if}
  {/if}
</section>

<style>
  section{padding:7px 20px 7px var(--page)}
  .head{display:flex;justify-content:space-between;gap:8px;width:100%;font-weight:550}.head:hover{color:var(--acc)}.head>span:last-child{color:var(--mut)}.head span:first-child{overflow:hidden;text-overflow:ellipsis}.head b{color:var(--acc);margin-left:6px}
  input[type=search]{width:100%;margin:6px 0}
  /* highlights stick out past the text, so the text stays on the same edge */
  ul{list-style:none;margin:4px -8px 0;padding:2px 8px;max-height:220px;overflow:hidden auto}
  label{display:flex;gap:6px;align-items:center;padding:3px 8px;margin:0 -8px;border-radius:4px}
  label input{margin:0 2px 0 0}
  label:hover{background:var(--soft)}
  label:has(:checked){background:var(--soft);font-weight:650}
  .t{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  small{font-size:13px;font-weight:500}
</style>
