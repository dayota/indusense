<script setup lang="ts">
const items = [
  { label: 'Accueil', to: '/documentation', exact: true, icon: 'i-lucide-library' },
  { label: 'Workflow vers Gold', to: '/documentation/workflow', icon: 'i-lucide-workflow' },
  { label: 'Méthodes d’analyse', to: '/documentation/methodes', icon: 'i-lucide-scan-search' },
  { label: 'Documents du projet', to: '/documentation/ressources', icon: 'i-lucide-folder-open' },
]
</script>

<template>
  <nav aria-label="Pages de documentation" class="overflow-x-auto border-b border-default">
    <UNavigationMenu :items="items" class="min-w-max" />
  </nav>
</template>
