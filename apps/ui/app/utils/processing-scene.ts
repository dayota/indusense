import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { createWarehouseCycle, WAREHOUSE } from './warehouse-cycle'
import type { ProcessingLog, ProcessingLogConnection } from '../types/processing-log'
import { layoutMonitorEntries, wrapMonitorText } from './monitor-layout'

const smooth = (value: number) => value * value * (3 - 2 * value)
const lerp = THREE.MathUtils.lerp

/** Entrepôt et cycle de collecte indépendants de l'avancement réel du traitement API. */
export function createProcessingScene(host: HTMLElement, onContextLost: () => void, onMonitorClick?: () => void) {
  // Les tas et le premier trajet existent avant le premier rendu de la pièce.
  const cycle = createWarehouseCycle()
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5))
  renderer.setClearColor(0x080d1e, 0)
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.15
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.domElement.setAttribute('aria-hidden', 'true')
  host.appendChild(renderer.domElement)
  const scene = new THREE.Scene()
  const camera = new THREE.OrthographicCamera(-9, 9, 5.5, -5.5, 0.1, 70)
  const lookAt = new THREE.Vector3(0, 1.95, -0.1)
  camera.position.set(1.7, 8.7, 17)
  camera.lookAt(lookAt)
  scene.add(new THREE.HemisphereLight(0xc5e3ff, 0x222138, 2.8))
  const key = new THREE.DirectionalLight(0xe7f1ff, 3.6)
  key.position.set(-3, 10, 8); key.castShadow = true
  key.shadow.mapSize.set(1024, 1024)
  Object.assign(key.shadow.camera, { left: -10, right: 10, top: 9, bottom: -9, near: 0.5, far: 35 })
  key.shadow.normalBias = 0.035
  scene.add(key)
  for (const [color, x] of [[0x28e9e0, -5], [0xc254f5, 5]]) {
    const light = new THREE.PointLight(color!, 55, 18, 2)
    light.position.set(x!, 4, 0); scene.add(light)
  }
  const metal = new THREE.MeshStandardMaterial({ color: 0x384961, metalness: 0.65, roughness: 0.4 })
  const dark = new THREE.MeshStandardMaterial({ color: 0x101b2c, metalness: 0.45, roughness: 0.6 })
  const wall = new THREE.MeshStandardMaterial({ color: 0x202c41, metalness: 0.3, roughness: 0.7 })
  const shell = new THREE.MeshStandardMaterial({ color: 0xc1d3e5, metalness: 0.5, roughness: 0.3 })
  const paper = new THREE.MeshStandardMaterial({ color: 0xe9e7e1, roughness: 0.95 })
  const paperEdge = new THREE.MeshStandardMaterial({ color: 0xc4d0da, roughness: 0.9 })
  const ink = new THREE.MeshBasicMaterial({ color: 0x43596a })
  const visor = new THREE.MeshStandardMaterial({ color: 0x081a29, metalness: 0.75, roughness: 0.2 })
  const cyan = new THREE.MeshBasicMaterial({ color: 0x67ffe1 })
  const pink = new THREE.MeshBasicMaterial({ color: 0xe185fa })
  const amber = new THREE.MeshBasicMaterial({ color: 0xffba6d })
  const geometryCache = new Map<string, THREE.BufferGeometry>()
  const textures = new Set<THREE.Texture>()
  function box(parent: THREE.Object3D, size: number[], position: number[], material: THREE.Material, radius = 0.025) {
    const cacheKey = `${size.join(',')}/${radius}`
    if (!geometryCache.has(cacheKey)) geometryCache.set(cacheKey, radius
      ? new RoundedBoxGeometry(size[0]!, size[1]!, size[2]!, 2, Math.min(radius, Math.min(...size) / 2))
      : new THREE.BoxGeometry(size[0]!, size[1]!, size[2]!))
    const mesh = new THREE.Mesh(geometryCache.get(cacheKey)!, material)
    mesh.position.set(position[0]!, position[1]!, position[2]!)
    mesh.castShadow = !(material instanceof THREE.MeshBasicMaterial) && material !== paper && material !== paperEdge
    mesh.receiveShadow = true
    parent.add(mesh)
    return mesh
  }
  function sphere(parent: THREE.Object3D, radius: number, position: number[], material: THREE.Material) {
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 16, 12), material)
    mesh.position.set(position[0]!, position[1]!, position[2]!); parent.add(mesh)
    return mesh
  }

  // Salle en coupe : sol, mur du fond et retours latéraux, poutres et rayonnages.
  box(scene, [15.4, 0.28, 10.2], [0, -0.2, -0.05], dark)
  box(scene, [15.4, 5.4, 0.22], [0, 2.6, -5.05], wall)
  box(scene, [0.2, 5.4, 9.6], [-7.6, 2.6, -0.3], wall)
  box(scene, [0.2, 0.65, 9.6], [7.6, 0.22, -0.3], wall)
  for (const x of [-7.3, -4.9, 4.9, 7.3]) {
    box(scene, [0.14, 5.4, 0.3], [x, 2.6, -4.82], metal)
    box(scene, [0.025, 4.7, 0.03], [x + 0.1, 2.65, -4.62], x < 0 ? cyan : pink)
  }
  box(scene, [15, 0.2, 0.34], [0, 5.18, -4.5], metal)
  for (const x of [-5.7, 5.7]) {
    box(scene, [0.2, 0.18, 7.2], [x, 5.15, -1.0], metal)
    box(scene, [0.12, 0.025, 3.2], [x, 5.04, -1], cyan)
  }
  const grid = new THREE.GridHelper(15, 30, 0x294655, 0x233744)
  grid.position.y = -0.045; scene.add(grid)
  for (const z of [-4.5, 1.1, 4.55]) box(scene, [14.4, 0.015, 0.035], [0, -0.025, z], z === 1.1 ? amber : cyan, 0)
  for (let index = 0; index < 12; index++) {
    const stripe = box(scene, [0.28, 0.02, 0.24], [-3.5 + index * 0.64, -0.02, 4.25], index % 2 ? dark : amber, 0)
    stripe.rotation.y = -0.4
  }
  for (const x of [-6.5, 6.5]) {
    for (const z of [-3.8, -1.9, 0]) box(scene, [0.12, 3.4, 0.14], [x, 1.6, z], metal)
    for (const y of [0.18, 1.3, 2.4, 3.25]) box(scene, [1.1, 0.1, 4.4], [x, y, -2], metal)
    for (const z of [-3.2, -1.9, -0.6]) for (const y of [0.62, 1.78, 2.75]) {
      box(scene, [0.7, 0.55, 0.9], [x, y, z], dark, 0.06)
      box(scene, [0.035, 0.18, 0.45], [x + (x < 0 ? 0.37 : -0.37), y, z], x < 0 ? cyan : pink)
    }
  }

  // Grand écran fixé au mur. Les lignes proviennent du même journal que la console HTML.
  const screenCanvas = document.createElement('canvas')
  screenCanvas.width = 1536; screenCanvas.height = 576
  const screenContext = screenCanvas.getContext('2d')!
  const screenTexture = new THREE.CanvasTexture(screenCanvas)
  screenTexture.colorSpace = THREE.SRGBColorSpace
  textures.add(screenTexture)
  box(scene, [9.5, 3.2, 0.22], [0, 3.13, -4.72], dark, 0.09)
  box(scene, [9.6, 0.035, 0.04], [0, 4.76, -4.56], cyan)
  box(scene, [9.6, 0.035, 0.04], [0, 1.5, -4.56], pink)
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(9.15, 2.92), new THREE.MeshBasicMaterial({ map: screenTexture, toneMapped: false }))
  screen.position.set(0, 3.13, -4.58); scene.add(screen)
  let phase = 'Préparation du traitement…', logLines: ProcessingLog[] = [], logConnection: ProcessingLogConnection = 'connecting'
  let monitorFocused = false, viewHeight = 1, monitorScale = 4, drawnScale = 0
  function drawMonitor() {
    const scale = monitorScale
    drawnScale = scale
    const margin = 10 * scale, lineHeight = 18 * scale, header = 28 * scale, footer = monitorFocused ? 0 : 18 * scale
    screenContext.fillStyle = '#071622'; screenContext.fillRect(0, 0, 1536, 576)
    screenContext.fillStyle = '#72ffe4'; screenContext.font = `600 ${12 * scale}px monospace`
    screenContext.fillText('JOURNAL API', margin, 19 * scale)
    screenContext.textAlign = 'right'; screenContext.fillStyle = logConnection === 'connected' ? '#8ff2d3' : '#ffd193'; screenContext.font = `${10 * scale}px monospace`
    const connectionLabel = { idle: 'AUCUN JOURNAL', connecting: 'CONNEXION…', connected: 'API CONNECTÉE', retrying: 'RECONNEXION…' }[logConnection]
    screenContext.fillText(connectionLabel, 1536 - margin, 19 * scale)
    screenContext.textAlign = 'left'
    screenContext.fillStyle = '#385361'; screenContext.fillRect(margin, header - 5 * scale, 1536 - margin * 2, 2)
    screenContext.font = `500 ${14 * scale}px monospace`
    const measure = (text: string) => screenContext.measureText(text).width
    const width = 1536 - margin * 2
    const budget = Math.floor((576 - header - footer) / lineHeight)
    const display = layoutMonitorEntries(logLines, budget, width, measure)
    let y = header + 12 * scale
    if (!display.length) {
      screenContext.fillStyle = '#e1eef8'
      const empty = logLines.length ? 'Ouvrez le journal complet pour lire les événements.' : phase
      for (const line of wrapMonitorText(empty, width, measure).slice(0, Math.max(1, budget - 1))) {
        screenContext.fillText(line, margin, y); y += lineHeight
      }
    }
    for (const { entry, lines } of display) {
      const time = new Date(entry.created_at).toLocaleTimeString('fr-FR', { timeZone: 'Europe/Paris', hour12: false })
      const level = entry.level === 'error' ? 'ERREUR' : entry.level === 'success' ? 'OK' : 'INFO'
      screenContext.font = `600 ${11 * scale}px monospace`
      screenContext.fillStyle = entry.level === 'error' ? '#ffacb9' : entry.level === 'success' ? '#79f8ce' : '#9edcff'
      screenContext.fillText(`${time}  ${level}`, margin, y); y += lineHeight
      screenContext.font = `500 ${14 * scale}px monospace`; screenContext.fillStyle = '#f1f7fd'
      for (const line of lines) { screenContext.fillText(line, margin, y); y += lineHeight }
    }
    if (!monitorFocused) {
      screenContext.fillStyle = '#385361'; screenContext.fillRect(margin, 576 - footer, width, 2)
      screenContext.font = `${10 * scale}px monospace`; screenContext.fillStyle = '#dbbcff'
      screenContext.fillText('Cliquez sur l’écran pour l’agrandir', margin, 576 - 6 * scale)
    }
    screenTexture.needsUpdate = true
  }

  // Le convoyeur traverse la pièce de gauche à droite, au premier plan.
  box(scene, [13.8, 0.32, 1.6], [0, 0.55, WAREHOUSE.beltZ], metal)
  box(scene, [13.45, 0.04, 1.28], [0, 0.74, WAREHOUSE.beltZ], dark)
  const rollers: THREE.Mesh[] = []
  for (let index = 0; index < 46; index++) {
    const roller = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.25, 8), metal)
    roller.rotation.x = Math.PI / 2
    roller.position.set(-6.5 + index * 0.29, 0.77, WAREHOUSE.beltZ)
    rollers.push(roller); scene.add(roller)
  }
  for (const z of [WAREHOUSE.beltZ - 0.77, WAREHOUSE.beltZ + 0.77]) {
    box(scene, [13.8, 0.04, 0.045], [0, 0.8, z], cyan)
    for (const x of [-6.1, -3.7, 3.7, 6.1]) box(scene, [0.15, 0.64, 0.15], [x, 0.2, z], metal)
  }
  // Indicateurs de sens sur la jupe du tapis.
  for (let index = 0; index < 8; index++) {
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.2, 3), cyan)
    arrow.rotation.z = -Math.PI / 2; arrow.position.set(index * 1.5 - 5.3, 0.54, WAREHOUSE.beltZ + 0.82); scene.add(arrow)
  }
  // Scanner au milieu : plateau d'entrée arrière, vitre, portique et poussoir latéral.
  box(scene, [2.7, 0.36, 2.15], [0, 0.89, 2.7], shell, 0.08)
  box(scene, [1.05, 0.1, 1.25], [WAREHOUSE.dock.x, 0.96, 1.65], metal, 0.04)
  box(scene, [1.95, 0.035, 1.3], [0, 1.09, 2.85], visor)
  for (const x of [-1.2, 1.2]) {
    box(scene, [0.23, 1.48, 0.25], [x, 1.8, 2.83], metal)
    box(scene, [0.035, 1.25, 0.035], [x, 1.84, 2.98], pink)
  }
  box(scene, [2.7, 0.24, 0.6], [0, 2.55, 2.83], dark, 0.06)
  box(scene, [1.9, 0.04, 0.035], [0, 2.53, 3.15], cyan)
  const laser = box(scene, [0.83, 0.025, 0.025], [-0.65, 1.16, 2.55], cyan)
  const beamMaterial = new THREE.MeshBasicMaterial({ color: 0x5affdc, transparent: true, opacity: 0.12, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending })
  const beam = new THREE.Mesh(new THREE.PlaneGeometry(0.85, 1.28), beamMaterial)
  beam.position.set(-0.65, 1.81, 2.55); scene.add(beam)
  const pusher = box(scene, [0.08, 0.22, 0.95], [0.15, 1.2, WAREHOUSE.beltZ], metal)

  function paperPile(accent: THREE.Material = ink) {
    const group = new THREE.Group(), sheets: THREE.Mesh[] = []
    for (let index = 0; index < 11; index++) {
      const sheet = box(group, [0.72, 0.022, 0.94], [Math.sin(index * 4.2) * 0.025, 0.014 + index * 0.029, Math.cos(index * 2.3) * 0.02], index % 2 ? paper : paperEdge, 0)
      sheet.rotation.y = Math.sin(index * 3.1) * 0.035; sheets.push(sheet)
    }
    const print = new THREE.Group()
    for (let index = 0; index < 3; index++) box(print, [0.42 - index * 0.06, 0.003, 0.014], [-0.07, 0, -0.22 + index * 0.08], accent, 0)
    group.add(print); scene.add(group)
    return { group, sheets, print }
  }
  type PaperPile = ReturnType<typeof paperPile>
  function sheetCount(pile: PaperPile, count: number) {
    pile.group.visible = count > 0
    pile.sheets.forEach((sheet, index) => { sheet.visible = index < count })
    pile.print.position.y = count * 0.029 + 0.001
  }
  const floorPiles = cycle.piles.map(() => paperPile())
  const carriedPile = paperPile(), inputPile = paperPile(), scannedPile = paperPile(cyan)
  const beltPiles = Array.from({ length: 3 }, () => paperPile(cyan))
  const activeSheet = paperPile(cyan); sheetCount(activeSheet, 1)

  // Petit robot mobile : les jambes marchent, le torse se penche et les bras portent le tas.
  const robot = new THREE.Group(); robot.scale.setScalar(0.7); scene.add(robot)
  const body = new THREE.Group(); robot.add(body)
  box(body, [1.06, 1.02, 0.78], [0, 1.36, 0], shell, 0.18)
  box(body, [0.78, 0.6, 0.08], [0, 1.4, 0.43], metal, 0.09)
  const core = sphere(body, 0.19, [0, 1.45, 0.5], cyan); core.scale.z = 0.35
  box(body, [0.45, 0.035, 0.03], [0, 1.07, 0.48], pink)
  box(body, [0.65, 0.28, 0.5], [0, 0.76, 0], dark, 0.1)
  const legs: THREE.Group[] = []
  for (const x of [-0.3, 0.3]) {
    const leg = new THREE.Group(); leg.position.set(x, 0.7, 0); robot.add(leg)
    box(leg, [0.25, 0.33, 0.28], [0, -0.23, 0], metal, 0.06)
    box(leg, [0.36, 0.22, 0.55], [0, -0.45, 0.12], shell, 0.08)
    box(leg, [0.24, 0.035, 0.03], [0, -0.46, 0.41], cyan); legs.push(leg)
  }
  box(body, [0.28, 0.22, 0.26], [0, 2.01, 0], metal)
  const head = new THREE.Group(); head.position.set(0, 2.42, 0.02); body.add(head)
  box(head, [1.33, 0.94, 1.0], [0, 0, 0], shell, 0.2)
  box(head, [1.13, 0.63, 0.13], [0, -0.02, 0.52], visor, 0.15)
  const eyes: THREE.Mesh[] = []
  for (const x of [-0.26, 0.26]) {
    eyes.push(box(head, [0.15, 0.22, 0.04], [x, 0.02, 0.6], cyan, 0.06))
    sphere(head, 0.19, [x < 0 ? -0.73 : 0.73, -0.03, 0], metal)
    sphere(head, 0.12, [x < 0 ? -0.78 : 0.78, -0.03, 0], x < 0 ? pink : cyan)
  }
  box(head, [0.21, 0.025, 0.025], [0, -0.2, 0.61], cyan)
  box(head, [0.045, 0.3, 0.045], [0.38, 0.6, -0.1], metal)
  sphere(head, 0.08, [0.38, 0.8, -0.1], amber)
  const arms: THREE.Group[] = []
  for (const direction of [-1, 1]) {
    const arm = new THREE.Group(); arm.position.set(direction * 0.65, 1.65, 0); body.add(arm)
    sphere(arm, 0.17, [0, 0, 0], metal)
    box(arm, [0.26, 0.5, 0.28], [direction * 0.09, -0.3, 0.06], shell, 0.09)
    sphere(arm, 0.13, [direction * 0.09, -0.55, 0.08], dark)
    box(arm, [0.24, 0.23, 0.5], [direction * 0.09, -0.55, 0.32], shell, 0.08)
    box(arm, [0.25, 0.16, 0.22], [direction * 0.09, -0.55, 0.67], metal, 0.04); arms.push(arm)
  }
  // Ombre de contact du robot, sans lumière solidaire d'un ancien emplacement.
  const contact = new THREE.Mesh(new THREE.CircleGeometry(0.48, 24), new THREE.MeshBasicMaterial({ color: 0x020713, transparent: true, opacity: 0.35, depthWrite: false }))
  contact.rotation.x = -Math.PI / 2; contact.position.y = -0.01; scene.add(contact)

  let disposed = false, paused = false, contextUnavailable = false, frameId = 0, elapsed = 0, lastFrame = 0, displayYaw = 0
  const pointer = { x: 0, y: 0 }
  const heldPosition = new THREE.Vector3()
  function render(time: number) {
    const current = cycle.robot, scanner = cycle.scanner
    floorPiles.forEach((pile, index) => {
      const source = cycle.piles[index]!
      sheetCount(pile, source.available ? source.sheets : 0)
      pile.group.position.set(source.x, 0, source.z)
      pile.group.rotation.y = Math.sin(source.x * 4 + source.z) * 0.2
    })
    robot.position.set(current.x, 0.01, current.z)
    const turn = Math.atan2(Math.sin(current.yaw - displayYaw), Math.cos(current.yaw - displayYaw))
    displayYaw += turn * 0.2; robot.rotation.y = displayYaw
    const walk = current.moving ? Math.sin(time * 11) : 0
    const picking = current.action === 'picking' ? Math.sin(current.progress * Math.PI) : 0
    const dropping = current.action === 'dropping' ? Math.sin(current.progress * Math.PI) : 0
    body.position.y = current.moving ? Math.abs(walk) * 0.045 : Math.sin(time * 1.8) * 0.012
    body.rotation.x = picking * 0.42 + dropping * 0.12
    legs.forEach((leg, index) => { leg.rotation.x = (index ? 1 : -1) * walk * 0.4 })
    head.rotation.y = current.moving ? 0 : Math.sin(time * 0.6) * 0.12
    head.rotation.x = picking * 0.2
    eyes.forEach(eye => { eye.scale.y = time % 4.8 > 4.65 ? 0.18 : 1 })
    arms.forEach((arm, index) => {
      arm.rotation.x = current.carried || current.action === 'picking' ? -0.16 - picking * 0.45 : (index ? 1 : -1) * walk * 0.22
      arm.rotation.z = (index ? 1 : -1) * (current.carried ? 0.14 : 0.06)
    })
    core.scale.x = core.scale.y = 1 + Math.sin(time * 2) * 0.04
    contact.position.x = current.x; contact.position.z = current.z
    robot.updateMatrixWorld(true)
    heldPosition.set(0, 1.06, 0.93).applyMatrix4(body.matrixWorld)
    sheetCount(carriedPile, current.carried)
    carriedPile.group.position.copy(heldPosition)
    carriedPile.group.rotation.y = displayYaw
    if (current.action === 'picking') {
      const source = cycle.piles[current.targetPile]!
      // Le tas quitte le sol au milieu de la prise, puis rejoint réellement les mains.
      const lift = smooth(Math.max(0, (current.progress - 0.4) / 0.6))
      if (current.progress >= 0.4) {
        sheetCount(floorPiles[current.targetPile]!, 0)
        sheetCount(carriedPile, source.sheets)
        carriedPile.group.position.set(lerp(source.x, heldPosition.x, lift), lerp(0, heldPosition.y, lift), lerp(source.z, heldPosition.z, lift))
        carriedPile.group.rotation.y = lerp(0, displayYaw, lift)
      }
    } else if (current.action === 'dropping') {
      const progress = smooth(current.progress)
      carriedPile.group.position.set(lerp(heldPosition.x, WAREHOUSE.dock.x, progress), lerp(heldPosition.y, 1.02, progress) + Math.sin(progress * Math.PI) * 0.12, lerp(heldPosition.z, 1.65, progress))
      carriedPile.group.rotation.y = displayYaw * (1 - progress)
    }
    const scanning = scanner.action === 'scanning', progress = scanner.sheetProgress
    sheetCount(inputPile, scanning ? Math.max(0, scanner.total - scanner.scanned - 1) : 0)
    inputPile.group.position.set(WAREHOUSE.dock.x, 1.02, 1.65)
    sheetCount(scannedPile, scanner.scanned)
    scannedPile.group.position.set(0.6, 1.08, WAREHOUSE.beltZ)
    if (scanner.action === 'ejecting') {
      const release = smooth(scanner.ejectProgress)
      scannedPile.group.position.set(lerp(0.6, WAREHOUSE.beltStart, release), lerp(1.08, 0.84, release), WAREHOUSE.beltZ)
      pusher.position.x = lerp(0.15, 1.35, release)
    } else pusher.position.x = 0.15
    sheetCount(activeSheet, scanning ? 1 : 0)
    if (scanning) {
      const top = 1.02 + (scanner.total - scanner.scanned - 1) * 0.029
      if (progress < 0.3) {
        const move = smooth(progress / 0.3)
        activeSheet.group.position.set(lerp(WAREHOUSE.dock.x, -0.65, move), lerp(top, 1.12, move) + Math.sin(move * Math.PI) * 0.08, lerp(1.65, 2.78, move))
      } else if (progress < 0.75) activeSheet.group.position.set(-0.65, 1.12, 2.78)
      else {
        const move = smooth((progress - 0.75) / 0.25)
        activeSheet.group.position.set(lerp(-0.65, 0.6, move), lerp(1.12, 1.08 + scanner.scanned * 0.029, move) + Math.sin(move * Math.PI) * 0.08, lerp(2.78, WAREHOUSE.beltZ, move))
      }
    }
    laser.visible = beam.visible = scanning && progress >= 0.3 && progress < 0.75
    laser.position.z = beam.position.z = 2.3 + Math.max(0, Math.min(1, (progress - 0.3) / 0.45)) * 0.94
    beamMaterial.opacity = 0.1 + Math.sin(time * 5) * 0.025
    beltPiles.forEach((pile, index) => {
      const output = cycle.outputs[index]
      sheetCount(pile, output?.sheets || 0)
      if (output) pile.group.position.set(output.x, 0.84, WAREHOUSE.beltZ)
    })
    // L'axe des rouleaux est Z : cette rotation pousse les feuilles vers +X.
    rollers.forEach(roller => { roller.rotation.set(Math.PI / 2, time * 2.2, 0) })
    camera.position.set(monitorFocused ? 0 : 1.7 + pointer.x * 0.45, monitorFocused ? 3.13 : 8.7 + pointer.y * 0.25, 17)
    camera.lookAt(monitorFocused ? screen.position : lookAt)
    camera.updateMatrixWorld(true)
    const screenTop = new THREE.Vector3(0, 4.59, -4.58).project(camera)
    const screenBottom = new THREE.Vector3(0, 1.67, -4.58).project(camera)
    const projectedHeight = Math.abs(screenTop.y - screenBottom.y) * viewHeight / 2
    monitorScale = Math.max(1.5, Math.min(7.2, 576 / Math.max(1, projectedHeight)))
    if (Math.abs(monitorScale - drawnScale) > 0.025) drawMonitor()
    renderer.render(scene, camera)
  }
  function frame(now: number) {
    if (disposed || paused) return
    frameId = requestAnimationFrame(frame)
    if (lastFrame && now - lastFrame < 1000 / 30) return
    const dt = lastFrame ? Math.min((now - lastFrame) / 1000, 0.1) : 0
    elapsed += dt; lastFrame = now; cycle.step(dt); render(elapsed)
  }
  function setPaused(value: boolean) {
    paused = value || contextUnavailable; cancelAnimationFrame(frameId); lastFrame = 0
    if (!paused && !disposed) frameId = requestAnimationFrame(frame)
    else if (!disposed) render(elapsed)
  }
  function refreshMonitor() { drawMonitor(); if (paused && !disposed) renderer.render(scene, camera) }
  function setPhase(value: string) { phase = value; refreshMonitor() }
  function setLogs(value: ProcessingLog[]) { logLines = value.slice(-30); refreshMonitor() }
  function setConnection(value: ProcessingLogConnection) { logConnection = value; refreshMonitor() }
  function setMonitorFocused(value: boolean) { monitorFocused = value; resize() }
  function resize() {
    const { width, height } = host.getBoundingClientRect()
    if (!width || !height || disposed) return
    viewHeight = height
    const aspect = width / height
    const vertical = monitorFocused ? Math.max(3.55, 10 / aspect) : Math.max(10.6, 17.5 / aspect)
    // Dans la vue de lecture, la coupe passe derrière les machines : aucune ne masque le journal.
    camera.near = monitorFocused ? 21.15 : 0.1
    camera.left = -vertical * aspect / 2; camera.right = vertical * aspect / 2
    camera.top = vertical / 2; camera.bottom = -vertical / 2
    camera.updateProjectionMatrix(); renderer.setSize(width, height); render(elapsed)
  }
  function move(event: PointerEvent) {
    const bounds = host.getBoundingClientRect()
    pointer.x = (event.clientX - bounds.left) / bounds.width - 0.5
    pointer.y = (event.clientY - bounds.top) / bounds.height - 0.5
  }
  function resetPointer() { pointer.x = 0; pointer.y = 0 }
  const raycaster = new THREE.Raycaster()
  function clickMonitor(event: MouseEvent) {
    const bounds = host.getBoundingClientRect()
    const point = new THREE.Vector2((event.clientX - bounds.left) / bounds.width * 2 - 1, 1 - (event.clientY - bounds.top) / bounds.height * 2)
    raycaster.setFromCamera(point, camera)
    if (raycaster.intersectObject(screen).length) onMonitorClick?.()
  }
  function contextLost(event: Event) { event.preventDefault(); contextUnavailable = true; setPaused(true); onContextLost() }
  const observer = new ResizeObserver(resize); observer.observe(host)
  host.addEventListener('pointermove', move); host.addEventListener('pointerleave', resetPointer)
  host.addEventListener('click', clickMonitor)
  renderer.domElement.addEventListener('webglcontextlost', contextLost)
  drawMonitor(); resize(); frameId = requestAnimationFrame(frame)
  return { setPaused, setPhase, setLogs, setConnection, setMonitorFocused, dispose() {
    disposed = true; cancelAnimationFrame(frameId); observer.disconnect()
    host.removeEventListener('pointermove', move); host.removeEventListener('pointerleave', resetPointer)
    host.removeEventListener('click', clickMonitor)
    renderer.domElement.removeEventListener('webglcontextlost', contextLost)
    const geometries = new Set<THREE.BufferGeometry>(), materials = new Set<THREE.Material>()
    scene.traverse(object => {
      if ('geometry' in object) geometries.add(object.geometry as THREE.BufferGeometry)
      if ('material' in object) {
        const value = object.material as THREE.Material | THREE.Material[]
        ;(Array.isArray(value) ? value : [value]).forEach(material => materials.add(material))
      }
    })
    geometries.forEach(geometry => geometry.dispose()); materials.forEach(material => material.dispose())
    textures.forEach(texture => texture.dispose()); key.shadow.dispose()
    renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove()
  } }
}
