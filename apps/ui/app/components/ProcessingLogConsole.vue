<script setup lang="ts">
import type { ProcessingLog, ProcessingLogPage, ProcessingLogConnection } from '~/types/processing-log'
const props = withDefaults(defineProps<{ versionId?: string; stage?: 'bronze' | 'silver' | 'gold'; executionId?: string; operation?: 'ingestion' | 'analysis' }>(), { stage: 'bronze' })
const emit = defineEmits<{ entries: [value: ProcessingLog[]]; connection: [value: ProcessingLogConnection] }>()
const baseURL = useApiBase()
const lines = ref<ProcessingLog[]>([])
watch(lines, value => emit('entries', value))
const following = ref(true), expanded = ref(false)
const connection = ref<'connecting' | 'connected' | 'retrying'>('connecting')
watch(() => props.versionId ? connection.value : 'idle', value => emit('connection', value), { immediate: true })
const viewport = useTemplateRef<HTMLDivElement>('viewport')
let cursor = 0, timer: ReturnType<typeof setTimeout> | undefined, controller: AbortController | undefined, generation = 0, stopped = false
const time = (value: string) => new Date(value).toLocaleTimeString('fr-FR', { timeZone: 'Europe/Paris', hour12: false })
async function scrollToEnd() { await nextTick(); if (following.value && viewport.value) viewport.value.scrollTop = viewport.value.scrollHeight }
async function poll(run: number) {
  if (stopped || run !== generation || !props.versionId) return
  controller = new AbortController()
  let delay = 1000
  try {
    const page = await $fetch<ProcessingLogPage>(`/model-versions/${props.versionId}/execution-logs`, { baseURL, timeout: 10000, retry: 0,
      query: { stage: props.stage, execution_id: props.executionId || undefined, operation: props.operation, after: cursor }, signal: controller.signal })
    if (run !== generation || stopped) return
    connection.value = 'connected'
    cursor = page.cursor
    if (page.items.length) {
      const existing = new Set(lines.value.map(line => line.id))
      lines.value = [...lines.value, ...page.items.filter(line => !existing.has(line.id))].slice(-500)
      await scrollToEnd()
    }
    if (page.has_more) delay = 0
  } catch {
    if (run !== generation || stopped) return
    connection.value = 'retrying'; delay = 2500
  }
  if (!stopped && run === generation) timer = setTimeout(() => { void poll(run) }, delay)
}
function start() {
  generation++; clearTimeout(timer); controller?.abort(); cursor = 0; lines.value = []; connection.value = 'connecting'
  void poll(generation)
}
function toggleFollow() { following.value = !following.value; if (following.value) void scrollToEnd() }
function handleScroll() {
  const element = viewport.value
  if (element && element.scrollHeight - element.scrollTop - element.clientHeight > 32) following.value = false
}
watch(() => [props.versionId, props.stage, props.executionId, props.operation], start)
onMounted(start)
onBeforeUnmount(() => { stopped = true; generation++; clearTimeout(timer); controller?.abort() })
</script>

<template>
  <section class="log-console" :class="{ 'log-console--expanded': expanded }" aria-label="Console des événements API">
    <header class="console-header">
      <div class="console-title"><span class="console-dot" :class="`console-dot--${connection}`" /><span>JOURNAL API</span><span class="console-stage">{{ stage.toUpperCase() }}</span></div>
      <div class="console-actions">
        <button type="button" :aria-label="following ? 'Suspendre le défilement des logs' : 'Reprendre le défilement des logs'" :aria-pressed="!following" :title="following ? 'Suspendre le défilement' : 'Reprendre le défilement'" @click="toggleFollow"><UIcon :name="following ? 'i-lucide-pause' : 'i-lucide-play'" /></button>
        <button type="button" :aria-label="expanded ? 'Réduire la console' : 'Agrandir la console'" :aria-expanded="expanded" @click="expanded = !expanded"><UIcon :name="expanded ? 'i-lucide-minimize-2' : 'i-lucide-maximize-2'" /></button>
      </div>
    </header>
    <div ref="viewport" class="console-viewport" role="log" aria-live="off" tabindex="0" aria-label="Événements du traitement, du plus ancien au plus récent" @scroll.passive="handleScroll">
      <p class="console-prompt"><span>indusense</span><span class="prompt-separator"> / </span>{{ operation === 'analysis' ? 'analysis' : 'pipeline' }}<span class="prompt-separator"> &gt; </span>suivi des événements</p>
      <p v-if="!versionId" class="console-empty">Le journal sera connecté au lancement d’un traitement.</p>
      <p v-else-if="!lines.length" class="console-empty">{{ connection === 'retrying' ? 'Connexion interrompue. Nouvelle tentative…' : 'En attente des premiers événements API…' }}</p>
      <div v-for="line in lines" :key="line.id" class="console-line" :class="`console-line--${line.level}`">
        <time :datetime="line.created_at">{{ time(line.created_at) }}</time>
        <span class="line-level">{{ line.level === 'success' ? 'OK' : line.level === 'error' ? 'ERR' : 'INFO' }}</span>
        <span class="line-message">{{ line.message }}</span>
      </div>
      <span class="console-cursor" aria-hidden="true">▌</span>
    </div>
    <footer class="console-footer"><span>{{ !versionId ? 'En attente' : connection === 'connected' ? 'API connectée · actualisation 1 s' : connection === 'retrying' ? 'Reconnexion en cours…' : 'Connexion à l’API…' }}</span><span>{{ following ? 'Suivi actif' : 'Défilement suspendu' }} · {{ lines.length }} lignes{{ lines.length === 500 ? ' (dernières)' : '' }}</span></footer>
  </section>
</template>

<style scoped>
.log-console{display:flex;min-width:0;flex-direction:column;overflow:hidden;border:1px solid #25424e;border-radius:14px;background:linear-gradient(135deg,#091922f5,#060d18fa);box-shadow:inset 0 1px #8fffff0a,0 12px 40px #0003;color:#bdd3e3;font:11px/1.8 ui-monospace,SFMono-Regular,Consolas,monospace;text-align:left}
.console-header,.console-footer{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding:12px 16px;background:#10233155}.console-header{border-bottom:1px solid #24404b}.console-title,.console-actions{display:flex;align-items:center;gap:10px}.console-title{color:#cffcfa;font-size:10px;font-weight:600;letter-spacing:.12em}.console-stage{border:1px solid #3ddaca35;border-radius:4px;padding:1px 6px;color:#74eadd;font-size:9px;letter-spacing:.08em}.console-dot{height:6px;width:6px;border-radius:50%;background:#fbbf66}.console-dot--connected{background:#58efd2;box-shadow:0 0 10px #58efd288}.console-dot--retrying{background:#fbac7e}.console-actions button{display:grid;width:28px;height:28px;place-items:center;border:1px solid #31505e;border-radius:6px;color:#b8d3de;cursor:pointer}.console-actions button:hover{border-color:#6ae5df;color:#6ae5df}.console-actions button:focus-visible{outline:2px solid #6ae5df;outline-offset:3px}.console-viewport{height:288px;overflow:auto;overscroll-behavior:contain;padding:16px;scrollbar-color:#31505e #0b1620;scrollbar-width:thin}.log-console--expanded .console-viewport{height:480px}.console-viewport:focus-visible{outline:2px solid #6ae5df;outline-offset:-3px}.console-prompt{margin-bottom:18px;color:#a9b4d4;overflow-wrap:anywhere}.console-prompt>span:first-child{color:#58efd2}.prompt-separator{color:#596880}.console-empty{color:#8295ad}.console-line{display:grid;grid-template-columns:54px 32px minmax(0,1fr);gap:9px;margin-bottom:10px;align-items:start}.console-line time{color:#617990;font-size:10px}.line-level{color:#7dc5e6;font-size:9px;line-height:2.2}.console-line--success .line-level,.console-line--success .line-message{color:#69e6c0}.console-line--error .line-level,.console-line--error .line-message{color:#ff9ba9}.line-message{overflow-wrap:anywhere}.console-cursor{color:#6ae5df;animation:terminal-blink 1.2s steps(2,start) infinite}.console-footer{border-top:1px solid #203440;color:#8295ad;font-size:9px;line-height:1.6}@keyframes terminal-blink{to{opacity:0}}@media(prefers-reduced-motion:reduce){.console-cursor{animation:none}}
.console-viewport { font-size: 13px; line-height: 1.7; }
.console-line { grid-template-columns: 62px 36px minmax(0, 1fr); }
.console-line time { color: #9aafc2; font-size: 11px; }
.line-level { font-size: 10px; }
</style>
