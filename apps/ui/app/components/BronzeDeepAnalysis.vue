<script setup lang="ts">
import type { BronzeAssessment,BronzeAnalysisSettings,BronzeAnalysisSuggestions } from '~/types/bronze-assessment'
const props=defineProps<{versionId:string;final?:boolean}>()
const emit=defineEmits<{updated:[];working:[value:boolean];dirty:[value:boolean]}>()
const baseURL=useApiBase()
const prefix=computed(()=>`/model-versions/${props.versionId}/bronze`)
const state=ref<BronzeAssessment|null>(null)
const settings=ref<BronzeAnalysisSettings|null>(null)
const contracts=ref<BronzeAssessment['files']>([])
const analysisTable=ref('')
const analysisTab=ref('settings')
const busy=ref(false),failure=ref(''),notice=ref('')
const analysisPhase=ref('')
const suggestions=ref<Record<string,BronzeAnalysisSuggestions>>({})
function stable(value:unknown){return JSON.stringify(value,(_,item)=>item && typeof item==='object' && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([left],[right])=>left.localeCompare(right))) : item)}
const optionsDirty=computed(()=>!!settings.value && !!state.value && stable(settings.value)!==stable(state.value.report?.settings ?? state.value.defaults))
const contractsDirty=computed(()=>stable(contracts.value)!==stable(state.value?.files ?? []))
watch([optionsDirty,contractsDirty],()=>emit('dirty',optionsDirty.value || contractsDirty.value))
const tables=computed(()=>contracts.value.flatMap(file=>file.configs.map(config=>({fileId:file.id,config}))))
const current=computed(()=>tables.value.find(table=>table.config.target.table===analysisTable.value))
const analysisConfig=computed(()=>tables.value.find(table=>table.config.target.table===analysisTable.value)?.config)
const tableSettings=computed(()=>settings.value?.tables[analysisTable.value])
const uniqueColumns=computed(()=>Object.entries(state.value?.report?.tables[analysisTable.value]?.columns ?? {}).filter(([,stats])=>stats.rows>0 && stats.distinct===stats.rows).map(([name])=>name))
const tableReport=computed(()=>{
  const report=state.value?.report,name=analysisTable.value
  return report?.tables[name] ? {...report,tables:{[name]:report.tables[name]},methods:report.methods.filter(method=>method.table===name),correlations:report.correlations.filter(method=>method.table===name),questions:report.questions.filter(question=>question.table===name)} : null
})
function tableCurrent(name:string){return !!state.value?.current_tables.includes(name) && stable(settings.value?.tables[name])===stable(state.value.report?.settings.tables[name])}
function reset() {
  if(!state.value)return
  settings.value=structuredClone(toRaw(state.value.report?.settings ?? state.value.defaults))
  contracts.value=structuredClone(toRaw(state.value.files))
  if(!tables.value.some(table=>table.config.target.table===analysisTable.value))analysisTable.value=tables.value[0]?.config.target.table ?? ''
}
async function perform(action:()=>Promise<void>) {
  if(busy.value)return
  busy.value=true;failure.value='';notice.value='';emit('working',true)
  try {await action()}catch(error){const detail=(error as {data?:{detail?:unknown}}).data?.detail;failure.value=typeof detail==='string'?detail:'La demande a échoué.'}
  finally {busy.value=false;emit('working',false)}
}
async function load(){state.value=await $fetch<BronzeAssessment>(`${prefix.value}/deep-analysis`,{baseURL});reset()}
async function questionsUpdated(){
  const keepSettings=optionsDirty.value,keepContracts=contractsDirty.value
  try{
    state.value=await $fetch<BronzeAssessment>(`${prefix.value}/deep-analysis`,{baseURL})
    if(!keepSettings)settings.value=structuredClone(toRaw(state.value.report?.settings ?? state.value.defaults))
    if(!keepContracts)contracts.value=structuredClone(toRaw(state.value.files))
    emit('updated')
  }catch{failure.value='Impossible d’actualiser les questions métier. Rechargez la page.'}
}
async function suggest(name:string){
  if(props.final || suggestions.value[name] || !settings.value || !state.value)return
  const initial=stable(settings.value.tables[name])
  const standard=initial===stable(state.value.defaults.tables[name])
  analysisPhase.value=`Profilage de la table ${name} et de ses colonnes pour proposer les réglages…`
  try {
    const proposal=await $fetch<BronzeAnalysisSuggestions>(`${prefix.value}/deep-analysis/suggestions`,{baseURL,method:'POST',body:{table:name}})
    suggestions.value[name]=proposal
    if(standard && settings.value && stable(settings.value.tables[name])===initial)settings.value.tables[name]=structuredClone(proposal.settings)
  } finally {analysisPhase.value=''}
}
function applySuggestions(){
  const proposal=suggestions.value[analysisTable.value]
  if(settings.value && proposal)settings.value.tables[analysisTable.value]=structuredClone(toRaw(proposal.settings))
}
watch(analysisTable,(name,previous)=>{
  analysisTab.value=state.value?.report?.tables[name] ? 'results' : 'settings'
  if(previous && name && analysisTab.value==='settings' && !busy.value)void perform(()=>suggest(name))
})
watch(analysisTab,tab=>{if(tab==='settings' && analysisTable.value && !busy.value)void perform(()=>suggest(analysisTable.value))})
function run(all=false){void perform(async()=>{
  analysisPhase.value=all ? 'Analyse approfondie de toutes les tables en cours…' : `Analyse approfondie de la table ${analysisTable.value} en cours…`
  try {
    state.value=await $fetch<BronzeAssessment>(`${prefix.value}/deep-analysis`,{baseURL,method:'POST',body:{options:settings.value,table:all ? null : analysisTable.value}})
    // Conserver les annotations en cours pendant une nouvelle analyse.
    if(!contractsDirty.value)contracts.value=structuredClone(toRaw(state.value.files))
    analysisTab.value='results'
    notice.value=all ? 'Analyse de toutes les tables terminée.' : `Analyse de la table ${analysisTable.value} terminée.`;emit('updated')
  } finally {analysisPhase.value=''}
})}
function save(){void perform(async()=>{
  state.value=await $fetch<BronzeAssessment>(`${prefix.value}/contract-enrichment`,{baseURL,method:'POST',body:{revision:state.value?.revision,files:contracts.value.map(file=>({id:file.id,configs:file.configs}))}})
  contracts.value=structuredClone(toRaw(state.value.files));notice.value='Colonnes dérivées enregistrées, sans changer la version du contrat.';emit('updated')
})}
onMounted(()=>{void perform(async()=>{await load();if(analysisTable.value && !tableReport.value)await suggest(analysisTable.value)})})
</script>

<template>
  <div class="space-y-5">
    <UAlert v-if="failure" color="error" :description="failure" class="whitespace-pre-wrap" />
    <UAlert v-if="notice" color="success" :description="notice" />
    <template v-if="state && settings">
      <template v-if="!final">
        <div class="grid min-w-0 items-start gap-5 xl:grid-cols-[220px_minmax(0,1fr)]">
          <UCard><template #header><h2 class="font-semibold">Tables Bronze</h2></template>
            <nav class="space-y-2" aria-label="Tables à analyser">
              <UButton v-for="table in tables" :key="table.config.target.table" :label="table.config.target.table" :icon="tableCurrent(table.config.target.table) ? 'i-lucide-circle-check' : 'i-lucide-table-2'" :variant="analysisTable===table.config.target.table ? 'soft':'ghost'" :color="analysisTable===table.config.target.table ? 'primary':'neutral'" :disabled="busy" class="h-auto w-full justify-start text-left" :ui="{ label:'whitespace-normal [overflow-wrap:anywhere] overflow-visible text-clip' }" @click="analysisTable=table.config.target.table" />
            </nav>
            <p class="mt-4 text-xs text-muted">{{ tables.filter(table=>tableCurrent(table.config.target.table)).length }} / {{ tables.length }} tables à jour. Toutes les tables doivent être à jour avant la validation finale.</p>
          </UCard>
          <div class="min-w-0 space-y-5">
            <div v-if="analysisConfig" class="flex flex-wrap items-center justify-between gap-2"><h2 class="font-semibold">Analyse approfondie — {{ analysisTable }}</h2><UBadge :color="tableCurrent(analysisTable) ? 'success':'warning'" variant="subtle">{{ tableCurrent(analysisTable) ? 'À jour':'À analyser' }}</UBadge></div>
            <BronzeLoadingRobot v-if="analysisPhase" :phase="analysisPhase" :version-id="versionId" stage="bronze" operation="analysis" />
        <UTabs v-if="analysisConfig && tableSettings" v-show="!analysisPhase" :key="analysisTable" v-model="analysisTab" :items="[{label:'Réglages',value:'settings',slot:'settings'},{label:'Résultats',value:'results',slot:'results'},{label:'Questions métier',value:'questions',slot:'questions'},{label:'Contrats',value:'contracts',slot:'contracts'}]" :unmount-on-hide="false" variant="link" orientation="horizontal" :ui="{ root:'w-full min-w-0 flex-col items-stretch gap-4', list:'w-full min-w-0 shrink-0 flex-wrap gap-1 overflow-visible', indicator:'hidden', trigger:'h-auto max-w-full min-w-0 flex-none justify-start text-left data-[state=active]:bg-primary/10', label:'whitespace-normal [overflow-wrap:anywhere] overflow-visible text-clip', content:'w-full min-w-0' }" aria-label="Analyse et contrats de la table Bronze">
        <template #settings>
            <UCard>
              <div class="space-y-4">
                <p class="text-sm text-muted">Les valeurs distinctes, valeurs manquantes, erreurs de conversion et doublons sont toujours comptés sur toutes les lignes de cette table. Réglez les méthodes communes, puis personnalisez les colonnes si nécessaire.</p>
                <div v-if="suggestions[analysisTable]" class="space-y-3 rounded-lg border border-default bg-elevated/30 p-3">
                  <p class="text-sm font-medium">Propositions calculées sur {{ suggestions[analysisTable]!.profile.rows.toLocaleString('fr-FR') }} lignes et {{ suggestions[analysisTable]!.profile.columns }} colonnes · {{ suggestions[analysisTable]!.profile.null_cells }} NULL · {{ suggestions[analysisTable]!.profile.exact_duplicate_rows }} doublons exacts</p>
                  <p class="text-xs text-muted">Les réglages personnalisés sont conservés. Les icônes d’aide expliquent les valeurs proposées pour chaque colonne ; les propositions restent exploratoires et modifiables.</p>
                  <details class="text-xs text-muted"><summary class="cursor-pointer">Comment les propositions sont calculées</summary><ul class="mt-2 list-disc space-y-1 pl-4"><li v-for="reason in suggestions[analysisTable]!.explanations" :key="reason">{{ reason }}</li></ul></details>
                  <UButton label="Appliquer les propositions à cette table" icon="i-lucide-sparkles" variant="outline" color="neutral" size="sm" :disabled="busy" @click="applySuggestions" />
                </div>
                <UButton v-else label="Proposer des réglages à partir des données" icon="i-lucide-sparkles" color="neutral" :disabled="busy" @click="perform(()=>suggest(analysisTable))" />
                <BronzeAnalysisMethodForm :model-value="tableSettings" :columns="analysisConfig.columns" :unique-columns="uniqueColumns" :suggestions="suggestions[analysisTable]" :disabled="busy" />
                <div class="flex flex-wrap gap-3">
                  <UButton :label="state.report?.tables[analysisTable] ? 'Relancer l’analyse de cette table':'Analyser cette table'" icon="i-lucide-scan-search" :loading="busy" :disabled="busy" @click="run()" />
                  <UButton label="Analyser toutes les tables" color="neutral" variant="outline" :disabled="busy" @click="run(true)" />
                  <UButton v-if="optionsDirty || contractsDirty" label="Annuler les modifications non enregistrées" color="neutral" variant="ghost" :disabled="busy" @click="reset" />
                </div>
              </div>
            </UCard>
        </template>
        <template #results>
          <div v-if="tableReport" class="space-y-4"><UAlert v-if="!tableCurrent(analysisTable)" color="warning" title="Résultats à actualiser" description="Les résultats affichés proviennent d’une analyse précédente. Relancez cette table avec les réglages actuels." /><BronzeAnalysisResults :analysis="tableReport" :config="analysisConfig" /></div>
          <UAlert v-else color="info" title="Aucun résultat pour cette table" description="Lancez son analyse depuis l’onglet Réglages." />
        </template>
        <template #questions>
          <UCard>
            <template #header><h2 class="font-semibold">Questions à l’équipe métier</h2></template>
            <p class="mb-3 text-sm text-muted">Ajoutez vos questions aux propositions de l’analyse. Ces échanges ne constituent ni une décision de correction ni un motif de suppression automatique.</p>
            <UAlert v-if="tableReport && !tableCurrent(analysisTable)" color="warning" title="Questions à actualiser" description="Relancez l’analyse de cette table avec les réglages actuels pour actualiser les questions." class="mb-3" />
            <BronzeBusinessQuestions v-if="tableReport" :version-id="versionId" :analysis-id="state.report!.id" :questions="tableReport.questions" :editable="state.ready && !busy" allow-create :table="analysisTable" :columns="analysisConfig.columns.map(column=>column.target_name)" @updated="questionsUpdated" />
            <p v-if="!tableReport" class="text-sm text-muted">Lancez l’analyse de cette table depuis l’onglet Réglages pour générer les questions métier.</p>
          </UCard>
        </template>
        <template #contracts>
        <UCard><template #header><h2 class="font-semibold">Contrat — {{ analysisTable }}</h2></template>
          <div class="space-y-4">
            <p class="text-sm text-muted">Seules les colonnes dérivées sont modifiables, jusqu’à la création du dataset Silver. Elles ne sont pas exécutées en Bronze et la version du contrat reste inchangée.</p>
            <UAlert v-if="!state.ready && state.metadata_editable" color="info" title="Enrichissement après analyse" description="Les contrats sont consultables. Analysez toutes les tables avec des réglages à jour pour pouvoir modifier leurs colonnes dérivées." />
            <BronzeContractForm v-if="current" v-model="current.config" enrichment-only :column-types="state.schema.column_types" :operations="state.schema.operations" :timezones="state.schema.timezones" :silver-types="state.schema.silver_types" :postgres-types="state.schema.postgres_types" :source-fields="false" :disabled="busy || !state.metadata_editable || !state.ready" />
            <UButton v-if="state.metadata_editable" label="Enregistrer les colonnes dérivées" :disabled="busy || !contractsDirty || !state.ready" :loading="busy" @click="save" />
            <p v-else class="text-sm text-muted">Le dataset Silver est créé ou sa création est en cours : consultation seule.</p>
          </div>
        </UCard>
        </template>
        </UTabs>
          </div>
        </div>
      </template>
      <template v-else>
        <UAlert v-if="!state.ready" color="warning" title="Analyse approfondie requise" description="Lancez une analyse à jour à l’étape 6 avant la validation finale." />
        <template v-else>
          <BronzeFinalReport :version-id="versionId" :state="state" @updated="load().then(()=>emit('updated'))" />
        </template>
      </template>
    </template>
  </div>
</template>
