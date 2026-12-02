<script setup lang="ts">
import type { SilverState, SilverConfig, SilverIssue, SilverAnalysis, SilverAnalysisOptions,SilverContractEditor } from '~/types/silver'
import type { TableColumn } from '@nuxt/ui'
import { contractVersionChoices } from '~/utils/contract-versions'
const props = defineProps<{ versionId: string }>()
const emit = defineEmits<{ updated: []; working: [boolean] }>()
const baseURL = useApiBase()
const prefix = computed(() => `/model-versions/${props.versionId}/silver/v2`)
const state = ref<SilverState | null>(null)
const config = ref<SilverConfig | null>(null)
const contractEditor=ref<SilverContractEditor|null>(null)
const contractEditing=ref(false),modifyOpen=ref(false)
const contractTab=ref('contract')
const validationReport=ref<{valid:boolean;key:string;checked_at:string;message:string}|null>(null)
const metadata = ref<{ column_types: string[]; postgres_types: string[] } | null>(null)
const contractForm = ref<{ valid: boolean } | null>(null)
const analysisForm = ref<{ valid: boolean } | null>(null)
const contractUpload = useTemplateRef<HTMLInputElement>('contractUpload')
const busy = ref(false)
const failure = ref('')
const notice = ref('')
const phase = ref('')
const analysisPhase = ref('')
const executionId = ref<string>()
const step = ref('1')
const approved = ref(false)
const analysisOptions = ref<SilverAnalysisOptions>({ methods: [], correlations: [] })
const analysisScope = ref('bronze')
const explorationOptions = ref<SilverAnalysisOptions>({methods:[],correlations:[]})
const explorationReport = ref<SilverAnalysis | null>(null)
const discussion=ref<{ready:boolean;report:{id:string;questions:import('~/types/bronze-assessment').BronzeBusinessQuestion[]}|null}|null>(null)
async function loadDiscussion(){discussion.value=await $fetch(`${prefix.value}/questions`,{baseURL})}
async function analyzeSilver(){await perform(async()=>{analysisPhase.value='Analyse du dataset Silver…';try{await $fetch(`${prefix.value}/analysis/retained`,{baseURL,method:'POST',body:analysisOptions.value});await refresh();await loadDiscussion()}finally{analysisPhase.value=''}})}
const currentAnalysisOptions = computed({get:()=>analysisScope.value==='bronze' ? explorationOptions.value : analysisOptions.value,set:(value:SilverAnalysisOptions)=>{if(analysisScope.value==='bronze') explorationOptions.value=value;else analysisOptions.value=value}})
const analysisTables = computed(() => {
  if(analysisScope.value!=='bronze')return state.value?.config?.tables ?? []
  const hidden=new Set((state.value?.config?.tables ?? []).flatMap(table=>table.columns.filter(column=>column.privacy.action==='drop').map(column=>column.source_name.includes('.') ? column.source_name : table.source_table+'.'+column.source_name)))
  return (state.value?.proposal.tables ?? []).map(table=>({...table,columns:table.columns.filter(column=>!hidden.has(table.source_table+'.'+column.source_name))}))
})
const displayedAnalysis = computed(() => analysisScope.value==='bronze' ? explorationReport.value : state.value?.analysis)
const issues = ref<SilverIssue[]>([])
const issueTotal = ref(0), issuePage = ref(1), issueState = ref('pending')
const selectedIssue = ref<SilverIssue | null>(null)
const resolveOpen = ref(false), reason = ref('')
const corrections = ref<Record<string, string | null>>({})
const tables = ref<{ name: string; rows: number; columns: { name: string; type: string }[] }[]>([])
const selectedTable = ref(''), dataPage = ref(1)
const dataRows = ref<Record<string, unknown>[]>([])
let disposed = false
onBeforeUnmount(() => { disposed = true })
const dirty = computed(() => JSON.stringify(config.value) !== JSON.stringify(state.value?.config ?? state.value?.proposal))
const analysisDirty = computed(() => JSON.stringify(analysisOptions.value)!==JSON.stringify(state.value?.analysis?.options ?? {methods:[],correlations:[]}))
const afterAnalysis = computed(() => state.value?.post_analysis ?? state.value?.runs[0]?.report?.analysis_after as SilverAnalysis | undefined)
const editingDisabled = computed(() => busy.value || !!state.value?.readonly || state.value?.state !== 'draft')
const contractWritable=computed(()=>!editingDisabled.value && !!contractEditor.value && (!contractEditor.value.existing || contractEditing.value))
const canModify=computed(()=>!editingDisabled.value && !!contractEditor.value?.existing && !contractEditing.value)
const canSave=computed(()=>contractWritable.value && !!contractForm.value?.valid)
const versionChoices=computed(()=>contractVersionChoices(contractEditor.value?.config.version ?? ''))
const contractKey=computed(()=>JSON.stringify(config.value))
const validationStale=computed(()=>!!validationReport.value && validationReport.value.key!==contractKey.value)
const canCheck=computed(()=>!!config.value && !busy.value && (!validationReport.value?.valid || validationStale.value))
const contractPath=computed(()=>!contractEditing.value && contractEditor.value?.existing ? contractEditor.value.path : contractEditor.value?.path.replace(/silver(?:-[0-9]+\.[0-9]+\.[0-9]+)?\.yml$/,`silver-${config.value?.version}.yml`))
function startEditing(version:string){
  if(!canModify.value || !config.value || !versionChoices.value.some(choice=>choice.version===version))return
  config.value.version=version;contractEditing.value=true;modifyOpen.value=false;contractTab.value='contract';validationReport.value=null
}
function cancelEditing(){return perform(async()=>{await refresh(true);notice.value='Modifications annulées. Le contrat enregistré est conservé.'})}
function checkContract(){
  if(!canCheck.value)return
  return perform(async()=>{
    const key=contractKey.value
    try{
      await $fetch(`${prefix.value}/contracts/validate`,{baseURL,method:'POST',body:{config:config.value,revision:state.value?.revision ?? 0}})
      validationReport.value={valid:true,key,checked_at:new Date().toISOString(),message:'Schéma, sources, types, dépendances, relations et justifications du contrat Silver validés. La simulation des données reste nécessaire.'}
    }catch(error){validationReport.value={valid:false,key,checked_at:new Date().toISOString(),message:message(error)}}
  })
}
const migrationReady = computed(() => !!state.value?.config && !!state.value.analysis && !dirty.value && !analysisDirty.value)
const maximum = computed(() => state.value?.state === 'complete' ? 6 : state.value?.state === 'prepared' ? (Object.values(state.value.metrics).some(metric => metric.pending) ? 4 : 6) : state.value?.config && state.value.analysis ? 3 : 2)
const steps = computed(() => [{label:'1. Contrat et modèle relationnel',value:'1'},{label:'2. Analyse approfondie',value:'2'},{label:'3. Migration et préparation',value:'3'},{label:'4. Résolution des anomalies',value:'4'},{label:'5. Analyse du Silver',value:'5'},{label:'6. Rapports finaux',value:'6'}].map(item => ({...item,disabled:busy.value || Number(item.value)>maximum.value || (Number(item.value)>=3 && state.value?.state==='draft' && !migrationReady.value)})))
const pending = computed(() => Object.values(state.value?.metrics ?? {}).reduce((total,metric) => total+metric.pending,0))
const selectedDefinition = computed(() => tables.value.find(table => table.name===selectedTable.value))
const dataColumns = computed<TableColumn<Record<string,unknown>>[]>(() => (selectedDefinition.value?.columns ?? []).map((column,index) => ({id:`column-${index}`,header:column.name,cell:({row})=>{const value=row.original[column.name];return value==null?'NULL':typeof value==='object'?JSON.stringify(value):String(value)}})))
const issueSpec = computed(() => config.value?.tables.find(table => table.name===selectedIssue.value?.table_name))
function message(error: unknown) { const detail=(error as {data?:{detail?:unknown}}).data?.detail; return typeof detail==='string' ? detail : error instanceof Error ? error.message : 'La demande a échoué.' }
async function perform(action:()=>Promise<void>) {
  if(busy.value) return
  busy.value=true; emit('working',true); failure.value=''; notice.value=''
  try { await action() } catch(error) { failure.value=message(error) }
  finally { busy.value=false; emit('working',false) }
}
async function refresh(reloadConfig=false) {
  state.value=await $fetch<SilverState>(prefix.value,{baseURL})
  explorationReport.value=state.value.exploration ?? null
  if(reloadConfig || !config.value){
    contractEditor.value=await $fetch<SilverContractEditor>(`${prefix.value}/contracts/editor`,{baseURL})
    config.value=structuredClone(toRaw(contractEditor.value.config));contractEditing.value=false;validationReport.value=null
  }
}
function go(value:string) { void perform(async()=>{
  if(Number(value)>maximum.value) return
  if(Number(value)>=3 && state.value?.state==='draft' && !migrationReady.value) return
  if(value==='3' && !state.value?.migration && state.value?.analysis && !state.value.readonly) {await $fetch(`${prefix.value}/migrations/generate`,{baseURL,method:'POST'});await refresh()}
  step.value=value
  if(value==='4') await loadIssues()
  if(value==='6') {await loadTables();await loadDiscussion()}
}) }
async function persistContract(){
  await $fetch(`${prefix.value}/contracts`,{baseURL,method:'POST',body:{config:config.value,revision:state.value?.revision ?? 0}})
  await refresh(true);analysisScope.value='silver';contractTab.value='contract';notice.value='Contrat Silver sauvegardé. Il est maintenant affiché en consultation.'
}
function save() {if(!canSave.value)return;return perform(persistContract)}
async function importContract(event: Event) {
  const input=event.target as HTMLInputElement;const file=input.files?.[0];if(!file)return
  await perform(async()=>{
    if(file.size>4*1024*1024)throw new Error('Le contrat doit faire moins de 4 Mio.')
    if(!contractEditor.value || state.value?.readonly || state.value?.state!=='draft' || (contractEditor.value.existing && !contractEditing.value))throw new Error('Cliquez sur Modifier le contrat avant d’importer une modification.')
    const imported=await $fetch<SilverConfig>(`${prefix.value}/contracts/parse`,{baseURL,method:'POST',body:{text:await file.text()}})
    if(contractEditing.value && config.value)imported.version=config.value.version
    config.value=imported;validationReport.value=null
    notice.value='Contrat importé dans le formulaire. Vérifie et sauvegarde avant de poursuivre.'
  });input.value=''
}
function analyze() { return perform(async()=>{
  if(!analysisForm.value?.valid) throw new Error('Complète les formulaires d’analyse avant de continuer.')
  analysisPhase.value = analysisScope.value === 'bronze' ? 'Exploration des données Bronze en cours…' : 'Simulation du contrat et analyse Silver en cours…'
  try {
  if(analysisScope.value==='bronze') {
    explorationReport.value=await $fetch<SilverAnalysis>(`${prefix.value}/analysis/bronze`,{baseURL,method:'POST',body:explorationOptions.value})
    notice.value='Analyse exploratoire Bronze terminée. Le résultat est conservé avec la version du modèle.'
    return
  }
  if(!state.value?.config || dirty.value) throw new Error('Sauvegarde les contrats Silver de toutes les tables avant la simulation.')
  await $fetch(`${prefix.value}/analysis`,{baseURL,method:'POST',body:analysisOptions.value}); await refresh()
  notice.value='Analyse complète et simulation enregistrées. Les données Bronze restent intactes.'
  } finally { analysisPhase.value = '' }
}) }
async function follow() {
  step.value='3'
  while(!disposed) {
    try {
      await refresh()
      const current=state.value?.runs[0]; phase.value=current?.phase ?? 'Démarrage du traitement…'
      executionId.value=current?.id
      if(current && !['QUEUED','RUNNING'].includes(current.status)) {
        if(current.error) failure.value=current.error
        step.value=state.value?.state==='prepared' ? (pending.value ? '4':'6') : '3'
        if(step.value==='4') await loadIssues()
        if(step.value==='6') {await loadTables();await loadDiscussion()}
        emit('updated'); return
      }
    } catch { notice.value='Connexion au suivi interrompue. Nouvelle tentative…' }
    await new Promise(resolve=>setTimeout(resolve,1500))
  }
}
function launch() { return perform(async()=>{
  if(!migrationReady.value) throw new Error('Enregistre tous les contrats Silver et relance leur analyse avant la migration.')
  await $fetch(`${prefix.value}/migrations/approve`,{baseURL,method:'POST',body:{hash:state.value?.migration?.hash}})
  const queued = await $fetch<{id:string}>(`${prefix.value}/executions`,{baseURL,method:'POST',body:{revision:state.value?.revision}})
  executionId.value = queued.id
  phase.value='Démarrage de la préparation Silver…'
  try { await follow() } finally { phase.value='' }
}) }
function retry() { return perform(async()=>{
  const queued = await $fetch<{id:string}>(`${prefix.value}/executions`,{baseURL,method:'POST',body:{revision:state.value?.revision}})
  executionId.value = queued.id
  try { phase.value='Reprise du traitement…'; await follow() } finally { phase.value='' }
}) }
function next() { return perform(async()=>{
  if(step.value==='1' && !state.value?.readonly && state.value?.state==='draft' && (!contractEditor.value?.saved || contractEditing.value || dirty.value)){
    if(!contractForm.value?.valid)throw new Error('Complétez le contrat avant de le sauvegarder. L’onglet 2 reste accessible pour explorer Bronze.')
    await persistContract()
  }
  if(step.value==='2') { if(!migrationReady.value) return; await $fetch(`${prefix.value}/migrations/generate`,{baseURL,method:'POST'}); await refresh(); approved.value=false }
  step.value=String(Number(step.value)+1)
  if(step.value==='4') await loadIssues()
  if(step.value==='6') {await loadTables();await loadDiscussion()}
}) }
async function loadIssues() {
  const result=await $fetch<{rows:SilverIssue[];total:number}>(`${prefix.value}/quarantine`,{baseURL,query:{state:issueState.value,offset:(issuePage.value-1)*20,limit:20}})
  issues.value=result.rows; issueTotal.value=result.total
}
function openIssue(issue:SilverIssue) { selectedIssue.value=issue; corrections.value={}; reason.value=''; resolveOpen.value=true }
function resolveIssue(action:string) { return perform(async()=>{
  if(!selectedIssue.value) return
  const result=await $fetch<{resolved:boolean;errors?:unknown}>(`${prefix.value}/quarantine/${selectedIssue.value.row_id}/resolve`,{baseURL,method:'POST',body:{action,reason:reason.value,values:corrections.value}})
  if(!result.resolved) { failure.value=JSON.stringify(result.errors); return }
  resolveOpen.value=false; await refresh(); await loadIssues()
}) }
async function loadTables() {
  const result=await $fetch<{tables:typeof tables.value}>(`${prefix.value}/tables`,{baseURL}); tables.value=result.tables
  if(!tables.value.some(table=>table.name===selectedTable.value)) selectedTable.value=tables.value[0]?.name ?? ''
  if(selectedTable.value) await loadRows()
}
async function loadRows() { if(selectedTable.value) dataRows.value=(await $fetch<{rows:Record<string,unknown>[]}>(`${prefix.value}/rows`,{baseURL,query:{table:selectedTable.value,offset:(dataPage.value-1)*20,limit:20}})).rows }
function validate() { return perform(async()=>{ await $fetch(`${prefix.value}/validate`,{baseURL,method:'POST'}); await refresh(); emit('updated'); notice.value='Dataset Silver validé. La version est prête pour Gold.' }) }
watch([issuePage,issueState],([,filter],[,previous])=>{ if(filter!==previous && issuePage.value!==1) {issuePage.value=1;return} void perform(loadIssues) })
watch([selectedTable,dataPage],([table],[previous])=>{ if(table!==previous && dataPage.value!==1) { dataPage.value=1; return } void perform(loadRows) })
onMounted(()=>{ void perform(async()=>{
  metadata.value=await $fetch(`${prefix.value}/schema`,{baseURL}); await refresh(true)
  if(state.value?.analysis?.options) analysisOptions.value=structuredClone(toRaw(state.value.analysis.options))
  if(state.value?.config) analysisScope.value='silver'
  if(state.value?.runs[0] && ['QUEUED','RUNNING'].includes(state.value.runs[0].status)) {try { await follow() } finally {phase.value=''};return}
  step.value=state.value?.config ? String(maximum.value) : '1'
  if(step.value==='3' && state.value?.analysis && !state.value.migration && !state.value.readonly) {await $fetch(`${prefix.value}/migrations/generate`,{baseURL,method:'POST'});await refresh()}
  if(step.value==='4') await loadIssues()
  if(step.value==='6') {await loadTables();await loadDiscussion()}
}) })
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-4">
    <UAlert v-if="failure" color="error" title="Préparation Silver" :description="failure" class="max-h-48 shrink-0 overflow-y-auto whitespace-pre-wrap" role="alert" />
    <UAlert v-if="notice" color="info" :description="notice" class="shrink-0" />
    <UAlert v-if="state?.privacy_notice" color="info" title="Confidentialité des sorties Silver" :description="state.privacy_notice" class="shrink-0" />
    <UTabs :model-value="step" :items="steps" :content="false" variant="link" class="shrink-0" aria-label="Étapes Silver" @update:model-value="go(String($event))" />
    <div class="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain px-1 pt-2 pb-1" role="tabpanel" aria-label="Contenu de l’étape Silver">
      <template v-if="step==='1' && config && metadata && state">
        <div class="space-y-3">
          <p class="break-all text-xs text-muted">{{ contractPath }}</p>
          <UBadge v-if="contractEditor?.existing" :color="contractEditing ? 'warning':'success'">{{ contractEditing ? 'Contrat en cours de modification':'Contrat existant · consultation' }}</UBadge>
          <UAlert v-else color="info" title="Nouveau contrat Silver" description="Complétez le contrat relationnel global, édité par table. Sa sauvegarde reste explicite." />
          <p v-if="contractEditor?.existing && !contractEditor.saved" class="text-sm text-muted">La dernière version du contrat du modèle est chargée automatiquement. Suivant l’associe à cette version du modèle ; Modifier crée une nouvelle version du contrat.</p>
          <UTabs v-model="contractTab" :items="[{label:'Contrat',value:'contract',slot:'contract'},{label:'Validation',value:'validation',slot:'validation'}]" :unmount-on-hide="false" variant="link" aria-label="Contrat et validation Silver">
            <template #contract>
              <div class="space-y-4">
                <div class="flex flex-wrap gap-3"><input ref="contractUpload" type="file" accept=".yml,.yaml" class="hidden" @change="importContract"><UButton v-if="!state.readonly && state.state==='draft'" label="Importer un contrat YAML" color="neutral" :disabled="!contractWritable" @click="contractUpload?.click()" /><UButton v-if="contractEditor?.existing" :to="baseURL+prefix+'/contracts/download'" external label="Télécharger le contrat YAML" color="neutral" /></div>
                <SilverContractForm ref="contractForm" v-model="config" :sources="state.sources" :declarations="state.bronze_declarations" :bronze-prefill="state.bronze_prefill" :proposals="state.proposal.tables" :column-types="metadata.column_types" :postgres-types="metadata.postgres_types" :disabled="!contractWritable" version-locked />
              </div>
            </template>
            <template #validation>
              <section class="space-y-4 pt-4" aria-label="Validation du contrat Silver">
                <p class="text-sm text-muted">Validation de la structure et des choix relationnels du contrat. La simulation de l’étape 2 vérifie ensuite son application aux données.</p>
                <UButton :label="validationReport ? 'Relancer la validation':'Lancer la validation'" icon="i-lucide-list-checks" :disabled="!canCheck" :loading="busy" @click="checkContract" />
                <UAlert v-if="validationStale" color="warning" title="Validation obsolète" description="Le contrat a changé depuis ce contrôle. Relancez sa validation." />
                <UAlert v-if="validationReport" :color="validationReport.valid ? 'success':'error'" :icon="validationReport.valid ? 'i-lucide-circle-check':'i-lucide-circle-x'" :title="validationReport.valid ? 'Validation réussie':'Contrat à corriger'" :description="validationReport.message" class="whitespace-pre-wrap" />
                <p v-if="validationReport" class="text-xs text-muted">Dernier contrôle : {{ new Date(validationReport.checked_at).toLocaleString('fr-FR') }}</p>
                <p v-if="validationReport?.valid && !validationStale" class="text-xs text-muted">Validation déjà réussie : modifiez le contrat pour autoriser une nouvelle validation.</p>
              </section>
            </template>
          </UTabs>
        </div>
      </template>
      <template v-if="step==='2' && state">
        <BronzeLoadingRobot v-if="analysisPhase" :phase="analysisPhase" :version-id="versionId" stage="silver" operation="analysis" />
        <UFormField label="Données à analyser"><USelect v-model="analysisScope" :items="[{label:'Explorer les données Bronze',value:'bronze'},{label:'Simuler le contrat Silver enregistré',value:'silver',disabled:!state.config || dirty}]" :disabled="busy" class="w-full" /></UFormField>
        <UAlert v-if="analysisScope==='bronze'" color="info" title="Exploration avant le contrat" description="Analyse les valeurs présentes en Bronze pour préparer tes choix. Aucune règle Silver n’est appliquée. Ce résultat est conservé et reste distinct de la simulation requise pour la migration." />
        <UAlert v-if="!state.config || dirty" color="warning" title="Migration verrouillée" description="Enregistre les contrats Silver de toutes les tables, puis analyse leur simulation avant Migration et préparation. L’exploration Bronze reste disponible." />
        <UCard><template #header><h2 class="font-semibold">Analyses configurées</h2></template><div class="space-y-4">
          <SilverAnalysisForm ref="analysisForm" :key="analysisScope" v-model="currentAnalysisOptions" :tables="analysisTables" :disabled="editingDisabled" />
          <UButton label="Analyser toutes les données" icon="i-lucide-chart-no-axes-combined" :disabled="busy || (analysisScope==='silver' && (!state.config || dirty)) || !analysisForm?.valid || state.readonly || state.state!=='draft'" :loading="busy" @click="analyze" />
        </div></UCard>
        <UAccordion v-if="state.bronze_report" :items="[{label:'Consulter l’analyse Bronze validée',slot:'bronze'}]"><template #bronze><SilverReportTables :analysis="state.bronze_report" /></template></UAccordion><SilverReportTables v-if="displayedAnalysis" :analysis="displayedAnalysis" />
      </template>
      <UCard v-if="step==='3' && state"><template #header><h2 class="font-semibold">{{ phase ? 'Préparation du dataset Silver' : 'Revue de la migration SQL' }}</h2></template>
        <BronzeLoadingRobot v-if="phase" :phase="phase" :version-id="versionId" stage="silver" :execution-id="executionId" operation="ingestion" />
        <div v-else class="space-y-4"><p class="text-sm text-muted">Base {{ state.database_name }} · schéma {{ state.schema_name }}</p><pre v-if="state.migration" class="max-h-[55vh] overflow-auto rounded bg-elevated p-4 text-xs">{{ state.migration.sql }}</pre><UCheckbox v-if="!state.readonly && state.state==='draft'" v-model="approved" label="J’ai relu la migration et j’approuve la préparation Silver." /><UButton v-if="!state.readonly && state.runs[0]?.status==='FAILED'" label="Reprendre la préparation" color="neutral" @click="retry" /></div>
      </UCard>
      <template v-if="step==='4' && state">
        <UAlert :color="pending ? 'warning':'success'" :title="`${pending} anomalie(s) en attente`" description="Une correction doit respecter le contrat. Toute exclusion ou réintégration exige une justification ; Bronze reste intact." />
        <USelect v-model="issueState" :items="[{label:'En attente',value:'pending'},{label:'Réintégrées',value:'reintegrated'},{label:'Exclues',value:'excluded'},{label:'Toutes',value:'all'}]" :disabled="busy" aria-label="État des anomalies Silver" />
        <UCard v-for="issue in issues" :key="issue.row_id"><template #header><div class="flex flex-wrap justify-between gap-2"><h3 class="font-semibold">{{ issue.table_name }}</h3><UBadge color="neutral">{{ issue.state }}</UBadge></div></template><div class="space-y-3"><p class="break-all text-xs text-muted">Ligne {{ issue.row_id }} · origine {{ issue.sources[0]?.schema }}.{{ issue.sources[0]?.table }} n° {{ issue.sources[0]?.row_number }} · batch {{ issue.sources[0]?.batch_id }}</p><ul class="list-disc ps-5 text-sm"><li v-for="(error,index) in issue.errors" :key="index">{{ error.column }} : {{ error.message }}</li></ul><pre class="overflow-auto text-xs">{{ JSON.stringify(issue.candidate,null,2) }}</pre><UButton v-if="issue.state==='pending' && !state.readonly" label="Résoudre cette anomalie" color="neutral" :disabled="busy" @click="openIssue(issue)" /><p v-if="issue.reason" class="text-sm">Décision : {{ issue.reason }}</p></div></UCard>
        <UPagination v-if="issueTotal>20" v-model:page="issuePage" :total="issueTotal" :items-per-page="20" :disabled="busy" />
      </template>
      <template v-if="step==='5' && state"><BronzeLoadingRobot v-if="analysisPhase" :phase="analysisPhase" :version-id="versionId" stage="silver" operation="analysis" /><SilverAnalysisForm v-model="analysisOptions" :tables="config?.tables ?? []" :disabled="busy || state.readonly" /><UButton v-if="!state.readonly" label="Analyser le dataset Silver" :disabled="busy" @click="analyzeSilver" /><SilverReportTables v-if="afterAnalysis" :analysis="afterAnalysis" /></template>
      <template v-if="step==='6' && state">
        <UAlert v-if="state.state==='complete'" color="success" title="Dataset Silver validé — prêt pour Gold" />
        <UTabs :items="[{label:'Rapport',slot:'report'},{label:'Revue',slot:'review'},{label:'Questions métier',slot:'questions'}]" variant="link" aria-label="Rapport et revue Silver">
          <template #report><div class="space-y-4 pt-4">
            <UButton :to="baseURL+prefix+'/export'" external label="Exporter le dataset et ses rapports" icon="i-lucide-download" color="neutral" />
            <UCard v-for="(metric,name) in state.metrics" :key="name"><template #header><h3 class="font-semibold">{{ name }}</h3></template><div class="grid gap-3 sm:grid-cols-3"><p>Reçues : {{ metric.received }}</p><p>Retenues : {{ metric.retained }}</p><p>Copies : {{ metric.copies }}</p><p>En attente : {{ metric.pending }}</p><p>Exclues : {{ metric.excluded }}</p><p>Réintégrées : {{ metric.reintegrated }}</p></div><UBadge :color="metric.reconciled?'success':'error'" class="mt-3">{{ metric.reconciled?'Volumes réconciliés':'Écart de volumes' }}</UBadge></UCard>
            <UCard v-for="run in state.runs" :key="run.id"><p class="break-all text-sm">Run {{ run.id }} · {{ run.status }} · {{ run.phase }}</p><p class="text-xs text-muted">{{ run.created_at }} → {{ run.completed_at ?? 'en cours' }}</p><UAlert v-if="run.error" color="error" :description="run.error" /></UCard>
            <UTabs :items="[{label:'Avant — simulation',slot:'before'},{label:'Après — données retenues',slot:'after'}]" variant="link"><template #before><SilverReportTables v-if="state.analysis" :analysis="state.analysis" /></template><template #after><SilverReportTables v-if="afterAnalysis" :analysis="afterAnalysis" /></template></UTabs>
          </div></template>
          <template #questions><BronzeBusinessQuestions v-if="discussion?.report" :version-id="versionId" stage="silver" :analysis-id="discussion.report.id" :questions="discussion.report.questions" :editable="discussion.ready" exchange @updated="loadDiscussion" /></template>
          <template #review><div class="space-y-4 pt-4"><UFormField label="Table Silver — lecture seule"><USelect v-model="selectedTable" :items="tables.map(table=>({label:`${table.name} · ${table.rows} lignes`,value:table.name}))" :disabled="busy" class="w-full" /></UFormField><UAccordion v-if="selectedDefinition" :items="[{label:'Structure',slot:'structure'}]"><template #structure><UTable :data="selectedDefinition.columns" /></template></UAccordion><UTable :data="dataRows" :columns="dataColumns" /><UPagination v-if="selectedDefinition && selectedDefinition.rows>20" v-model:page="dataPage" :total="selectedDefinition.rows" :items-per-page="20" :disabled="busy" /></div></template>
        </UTabs>
      </template>
    </div>
    <div class="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-default bg-default pt-4" aria-label="Actions Silver">
      <UButton v-if="step!=='1'" label="Retour" color="neutral" :disabled="busy" @click="step=String(Number(step)-1)" /><span v-else />
      <div v-if="step==='1' && !state?.readonly && state?.state==='draft'" class="flex flex-1 flex-wrap justify-center gap-3">
        <UButton label="Modifier le contrat" icon="i-lucide-pencil" color="neutral" :disabled="!canModify" @click="modifyOpen=true" />
        <UButton label="Sauvegarder le contrat Silver" :disabled="!canSave" :loading="busy" @click="save" />
        <UButton v-if="contractEditing" label="Annuler la modification" color="neutral" variant="ghost" :disabled="busy" @click="cancelEditing" />
      </div>
      <div class="flex flex-wrap gap-3">
        <UButton v-if="step==='3' && !state?.readonly && state?.state==='draft'" label="Approuver et préparer Silver" :disabled="busy || !approved || !state?.migration || !migrationReady" @click="launch" />
        <UButton v-if="step==='6' && !state?.readonly" label="Valider le dataset Silver" :disabled="busy || !state?.can_validate" @click="validate" />
        <UButton v-if="step==='1' || (step==='2' && migrationReady) || (step==='4' && !pending) || step==='5'" label="Suivant" :disabled="busy" @click="next" />
      </div>
    </div>
    <UModal v-model:open="modifyOpen" title="Modifier le contrat" description="Choisissez la nouvelle version pour activer l’édition du contrat Silver global." :ui="{content:'sm:max-w-sm'}">
      <template #body><div class="space-y-4"><p class="text-sm text-muted">Version actuelle : {{ contractEditor?.config.version }}</p><div class="flex flex-col gap-2"><UButton v-for="choice in versionChoices" :key="choice.label" :label="`${choice.label} (${choice.version})`" color="neutral" variant="outline" class="justify-center" @click="startEditing(choice.version)" /></div><div class="flex justify-end"><UButton label="Annuler" color="neutral" variant="ghost" @click="modifyOpen=false" /></div></div></template>
    </UModal>
    <UModal v-model:open="resolveOpen" title="Résoudre l’anomalie Silver" description="Les nouvelles valeurs sont interprétées selon le contrat. Les sources Bronze restent inchangées.">
      <template #body>
        <div class="space-y-4">
          <UFormField v-for="column in issueSpec?.columns.filter(column=>column.privacy.action!=='drop') ?? []" :key="column.source_name" :label="`${column.source_name} → ${column.target_name}`">
            <div class="space-y-2"><UInput :model-value="corrections[column.source_name] ?? undefined" :disabled="busy || corrections[column.source_name]===null" placeholder="Laisser non renseigné pour conserver la source" class="w-full" @update:model-value="corrections[column.source_name]=String($event)" /><UCheckbox :model-value="corrections[column.source_name]===null" label="Définir explicitement NULL" :disabled="busy" @update:model-value="$event ? corrections[column.source_name]=null : delete corrections[column.source_name]" /></div>
          </UFormField>
          <UFormField label="Justification obligatoire" required><UTextarea v-model="reason" :disabled="busy" class="w-full" /></UFormField><UAlert v-if="failure" color="error" :description="failure" />
          <div class="flex flex-wrap justify-end gap-3"><UButton label="Exclure définitivement" color="error" :disabled="busy || !reason.trim()" @click="resolveIssue('exclude')" /><UButton label="Revalider et réintégrer" :disabled="busy || !reason.trim()" @click="resolveIssue('reintegrate')" /></div>
        </div>
      </template>
    </UModal>
  </div>
</template>
