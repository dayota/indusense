<script setup lang="ts">
import type { BronzeValidationContext,BronzeValidationReport } from '~/types/bronze-validation'
const props=defineProps<{versionId:string;fileId:string;context:BronzeValidationContext[];report:BronzeValidationReport|null;disabled:boolean}>()
const emit=defineEmits<{working:[value:boolean]}>()
const baseURL=useApiBase()
const report=ref(props.report)
watch(()=>props.report,value=>{report.value=value})
const busy=ref(false),failure=ref('')
function stable(value:unknown):string {
  return JSON.stringify(value,(_,item)=>item && typeof item==='object' && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([left],[right])=>left.localeCompare(right))) : item)
}
const contractsChanged=computed(()=>!!report.value && stable(report.value.context)!==stable(props.context))
const stale=computed(()=>!!report.value && (report.value.stale || contractsChanged.value))
const canRun=computed(()=>!report.value || !report.value.valid || contractsChanged.value)
const statusLabels={passed:'Réussi',failed:'Échec',blocked:'Non exécuté — prérequis invalide',not_applicable:'Sans objet (CSV)'}
async function run() {
  if(busy.value || props.disabled || !canRun.value)return
  busy.value=true;failure.value='';emit('working',true)
  try {
    report.value=await $fetch<BronzeValidationReport>(`/model-versions/${props.versionId}/bronze/files/${props.fileId}/validate`,{baseURL,method:'POST',body:{files:props.context.map(file=>({id:file.id,configs:file.configs}))}})
  } catch(error) {
    const detail=(error as {data?:{detail?:unknown}}).data?.detail
    failure.value=typeof detail==='string' ? detail : 'La validation n’a pas pu être exécutée.'
  } finally {busy.value=false;emit('working',false)}
}
</script>

<template>
  <section class="space-y-4 pt-4" aria-label="Validation du fichier Bronze">
    <UAlert v-if="failure" color="error" title="Validation indisponible" :description="failure" />
    <UAlert v-if="stale" color="warning" title="Validation obsolète" description="Les contrats, les sources ou les validateurs ont changé. Les résultats ci-dessous correspondent à la précédente exécution. La relance est autorisée après modification du contrat ou après un échec." />
    <p v-if="!report" class="text-sm text-muted">Aucun rapport de validation détaillée n’a encore été enregistré pour ce fichier.</p>
    <div class="flex flex-wrap items-center justify-between gap-3">
      <UButton :label="report ? 'Relancer la validation' : 'Lancer la validation'" icon="i-lucide-list-checks" :loading="busy" :disabled="disabled || busy || !canRun || !context.length || context.some(file=>!file.configs.length)" @click="run" />
      <p v-if="report" class="text-xs text-muted">Dernière validation : {{ new Date(report.validated_at).toLocaleString('fr-FR') }}</p>
    </div>
    <p v-if="report && !canRun" class="text-xs text-muted">Validation déjà réussie : modifiez le contrat pour autoriser une nouvelle validation.</p>
    <UAlert v-if="report && !stale" :color="report.valid ? 'success':'error'" :title="report.valid ? 'Validation réussie' : 'Validation en échec ou incomplète'" />
    <ul v-if="report" class="space-y-3" aria-label="Résultats des dix validateurs Bronze">
      <li v-for="check in report.checks" :key="check.rule" class="space-y-2 rounded-lg border border-default p-3">
        <div class="flex items-start gap-3">
          <UIcon :name="check.status==='passed' ? 'i-lucide-circle-check' : check.status==='not_applicable' ? 'i-lucide-minus' : 'i-lucide-circle-x'" :class="check.status==='passed' ? 'text-success' : check.status==='not_applicable' ? 'text-muted' : 'text-error'" class="mt-0.5 size-5 shrink-0" aria-hidden="true" />
          <div class="min-w-0 flex-1"><p class="text-sm font-medium">{{ check.rule }}. {{ check.label }}</p><p class="text-xs text-muted">{{ statusLabels[check.status] }}{{ check.detail ? ' — '+check.detail : '' }}</p></div>
        </div>
        <ul v-if="check.errors.length" class="space-y-2 pl-8 text-sm text-error"><li v-for="(error,index) in check.errors" :key="index"><code class="break-all text-xs">{{ error.location }}</code><p class="whitespace-pre-wrap break-words">{{ error.message }}</p></li></ul>
      </li>
    </ul>
  </section>
</template>
