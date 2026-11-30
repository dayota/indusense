<script setup lang="ts">
import type { TreeItem } from '@nuxt/ui'
import { MODEL_STAGES,findModelVersion,isModelStage,stageAccessible,stageForStatus } from '~/utils/model-navigation'
import type { ModelStage } from '~/utils/model-navigation'

defineProps<{searchable?:boolean}>()
const emit=defineEmits<{navigate:[]}>()
const route=useRoute(),router=useRouter()
const {data:models,error,refresh}=await useModelCatalog()
const search=ref('')
const filteredModels=computed(()=>models.value.filter(model=>`${model.name} ${model.description}`.toLocaleLowerCase('fr').includes(search.value.trim().toLocaleLowerCase('fr'))))
interface Node extends TreeItem {
  key:string;kind:'root'|'model'|'version'|'stage';children?:Node[];modelId?:string;versionId?:string;stage?:ModelStage
}
const nodes=computed<Node[]>(()=>[{
  key:'models',kind:'root',label:'Modèles',icon:'i-lucide-boxes',children:filteredModels.value.map(model=>({
    key:`model:${model.id}`,kind:'model',label:model.name,icon:'i-lucide-box',modelId:model.id,
    children:model.versions.map(version=>({
      key:`version:${version.id}`,kind:'version',label:`Version ${version.number}`,icon:'i-lucide-git-branch',modelId:model.id,versionId:version.id,
      children:MODEL_STAGES.map(stage=>({key:`${version.id}:${stage.value}`,kind:'stage',label:stage.label,icon:stage.icon,modelId:model.id,versionId:version.id,stage:stage.value,disabled:!stageAccessible(stage.value,version.status)}))
    }))
  }))
}])
const expanded=ref<string[]>([])
watch(search,value=>{if(value.trim() && !expanded.value.includes('models'))expanded.value.push('models')})
const currentModel=computed(()=>models.value.find(model=>model.id===route.query.modele))
const currentVersion=computed(()=>findModelVersion(currentModel.value?.versions ?? [],route.query.version))
const selected=computed(()=>{
  if(route.path!=='/modeles')return undefined
  if(!currentModel.value)return nodes.value[0]
  const model=nodes.value[0]?.children?.find(item=>item.modelId===currentModel.value?.id)
  if(!currentVersion.value)return model
  if(!route.query.version && !isModelStage(route.query.palier))return model
  const version=model?.children?.find(item=>item.versionId===currentVersion.value?.id)
  if(!isModelStage(route.query.palier))return version
  const stage=isModelStage(route.query.palier) && stageAccessible(route.query.palier,currentVersion.value.status) ? route.query.palier : stageForStatus(currentVersion.value.status)
  return version?.children?.find(item=>item.stage===stage)
})
watch([()=>route.fullPath,models],()=>{
  if(route.path!=='/modeles')return
  const keys=['models',...(currentModel.value ? [`model:${currentModel.value.id}`] : []),...(currentVersion.value && (route.query.version || route.query.palier) ? [`version:${currentVersion.value.id}`] : [])]
  expanded.value=[...new Set([...expanded.value,...keys])]
},{immediate:true})
function select(item:Node){
  if(item.disabled)return
  if(item.kind==='root'){
    void router.push('/modeles');emit('navigate')
    return
  }
  const model=models.value.find(model=>model.id===item.modelId)
  const version=model?.versions.find(version=>version.id===item.versionId) ?? model?.versions[0]
  if(!model || (item.kind!=='model' && !version))return
  void router.push({path:'/modeles',query:{modele:model.id,...(item.kind!=='model' && version ? {version:version.id}:{}),...(item.kind==='stage' ? {palier:item.stage}: {})}})
  emit('navigate')
}
function create(item:Node){
  if(item.kind==='root')void router.push('/modeles?nouveau=1')
  else {
    const model=models.value.find(model=>model.id===item.modelId)
    if(!model)return
    void router.push({path:'/modeles',query:{modele:model.id,version:model.versions[0]?.id,palier:'bronze',nouvelle_version:'1'}})
  }
  emit('navigate')
}
</script>

<template>
  <div class="min-w-0">
    <UInput v-if="searchable" v-model="search" autofocus aria-label="Rechercher un modèle dans la navigation" placeholder="Rechercher un modèle…" icon="i-lucide-search" class="mb-3 w-full" />
    <UTree v-model:expanded="expanded" :items="nodes" :get-key="item=>item.key" :model-value="selected" size="sm" aria-label="Modèles, versions et paliers" @select="(_,item)=>select(item)">
      <template #item-wrapper="{item,selected,expanded,handleToggle}">
        <div :aria-label="item.label" class="flex min-w-0 cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary" :class="item.disabled ? 'cursor-not-allowed opacity-50' : selected ? 'bg-primary/10 text-primary' : 'text-muted hover:bg-elevated hover:text-default'">
          <UIcon v-if="item.icon" :name="item.icon" class="size-4 shrink-0" />
          <span class="min-w-0 flex-1" :class="searchable ? 'whitespace-normal break-words':'truncate'" :title="item.label">{{ item.label }}</span>
          <UTooltip v-if="item.kind==='root' || item.kind==='model'" :text="item.kind==='root' ? 'Créer un modèle':`Créer une nouvelle version de ${item.label}`" :content="{side:'right'}"><UButton icon="i-lucide-plus" :aria-label="item.kind==='root' ? 'Créer un modèle':`Créer une nouvelle version de ${item.label}`" color="neutral" variant="ghost" size="xs" @click.stop="create(item)" @pointerdown.stop @keydown.stop /></UTooltip>
          <UButton v-if="item.children?.length" :icon="expanded ? 'i-lucide-chevron-down':'i-lucide-chevron-right'" :aria-label="`${expanded ? 'Replier':'Déplier'} ${item.label}`" color="neutral" variant="ghost" size="xs" @click.stop="handleToggle()" @pointerdown.stop @keydown.stop />
        </div>
      </template>
    </UTree>
    <p v-if="searchable && search && !filteredModels.length" role="status" class="px-2 py-3 text-sm text-muted">Aucun modèle correspondant.</p>
    <div v-if="error" class="px-2 py-2 text-xs text-muted">Modèles indisponibles. <UButton label="Recharger" color="neutral" variant="link" size="xs" @click="refresh()" /></div>
  </div>
</template>
