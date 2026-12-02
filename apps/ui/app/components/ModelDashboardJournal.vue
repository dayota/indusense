<script setup lang="ts">
import type { TimelineItem } from '@nuxt/ui'
import type { DashboardHistory } from '~/types/dashboard'
import {formatDashboardDate} from '~/utils/dashboard-format'
const props=defineProps<{history:DashboardHistory[];total:number;showVersion:boolean}>()
const limit=ref(20)
watch(()=>props.history,()=>{limit.value=20})
const labels:Record<string,string>={model_created:'Modèle créé',version_created:'Version créée',status_changed:'Changement de statut',stage_validated:'Palier validé',file_staged:'Fichier téléversé',source_archived:'Source archivée',bronze_contract_saved:'Contrat Bronze enregistré',bronze_contract_loaded:'Contrat Bronze chargé',bronze_contract_validated:'Contrat Bronze contrôlé',bronze_contract_enriched:'Contrat Bronze enrichi',bronze_identities_reviewed:'Cartes d’identité validées',bronze_migration_generated:'Migration Bronze générée',bronze_migration_approved:'Migration Bronze approuvée',bronze_batch_finished:'Lot Bronze terminé',bronze_dataset_created:'Dataset Bronze créé',bronze_deep_analysis_completed:'Analyse approfondie Bronze terminée',silver_contract_saved:'Contrat Silver enregistré',silver_prepared:'Dataset Silver préparé',silver_row_resolved:'Anomalie Silver résolue',bronze_row_resolved:'Anomalie Bronze résolue',dataset_uploaded:'Dataset téléversé',dataset_reused:'Dataset réutilisé',upload_duplicate:'Doublon de fichier détecté',upload_rejected:'Téléversement refusé'}
labels.execution_log = 'Événement de traitement'
labels.bronze_business_question_added = 'Question métier ajoutée'
function description(event:DashboardHistory){
  const details=event.details
  if(event.action==='execution_log' && typeof details.message==='string')return details.message
  if(event.action==='status_changed')return `${details.from_status} → ${details.to_status}`
  return ['filename','table','stage','name','reason','decision','status'].map(key=>details[key]).filter(value=>typeof value==='string').join(' · ')
}
const items=computed<TimelineItem[]>(()=>props.history.slice(0,limit.value).map(event=>({
  date:formatDashboardDate(event.created_at),title:(props.showVersion ? `v${event.version_number} · `:'')+(labels[event.action] ?? event.action.replaceAll('_',' ')),
  description:description(event),icon:event.details.level==='error' || event.action.includes('reject') || event.action.includes('failed') ? 'i-lucide-circle-alert':'i-lucide-history'
})))
</script>

<template>
  <UCard id="dashboard-journal"><template #header><h2 class="font-semibold">Journal {{ showVersion ? 'du modèle':'de la version' }}</h2><p class="mt-1 text-xs text-muted">{{ total }} événements<span v-if="total>history.length"> · {{ history.length }} événements les plus récents disponibles ici</span></p></template>
    <div class="max-h-[70vh] space-y-4 overflow-y-auto pr-1">
      <UTimeline v-if="items.length" :items="items" :default-value="items.length-1" />
      <UEmpty v-else icon="i-lucide-history" title="Aucun événement" />
      <UButton v-if="limit<history.length" label="Afficher plus d’événements" color="neutral" variant="outline" @click="limit+=20" />
    </div>
  </UCard>
</template>
