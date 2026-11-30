import assert from 'node:assert/strict'
import { test } from 'node:test'
import { layoutMonitorEntries, wrapMonitorText } from '../app/utils/monitor-layout.ts'
import type { ProcessingLog } from '../app/types/processing-log.ts'

const measure = (text: string) => Array.from(text).length
const entry = (id: number, message: string): ProcessingLog => ({ id, message, level: 'info', stage: 'bronze', operation: 'analysis', execution_id: 'run', created_at: '2026-11-30T12:00:00Z', status: 'RUNNING' })

test('les messages et identifiants longs reviennent à la ligne sans perdre de caractères', () => {
  for (const text of ['Lecture des données puis calcul des diagnostics', '123456789012345678901234567890', 'Événement 🚀 terminé']) {
    const lines = wrapMonitorText(text, 12, measure)
    assert.ok(lines.every(line => measure(line) <= 12))
    assert.equal(lines.join('').replaceAll(' ', ''), text.replaceAll(' ', ''))
  }
})

test('les derniers événements restent dans l’ordre chronologique et dans le budget de lecture', () => {
  const logs = [entry(1, 'Ancien'), entry(2, 'Milieu'), entry(3, 'Récent')]
  const layout = layoutMonitorEntries(logs, 4, 20, measure)
  assert.deepEqual(layout.map(item => item.entry.id), [2, 3])
  assert.equal(layout.reduce((sum, item) => sum + item.lines.length + 1, 0), 4)
})

test('un message trop long est signalé par une ellipse sans modifier le journal original', () => {
  const log = entry(1, 'Une très longue observation à consulter dans le journal complet')
  const before = log.message
  const [layout] = layoutMonitorEntries([log], 3, 15, measure)
  assert.equal(layout?.lines.length, 2)
  assert.ok(layout?.lines.at(-1)?.endsWith('…'))
  assert.ok(layout?.lines.every(line => measure(line) <= 15))
  assert.equal(log.message, before)
})

test('un écran agrandi permet de lire davantage du même journal', () => {
  const logs = Array.from({ length: 10 }, (_, id) => entry(id, 'Analyse de la table terminée'))
  const small = layoutMonitorEntries(logs, 3, 20, measure)
  const large = layoutMonitorEntries(logs, 12, 60, measure)
  assert.ok(large.length > small.length)
  assert.equal(large.at(-1)?.entry.id, 9)
})
