<script setup lang="ts">
import type { BronzeAssessment,BronzeBusinessQuestion } from '~/types/bronze-assessment'
const props=defineProps<{versionId:string;analysisId:string;questions:BronzeBusinessQuestion[];editable:boolean;exchange?:boolean;stage?:'bronze'|'silver';table?:string;columns?:string[];allowCreate?:boolean}>()
const emit=defineEmits<{updated:[]}>()
const baseURL=useApiBase()
const prefix=computed(()=>`/model-versions/${props.versionId}/${props.stage==='silver' ? 'silver/v2':'bronze'}/questions`)
const drafts=ref<Record<string,string>>({})
const busy=ref(false),failure=ref(''),notice=ref('')
const input=ref<HTMLInputElement|null>(null)
const showDismissed=ref(false),dismissOpen=ref(false)
const createOpen=ref(false),newQuestion=ref(''),newColumn=ref('table')
const columnOptions=computed(()=>[{label:'Toute la table',value:'table'},...(props.columns ?? []).map(name=>({label:name,value:'column:'+name}))])
const dismissTarget=ref<BronzeBusinessQuestion|null>(null),justification=ref('')
const visibleQuestions=computed(()=>props.questions.filter(question=>showDismissed.value || !question.dismissed))
const dismissedCount=computed(()=>props.questions.filter(question=>question.dismissed).length)
const selected=ref<BronzeBusinessQuestion|null>(null)
const sampleOpen=ref(false),sampleBusy=ref(false)
const samples=ref<{row_id:string;values:Record<string,unknown>;source_values:Record<string,unknown>;sources:unknown[]}[]>([])
const sampleFailure=ref('')
watch(()=>props.questions,questions=>{drafts.value=Object.fromEntries(questions.map(question=>[question.id,question.answer]))},{immediate:true})
const changed=computed(()=>props.questions.filter(question=>!question.dismissed && drafts.value[question.id]!==question.answer))
function requestCreate(){newQuestion.value='';newColumn.value='table';failure.value='';createOpen.value=true}
async function createQuestion(){
  if(!props.table || !newQuestion.value.trim() || busy.value)return
  busy.value=true;failure.value='';notice.value=''
  try{
    await $fetch<BronzeAssessment>(prefix.value,{baseURL,method:'POST',body:{analysis_id:props.analysisId,table:props.table,column:newColumn.value==='table'?null:newColumn.value.slice(7),question:newQuestion.value.trim()}})
    createOpen.value=false;emit('updated');notice.value='Question métier ajoutée. Elle sera conservée lors des prochaines analyses et incluse dans les rapports.'
  }catch(error){failure.value=errorMessage(error)}finally{busy.value=false}
}
function requestDismiss(question:BronzeBusinessQuestion){dismissTarget.value=question;justification.value=question.answer;dismissOpen.value=true}
async function dismissQuestion(){
  const question=dismissTarget.value;if(!question || !justification.value.trim())return
  busy.value=true;failure.value='';notice.value=''
  try{
    const state=await $fetch<BronzeAssessment>(`${prefix.value}/answers`,{baseURL,method:'POST',body:{analysis_id:props.analysisId,answers:[{id:question.id,answer:justification.value.trim(),revision:question.answer_revision,dismissed:true}]}})
    emit('updated');dismissOpen.value=false;notice.value='Question supprimée de la liste active. Sa justification est conservée en réponse.'
  }catch(error){failure.value=errorMessage(error)}finally{busy.value=false}
}
function errorMessage(error:unknown){const detail=(error as {data?:{detail?:unknown}}).data?.detail;return typeof detail==='string'?detail:'La demande a échoué.'}
async function save(){
  busy.value=true;failure.value='';notice.value=''
  try{
    const state=await $fetch<BronzeAssessment>(`${prefix.value}/answers`,{baseURL,method:'POST',body:{analysis_id:props.analysisId,answers:changed.value.map(question=>({id:question.id,answer:drafts.value[question.id],revision:question.answer_revision}))}})
    emit('updated');notice.value='Réponses enregistrées.'
  }catch(error){failure.value=errorMessage(error)}finally{busy.value=false}
}
async function importFile(event:Event){
  const file=(event.target as HTMLInputElement).files?.[0];if(!file)return
  busy.value=true;failure.value='';notice.value=''
  try{
    const data=new FormData();data.append('file',file)
    const state=await $fetch<BronzeAssessment>(`${prefix.value}/import`,{baseURL,method:'POST',body:data})
    emit('updated');notice.value='Réponses importées et enregistrées.'
  }catch(error){failure.value=errorMessage(error)}finally{busy.value=false;if(input.value)input.value.value=''}
}
async function showSamples(question:BronzeBusinessQuestion){
  selected.value=question;sampleOpen.value=true;sampleBusy.value=true;sampleFailure.value='';samples.value=[]
  try{const result=await $fetch<{rows:typeof samples.value}>(`${prefix.value}/${question.id}/samples`,{baseURL});samples.value=result.rows}
  catch(error){sampleFailure.value=errorMessage(error)}finally{sampleBusy.value=false}
}
</script>

<template>
  <div class="space-y-4">
    <UAlert v-if="failure" color="error" :description="failure" />
    <UAlert v-if="notice" color="success" :description="notice" />
    <div v-if="exchange" class="flex flex-wrap gap-3">
      <UButton :to="baseURL+prefix+'/export'" external label="Questions métier — JSON" icon="i-lucide-download" color="neutral" :disabled="!editable" />
      <UButton :to="baseURL+prefix+'/export?format=pdf'" external label="Questions métier — PDF remplissable" icon="i-lucide-file-text" color="neutral" :disabled="!editable" />
      <UButton :to="baseURL+prefix+'/export?format=md'" external label="Questions métier — Markdown" icon="i-lucide-file-text" color="neutral" :disabled="!editable" />
      <UButton label="Importer les réponses métier — JSON, PDF ou Markdown" icon="i-lucide-upload" color="neutral" :disabled="busy || !editable || !!changed.length" @click="input?.click()" />
      <input ref="input" type="file" accept=".json,.pdf,.md,.markdown,application/json,application/pdf,text/markdown" class="hidden" aria-label="Fichier de réponses métier" @change="importFile">
    </div>
    <p class="text-sm text-muted">Les réponses documentent les décisions métier ; elles ne modifient pas les données Bronze.</p>
    <UButton v-if="allowCreate && table && stage!=='silver'" label="Ajouter une question métier" icon="i-lucide-plus" :disabled="busy || !editable || !!changed.length" @click="requestCreate" />
    <UCheckbox v-if="dismissedCount" v-model="showDismissed" :label="`Afficher les questions supprimées (${dismissedCount})`" />
    <p v-if="changed.length" class="text-xs text-muted">Enregistrez les réponses en cours avant d’ajouter ou de supprimer une question.</p>
    <UCard v-for="(question,index) in visibleQuestions" :key="question.id">
      <div class="space-y-3">
        <div class="flex flex-wrap items-center gap-2"><h3 class="font-medium">{{ index+1 }}. {{ question.table }} / {{ question.column }}</h3><UBadge color="neutral" variant="soft">{{ question.reason }}</UBadge><UBadge v-if="question.count!==null" color="neutral" variant="outline">{{ question.count }} observations</UBadge></div>
        <p class="text-sm">{{ question.question }}</p>
        <UBadge v-if="question.dismissed" color="neutral">Question supprimée</UBadge>
        <UButton :label="question.origin==='manual' ? 'Voir un échantillon de la table':'Voir l’échantillon concerné'" icon="i-lucide-eye" variant="ghost" color="neutral" :disabled="!editable || busy" @click="showSamples(question)" />
        <UFormField :label="question.dismissed ? 'Justification de la suppression (enregistrée en réponse)' : 'Réponse de l’équipe métier'"><UTextarea v-model="drafts[question.id]" :rows="3" :maxlength="20000" :disabled="!editable || busy || question.dismissed" placeholder="Réponse, explication ou décision de l’équipe métier…" class="w-full" /></UFormField>
        <p v-if="question.answered_at" class="text-xs text-muted">Enregistrée le {{ new Date(question.answered_at).toLocaleString('fr-FR',{timeZone:'Europe/Paris'}) }} · Révision {{ question.answer_revision }}</p>
        <UButton v-if="!question.dismissed" label="Supprimer la question" icon="i-lucide-trash-2" color="error" variant="ghost" :disabled="busy || !editable || !!changed.length" @click="requestDismiss(question)" />
      </div>
    </UCard>
    <p v-if="!visibleQuestions.length" class="text-sm text-muted">Aucune question active pour cette analyse.</p>
    <UButton v-if="questions.length" label="Enregistrer les réponses" icon="i-lucide-save" :loading="busy" :disabled="busy || !editable || !changed.length" @click="save" />
    <UModal v-model:open="createOpen" title="Ajouter une question métier" :dismissible="!busy">
      <template #body><div class="space-y-4"><UFormField label="Table"><UInput :model-value="table" disabled class="w-full" /></UFormField><UFormField label="Colonne concernée (facultative)"><USelect v-model="newColumn" :items="columnOptions" :disabled="busy" class="w-full" /></UFormField><UFormField label="Question à l’équipe métier" required><UTextarea v-model="newQuestion" :rows="5" :maxlength="4000" :disabled="busy" placeholder="Quel point souhaitez-vous faire préciser ou valider par l’équipe métier ?" class="w-full" /></UFormField><p class="text-xs text-muted">La question sera rattachée à cette version et conservée lors des relances d’analyse. Aucun nombre d’observations n’est déduit automatiquement.</p><UAlert v-if="failure" color="error" :description="failure" /></div></template>
      <template #footer><UButton label="Annuler" color="neutral" variant="outline" :disabled="busy" @click="createOpen=false" /><UButton label="Enregistrer la question" icon="i-lucide-save" :loading="busy" :disabled="busy || !newQuestion.trim()" @click="createQuestion" /></template>
    </UModal>
    <UModal v-model:open="dismissOpen" title="Supprimer la question métier" :dismissible="!busy">
      <template #body><div class="space-y-4"><p class="text-sm">{{ dismissTarget?.question }}</p><p class="text-sm text-muted">La question sera masquée de la liste active. La justification sera enregistrée comme réponse et conservée dans l’historique et les rapports.</p><UFormField label="Justification de la suppression" required><UTextarea v-model="justification" :rows="4" :maxlength="20000" :disabled="busy" placeholder="Pourquoi cette question doit-elle être supprimée ?" class="w-full" /></UFormField><UAlert v-if="failure" color="error" :description="failure" /></div></template>
      <template #footer><UButton label="Annuler" color="neutral" variant="outline" :disabled="busy" @click="dismissOpen=false" /><UButton label="Confirmer la suppression" color="error" :disabled="busy || !justification.trim()" :loading="busy" @click="dismissQuestion" /></template>
    </UModal>
    <UModal v-model:open="sampleOpen" :title="selected ? `Échantillon — ${selected.table} / ${selected.column}`:'Échantillon'" :ui="{content:'max-w-6xl',body:'max-h-[70vh] overflow-auto'}">
      <template #body>
        <UProgress v-if="sampleBusy" />
        <UAlert v-else-if="sampleFailure" color="error" :description="sampleFailure" />
        <div v-else class="space-y-4"><p class="text-sm text-muted">Échantillon limité à 20 lignes en lecture seule. Les valeurs sources et typées permettent de comparer les données avant et après conversion.</p><UAlert v-if="selected?.origin==='manual'" color="info" description="Aperçu de la table : ces lignes ne sont pas filtrées par une anomalie et ne prouvent pas qu’elles sont toutes concernées par la question." /><p v-if="!samples.length" class="text-sm">Aucune ligne disponible dans les exemples conservés pour cette méthode.</p><UCard v-for="row in samples" :key="row.row_id"><p class="mb-2 break-all text-xs text-muted">{{ row.row_id }}</p><UTable :data="Object.keys(row.values).map(column=>({Colonne:column,'Valeur source':row.source_values[column],'Valeur typée':row.values[column]}))" /></UCard></div>
      </template>
    </UModal>
  </div>
</template>
