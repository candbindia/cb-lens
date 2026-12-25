let el
export function tip(node, text) {
  const move = e => { el ||= document.body.appendChild(Object.assign(document.createElement('div'), { className: 'tip' }))
    el.textContent = text; el.style.left = Math.min(e.clientX + 12, innerWidth - 230) + 'px'; el.style.top = e.clientY + 14 + 'px' }
  const out = () => { el?.remove(); el = null }
  node.addEventListener('mousemove', move); node.addEventListener('mouseleave', out); node.addEventListener('click', out)
  return { update: t => text = t, destroy() { out(); node.removeEventListener('mousemove', move); node.removeEventListener('mouseleave', out) } }
}
