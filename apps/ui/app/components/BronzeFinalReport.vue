<script setup lang="ts">
import type { BronzeAssessment } from '~/types/bronze-assessment'
const props=defineProps<{versionId:string;state:BronzeAssessment}>()
const emit=defineEmits<{updated:[]}>()
const baseURL=useApiBase()
const prefix=computed(()=>`/model-versions/${props.versionId}/bronze`)
const active=ref('summary')
const tables=computed(()=>props.state.files.flatMap(file=>file.configs))
const tabs=computed(()=>[
  {label:'Synthèse',value:'summary',slot:'summary',icon:'i-lucide-chart-no-axes-combined'},
  ...tables.value.map(config=>({label:config.target.table,value:`table:${config.target.table}`,slot:'table',icon:'i-lucide-table-2'})),
  {label:'Questions métier',value:'questions',slot:'questions',icon:'i-lucide-messages-square'}
])
const selected=computed(()=>tables.value.find(config=>`table:${config.target.table}`===active.value))
</script>

<template>
  <div v-if="state.report" class="space-y-4">
    <div class="flex flex-wrap gap-3"><UButton :to="baseURL+prefix+'/deep-analysis/export?format=md'" external label="Télécharger le rapport final Markdown" icon="i-lucide-download" color="neutral" /><UButton :to="baseURL+prefix+'/deep-analysis/export?format=json'" external label="Télécharger le rapport final JSON" icon="i-lucide-download" color="neutral" /></div>
    <UTabs v-model="active" :items="tabs" variant="link" orientation="horizontal" :ui="{ root:'w-full min-w-0 items-stretch', list:'w-full min-w-0 flex-wrap justify-start gap-1 overflow-visible', indicator:'hidden', trigger:'h-auto max-w-full min-w-0 flex-none justify-start text-left data-[state=active]:bg-primary/10', label:'whitespace-normal [overflow-wrap:anywhere] overflow-visible text-clip', content:'pt-4 w-full min-w-0' }" aria-label="Rapports finaux Bronze par table">
      <template #summary>
        <UCard><template #header><h2 class="font-semibold">Synthèse finale Bronze</h2></template>
          <p class="mb-3 text-sm text-muted">Analyse du {{ new Date(state.report.analyzed_at).toLocaleString('fr-FR',{timeZone:'Europe/Paris'}) }} · Révision descriptive {{ state.revision }}</p>
          <UTable :data="Object.entries(state.report.tables).map(([name,table])=>({Table:name,Lignes:table.rows,'Lignes distinctes brutes':table.raw_distinct_rows,'Lignes distinctes typées':table.distinct_rows,'Doublons exacts':table.exact_duplicate_rows}))" />
        </UCard>
      </template>
      <template #table>
        <BronzeAnalysisResults v-if="selected" :key="selected.target.table" :analysis="state.report" :config="selected" show-contract />
      </template>
      <template #questions>
        <UCard><template #header><h2 class="font-semibold">Questions à l’équipe métier — toutes les tables</h2></template><BronzeBusinessQuestions :version-id="versionId" :analysis-id="state.report.id" :questions="state.report.questions" :editable="state.ready" exchange @updated="emit('updated')" /></UCard>
      </template>
    </UTabs>
  </div>
</template>
