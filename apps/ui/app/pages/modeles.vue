<script setup lang="ts">
import type { BreadcrumbItem } from '@nuxt/ui'
import {MODEL_STAGES,isModelStage} from '~/utils/model-navigation'
const workspace = ref<{ openNewModel: () => void; openJournal: () => void; openSection: (section: 'contracts' | 'quarantine') => void } | null>(null)
const route=useRoute(),router=useRouter()
const modelId=computed(()=>typeof route.query.modele==='string' ? route.query.modele:'')
const versionId=computed(()=>typeof route.query.version==='string' ? route.query.version:undefined)
const dashboard=computed(()=>!!modelId.value && !isModelStage(route.query.palier) && route.query.nouveau!=='1' && route.query.nouvelle_version!=='1' && !['#contrats-yaml','#table-tampon'].includes(route.hash))
const modelsDashboard=computed(()=>!modelId.value && route.query.nouveau!=='1' && route.query.nouvelle_version!=='1' && !isModelStage(route.query.palier))
const stagePage=computed(()=>isModelStage(route.query.palier) && route.query.nouveau!=='1' && route.query.nouvelle_version!=='1')
const stageNotice=ref<{title:string;description:string}|null>(null)
const naturalBronzeReport = ref(false)
watch(()=>[route.query.modele,route.query.version,route.query.palier],()=>{stageNotice.value=null})
const title=computed(()=>stagePage.value ? `Préparation des données - ${MODEL_STAGES.find(stage=>stage.value===route.query.palier)?.label}` : modelsDashboard.value ? 'Modèles' : dashboard.value ? versionId.value ? 'Dashboard de version':'Dashboard du modèle' : 'Modèles et datasets')
const breadcrumbs=computed<BreadcrumbItem[]>(()=>modelsDashboard.value ? [{label:'Modèles',icon:'i-lucide-boxes'}] : dashboard.value ? [{label:'Modèles',to:'/modeles',icon:'i-lucide-boxes'},{label:title.value}] : [{label:'Préparation des données',icon:'i-lucide-layers'}])
function newModel(){if(workspace.value)workspace.value.openNewModel();else void router.push('/modeles?nouveau=1')}
useHead({ title:()=>`${title.value} — InduSense` })
</script>

<template>
  <UDashboardPanel id="models" role="main" :ui="{ body: naturalBronzeReport ? 'min-h-0 overflow-y-auto' : 'min-h-0 overflow-hidden' }">
    <template #header>
      <UDashboardNavbar :title="title">
        <template #leading><UDashboardSidebarCollapse /></template>
        <template #right><UTooltip v-if="stagePage && stageNotice" :text="stageNotice.description" :ui="{content:'max-w-sm h-auto',text:'whitespace-normal break-words overflow-visible text-clip'}"><UBadge icon="i-lucide-lock-keyhole" color="info" variant="subtle" tabindex="0">{{ stageNotice.title }}</UBadge></UTooltip><UButton v-else-if="!stagePage" icon="i-lucide-plus" label="Nouveau modèle" @click="newModel" /></template>
      </UDashboardNavbar>
      <UDashboardToolbar v-if="!stagePage">
        <template #left><UBreadcrumb :items="breadcrumbs" /></template>
        <template v-if="!modelsDashboard && !dashboard" #right>
          <UButton color="neutral" variant="outline" icon="i-lucide-history" label="Journal" @click="workspace?.openJournal()" />
          <UButton color="neutral" variant="outline" icon="i-lucide-list-checks" label="Rapports et anomalies" @click="workspace?.openSection('quarantine')" />
        </template>
      </UDashboardToolbar>
    </template>
    <template #body><div v-if="modelsDashboard" class="h-full min-h-0 overflow-y-auto pb-2"><ModelsDashboard @create-model="newModel" /></div><div v-else-if="dashboard" class="h-full min-h-0 overflow-y-auto pb-2"><ModelOverviewDashboard :key="`${modelId}:${versionId ?? 'model'}`" :model-id="modelId" :version-id="versionId" /></div><BronzeWorkspace v-else ref="workspace" :compact="stagePage" @notice="stageNotice=$event" @report-layout="naturalBronzeReport = $event" /></template>
  </UDashboardPanel>
</template>
