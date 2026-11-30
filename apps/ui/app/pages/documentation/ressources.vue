<script setup lang="ts">
import { documentFileUrl, documentPageUrl } from '~~/shared/types/documentation'
import type { ProjectDocument } from '~~/shared/types/documentation'
import { renderProjectMarkdown } from '~/utils/project-markdown'

useHead({ title: 'Documents du projet — Documentation — InduSense' })
const route = useRoute()
const search = ref(''), kind = ref('all'), folder = ref('all'), imageFailed = ref(false)
const { data: documents, error: catalogError, status: catalogStatus, refresh } = await useFetch<ProjectDocument[]>('/documentation-files', { default: () => [] })
const requestedPath = computed(() => typeof route.query.fichier === 'string' ? route.query.fichier : '')
const selected = computed(() => documents.value.find(document => document.path === requestedPath.value))
const { data: content, error: contentError, status: contentStatus } = await useAsyncData('project-document-content', () =>
  selected.value?.kind === 'markdown' ? $fetch<string>(documentFileUrl(selected.value.path), { responseType: 'text' }) : Promise.resolve(null),
{ watch: [() => selected.value?.path], default: () => null })
const rendered = computed(() => selected.value?.kind === 'markdown' && content.value
  ? renderProjectMarkdown(content.value, selected.value.path, documents.value) : { html: '', headings: [] })
const folders = computed(() => [{ label: 'Tous les dossiers', value: 'all' }, ...[...new Set(documents.value.map(document => document.folder))].sort().map(value => ({ label: value || 'Racine de docs', value: `folder:${value}` }))])
function normalize(value: string) { return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('fr') }
const filtered = computed(() => {
  const terms = normalize(search.value).trim().split(/\s+/).filter(Boolean)
  return documents.value.filter(document => (kind.value === 'all' || kind.value === document.kind)
    && (folder.value === 'all' || folder.value === `folder:${document.folder}`)
    && terms.every(term => normalize(`${document.title} ${document.path}`).includes(term)))
})
function reset() { search.value = ''; kind.value = 'all'; folder.value = 'all' }
function size(bytes: number) { return bytes < 1024 ? `${bytes} o` : `${(bytes / 1024).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Ko` }
watch(requestedPath, async () => {
  imageFailed.value = false
  if (!import.meta.client || !selected.value) return
  await nextTick()
  document.getElementById('document-viewer')?.scrollIntoView({ block: 'start' })
})
// Les liens Markdown et les changements de document peuvent cibler un titre.
watch([() => rendered.value.html, () => route.hash], async () => {
  if (!import.meta.client || !route.hash) return
  await nextTick()
  try { document.getElementById(decodeURIComponent(route.hash.slice(1)))?.scrollIntoView({ block: 'start' }) } catch { /* Ancre mal encodée. */ }
}, { flush: 'post' })
</script>

<template>
  <DocumentationPage title="Documents du projet">
    <header class="space-y-3">
      <UBadge icon="i-lucide-folder-open" variant="subtle">Bibliothèque du projet</UBadge>
      <h1 class="text-3xl font-semibold tracking-tight text-highlighted">Guides, documents et images</h1>
      <p class="max-w-3xl leading-7 text-muted">Les fichiers Markdown et les images du dossier docs, consultables dans l’application et téléchargeables dans leur format d’origine.</p>
    </header>
    <div class="flex flex-col gap-3 xl:flex-row">
      <UInput v-model="search" icon="i-lucide-search" aria-label="Rechercher un document" placeholder="Rechercher par titre ou chemin…" class="min-w-0 flex-1" />
      <USelect v-model="kind" :items="[{ label: 'Tous les formats', value: 'all' }, { label: 'Markdown', value: 'markdown' }, { label: 'Images', value: 'image' }]" aria-label="Filtrer par format" class="w-full xl:w-40" />
      <USelect v-model="folder" :items="folders" aria-label="Filtrer par dossier" class="w-full xl:w-56" />
      <UButton label="Actualiser" icon="i-lucide-refresh-cw" color="neutral" variant="outline" :loading="catalogStatus === 'pending'" @click="refresh()" />
    </div>
    <UAlert v-if="catalogError" color="error" title="Bibliothèque indisponible" description="Impossible de lire le dossier docs. Vérifiez que le dossier du projet est monté dans le service UI, puis actualisez." />
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        <p role="status">{{ filtered.length }} fichier{{ filtered.length > 1 ? 's' : '' }} sur {{ documents.length }} · {{ documents.filter(document => document.kind === 'markdown').length }} Markdown · {{ documents.filter(document => document.kind === 'image').length }} images</p>
        <UButton v-if="search || kind !== 'all' || folder !== 'all'" label="Réinitialiser les filtres" color="neutral" variant="ghost" size="sm" @click="reset" />
      </div>
      <div class="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
        <nav aria-label="Fichiers de documentation" class="max-h-[28rem] min-w-0 space-y-2 overflow-y-auto rounded-lg border border-default p-3 lg:sticky lg:top-4 lg:max-h-[calc(100dvh-12rem)]">
          <NuxtLink v-for="file in filtered" :key="file.path" :to="documentPageUrl(file.path)" :aria-current="selected?.path === file.path ? 'page' : undefined" class="flex gap-2 rounded-lg p-3 hover:bg-elevated focus-visible:outline-primary" :class="selected?.path === file.path ? 'bg-primary/10 text-primary' : ''">
            <UIcon :name="file.kind === 'markdown' ? 'i-lucide-file-text' : 'i-lucide-image'" class="mt-1 size-4 shrink-0" />
            <span class="min-w-0"><span class="block break-words text-sm font-medium">{{ file.title }}</span><span class="mt-1 block break-all text-xs text-muted">{{ file.path }}</span></span>
          </NuxtLink>
          <p v-if="!filtered.length" class="p-3 text-sm text-muted">{{ documents.length ? 'Aucun fichier ne correspond aux filtres.' : 'Aucun Markdown ni image dans le dossier docs.' }}</p>
          <p v-if="!filtered.length" class="p-3 text-sm text-muted">{{ documents.length ? 'Aucun fichier ne correspond aux filtres.' : 'Le dossier docs ne contient aucun Markdown ni aucune image consultable.' }}</p>
        </nav>
        <div class="min-w-0 space-y-4">
          <UAlert v-if="requestedPath && !selected" color="warning" title="Document introuvable" description="Ce fichier est absent de la bibliothèque. Choisissez un autre document ou actualisez la liste." />
          <UCard v-if="selected" id="document-viewer" class="min-w-0 scroll-mt-4">
            <template #header>
              <div class="space-y-3">
                <h2 class="break-words text-xl font-semibold">{{ selected.title }}</h2>
                <p class="break-all text-xs text-muted">docs/{{ selected.path }} · {{ size(selected.size) }} · Modifié le {{ new Date(selected.modifiedAt).toLocaleDateString('fr-FR', { timeZone: 'Europe/Paris' }) }}</p>
                <div class="flex flex-wrap gap-2">
                  <UButton :to="`${documentFileUrl(selected.path)}?download=1`" external label="Télécharger l’original" icon="i-lucide-download" color="neutral" variant="outline" size="sm" />
                  <UButton :to="documentFileUrl(selected.path)" external target="_blank" :label="selected.kind === 'markdown' ? 'Voir le Markdown brut' : 'Ouvrir l’image'" icon="i-lucide-arrow-up-right" color="neutral" variant="ghost" size="sm" />
                </div>
              </div>
            </template>
            <template v-if="selected.kind === 'markdown'">
              <p v-if="contentStatus === 'pending'" role="status" class="text-sm text-muted">Chargement du document…</p>
              <UAlert v-else-if="contentError" color="error" title="Lecture impossible" description="Le fichier a peut-être été déplacé ou supprimé. Actualisez la bibliothèque." />
              <template v-else>
                <details v-if="rendered.headings.length > 1" class="mb-6 rounded-lg border border-default p-4">
                  <summary class="cursor-pointer text-sm font-semibold">Sommaire du document</summary>
                  <nav aria-label="Sommaire du document" class="mt-3 max-h-64 space-y-2 overflow-y-auto text-sm">
                    <a v-for="heading in rendered.headings" :key="heading.id" :href="`#${heading.id}`" class="block text-primary hover:underline" :class="heading.level > 2 ? 'pl-4' : ''">{{ heading.title }}</a>
                  </nav>
                </details>
                <p v-if="!content" class="text-sm text-muted">Ce document est vide.</p>
                <article v-else class="project-markdown min-w-0" :aria-label="`Document ${selected.title}`" v-html="rendered.html" />
              </template>
            </template>
            <figure v-else class="space-y-3">
              <UAlert v-if="imageFailed" color="error" title="Image indisponible" description="Actualisez la bibliothèque pour vérifier si le fichier existe toujours." />
              <img v-else :key="selected.path" :src="documentFileUrl(selected.path)" :alt="selected.title" class="mx-auto h-auto max-w-full rounded-lg bg-white" @error="imageFailed = true">
              <figcaption class="break-all text-center text-xs text-muted">{{ selected.path }}</figcaption>
            </figure>
          </UCard>
          <UEmpty v-else icon="i-lucide-book-open" title="Choisissez un document" description="Sélectionnez un guide Markdown ou une image dans la liste pour l’ouvrir ici." />
          <p class="text-xs leading-5 text-muted">Les documents sont affichés tels qu’ils sont conservés dans le projet. Certains décrivent des étapes historiques ou prévues : le guide du workflow précise le périmètre applicatif actuel. Les liens vers des fichiers absents ou extérieurs à docs restent sous forme de texte ; les blocs Mermaid et les formules sont affichés dans leur notation d’origine.</p>
        </div>
      </div>
    </template>
  </DocumentationPage>
</template>

<style scoped>
.project-markdown { overflow-wrap: anywhere; font-size: 0.875rem; line-height: 1.8; }
.project-markdown :deep(h1), .project-markdown :deep(h2), .project-markdown :deep(h3), .project-markdown :deep(h4), .project-markdown :deep(h5), .project-markdown :deep(h6) { margin: 1.75rem 0 0.75rem; font-weight: 600; line-height: 1.4; scroll-margin-top: 1rem; }
.project-markdown :deep(h1) { font-size: 1.6rem; }
.project-markdown :deep(h2) { font-size: 1.3rem; }
.project-markdown :deep(h3) { font-size: 1.1rem; }
.project-markdown :deep(> :first-child) { margin-top: 0; }
.project-markdown :deep(p), .project-markdown :deep(ul), .project-markdown :deep(ol) { margin: 0.8rem 0; }
.project-markdown :deep(ul) { list-style: disc; padding-left: 1.5rem; }
.project-markdown :deep(ol) { list-style: decimal; padding-left: 1.5rem; }
.project-markdown :deep(.markdown-table) { max-width: 100%; overflow-x: auto; margin: 1rem 0; }
.project-markdown :deep(table) { width: 100%; border-collapse: collapse; }
.project-markdown :deep(th), .project-markdown :deep(td) { border: 1px solid var(--ui-border); padding: 0.5rem 0.75rem; text-align: left; }
.project-markdown :deep(th) { background: var(--ui-bg-elevated); font-weight: 600; }
.project-markdown :deep(code) { background: var(--ui-bg-elevated); padding: 0.1rem 0.25rem; border-radius: 0.25rem; font-size: 0.85em; }
.project-markdown :deep(pre) { max-width: 100%; overflow-x: auto; background: var(--ui-bg-elevated); padding: 1rem; border-radius: 0.5rem; }
.project-markdown :deep(pre code) { padding: 0; overflow-wrap: normal; }
.project-markdown :deep(a) { color: var(--ui-primary); text-decoration: underline; text-underline-offset: 3px; }
.project-markdown :deep(.unavailable-document-link) { text-decoration: underline dotted; color: var(--ui-text-muted); }
.project-markdown :deep(blockquote) { border-left: 3px solid var(--ui-border); padding-left: 1rem; color: var(--ui-text-muted); }
.project-markdown :deep(hr) { margin: 1.75rem 0; border-color: var(--ui-border); }
.project-markdown :deep(img) { max-width: 100%; height: auto; border-radius: 0.5rem; }
</style>
