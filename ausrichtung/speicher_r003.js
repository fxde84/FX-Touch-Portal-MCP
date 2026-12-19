// Webtasten und nativer Vergleichswert bleiben unabhängig.
const tasten = Array.from(document.querySelectorAll('input'))
const anzeige = document.querySelector('strong')
const key = 'fx.drehung.r003.web'
const muster = /^[01]{8}$/
let auswahl = '00000000'
let speicher = null
let status = 'flüchtig'

function anzeigen() {
  tasten.forEach((taste, i) => { taste.checked = auswahl[i] === '1' })
  anzeige.textContent = 'Web · ' + status
  // Nur eine gültige Ersetzung des URL-Platzhalters darf als TP-Wert erscheinen.
  const wert = location.hash.slice(1)
  document.querySelector('output').textContent = 'TP · ' + (['EIN','AUS'].includes(wert) ? wert : '–')
}

for (const [art, name] of [['localStorage','Lokal'],['sessionStorage','Sitzung']]) {
  try {
    const s = window[art]
    const alt = s.getItem(key)
    if (alt !== null && !muster.test(alt)) continue
    const probe = key + '.probe'
    if (s.getItem(probe) !== null) continue
    s.setItem(probe, '1')
    const ok = s.getItem(probe) === '1'
    s.removeItem(probe)
    if (!ok) continue
    speicher = s
    status = name
    if (alt !== null) auswahl = alt
    break
  } catch {}
}

function wechseln() {
  auswahl = tasten.map(taste => taste.checked ? '1' : '0').join('')
  if (speicher) {
    try {
      if (auswahl.includes('1')) speicher.setItem(key, auswahl)
      else speicher.removeItem(key)
      if ((speicher.getItem(key) ?? '00000000') !== auswahl) throw Error()
    } catch {
      status = 'Fehler'
    }
  }
  anzeigen()
}

tasten.forEach(taste => taste.addEventListener('change', wechseln))
window.addEventListener('pageshow', anzeigen)
window.addEventListener('hashchange', anzeigen)
anzeigen()
