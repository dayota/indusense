import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createWarehouseCycle, WAREHOUSE } from '../app/utils/warehouse-cycle.ts'

function randomFor(seed: number) {
  let current = seed
  return () => { current = (Math.imul(current, 1664525) + 1013904223) >>> 0; return current / 4294967296 }
}

test('les tas existent avant le premier pas, dans des zones séparées du convoyeur', () => {
  const cycle = createWarehouseCycle(randomFor(42))
  assert.equal(cycle.piles.length, WAREHOUSE.pileCount)
  assert.ok(cycle.piles.every(pile => pile.available && pile.sheets >= 7 && pile.sheets <= 11 && pile.z < 0 && Math.abs(pile.x) < 5))
  for (const left of cycle.piles) for (const right of cycle.piles) {
    if (left.id !== right.id) assert.ok(Math.hypot(left.x - right.x, left.z - right.z) > 1.7)
  }
  assert.notDeepEqual(cycle.piles, createWarehouseCycle(randomFor(43)).piles)
})

test('collecte, retour au scanner, numérisation feuille par feuille puis évacuation vers la droite', () => {
  const cycle = createWarehouseCycle(randomFor(8))
  const actions = new Set<string>(), scanned = new Set<number>()
  let previousX = cycle.robot.x, previousZ = cycle.robot.z, outputSeen = false
  for (let frame = 0; frame < 60 * 40; frame++) {
    cycle.step(1 / 60)
    actions.add(cycle.robot.action)
    assert.ok(Math.hypot(cycle.robot.x - previousX, cycle.robot.z - previousZ) <= WAREHOUSE.speed / 60 + 1e-6, 'Le robot ne se téléporte pas')
    previousX = cycle.robot.x; previousZ = cycle.robot.z
    if (cycle.scanner.action === 'scanning') scanned.add(cycle.scanner.scanned)
    if (cycle.scanner.action === 'ejecting') assert.equal(cycle.scanner.scanned, cycle.scanner.total, 'Aucune pile libérée avant la dernière feuille')
    if (cycle.outputs.length) {
      const pile = cycle.outputs[0]!
      assert.ok(pile.x >= WAREHOUSE.beltStart)
      const before = pile.x
      cycle.step(1 / 60)
      assert.ok(pile.x > before, 'Le tapis avance vers la droite')
      previousX = cycle.robot.x; previousZ = cycle.robot.z; outputSeen = true
    }
    const accounted = cycle.piles.filter(pile => pile.available).reduce((sum, pile) => sum + pile.sheets, 0)
      + cycle.robot.carried + cycle.scanner.total + cycle.outputs.reduce((sum, pile) => sum + pile.sheets, 0) + cycle.totals.deliveredSheets
    assert.equal(accounted, cycle.totals.generatedSheets, 'Chaque feuille reste sur le sol, portée, au scanner ou évacuée')
    if (cycle.robot.action === 'dropping' || cycle.robot.action === 'waiting') {
      assert.ok(Math.hypot(cycle.robot.x - WAREHOUSE.dock.x, cycle.robot.z - WAREHOUSE.dock.z) < 0.001, 'Le dépôt se fait au scanner')
    }
  }
  for (const action of ['fetching', 'picking', 'returning', 'dropping']) assert.ok(actions.has(action), action)
  assert.ok(scanned.size > 4, 'Les feuilles passent successivement dans le scanner')
  assert.ok(outputSeen)
  assert.ok(cycle.totals.completedPiles >= 2)
})

test('plusieurs générations se poursuivent sans traverser les tas ni faire disparaître des feuilles', () => {
  for (const seed of [1, 2, 7, 29, 100]) {
    const cycle = createWarehouseCycle(randomFor(seed))
    let robotAwayDuringScan = false
    for (let frame = 0; frame < 30 * 200; frame++) {
      cycle.step(1 / 30)
      if (cycle.scanner.action === 'scanning' && cycle.robot.action === 'fetching') robotAwayDuringScan = true
      if (cycle.robot.moving) for (const pile of cycle.piles.filter(pile => pile.available)) {
        assert.ok(Math.hypot(cycle.robot.x - pile.x, cycle.robot.z - pile.z) >= WAREHOUSE.pileClearance - 0.002)
      }
      const accounted = cycle.piles.filter(pile => pile.available).reduce((sum, pile) => sum + pile.sheets, 0)
        + cycle.robot.carried + cycle.scanner.total + cycle.outputs.reduce((sum, pile) => sum + pile.sheets, 0) + cycle.totals.deliveredSheets
      assert.equal(accounted, cycle.totals.generatedSheets)
    }
    assert.ok(cycle.totals.round >= 2, `L'animation doit se renouveler (seed ${seed})`)
    assert.ok(cycle.totals.completedPiles >= 10)
    assert.ok(robotAwayDuringScan, 'Le robot repart pendant la numérisation')
  }
})

test('le placement reste borné même si le générateur répète toujours la même valeur', () => {
  const cycle = createWarehouseCycle(() => 0.5)
  assert.equal(cycle.piles.length, WAREHOUSE.pileCount)
  cycle.step(30)
  assert.ok(cycle.totals.completedPiles > 0)
})
