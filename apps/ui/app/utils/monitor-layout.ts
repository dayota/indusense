import type { ProcessingLog } from '../types/processing-log'

/** Retour à la ligne mesuré, y compris pour un identifiant sans espaces. */
export function wrapMonitorText(text: string, width: number, measure: (text: string) => number): string[] {
  const lines: string[] = []
  let current = ''
  for (const word of text.trim().split(/\s+/).filter(Boolean)) {
    const joined = current ? `${current} ${word}` : word
    if (measure(joined) <= width) { current = joined; continue }
    if (current) { lines.push(current); current = '' }
    for (const character of word) {
      if (current && measure(current + character) > width) { lines.push(current); current = '' }
      current += character
    }
  }
  if (current) lines.push(current)
  return lines.length ? lines : ['']
}

export interface MonitorEntryLayout { entry: ProcessingLog; lines: string[] }

/** Privilégier les derniers événements en gardant leur ordre et leur message complet si possible. */
export function layoutMonitorEntries(entries: ProcessingLog[], budget: number, width: number, measure: (text: string) => number): MonitorEntryLayout[] {
  const result: MonitorEntryLayout[] = []
  let remaining = Math.max(2, Math.floor(budget))
  for (const entry of entries.slice().reverse()) {
    const wrapped = wrapMonitorText(entry.message, width, measure)
    const capacity = remaining - 1 // Une ligne supplémentaire pour l'heure et le niveau.
    if (capacity < 1 || (result.length && wrapped.length > capacity)) break
    const lines = wrapped.slice(0, capacity)
    if (lines.length < wrapped.length) {
      let last = lines[lines.length - 1] || ''
      while (last && measure(`${last}…`) > width) last = Array.from(last).slice(0, -1).join('')
      lines[lines.length - 1] = `${last}…`
    }
    result.unshift({ entry, lines })
    remaining -= lines.length + 1
  }
  return result
}
