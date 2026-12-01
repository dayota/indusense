<script setup lang="ts">
import type { createProcessingScene } from '~/utils/processing-scene'
import type { ProcessingLog, ProcessingLogConnection } from '~/types/processing-log'
const props = withDefaults(defineProps<{ phase?: string; versionId?: string; stage?: 'bronze' | 'silver' | 'gold'; executionId?: string; operation?: 'ingestion' | 'analysis'; preview?: boolean }>(), { phase: 'Préparation du chargement…', stage: 'bronze', preview: false })
const sceneHost = useTemplateRef<HTMLDivElement>('sceneHost')
const sceneReady = ref(false), unavailable = ref(false), userPaused = ref(false), reducedMotion = ref(false)
const monitorFocused = ref(false)
let logEntries: ProcessingLog[] = []
let logConnection: ProcessingLogConnection = 'connecting'
let scene: ReturnType<typeof createProcessingScene> | undefined
let disposed = false, visible = true, observer: IntersectionObserver | undefined, motion: MediaQueryList | undefined
function updatePlayback() { scene?.setPaused(userPaused.value || reducedMotion.value || document.hidden || !visible) }
function updateMotion() { reducedMotion.value = !!motion?.matches; updatePlayback() }
watch(userPaused, updatePlayback)
watch(() => props.phase, phase => scene?.setPhase(phase))
function updateLogs(entries: ProcessingLog[]) { logEntries = entries; scene?.setLogs(entries) }
function updateConnection(value: ProcessingLogConnection) { logConnection = value; scene?.setConnection(value) }
function toggleMonitor() { monitorFocused.value = !monitorFocused.value; scene?.setMonitorFocused(monitorFocused.value) }
onMounted(async () => {
  motion = window.matchMedia('(prefers-reduced-motion: reduce)'); reducedMotion.value = motion.matches
  motion.addEventListener('change', updateMotion); document.addEventListener('visibilitychange', updatePlayback)
  try {
    const { createProcessingScene } = await import('~/utils/processing-scene')
    if (disposed || !sceneHost.value) return
    scene = createProcessingScene(sceneHost.value, () => { unavailable.value = true; sceneReady.value = false }, toggleMonitor)
    scene.setPhase(props.phase); scene.setLogs(logEntries); scene.setConnection(logConnection); sceneReady.value = true; updatePlayback()
    observer = new IntersectionObserver(entries => { visible = entries.some(entry => entry.isIntersecting); updatePlayback() }); observer.observe(sceneHost.value)
  } catch { unavailable.value = true }
})
onBeforeUnmount(() => {
  disposed = true; observer?.disconnect(); scene?.dispose(); motion?.removeEventListener('change', updateMotion)
  document.removeEventListener('visibilitychange', updatePlayback)
})
</script>

<template>
  <section class="processing-station" aria-label="Suivi du traitement des données">
    <header class="station-header">
      <div class="station-identity"><span class="station-mark" aria-hidden="true"><UIcon name="i-lucide-bot" /></span><div><p class="station-eyebrow">INDUSENSE / DATA LAB</p><h3>Les données prennent vie<span>.</span></h3></div></div>
      <span class="station-badge"><span />{{ preview ? 'APERÇU DE L’ANIMATION' : 'TRAITEMENT EN COURS' }}</span>
    </header>
    <div class="station-content">
      <div class="scene-panel">
        <div class="scene-coordinate" aria-hidden="true"><span>ENTREPÔT / {{ stage.toUpperCase() }}</span><span>COLLECTE · SCAN · ARCHIVE</span></div>
        <div ref="sceneHost" class="scene-viewport" aria-hidden="true" />
        <div v-if="!sceneReady" class="scene-fallback" aria-hidden="true"><div class="fallback-orbit"><UIcon name="i-lucide-bot" class="fallback-bot" /><span /></div><p>{{ unavailable ? 'Station de traitement active' : 'Initialisation de la station…' }}</p></div>
        <div class="scene-caption">
          <span class="scene-caption-label">SOURCE <span>→</span> SCAN <span>→</span> DONNÉES</span>
          <div class="scene-controls">
            <button v-if="sceneReady" type="button" :aria-pressed="monitorFocused" :aria-label="monitorFocused ? 'Revenir à la vue de l’entrepôt' : 'Agrandir l’écran du journal API'" @click="toggleMonitor"><UIcon :name="monitorFocused ? 'i-lucide-warehouse' : 'i-lucide-scan-eye'" />{{ monitorFocused ? 'Voir l’entrepôt' : 'Lire l’écran' }}</button>
            <button v-if="sceneReady && !reducedMotion" type="button" :aria-label="userPaused ? 'Reprendre l’animation 3D' : 'Mettre l’animation 3D en pause'" :aria-pressed="userPaused" @click="userPaused = !userPaused"><UIcon :name="userPaused ? 'i-lucide-play' : 'i-lucide-pause'" />{{ userPaused ? 'Reprendre' : 'Pause' }}</button>
            <span v-else-if="reducedMotion" class="motion-label">Animation réduite</span>
          </div>
        </div>
      </div>
      <details class="journal-history">
        <summary><UIcon name="i-lucide-terminal" />Historique complet du journal</summary>
        <ProcessingLogConsole :version-id="versionId" :stage="stage" :execution-id="executionId" :operation="operation" @entries="updateLogs" @connection="updateConnection" />
      </details>
    </div>
    <footer class="station-footer"><span class="phase-icon" aria-hidden="true"><UIcon name="i-lucide-workflow" /></span><p role="status" aria-live="polite" :aria-busy="!preview">{{ phase }}</p><span class="phase-bars" aria-hidden="true"><i /><i /><i /><i /></span></footer>
  </section>
</template>

<style scoped>
.processing-station{container-type:inline-size;position:relative;min-width:0;overflow:hidden;border:1px solid #2e425b;border-radius:18px;background:radial-gradient(ellipse at 13% 40%,#113b413d,transparent 55%),radial-gradient(ellipse at 74% 30%,#78399b20,transparent 60%),#080f1f;color:#e3efff;box-shadow:0 16px 55px #02071322,inset 0 1px #ffffff08;text-align:left}.station-header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px;padding:23px 25px 17px}.station-identity{display:flex;align-items:center;gap:12px}.station-mark{display:grid;width:42px;height:42px;place-items:center;border:1px solid #56ebdf40;border-radius:12px;background:#3fffe20a;color:#82fff0;font-size:22px}.station-eyebrow{margin:0 0 5px;color:#6e9aaf;font:9px ui-monospace,monospace;letter-spacing:.2em}.station-identity h3{margin:0;font-size:17px;font-weight:600;letter-spacing:-.03em}.station-identity h3>span{color:#62ffe3}.station-badge{display:flex;align-items:center;gap:7px;border:1px solid #70e8d22b;border-radius:20px;padding:6px 9px;color:#8fd8cc;font:8px ui-monospace,monospace;letter-spacing:.08em}.station-badge>span{height:5px;width:5px;border-radius:50%;background:#72efd0;box-shadow:0 0 10px #72efd080}.station-content{display:grid;min-width:0;gap:16px;padding:0 16px 16px}.scene-panel{position:relative;min-width:0;overflow:hidden;border:1px solid #29394b;border-radius:14px;background:radial-gradient(ellipse at 40% 100%,#164d5340,transparent 60%),linear-gradient(150deg,#13182a30,#0a1225);isolation:isolate}.scene-viewport{height:335px;width:100%}.scene-viewport :deep(canvas){display:block;max-width:100%}.scene-coordinate{position:absolute;z-index:1;top:15px;right:15px;left:15px;display:flex;justify-content:space-between;gap:8px;color:#6c829c;font:8px ui-monospace,monospace;letter-spacing:.1em;pointer-events:none}.scene-caption{position:relative;display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:42px;padding:0 16px 12px}.scene-caption-label{color:#82b0b8;font:8px ui-monospace,monospace;letter-spacing:.16em}.scene-caption-label>span{padding:0 5px;color:#ce8ee8}.scene-caption button{display:flex;align-items:center;gap:6px;border:1px solid #385062;border-radius:6px;padding:4px 7px;color:#9bb2c8;font-size:10px;cursor:pointer}.scene-caption button:hover{color:#6affdf;border-color:#6affdf}.scene-caption button:focus-visible{outline:2px solid #6affdf;outline-offset:3px}.motion-label{color:#8295ad;font-size:9px}.station-footer{display:flex;align-items:center;gap:12px;padding:17px 23px;border-top:1px solid #2a3e5155;background:#10233355}.station-footer p{flex:1;min-width:0;margin:0;color:#c9dfea;font-size:12px;line-height:1.6;overflow-wrap:anywhere}.phase-icon{display:grid;place-items:center;width:28px;height:28px;flex-shrink:0;border:1px solid #3ef7d833;border-radius:8px;color:#68e5d1}.phase-bars{display:flex;align-items:center;gap:3px;height:18px}.phase-bars i{width:3px;height:10px;border-radius:3px;background:#61e4d3;animation:phase-wave 1.2s ease-in-out infinite}.phase-bars i:nth-child(2){animation-delay:.15s}.phase-bars i:nth-child(3){animation-delay:.3s}.phase-bars i:nth-child(4){animation-delay:.45s}.scene-fallback{position:absolute;inset:35px 0 50px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:28px;color:#88b2c5;font:10px ui-monospace,monospace}.fallback-orbit{position:relative;display:grid;width:130px;height:130px;place-items:center;border:1px solid #43edd155;border-radius:50%;background:radial-gradient(circle,#28788430,transparent 65%);box-shadow:0 0 50px #42e9dc0d}.fallback-bot{width:50px;height:50px;color:#80fff0}@container(min-width:900px){.station-content{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}}@container(max-width:420px){.station-header{padding:18px 14px}.station-identity h3{font-size:15px}.station-badge{display:none}.scene-viewport{height:280px}.station-content{padding:0 10px 10px;gap:10px}.station-footer{padding:14px}.scene-coordinate{font-size:7px}.scene-caption{padding-right:10px;padding-left:10px}.scene-caption-label{font-size:7px;letter-spacing:.06em}}@keyframes phase-wave{0%,100%{transform:scaleY(.5)}50%{transform:scaleY(1.4)}}@media(prefers-reduced-motion:reduce){.phase-bars i{animation:none}}
/* La pièce occupe toute la largeur pour garder l'écran mural et les allées lisibles. */
.scene-controls { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
.scene-controls > button:first-child { color: #a1ffea; border-color: #4fd4ba66; }
.journal-history { color: #bdd3e3; }
.journal-history > summary { display: flex; align-items: center; gap: 8px; padding: 10px 2px; font-size: 12px; cursor: pointer; }
.journal-history > summary::after { content: '+'; margin-left: auto; color: #78e8d0; }
.journal-history[open] > summary::after { content: '−'; }
.journal-history > summary:focus-visible { outline: 2px solid #6ae5df; outline-offset: 3px; border-radius: 5px; }
.station-content { display: block; }
.station-content > :last-child { margin-top: 16px; }
.scene-viewport { height: clamp(330px, 48cqw, 570px); }
@container (max-width: 420px) {
  .scene-viewport { height: 330px; }
  .scene-coordinate { font-size: 6px; letter-spacing: 0; }
}
</style>
