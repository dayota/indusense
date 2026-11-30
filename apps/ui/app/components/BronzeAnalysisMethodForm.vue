<script setup lang="ts">
import type { BronzeMethodSettings,BronzeTableAnalysisSettings,BronzeAnalysisSuggestions } from '~/types/bronze-assessment'
const settings=defineModel<BronzeTableAnalysisSettings>({required:true})
type Column={target_name:string;type:string}
const props=defineProps<{columns:Column[];uniqueColumns:string[];suggestions?:BronzeAnalysisSuggestions;disabled:boolean}>()
const excluded=['IDENTIFIER','DATE','TIME','TIMESTAMP','TIMESTAMPTZ','BOOLEAN']
const methods=[
  {label:'Valeurs rares',value:'rare-frequency',parameter:'rare_frequency' as const,parameterLabel:'Fréquence rare maximale',description:'Recherche les valeurs peu fréquentes. Exclut les identifiants, dates, heures, booléens et les colonnes entièrement uniques.'},
  {label:'Quartiles / IQR',value:'iqr',parameter:'iqr' as const,parameterLabel:'Seuil IQR',description:'Repère les valeurs numériques éloignées de l’intervalle entre le premier et le troisième quartile.'},
  {label:'Médiane / MAD',value:'mad',parameter:'mad' as const,parameterLabel:'Seuil MAD',description:'Mesure l’écart à la médiane avec une dispersion robuste aux valeurs extrêmes.'},
  {label:'Écart-type / z-score',value:'zscore',parameter:'zscore' as const,parameterLabel:'Seuil z-score',description:'Mesure l’écart à la moyenne en nombre d’écarts-types.'}
]
const rows=computed(()=>[
  {name:null as string|null,label:'Réglages communs',column:null as Column|null},
  ...props.columns.map(column=>({name:column.target_name,label:column.target_name,column}))
])
function applicable(method:string,column:Column|null){
  if(column && props.suggestions?.columns[column.target_name]?.methods[method])return props.suggestions.columns[column.target_name]!.methods[method]!.applicable
  if(!column && props.suggestions)return props.columns.some(item=>props.suggestions?.columns[item.target_name]?.methods[method]?.applicable)
  return (column ? [column] : props.columns).some(item=>method==='rare-frequency'
    ? !excluded.includes(item.type) && !props.uniqueColumns.includes(item.target_name)
    : ['NUMBER','INTEGER','DECIMAL'].includes(item.type))
}
function effective(name:string|null):BronzeMethodSettings{return name===null ? settings.value : settings.value.columns[name] ?? settings.value}
function editable(name:string|null):BronzeMethodSettings{
  if(name===null)return settings.value
  if(!settings.value.columns[name]){
    const {columns,...base}=settings.value
    settings.value.columns[name]={...base,methods:[...base.methods]}
  }
  return settings.value.columns[name]!
}
function checked(name:string|null,method:string,value:boolean|string){
  const target=editable(name)
  target.methods=value===true ? [...new Set([...target.methods,method])] : target.methods.filter(item=>item!==method)
}
function parameter(name:string|null,key:Exclude<keyof BronzeMethodSettings,'methods'>,value:unknown){editable(name)[key]=Number(value)}
function proposed(name:string|null){
  const proposal=name===null ? props.suggestions?.settings : props.suggestions?.settings.columns[name]
  const value=effective(name)
  return !!proposal && ['rare_frequency','iqr','mad','zscore','max_examples'].every(key=>value[key as Exclude<keyof BronzeMethodSettings,'methods'>]===proposal[key as Exclude<keyof BronzeMethodSettings,'methods'>]) && [...value.methods].sort().join(',')===[...proposal.methods].sort().join(',')
}
function proposalText(name:string|null,method:string){
  if(name===null)return props.suggestions ? 'Réglage commun proposé : médiane des seuils applicables calculés par colonne. Les propositions individuelles restent dans les lignes de chaque colonne.' : ''
  const proposal=props.suggestions?.columns[name]?.methods[method]
  return proposal ? `Proposition : ${proposal.threshold}. ${proposal.reason}` : ''
}
</script>
<template>
  <div class="space-y-3">
    <p class="text-xs text-muted">Chaque ligne affiche les réglages effectifs d’une colonne. Modifier une cellule personnalise cette colonne ; la flèche de réinitialisation rétablit les réglages communs.</p>
    <div class="overflow-x-auto rounded-lg border border-default">
      <table class="w-full min-w-[740px] text-sm" aria-label="Configuration des analyses par colonne">
        <thead class="bg-elevated text-muted">
          <tr class="border-b border-default">
            <th scope="col" class="sticky left-0 z-10 min-w-44 bg-elevated px-3 py-3 text-left font-medium">Colonne</th>
            <th v-for="method in methods" :key="method.value" scope="col" class="px-3 py-3 text-left font-medium"><div class="flex items-center gap-1"><span>{{ method.label }}</span><UTooltip :text="method.description" :ui="{content:'max-w-sm h-auto',text:'whitespace-normal break-words overflow-visible text-clip'}"><UButton icon="i-lucide-circle-help" :aria-label="`À propos de ${method.label}`" color="neutral" variant="ghost" size="xs" /></UTooltip></div></th>
            <th scope="col" class="px-3 py-3 text-left font-medium">Exemples par groupe</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-default">
          <tr v-for="row in rows" :key="row.name ?? '__defaults__'" :aria-label="row.label" :class="row.name===null ? 'bg-elevated/40' : ''">
            <th scope="row" class="sticky left-0 z-10 bg-default px-3 py-3 text-left font-normal">
              <div class="flex items-center justify-between gap-2"><span class="font-medium">{{ row.label }}</span><UTooltip v-if="row.name!==null && settings.columns[row.name]" text="Rétablir les réglages communs"><UButton icon="i-lucide-rotate-ccw" :aria-label="`Rétablir les réglages communs de ${row.name}`" color="neutral" variant="ghost" size="xs" :disabled="disabled" @click="delete settings.columns[row.name]" /></UTooltip></div>
              <div v-if="row.column" class="mt-1 text-xs text-muted">{{ row.column.type }} · {{ proposed(row.name) ? 'Proposés' : settings.columns[row.name!] ? 'Personnalisés':'Communs' }}</div>
              <div v-if="row.column && suggestions?.columns[row.name!]" class="mt-1 text-xs text-muted">{{ suggestions.columns[row.name!]!.distinct }} distinctes · {{ suggestions.columns[row.name!]!.nulls }} NULL</div>
            </th>
            <td v-for="method in methods" :key="method.value" class="px-3 py-3">
              <div v-if="applicable(method.value,row.column)" class="flex items-center gap-2">
                <UCheckbox :model-value="effective(row.name).methods.includes(method.value)" :aria-label="`${row.label} — ${method.label}`" :disabled="disabled" @update:model-value="checked(row.name,method.value,$event)" />
                <UInput :model-value="effective(row.name)[method.parameter]" :aria-label="`${row.label} — ${method.parameterLabel}`" type="number" min="0" :max="method.value==='rare-frequency' ? 1 : undefined" :step="method.value==='rare-frequency' ? 'any' : 0.1" :disabled="disabled || !effective(row.name).methods.includes(method.value)" class="w-24" @update:model-value="parameter(row.name,method.parameter,$event)" />
                <UTooltip v-if="suggestions" :text="proposalText(row.name,method.value)" :ui="{content:'max-w-sm h-auto',text:'whitespace-normal break-words overflow-visible text-clip'}"><UButton icon="i-lucide-sparkles" :aria-label="`Proposition ${method.label} — ${row.label}`" color="neutral" variant="ghost" size="xs" /></UTooltip>
              </div>
              <UTooltip v-else :disabled="!suggestions" :text="proposalText(row.name,method.value)" :ui="{content:'max-w-sm h-auto',text:'whitespace-normal break-words overflow-visible text-clip'}"><span class="text-xs text-muted" tabindex="0">Non applicable</span></UTooltip>
            </td>
            <td class="px-3 py-3"><UInput :model-value="effective(row.name).max_examples" :aria-label="`${row.label} — Exemples par groupe`" type="number" min="1" max="200" step="1" :disabled="disabled" class="w-20" @update:model-value="parameter(row.name,'max_examples',$event)" /></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
