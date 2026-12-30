// Shows that something is being waited for: a bar along the top for pages, a spinner on the button that was pressed for saves.
export const wait = $state({ on: false })
let n = 0, t
const once = f => { let done = false; return () => { if (!done) { done = true; f() } } }
// the bar only appears once a wait is long enough to notice, and then stays long enough to be seen
export function begin() {
  if (!n++) { clearTimeout(t); if (!wait.on) t = setTimeout(() => wait.on = true, 150) }
  return once(() => { if (!--n) { clearTimeout(t); if (wait.on) t = setTimeout(() => wait.on = false, 250) } })
}

let pressed = null, clear
const count = new Map()
function note(button) { pressed = button || null; clearTimeout(clear); clear = setTimeout(() => pressed = null, 50) }
addEventListener('click', e => note(e.target.closest?.('button')), true)
addEventListener('submit', e => note(e.submitter), true)
// one save can be several requests, so the button stays busy through the short gaps between them
export function press() {
  const b = pressed || [...count.keys()].at(-1)
  if (!b) return () => {}
  count.set(b, (count.get(b) || 0) + 1); b.setAttribute('aria-busy', 'true')
  return once(() => setTimeout(() => {
    count.set(b, count.get(b) - 1)
    if (!count.get(b)) { count.delete(b); b.removeAttribute('aria-busy') }
  }, 30))
}
