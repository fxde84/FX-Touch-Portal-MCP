// Ausschließlich die acht Testschalter. Keine Gerätekennung und keine externe Verbindung.
const keys = Array.from(document.querySelectorAll('input'))
const label = document.querySelector('strong')
const code = Math.random().toString(36).slice(2, 6).toUpperCase()
const valid = value => /^fxrot2-[01]{8}$/.test(value)
const hash = location.hash.slice(1)
const entry = valid(hash) ? hash : valid(window.name) ? window.name : ''
const originLabel = valid(hash) ? 'URL' : entry ? 'Fenster' : 'Start'
let bits = entry ? entry.slice(7) : '00000000'

function show() {
  keys.forEach((key, i) => { key.checked = bits[i] === '1' })
  label.textContent = code + ' · ' + originLabel
}

function save() {
  bits = keys.map(key => Number(key.checked)).join('')
  const value = 'fxrot2-' + bits
  // Fremde Fensternamen bleiben unangetastet.
  if (!window.name || valid(window.name)) window.name = value
  try { history.replaceState(null, '', '#' + value) } catch {}
  show()
  if (location.hash !== '#' + value && window.name !== value) label.textContent = code + ' · Nur hier'
}

keys.forEach(key => key.addEventListener('change', save))
window.addEventListener('pageshow', show)
window.addEventListener('resize', show)
show()
