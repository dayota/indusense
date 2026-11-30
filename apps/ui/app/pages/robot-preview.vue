<script setup lang="ts">
const route = useRoute()
const router = useRouter()
const { data: models, error: catalogError } = await useModelCatalog()
const versions = computed(() => models.value.flatMap(model => model.versions.map(version => ({ label: `${model.name} · Version ${version.number}`, value: version.id }))))
const versionId = computed({
  get: () => typeof route.query.version === 'string' && versions.value.some(version => version.value === route.query.version) ? route.query.version : versions.value[0]?.value,
  set: value => { void router.replace({ query: { ...route.query, version: value } }) },
})
const stage = computed({
  get: () => route.query.palier === 'silver' ? 'silver' : 'bronze',
  set: value => { void router.replace({ query: { ...route.query, palier: value } }) },
})
useHead({ title: 'Aperçu de l’entrepôt — InduSense' })
</script>

<template>
  <UDashboardPanel id="warehouse-preview" role="main">
    <template #header>
      <UDashboardNavbar title="Aperçu de l’entrepôt"><template #leading><UDashboardSidebarCollapse /></template></UDashboardNavbar>
    </template>
    <template #body>
      <p class="text-sm text-muted">Démonstration de l’animation : aucun traitement n’est lancé. Choisissez le journal à afficher sur l’écran mural, puis cliquez sur « Lire l’écran » pour l’agrandir.</p>
      <UAlert v-if="catalogError" color="warning" title="Catalogue indisponible" description="Le journal pourra être connecté une fois l’API accessible." />
      <div class="grid gap-3 sm:grid-cols-[minmax(0,1fr)_180px]">
        <UFormField label="Journal de la version"><USelect v-model="versionId" :items="versions" :disabled="!versions.length" placeholder="Aucune version disponible" class="w-full" /></UFormField>
        <UFormField label="Palier"><USelect v-model="stage" :items="[{ label: 'Bronze', value: 'bronze' }, { label: 'Silver', value: 'silver' }]" class="w-full" /></UFormField>
      </div>
      <BronzeLoadingRobot preview phase="Collecte des tas, numérisation feuille par feuille et évacuation sur le tapis — aperçu visuel." :version-id="versionId" :stage="stage" />
    </template>
  </UDashboardPanel>
</template>
