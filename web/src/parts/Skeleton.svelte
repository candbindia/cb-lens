<script>
  // grey shapes where the content will be, so the page does not jump when it arrives
  let { rows = 8, tiles = 0 } = $props()
</script>

<div class="skel" role="status" aria-label="Loading">
  {#if tiles}<div class="tiles">{#each Array(tiles) as _}<i class="tile"></i>{/each}</div>{/if}
  {#each Array(rows) as _, i}<i style="width:{100 - (i % 3) * 12}%"></i>{/each}
</div>

<style>
  .skel{display:flex;flex-direction:column;gap:12px;padding:var(--g) 0;animation:fade-in .2s .12s backwards}
  .tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
  i{display:block;height:18px;border-radius:3px;background:var(--soft);animation:pulse 1.2s ease-in-out infinite alternate}
  .tile{height:64px}
  @keyframes pulse{to{opacity:.45}}
  @media (prefers-reduced-motion:reduce){i,.skel{animation:none}}
</style>
