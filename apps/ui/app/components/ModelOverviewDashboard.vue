<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import type { DashboardVersion,WorkflowDashboard } from '~/types/dashboard'
import { MODEL_STAGES,stageAccessible,stageForStatus } from '~/utils/model-navigation'
import {formatDashboardDate} from '~/utils/dashboard-format'
const props=defineProps<{modelId:string;versionId?:string}>()
const baseURL=useApiBase()
const endpoint=props.versionId ? `/model-versions/${props.versionId}/dashboard` : `/models/${props.modelId}/dashboard`
const {data,error,pending,refresh}=await useFetch<WorkflowDashboard>(endpoint,{baseURL,key:`dashboard:${props.modelId}:${props.versionId ?? 'model'}`,query:props.versionId ? {model_id:props.modelId}:undefined})
const version=computed(()=>props.versionId ? data.value?.versions[0] : undefined)
const latest=computed(()=>data.value?.versions[0])
const resourceCount=computed(()=>data.value?.resources.length ?? 0)
const lastActivity=computed(()=>data.value?.history[0]?.created_at)
const versionColumns:TableColumn<DashboardVersion>[]=[{accessorKey:'number',header:'Version'},{accessorKey:'status',header:'Statut'},{accessorKey:'file_count',header:'Fichiers'},{accessorKey:'source_rows',header:'Lignes sources profilées'},{accessorKey:'created_at',header:'Créée le'},{id:'actions',header:''}]
function dashboardLink(item:DashboardVersion){return `/modeles?modele=${props.modelId}&version=${item.id}`}
function stageLink(item:DashboardVersion,stage=stageForStatus(item.status)){return `${dashboardLink(item)}&palier=${stage}`}
</script>

<template>
  <div class="space-y-5">
    <UAlert v-if="error" color="error" title="Dashboard indisponible" description="Le modèle ou la version n’est pas accessible, ou les ressources ne peuvent pas être chargées."><template #actions><UButton label="Réessayer" color="neutral" variant="outline" @click="refresh()" /></template></UAlert>
    <template v-if="data">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="space-y-2"><div class="flex flex-wrap items-center gap-3"><h1 class="text-2xl font-semibold">{{ version ? `Version ${version.number} · ${data.model.name}` : data.model.name }}</h1><ModelVersionStatusBadge v-if="version" :status="version.status" /></div><p v-if="data.model.description" class="whitespace-pre-wrap text-sm text-muted">{{ data.model.description }}</p><p class="text-xs text-muted">{{ version ? 'Dashboard de la version':'Dashboard du modèle' }} · Création : {{ formatDashboardDate(version?.created_at ?? data.model.created_at) }}<span v-if="version?.database_name ?? data.model.database_name"> · Base {{ version?.database_name ?? data.model.database_name }}</span></p></div>
        <div class="flex flex-wrap gap-2"><UButton v-if="version" :to="`/modeles?modele=${modelId}`" color="neutral" variant="outline" icon="i-lucide-box" label="Dashboard du modèle" /><UButton v-if="latest" :to="stageLink(latest)" icon="i-lucide-arrow-right" :label="version ? 'Ouvrir le palier actuel':'Préparer la dernière version'" /><UButton label="Actualiser" icon="i-lucide-refresh-cw" color="neutral" variant="ghost" :loading="pending" @click="refresh()" /></div>
      </div>
      <div class="flex justify-end"><ModelManagementActions :model-id="modelId" :model-name="data.model.name" :version="version" @deleted="refresh()" /></div>
      <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <UCard><p class="text-sm text-muted">{{ version ? 'Fichiers sources':'Versions' }}</p><p class="mt-2 text-3xl font-semibold">{{ version ? version.file_count : data.versions.length }}</p><p v-if="!version && latest" class="mt-2 text-xs text-muted">Dernière : v{{ latest.number }} · {{ latest.status }}</p></UCard>
        <UCard><p class="text-sm text-muted">Ressources disponibles</p><p class="mt-2 text-3xl font-semibold">{{ resourceCount }}</p><p class="mt-2 text-xs text-muted">{{ data.resource_counts.contract ?? 0 }} contrats · {{ data.resource_counts.report ?? 0 }} rapports</p></UCard>
        <UCard><p class="text-sm text-muted">{{ version ? 'Lignes sources profilées':'Livrables' }}</p><p class="mt-2 text-3xl font-semibold">{{ (version ? version.source_rows : data.resource_counts.deliverable ?? 0).toLocaleString('fr-FR') }}</p><p v-if="version" class="mt-2 text-xs text-muted">Bronze : {{ version.bronze_state ?? 'non commencé' }} · Silver : {{ version.silver_state ?? 'non commencé' }}</p></UCard>
        <UCard><p class="text-sm text-muted">Dernière activité</p><p class="mt-2 font-semibold">{{ lastActivity ? formatDashboardDate(lastActivity) : 'Aucune' }}</p><p class="mt-2 text-xs text-muted">{{ data.history_total }} événements dans le journal</p></UCard>
      </div>
      <UCard v-if="!version"><template #header><h2 class="font-semibold">Versions du modèle</h2></template>
        <ClientOnly><UTable :data="data.versions" :columns="versionColumns">
          <template #number-cell="{row}"><NuxtLink :to="dashboardLink(row.original)" class="font-medium text-primary hover:underline">Version {{ row.original.number }}</NuxtLink></template>
          <template #status-cell="{row}"><ModelVersionStatusBadge :status="row.original.status" /><p v-if="row.original.read_only" class="mt-1 text-xs text-muted">Consultation seule</p></template>
          <template #source_rows-cell="{row}">{{ row.original.source_rows.toLocaleString('fr-FR') }}</template>
          <template #created_at-cell="{row}">{{ formatDashboardDate(row.original.created_at,true) }}</template>
          <template #actions-cell="{row}"><div class="flex items-center justify-end gap-1"><UButton :to="dashboardLink(row.original)" label="Dashboard" icon="i-lucide-layout-dashboard" color="neutral" variant="ghost" /><ModelManagementActions :model-id="modelId" :model-name="data.model.name" :version="row.original" compact @deleted="refresh()" /></div></template>
        </UTable><template #fallback><USkeleton class="h-28" /></template></ClientOnly>
      </UCard>
      <UCard v-else><template #header><h2 class="font-semibold">Paliers de cette version</h2></template><div class="flex flex-wrap gap-3"><UButton v-for="stage in MODEL_STAGES" :key="stage.value" :to="stageLink(version,stage.value)" :label="stage.label" :icon="stage.icon" :disabled="!stageAccessible(stage.value,version.status)" :color="stageForStatus(version.status)===stage.value ? 'primary':'neutral'" variant="outline" /></div></UCard>
      <div class="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]"><ModelDashboardResources :resources="data.resources" :show-version="!version" /><ModelDashboardJournal :history="data.history" :total="data.history_total" :show-version="!version" /></div>
    </template>
    <USkeleton v-else-if="pending" class="h-72" />
  </div>
</template>
