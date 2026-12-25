<script>
  // a company's initials on its sector's colour, in place of a logo
  import { initials, sectorColor } from '../lib/look.js'
  let { name, sector = '', size = 27 } = $props()
</script>
<span aria-hidden="true" style="width:{size}px;height:{size}px;background:{sectorColor(sector)};font-size:{size < 40 ? 13 : size * .4}px">{initials(name)}</span>
<style>span{flex:none;border-radius:4px;color:#fff;font-weight:600;display:flex;align-items:center;justify-content:center}</style>
