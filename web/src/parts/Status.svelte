<script>
  // whether the app can reach its server, when data was last uploaded, and two standing notes
  import { app } from '../lib/state.svelte.js'
  import { date } from '../lib/format.js'
  let { link } = $props()
</script>

<span role="status" class={link}><i></i>{link === 'live' ? 'Up to date' : link === 'slow' ? 'Reconnecting. Your team’s latest edits may be missing' : 'Offline. You can look, but edits won’t save'}</span>
{#if app.me.uploaded}<span>Last file upload: {date(app.me.uploaded)}</span>{/if}
<span class="push">IPO results are a first check, not advice</span><span>For C&amp;B team use only</span>

<style>
  i{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--good);margin-right:8px}
  .slow{color:var(--hot-ink);font-weight:600}.slow i{background:var(--hot)}.off{color:var(--bad-ink);font-weight:600}.off i{background:var(--bad)}
  :global(footer) .push{margin-left:auto}
</style>
