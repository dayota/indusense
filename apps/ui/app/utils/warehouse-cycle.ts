export interface FloorPile { id: number; x: number; z: number; sheets: number; available: boolean }
export interface Waypoint { x: number; z: number }
export type RobotAction = 'fetching' | 'picking' | 'returning' | 'waiting' | 'dropping' | 'idle'
export interface BeltPile { id: number; sheets: number; x: number }
export const WAREHOUSE = {
  dock: { x: -1.65, z: 0.65 },
  beltZ: 3.25, beltStart: 1.8, beltEnd: 7.0,
  speed: 1.65, beltSpeed: 1.1, sheetDuration: 0.72, ejectDuration: 1.25,
  pileCount: 7, pileClearance: 0.78,
} as const

const distance = (a: Waypoint, b: Waypoint) => Math.hypot(a.x - b.x, a.z - b.z)
const clamp = (value: number) => Math.max(0, Math.min(1, value))

/** Trajets autour des tas, dans la partie libre de la salle située derrière le tapis. */
export function warehousePath(start: Waypoint, end: Waypoint, piles: FloorPile[]): Waypoint[] {
  const obstacles = piles.filter(pile => pile.available)
  const radius = WAREHOUSE.pileClearance
  function clear(a: Waypoint, b: Waypoint) {
    const dx = b.x - a.x, dz = b.z - a.z, length = dx * dx + dz * dz
    return obstacles.every(pile => {
      const t = length ? clamp(((pile.x - a.x) * dx + (pile.z - a.z) * dz) / length) : 0
      return Math.hypot(a.x + t * dx - pile.x, a.z + t * dz - pile.z) >= radius - 0.001
    })
  }
  if (clear(start, end)) return [{ ...end }]
  const nodes: Waypoint[] = [{ ...start }, { ...end }]
  for (const pile of obstacles) {
    for (let index = 0; index < 8; index++) {
      const angle = index * Math.PI / 4
      const point = { x: pile.x + Math.cos(angle) * 0.94, z: pile.z + Math.sin(angle) * 0.94 }
      if (point.x > -5.7 && point.x < 5.7 && point.z > -4.2 && point.z < 1.05
        && obstacles.every(other => distance(point, other) >= radius)) nodes.push(point)
    }
  }
  const costs = nodes.map(() => Infinity), previous = nodes.map(() => -1), visited = new Set<number>()
  costs[0] = 0
  while (visited.size < nodes.length) {
    let current = -1
    for (let index = 0; index < nodes.length; index++) if (!visited.has(index) && (current < 0 || costs[index]! < costs[current]!)) current = index
    if (current < 0 || !Number.isFinite(costs[current])) break
    if (current === 1) {
      const path: Waypoint[] = []
      while (current > 0) { path.unshift(nodes[current]!); current = previous[current]! }
      return path
    }
    visited.add(current)
    for (let next = 0; next < nodes.length; next++) {
      if (visited.has(next) || !clear(nodes[current]!, nodes[next]!)) continue
      const cost = costs[current]! + distance(nodes[current]!, nodes[next]!)
      if (cost < costs[next]!) { costs[next] = cost; previous[next] = current }
    }
  }
  // L'animation attend si le passage est impossible ; elle ne traverse pas un tas.
  return []
}

export function createWarehouseCycle(random: () => number = Math.random) {
  const robot = { x: WAREHOUSE.dock.x as number, z: WAREHOUSE.dock.z as number, yaw: 0,
    action: 'idle' as RobotAction, progress: 0, carried: 0, targetPile: -1, moving: false }
  const scanner = { action: 'idle' as 'idle' | 'scanning' | 'ejecting', total: 0, scanned: 0, sheetProgress: 0, ejectProgress: 0 }
  const piles: FloorPile[] = [], outputs: BeltPile[] = []
  let path: Waypoint[] = [], actionTime = 0, scanTime = 0, outputId = 0
  let generatedSheets = 0, deliveredSheets = 0, completedPiles = 0, round = 0

  function populate() {
    const next: FloorPile[] = []
    // Tirage libre dans la salle, avec assez d'espace pour le robot et la prise du tas.
    for (let attempt = 0; attempt < 350 && next.length < WAREHOUSE.pileCount; attempt++) {
      const point = { x: random() * 9.6 - 4.8, z: random() * 2.8 - 3.45 }
      const approach = { x: point.x, z: point.z + 0.94 }
      if (next.some(other => distance(point, other) < 1.85
        || distance(approach, other) < 0.9
        || distance(point, { x: other.x, z: other.z + 0.94 }) < 0.9)) continue
      next.push({ ...point, id: next.length, sheets: 7 + Math.floor(random() * 5), available: true })
    }
    // Repli borné si un générateur aléatoire pathologique ne produit pas assez de positions.
    const zones = [[-4.55, -2.95], [-1.55, -2.95], [1.55, -2.95], [4.55, -2.95], [-4.1, -0.65], [-1.15, -0.65], [3.5, -0.65]]
    if (next.length < WAREHOUSE.pileCount) {
      next.length = 0
      for (const [id, zone] of zones.entries()) {
        const pile = { id, x: zone[0]! + (random() - 0.5) * 0.55, z: zone[1]! + (random() - 0.5) * 0.55, sheets: 7 + Math.floor(random() * 5), available: true }
        next.push(pile)
      }
    }
    generatedSheets += next.reduce((sum, pile) => sum + pile.sheets, 0)
    piles.splice(0, piles.length, ...next); round++
  }
  function setAction(action: RobotAction) { robot.action = action; robot.progress = 0; actionTime = 0 }
  function choosePile() {
    const choices = piles.filter(pile => pile.available)
    if (!choices.length) { setAction('idle'); return }
    const offset = Math.floor(random() * choices.length)
    for (let index = 0; index < choices.length; index++) {
      const pile = choices[(offset + index) % choices.length]!
      const approach = { x: pile.x, z: pile.z + 0.94 }
      const candidate = warehousePath(robot, approach, piles)
      if (!candidate.length) continue
      robot.targetPile = pile.id; path = candidate; setAction('fetching'); return
    }
    setAction('idle')
  }
  function walk(dt: number) {
    let remaining = dt * WAREHOUSE.speed
    robot.moving = true
    while (path.length && remaining > 0) {
      const destination = path[0]!, length = distance(robot, destination)
      if (length > 0.001) robot.yaw = Math.atan2(destination.x - robot.x, destination.z - robot.z)
      if (length <= remaining) { robot.x = destination.x; robot.z = destination.z; path.shift(); remaining -= length }
      else { robot.x += (destination.x - robot.x) / length * remaining; robot.z += (destination.z - robot.z) / length * remaining; remaining = 0 }
    }
    if (!path.length) {
      robot.moving = false
      if (robot.action === 'fetching') { robot.yaw = Math.PI; setAction('picking') }
      else { robot.yaw = 0; setAction(scanner.action === 'idle' ? 'dropping' : 'waiting') }
    }
  }
  function step(dt: number) {
    if (!Number.isFinite(dt) || dt <= 0) return
    // Petits pas pour conserver les transitions feuille par feuille, même après un long frame.
    if (dt > 0.05) { let left = dt; while (left > 0.00001) { const slice = Math.min(left, 0.05); step(slice); left -= slice } return }
    for (let index = outputs.length - 1; index >= 0; index--) {
      const output = outputs[index]!
      output.x += WAREHOUSE.beltSpeed * dt
      if (output.x > WAREHOUSE.beltEnd) { deliveredSheets += output.sheets; outputs.splice(index, 1) }
    }
    if (scanner.action === 'scanning') {
      scanTime += dt
      scanner.scanned = Math.min(scanner.total, Math.floor(scanTime / WAREHOUSE.sheetDuration))
      scanner.sheetProgress = (scanTime % WAREHOUSE.sheetDuration) / WAREHOUSE.sheetDuration
      if (scanner.scanned === scanner.total) { scanner.action = 'ejecting'; scanner.ejectProgress = 0; scanner.sheetProgress = 0 }
    } else if (scanner.action === 'ejecting') {
      scanner.ejectProgress = Math.min(1, scanner.ejectProgress + dt / WAREHOUSE.ejectDuration)
      if (scanner.ejectProgress === 1) {
        outputs.push({ id: outputId++, sheets: scanner.total, x: WAREHOUSE.beltStart }); completedPiles++
        scanner.action = 'idle'; scanner.total = 0; scanner.scanned = 0; scanner.ejectProgress = 0
      }
    }
    robot.moving = false
    if (robot.action === 'fetching' || robot.action === 'returning') { walk(dt); return }
    actionTime += dt
    if (robot.action === 'picking') {
      robot.progress = Math.min(1, actionTime / 1.15)
      if (robot.progress === 1) {
        const pile = piles.find(pile => pile.id === robot.targetPile)!
        pile.available = false; robot.carried = pile.sheets
        path = warehousePath(robot, WAREHOUSE.dock, piles); setAction('returning')
      }
    } else if (robot.action === 'waiting') {
      if (scanner.action === 'idle') setAction('dropping')
    } else if (robot.action === 'dropping') {
      robot.progress = Math.min(1, actionTime / 0.95)
      if (robot.progress === 1) {
        scanner.action = 'scanning'; scanner.total = robot.carried; scanner.scanned = 0; scanner.sheetProgress = 0; scanTime = 0
        robot.carried = 0; choosePile()
      }
    } else if (robot.action === 'idle') {
      if (piles.every(pile => !pile.available) && scanner.action === 'idle') populate()
      choosePile()
    }
  }
  populate(); choosePile()
  return { robot, scanner, piles, outputs, step,
    get totals() { return { generatedSheets, deliveredSheets, completedPiles, round } },
  }
}
