<script>
  // the year the latest figures belong to, saved as its last day
  import { fy } from '../lib/format.js'
  let { value = $bindable(''), had = '' } = $props()
  const now = new Date(), last = now.getFullYear() - (now.getMonth() < 3 ? 1 : 0)   // the newest financial year that has ended
  const years = Array.from({ length: 10 }, (_, i) => `${last - i}-03-31`)
  // an older year, or one that ends in another month, stays in the list
  let options = $derived([...new Set([...years, ...[had, value].filter(Boolean)])].sort().reverse())
</script>

<select aria-label="Year of figures" bind:value><option value="">Not known</option>{#each options as d (d)}<option value={d}>{fy(d)}{d.slice(5) === '03-31' ? ` (Mar ${d.slice(0, 4)})` : ''}</option>{/each}</select>
