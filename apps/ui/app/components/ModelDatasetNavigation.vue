<script setup lang="ts">
import { MODEL_STAGES,findModelVersion,isModelStage,stageAccessible } from '~/utils/model-navigation'

const props=defineProps<{collapsed:boolean}>()
const emit=defineEmits<{navigate:[]}>()
const route=useRoute()
const {data:models}=await useModelCatalog()
const browsing=ref(false)
const model=computed(()=>route.path==='/modeles' ? models.value.find(model=>model.id===route.query.modele):undefined)
const version=computed(()=>findModelVersion(model.value?.versions ?? [],route.query.version))
const currentStage=computed(()=>isModelStage(route.query.palier) ? route.query.palier:undefined)
const modelLink=computed(()=>`/modeles?modele=${model.value?.id}`)
const versionLink=computed(()=>`${modelLink.value}&version=${version.value?.id}`)
const modelDashboard=computed(()=>!!model.value && !route.query.version && !currentStage.value && !route.query.nouveau && !route.query.nouvelle_version)
const versionDashboard=computed(()=>!!model.value && !!route.query.version && !currentStage.value && !route.query.nouveau && !route.query.nouvelle_version)
watch([()=>props.collapsed,()=>route.fullPath],()=>{browsing.value=false})
function navigate(){browsing.value=false;emit('navigate')}
</script>

<template>
  <ModelNavigationTree v-if="!collapsed" @navigate="navigate" />
  <nav v-else aria-label="Navigation rapide des modèles" class="space-y-1">
    <UPopover v-model:open="browsing" :content="{side:'right',align:'start',sideOffset:12}">
      <UTooltip text="Parcourir les modèles, versions et paliers" :disabled="browsing" :content="{side:'right'}">
        <UButton icon="i-lucide-boxes" aria-label="Parcourir les modèles, versions et paliers" color="neutral" variant="ghost" class="w-full justify-center" :class="route.path==='/modeles' ? 'bg-primary/10 text-primary':''" />
      </UTooltip>
      <template #content>
        <section aria-label="Explorateur des modèles" class="model-explorer flex min-h-0 flex-col" @keydown.esc.stop.prevent="browsing=false">
          <div class="flex items-start justify-between gap-3 border-b border-default p-4">
            <div class="min-w-0"><h2 class="text-sm font-semibold">Modèles, versions et paliers</h2><p v-if="model" class="mt-1 break-words text-xs text-muted">{{ model.name }}<span v-if="version"> · Version {{ version.number }}</span><span v-if="currentStage"> · {{ MODEL_STAGES.find(stage=>stage.value===currentStage)?.label }}</span></p></div>
            <UButton icon="i-lucide-x" aria-label="Fermer l’explorateur des modèles" color="neutral" variant="ghost" size="xs" @click="browsing=false" />
          </div>
          <div class="min-h-0 overflow-y-auto p-3"><ModelNavigationTree searchable @navigate="navigate" /></div>
        </section>
      </template>
    </UPopover>
    <template v-if="model">
      <UTooltip :text="`Dashboard du modèle · ${model.name}`" :content="{side:'right'}"><UButton :to="modelLink" icon="i-lucide-box" :aria-label="`Dashboard du modèle ${model.name}`" :aria-current="modelDashboard ? 'page':undefined" color="neutral" variant="ghost" class="w-full justify-center" :class="modelDashboard ? 'bg-primary/10 text-primary':''" @click="navigate" /></UTooltip>
      <UTooltip v-if="version" :text="`Dashboard de la version ${version.number} · ${model.name}`" :content="{side:'right'}"><UButton :to="versionLink" icon="i-lucide-git-branch" :aria-label="`Dashboard de la version ${version.number} de ${model.name}`" :aria-current="versionDashboard ? 'page':undefined" color="neutral" variant="ghost" class="w-full justify-center" :class="versionDashboard ? 'bg-primary/10 text-primary':''" @click="navigate" /></UTooltip>
      <template v-if="version">
        <USeparator class="my-1" />
        <UTooltip v-for="stage in MODEL_STAGES" :key="stage.value" :text="`${stage.label} · ${model.name} · v${version.number}${stageAccessible(stage.value,version.status) ? '':' · Palier non accessible'}`" :content="{side:'right'}">
          <span class="flex"><UButton :to="`${versionLink}&palier=${stage.value}`" :icon="stage.icon" :aria-label="`${stage.label} · ${model.name} · Version ${version.number}`" :aria-current="currentStage===stage.value ? 'page':undefined" :disabled="!stageAccessible(stage.value,version.status)" color="neutral" variant="ghost" class="w-full justify-center" :class="currentStage===stage.value ? 'bg-primary/10 text-primary':''" @click="navigate" /></span>
        </UTooltip>
      </template>
      <USeparator class="my-1" />
    </template>
    <UTooltip text="Créer un modèle" :content="{side:'right'}"><UButton to="/modeles?nouveau=1" icon="i-lucide-plus" aria-label="Créer un modèle" color="neutral" variant="ghost" class="w-full justify-center" @click="navigate" /></UTooltip>
  </nav>
</template>

<style scoped>
.model-explorer {
  width: 24rem;
  max-width: calc(100vw - 5rem);
  max-height: min(42rem, 85dvh);
}
</style>
