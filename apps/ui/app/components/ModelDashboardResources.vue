<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import type { DashboardResource,ResourceKind } from '~/types/dashboard'
import {formatDashboardDate} from '~/utils/dashboard-format'
const props=defineProps<{resources:DashboardResource[];showVersion:boolean}>()
const publicApi=useRuntimeConfig().public.apiBase
const search=ref(''),kind=ref('all'),stage=ref('all'),page=ref(1)
const selectedPreview=ref<DashboardResource|null>(null)
const labels:Record<ResourceKind,string>={report:'Rapports',artifact:'Artifacts',deliverable:'Livrables',contract:'Contrats'}
const icons:Record<ResourceKind,string>={report:'i-lucide-file-chart-column',artifact:'i-lucide-file-code-2',deliverable:'i-lucide-package',contract:'i-lucide-file-check-2'}
const matches=computed(()=>props.resources.filter(item=>(kind.value==='all'||item.kind===kind.value)&&(stage.value==='all'||item.stage===stage.value)&&`${item.filename} ${item.path ?? ''}`.toLocaleLowerCase('fr').includes(search.value.toLocaleLowerCase('fr'))))
const visible=computed(()=>matches.value.slice((page.value-1)*15,page.value*15))
watch([search,kind,stage,()=>props.resources],()=>{page.value=1})
const columns=computed<TableColumn<DashboardResource>[]>(()=>[
  {accessorKey:'filename',header:'Ressource'},
  ...(props.showVersion ? [{accessorKey:'version_number',header:'Version'}] : []),
  {accessorKey:'stage',header:'Palier'},
  {accessorKey:'size_bytes',header:'Taille'},
  {id:'actions',header:''}
])
function size(value:number|null){if(value===null)return 'À la demande';if(value<1024)return `${value} o`;if(value<1024**2)return `${(value/1024).toFixed(1)} Ko`;return `${(value/1024**2).toFixed(1)} Mo`}
</script>

<template>
  <UCard id="dashboard-resources" :ui="{body:'space-y-4'}">
    <template #header><h2 class="font-semibold">Rapports, artifacts, livrables et contrats</h2><p class="mt-1 text-xs text-muted">{{ resources.length }} ressources disponibles dans {{ showVersion ? 'les versions de ce modèle':'cette version' }}.</p></template>
    <div class="flex flex-wrap gap-3">
      <UInput v-model="search" icon="i-lucide-search" placeholder="Rechercher une ressource…" aria-label="Rechercher une ressource" class="min-w-48 flex-1" />
      <USelect v-model="kind" :items="[{label:'Tous les types',value:'all'},...Object.entries(labels).map(([value,label])=>({value,label}))]" aria-label="Type de ressource" class="w-40" />
      <USelect v-model="stage" :items="[{label:'Tous les paliers',value:'all'},...['bronze','silver','gold'].map(value=>({label:value[0]!.toUpperCase()+value.slice(1),value}))]" aria-label="Palier des ressources" class="w-40" />
    </div>
    <ClientOnly v-if="visible.length">
    <UTable :data="visible" :columns="columns">
      <template #filename-cell="{row}"><div class="flex items-start gap-2"><UIcon :name="icons[row.original.kind]" class="mt-0.5 size-4 shrink-0 text-primary" /><div><p class="font-medium text-highlighted">{{ row.original.filename }}</p><p class="max-w-xl break-all text-xs text-muted">{{ row.original.path ?? (row.original.generated ? 'Export à la demande':'Disponible au téléchargement') }}</p><p class="text-xs text-muted">{{ labels[row.original.kind] }}<span v-if="row.original.modified_at"> · {{ formatDashboardDate(row.original.modified_at) }}</span></p></div></div></template>
      <template #version_number-cell="{row}"><UBadge color="neutral" variant="subtle">v{{ row.original.version_number }}</UBadge></template>
      <template #stage-cell="{row}"><UBadge color="neutral" variant="outline">{{ row.original.stage }}</UBadge></template>
      <template #size_bytes-cell="{row}"><span class="whitespace-nowrap text-xs text-muted">{{ size(row.original.size_bytes) }}</span></template>
      <template #actions-cell="{row}"><div class="flex items-center justify-end gap-1"><UButton v-if="row.original.preview_type && row.original.preview_path" icon="i-lucide-eye" :aria-label="`Visualiser ${row.original.filename}`" color="neutral" variant="ghost" @click="selectedPreview=row.original" /><UButton :to="publicApi+row.original.download_path" external icon="i-lucide-download" :aria-label="`Télécharger ${row.original.filename}`" color="neutral" variant="ghost" /></div></template>
    </UTable>
    <template #fallback><USkeleton class="h-40" /></template>
    </ClientOnly>
    <UEmpty v-else icon="i-lucide-folder-open" :title="resources.length ? 'Aucune ressource correspondante':'Aucune ressource disponible'" description="Les fichiers apparaîtront au fil de la préparation des données." />
    <div v-if="matches.length>15" class="flex items-center justify-between gap-3"><span class="text-xs text-muted">{{ matches.length }} ressources</span><UPagination v-model:page="page" :total="matches.length" :items-per-page="15" /></div>
    <ResourcePreviewModal v-model:resource="selectedPreview" />
  </UCard>
</template>
