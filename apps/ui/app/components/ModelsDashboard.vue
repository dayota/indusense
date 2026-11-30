<script setup lang="ts">
import type {TableColumn} from '@nuxt/ui'
import type {Model} from '~/types/workflow'
import {MODEL_VERSION_STATUSES} from '~/types/workflow'
import {formatDashboardDate} from '~/utils/dashboard-format'
const emit=defineEmits<{createModel:[]}>()
const {data:models,error,refresh}=await useModelCatalog()
const search=ref(''),status=ref('all'),page=ref(1)
const versions=computed(()=>models.value.flatMap(model=>model.versions))
const distribution=computed(()=>MODEL_VERSION_STATUSES.map(value=>({value,count:versions.value.filter(version=>version.status===value).length})))
const filtered=computed(()=>models.value.filter(model=>`${model.name} ${model.description}`.toLocaleLowerCase('fr').includes(search.value.toLocaleLowerCase('fr')) && (status.value==='all' || model.versions.some(version=>version.status===status.value))))
const visible=computed(()=>filtered.value.slice((page.value-1)*15,page.value*15))
watch([search,status,models],()=>{page.value=1})
const columns:TableColumn<Model>[]=[{accessorKey:'name',header:'Modèle'},{accessorKey:'versions',header:'Versions'},{id:'status',header:'Dernière version'},{accessorKey:'created_at',header:'Créé le'},{id:'actions',header:''}]
</script>

<template>
  <div class="space-y-5">
    <div class="flex justify-end"><ModelImportModal /></div>
    <div class="flex flex-wrap items-start justify-between gap-3"><div><h1 class="text-2xl font-semibold">Dashboard des modèles</h1><p class="mt-1 text-sm text-muted">Retrouve les modèles, leurs versions et l’avancement de leur préparation.</p></div><UButton label="Actualiser" icon="i-lucide-refresh-cw" color="neutral" variant="ghost" @click="refresh()" /></div>
    <UAlert v-if="error" color="error" title="Modèles indisponibles" description="Le catalogue des modèles ne peut pas être chargé." />
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <UCard><p class="text-sm text-muted">Modèles</p><p class="mt-2 text-3xl font-semibold">{{ models.length }}</p></UCard>
      <UCard><p class="text-sm text-muted">Versions</p><p class="mt-2 text-3xl font-semibold">{{ versions.length }}</p></UCard>
      <UCard><p class="text-sm text-muted">Versions en préparation</p><p class="mt-2 text-3xl font-semibold">{{ versions.filter(version=>version.status.startsWith('ingestion-')).length }}</p></UCard>
      <UCard><p class="text-sm text-muted">Versions championnes</p><p class="mt-2 text-3xl font-semibold">{{ versions.filter(version=>version.status==='champion').length }}</p></UCard>
    </div>
    <UCard><template #header><h2 class="font-semibold">Répartition des versions par statut</h2></template><div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-6"><div v-for="item in distribution" :key="item.value" class="space-y-2"><div class="flex items-center justify-between gap-2"><ModelVersionStatusBadge :status="item.value" /><span class="text-sm font-semibold">{{ item.count }}</span></div><div class="h-1.5 rounded bg-elevated"><div class="h-full rounded bg-primary" :style="{width:`${100*item.count/Math.max(1,versions.length)}%`}" /></div></div></div></UCard>
    <UCard><template #header><h2 class="font-semibold">Tous les modèles</h2></template>
      <div class="mb-4 flex flex-wrap gap-3"><UInput v-model="search" aria-label="Rechercher un modèle" placeholder="Rechercher un modèle…" icon="i-lucide-search" class="min-w-48 flex-1" /><USelect v-model="status" aria-label="Filtrer les modèles par statut" :items="[{label:'Tous les statuts',value:'all'},...MODEL_VERSION_STATUSES.map(value=>({label:value,value}))]" class="w-52" /></div>
      <ClientOnly v-if="visible.length"><UTable :data="visible" :columns="columns">
        <template #name-cell="{row}"><NuxtLink :to="`/modeles?modele=${row.original.id}`" class="font-medium text-primary hover:underline">{{ row.original.name }}</NuxtLink><p v-if="row.original.description" class="mt-1 max-w-md truncate text-xs text-muted">{{ row.original.description }}</p></template>
        <template #versions-cell="{row}"><UBadge color="neutral" variant="subtle">{{ row.original.versions.length }}</UBadge></template>
        <template #status-cell="{row}"><div v-if="row.original.versions[0]" class="space-y-1"><NuxtLink :to="`/modeles?modele=${row.original.id}&version=${row.original.versions[0].id}`" class="block text-xs text-primary hover:underline">Version {{ row.original.versions[0].number }}</NuxtLink><ModelVersionStatusBadge :status="row.original.versions[0].status" /></div><span v-else class="text-muted">Aucune version</span></template>
        <template #created_at-cell="{row}">{{ formatDashboardDate(row.original.created_at,true) }}</template>
        <template #actions-cell="{row}"><div class="flex items-center justify-end gap-1"><UButton :to="`/modeles?modele=${row.original.id}`" label="Dashboard" icon="i-lucide-layout-dashboard" color="neutral" variant="ghost" /><ModelManagementActions :model-id="row.original.id" :model-name="row.original.name" compact /></div></template>
      </UTable><template #fallback><USkeleton class="h-36" /></template></ClientOnly>
      <UEmpty v-else icon="i-lucide-boxes" :title="models.length ? 'Aucun modèle correspondant':'Aucun modèle'" :description="models.length ? 'Modifie la recherche ou le filtre de statut.':'Crée un modèle pour démarrer la préparation de ses données.'"><template v-if="!models.length" #actions><UButton label="Créer un modèle" icon="i-lucide-plus" @click="emit('createModel')" /></template></UEmpty>
      <div v-if="filtered.length>15" class="mt-4 flex justify-end"><UPagination v-model:page="page" :total="filtered.length" :items-per-page="15" /></div>
    </UCard>
  </div>
</template>
