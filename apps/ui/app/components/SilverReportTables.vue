<script setup lang="ts">
import type { SilverAnalysis } from '~/types/silver'
const props=defineProps<{analysis:SilverAnalysis}>()
const selected=ref(Object.keys(props.analysis.tables)[0] ?? '')
const column=ref('')
watch(selected,()=>column.value='')
const tabs=computed(()=>Object.keys(props.analysis.tables).map(name=>({label:name,value:name})))
const columns=computed(()=>[{label:'Vue d’ensemble',value:''},...Object.keys(props.analysis.tables[selected.value]?.columns ?? {}).map(name=>({label:name,value:name}))])
const filtered=computed<SilverAnalysis>(()=>{
  const table=props.analysis.tables[selected.value]
  return {...props.analysis,tables:table ? {[selected.value]:{...table,columns:column.value ? {[column.value]:table.columns[column.value]!}:table.columns}}:{},
    methods:props.analysis.methods.filter(method=>method.table===selected.value && (!column.value || method.column===column.value)),correlations:column.value?[]:props.analysis.correlations.filter(item=>item.table===selected.value)}
})
</script>
<template><div class="space-y-4"><UTabs v-model="selected" :items="tabs" :content="false" variant="link" :ui="{list:'flex-wrap justify-start'}" aria-label="Tables du rapport Silver" /><div class="grid items-start gap-4 md:grid-cols-[12rem_minmax(0,1fr)]"><UTabs v-model="column" :items="columns" :content="false" orientation="vertical" variant="pill" :ui="{list:'w-full',trigger:'justify-start',label:'whitespace-normal break-words'}" aria-label="Colonnes du rapport Silver" /><SilverAnalysisView :analysis="filtered" /></div></div></template>
