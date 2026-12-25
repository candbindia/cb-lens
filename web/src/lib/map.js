// each district as one square, roughly in place: name in the data, label, column, row
export const TILES = [['Thiruvallur', '', 6, 1], ['Chennai', '', 7, 1], ['Krishnagiri', '', 2, 2], ['Tirupattur', '', 3, 2], ['Vellore', '', 4, 2], ['Ranipet', '', 5, 2], ['Kanchipuram', 'Kanchi', 6, 2], ['Chengalpattu', 'Chengal.', 7, 2],
  ['Dharmapuri', 'Dharma.', 3, 3], ['Tiruvannamalai', 'T.V. Malai', 4, 3], ['Kallakurichi', 'Kallak.', 5, 3], ['Viluppuram', 'Vilup.', 6, 3], ['Nilgiris', '', 1, 4], ['Erode', '', 2, 4], ['Salem', '', 3, 4], ['Namakkal', '', 4, 4], ['Ariyalur', '', 5, 4], ['Cuddalore', '', 6, 4],
  ['Coimbatore', '', 1, 5], ['Tiruppur', '', 2, 5], ['Karur', '', 3, 5], ['Tiruchirappalli', 'Trichy', 4, 5], ['Thanjavur', '', 5, 5], ['Mayiladuthurai', 'Mayilad.', 6, 5], ['Theni', '', 2, 6], ['Dindigul', '', 3, 6], ['Pudukkottai', 'Pudukk.', 4, 6], ['Thiruvarur', '', 5, 6], ['Nagapattinam', 'Nagai', 6, 6],
  ['Madurai', '', 3, 7], ['Sivaganga', '', 4, 7], ['Ramanathapuram', 'Ramnad', 5, 7], ['Tenkasi', '', 2, 8], ['Virudhunagar', 'Virudhun.', 3, 8], ['Thoothukudi', 'Tuticorin', 4, 8], ['Kanyakumari', 'Kanyak.', 2, 9], ['Tirunelveli', '', 3, 9]]

// squares-ish blocks whose areas match the values, largest first (squarified treemap)
export function treemap(items, W, H) {
  const total = items.reduce((a, x) => a + x.v, 0), out = []
  if (!total || W <= 0 || H <= 0) return out
  const area = items.map(x => x.v / total * W * H)
  let x = 0, y = 0, w = W, h = H, i = 0
  const worst = (r, side) => { const s = r.reduce((a, b) => a + b, 0); return Math.max(side * side * Math.max(...r) / (s * s), s * s / (side * side * Math.min(...r))) }
  while (i < items.length) {
    const side = Math.min(w, h), r = [area[i]]; let j = i + 1
    while (j < items.length && worst([...r, area[j]], side) <= worst(r, side)) r.push(area[j++])
    const s = r.reduce((a, b) => a + b, 0), thick = s / side
    let at = w >= h ? y : x
    r.forEach((a, k) => { const len = a / thick; out.push({ ...items[i + k], ...(w >= h ? { x, y: at, w: thick, h: len } : { x: at, y, w: len, h: thick }) }); at += len })
    if (w >= h) { x += thick; w -= thick } else { y += thick; h -= thick }
    i = j
  }
  return out
}
