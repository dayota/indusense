<script setup lang="ts">
import type { BronzeAssessment } from '~/types/bronze-assessment'
import type { BronzeContractConfig } from '~/types/contract'
import type { SilverAnalysis } from '~/types/silver'
const props=defineProps<{analysis:NonNullable<BronzeAssessment['report']>;config:BronzeContractConfig;showContract?:boolean}>()
const active=ref('table')
const name=computed(()=>props.config.target.table)
const table=computed(()=>props.analysis.tables[name.value])
const columns=computed(()=>props.config.columns.filter(column=>!!table.value?.columns[column.target_name]))
const tabs=computed(()=>[
  {label:name.value,value:'table',slot:'general',icon:'i-lucide-table-2'},
  ...columns.value.map(column=>({label:column.target_name,value:`column:${column.target_name}`,slot:'column',icon:'i-lucide-columns-3'})),
  ...(props.showContract ? (props.config.derived_columns ?? []).map(column=>({label:`${column.target_name} (dérivée)`,value:`derived:${column.target_name}`,slot:'derived',icon:'i-lucide-git-merge'})) : [])
])
const selected=computed(()=>columns.value.find(column=>`column:${column.target_name}`===active.value))
const derived=computed(()=>props.config.derived_columns?.find(column=>`derived:${column.target_name}`===active.value))
const generalAnalysis=computed<SilverAnalysis>(()=>({...props.analysis,tables:{},methods:props.analysis.methods.filter(method=>method.table===name.value && method.method==='missing-values'),correlations:props.analysis.correlations.filter(matrix=>matrix.table===name.value)}))
const columnAnalysis=computed<SilverAnalysis|null>(()=>{
  const column=selected.value?.target_name,stats=table.value
  if(!column || !stats || !stats.columns[column])return null
  const methods=props.analysis.methods.filter(method=>method.table===name.value && (method.column===column || method.method==='missing-values')).map(method=>{
    if(method.method!=='missing-values')return method
    return {...method,column,groups:method.groups.map(group=>{
      const counters=group.missing_columns?.find(item=>item.column===column)
      const examples=(group.missing_examples ?? []).filter(item=>!!item.reasons[column]).map(item=>({...item,values:{[column]:item.values[column]},reasons:{[column]:item.reasons[column]!}}))
      return {...group,affected_rows:counters?.affected ?? 0,affected_ratio:counters?.missing_ratio ?? 0,
        missing_columns:counters ? [counters] : [],
        missing_patterns:counters?.affected ? [{columns:[column],count:counters.affected,ratio:counters.missing_ratio}] : [],
        missing_examples:examples,examples_limited:(counters?.affected ?? 0)>examples.length}
    })}
  })
  return {...props.analysis,tables:{[name.value]:{...stats,columns:{[column]:stats.columns[column]}}},methods,correlations:[]}
})
</script>

<template>
  <div class="min-w-0">
  <UTabs v-model="active" :items="tabs" variant="link" orientation="horizontal" :ui="{ root:'w-full min-w-0 flex-col items-stretch gap-4', list:'w-full min-w-0 shrink-0 flex-wrap gap-1 overflow-visible', indicator:'hidden', trigger:'h-auto max-w-full min-w-0 flex-none justify-start text-left data-[state=active]:bg-primary/10', label:'whitespace-normal [overflow-wrap:anywhere] overflow-visible text-clip', content:'w-full min-w-0' }" aria-label="Résultats de la table et de ses colonnes">
    <template #general>
      <div v-if="table" class="space-y-5">
        <UCard><template #header><h3 class="font-semibold">Informations générales — {{ name }}</h3></template>
          <div class="space-y-5">
            <dl class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <div><dt class="text-xs text-muted">Lignes</dt><dd class="font-semibold">{{ table.rows.toLocaleString('fr-FR') }}</dd></div>
              <div><dt class="text-xs text-muted">Colonnes</dt><dd class="font-semibold">{{ columns.length }}</dd></div>
              <div><dt class="text-xs text-muted">Doublons exacts</dt><dd class="font-semibold">{{ table.exact_duplicate_rows?.toLocaleString('fr-FR') ?? '—' }}</dd></div>
              <div><dt class="text-xs text-muted">Lignes distinctes brutes</dt><dd class="font-semibold">{{ table.raw_distinct_rows?.toLocaleString('fr-FR') ?? '—' }}</dd></div>
              <div><dt class="text-xs text-muted">Lignes distinctes typées</dt><dd class="font-semibold">{{ table.distinct_rows?.toLocaleString('fr-FR') ?? '—' }}</dd></div>
              <div><dt class="text-xs text-muted">Contrat</dt><dd class="font-semibold">{{ config.version }}</dd></div>
            </dl>
            <div><p class="text-xs text-muted">Description de la table</p><p class="whitespace-pre-wrap text-sm">{{ config.description || 'Aucune description' }}</p></div>
            <p class="break-all text-xs text-muted">Source : {{ config.source.path }}{{ config.source.table ? ` · ${config.source.table}` : '' }}</p>
          </div>
        </UCard>
        <UCard><template #header><h3 class="font-semibold">Vue d’ensemble des colonnes</h3></template><UTable :data="columns.map(column=>({Colonne:column.target_name,Type:column.type,'Valeurs distinctes':table!.columns[column.target_name]!.distinct,'NULL':table!.columns[column.target_name]!.output_nulls,'Incompatibilités':table!.columns[column.target_name]!.conversion_errors}))" /></UCard>
        <UCard v-if="showContract"><template #header><h3 class="font-semibold">Contrat de la table</h3></template><dl class="grid gap-3 sm:grid-cols-2"><div><dt class="text-xs text-muted">Clé métier</dt><dd>{{ config.target.natural_key.join(', ') }}</dd></div><div><dt class="text-xs text-muted">Timezone</dt><dd>{{ config.timezone }}</dd></div><div><dt class="text-xs text-muted">Colonnes dérivées déclarées</dt><dd>{{ config.derived_columns?.length ?? 0 }}</dd></div></dl></UCard>
        <SilverAnalysisView :analysis="generalAnalysis" hide-intro />
      </div>
    </template>
    <template #column>
      <div v-if="selected && columnAnalysis" class="space-y-4">
        <div class="flex flex-wrap items-center gap-2"><h3 class="font-semibold">{{ selected.target_name }}</h3><UBadge color="neutral" variant="subtle">{{ selected.type }}</UBadge></div>
        <p v-if="selected.description" class="whitespace-pre-wrap text-sm text-muted">{{ selected.description }}</p>
        <UCard v-if="showContract"><template #header><h3 class="font-semibold">Définition dans le contrat</h3></template><dl class="grid gap-3 sm:grid-cols-2"><div><dt class="text-xs text-muted">Colonne source</dt><dd>{{ selected.source_name }}</dd></div><div><dt class="text-xs text-muted">Type PostgreSQL Silver</dt><dd>{{ selected.silver_type }}</dd></div><div><dt class="text-xs text-muted">Valeur nulle autorisée en Silver</dt><dd>{{ selected.nullable ? 'Oui':'Non' }}</dd></div><div v-if="selected.unit"><dt class="text-xs text-muted">Unité</dt><dd>{{ selected.unit }}</dd></div></dl></UCard>
        <SilverAnalysisView :analysis="columnAnalysis" hide-intro />
      </div>
    </template>
    <template #derived>
      <UCard v-if="derived"><template #header><h3 class="font-semibold">{{ derived.target_name }} — colonne dérivée à produire en Silver</h3></template><div class="space-y-4"><p class="whitespace-pre-wrap text-sm">{{ derived.description || 'Aucune description' }}</p><dl class="grid gap-3 sm:grid-cols-2"><div><dt class="text-xs text-muted">Opération</dt><dd>{{ derived.operation }}</dd></div><div><dt class="text-xs text-muted">Colonnes d’entrée</dt><dd>{{ derived.operate_on_columns.join(', ') }}</dd></div><div><dt class="text-xs text-muted">Type PostgreSQL Silver</dt><dd>{{ derived.silver_type }}</dd></div></dl><div v-if="derived.parameters"><p class="text-xs text-muted">Paramètres déclarés</p><pre class="overflow-auto text-sm">{{ JSON.stringify(derived.parameters,null,2) }}</pre></div></div></UCard>
    </template>
  </UTabs>
  </div>
</template>
