<script setup lang="ts">
useHead({ title: 'Documentation — InduSense' })
const guides = [
  { title: 'De la source au dataset Gold', description: 'Suivre les étapes d’ingestion, les validations Bronze et Silver, puis la préparation des variables et de la cible Gold.', to: '/documentation/workflow', icon: 'i-lucide-workflow', label: 'Comprendre le workflow' },
  { title: 'Méthodes d’analyse des données', description: 'Définitions, fonctionnement, cas d’usage et limites des méthodes, avec les repères Bronze → Silver et Silver → Gold.', to: '/documentation/methodes', icon: 'i-lucide-scan-search', label: 'Consulter les méthodes' },
  { title: 'Documents et images du projet', description: 'Parcourir les guides Markdown, décisions d’architecture, comptes rendus et illustrations conservés dans le dossier docs.', to: '/documentation/ressources', icon: 'i-lucide-folder-open', label: 'Explorer les documents' },
]
// Le fragment n'est pas transmis au serveur : recharger la bonne page plutôt
// que d'hydrater le HTML de l'accueil avec le composant des méthodes.
definePageMeta({
  middleware: to => {
    if (to.hash) return navigateTo(`/documentation/methodes${to.hash}`, { replace: true, external: true })
  },
})
</script>

<template>
  <DocumentationPage title="Documentation" home>
    <header class="space-y-3">
      <UBadge icon="i-lucide-book-open" variant="subtle">Guides et ressources</UBadge>
      <h1 class="text-3xl font-semibold tracking-tight text-highlighted">La documentation InduSense</h1>
      <p class="max-w-3xl leading-7 text-muted">Comprendre le parcours des données, choisir les méthodes d’analyse et retrouver les documents de référence du projet.</p>
    </header>
    <div class="grid gap-5 xl:grid-cols-3">
      <UCard v-for="guide in guides" :key="guide.to" class="flex flex-col" :ui="{ body: 'flex-1' }">
        <UIcon :name="guide.icon" class="size-7 text-primary" />
        <h2 class="mt-4 text-lg font-semibold">{{ guide.title }}</h2>
        <p class="mt-2 text-sm leading-6 text-muted">{{ guide.description }}</p>
        <template #footer><UButton :to="guide.to" :label="guide.label" trailing-icon="i-lucide-arrow-right" variant="link" class="px-0" /></template>
      </UCard>
    </div>
    <UAlert color="info" icon="i-lucide-info" title="Des guides reliés au parcours actuel" description="Bronze et Silver disposent d’un parcours applicatif. Le guide présente aussi la préparation du dataset Gold, dont l’exécution reste à implémenter dans l’application." />
  </DocumentationPage>
</template>
