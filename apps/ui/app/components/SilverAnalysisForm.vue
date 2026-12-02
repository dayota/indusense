<script setup lang="ts">
import type { SilverConfig, SilverAnalysisOptions } from '~/types/silver'
const options = defineModel<SilverAnalysisOptions>({required:true})
const props = defineProps<{ tables:SilverConfig['tables']; disabled:boolean }>()
const methods = [
  {label:'Couverture et trous temporels',value:'gaps',help:'Mesure les intervalles et coupures selon la cadence attendue explicitement déclarée.'},
  {label:'MAD locale passée',value:'local-mad',help:'Compare une mesure au voisinage strictement passé dans une fenêtre et un groupe déclarés.'},
  {label:'Isolation Forest',value:'isolation-forest',help:'Apprend une référence multivariée sur une période choisie puis signale les combinaisons rares hors de cette référence.'},
  {label:'LOF — nouveauté',value:'lof',help:'Compare la densité locale de nouvelles lignes à une période de référence. Échelle et voisinage doivent être explicités.'},
  {label:'Histogramme',value:'histogram',help:'Répartit les valeurs numériques en classes pour visualiser leur distribution, les concentrations et les écarts.'},
  {label:'Quartiles / IQR',value:'iqr',help:'Compare les valeurs à l’intervalle contenant les 50 % centraux des données. Sert à repérer des valeurs atypiques selon le seuil choisi.'},
  {label:'Médiane / MAD',value:'mad',help:'Mesure l’écart à la médiane à partir des écarts absolus médians. Sert à repérer des valeurs atypiques en limitant l’influence des valeurs extrêmes.'},
  {label:'Écart-type / z-score',value:'zscore',help:'Exprime la distance à la moyenne en nombre d’écarts-types. Sert à signaler les valeurs éloignées ; son interprétation dépend de la distribution.'},
  {label:'Fréquence des valeurs rares',value:'rare-frequency',help:'Compte la fréquence de chaque valeur et signale celles sous le seuil choisi. Aide à repérer des catégories rares ou de possibles erreurs de saisie.'},
  {label:'Série temporelle',value:'timeseries',help:'Représente une mesure dans le temps. Aide à observer les tendances, les variations et les ruptures ; exige une colonne temporelle avec fuseau.'},
  {label:'Nuage de points',value:'scatter',help:'Place deux variables numériques sur deux axes. Aide à visualiser leurs relations, des groupes de points et des observations atypiques.'},
  {label:'Recherche des valeurs manquantes',value:'missing-values',help:'Compte les NULL, textes vides, espaces seuls, marqueurs déclarés et incompatibilités de conversion. Permet de consulter les lignes concernées et les absences simultanées entre colonnes, sans modifier les données.'},
]
const correlations = [
  {label:'Pearson',help:'Mesure la relation linéaire entre deux variables numériques, de −1 à +1. Aide à repérer une évolution conjointe ; une corrélation ne prouve pas une causalité.'},
  {label:'Spearman',help:'Compare les rangs des valeurs, de −1 à +1. Repère une relation croissante ou décroissante, même non linéaire ; une corrélation ne prouve pas une causalité.'},
]
const tooltipUi = {
  content:'h-auto max-w-xs',
  text:'whitespace-normal break-words overflow-visible text-clip',
}
function columns(name:string) { const table=props.tables.find(table=>table.name===name);return table ? [...table.columns,...table.derived_columns].filter(column=>column.privacy.action!=='drop').map(column=>column.target_name) : [] }
function addMethod() { options.value.methods.push({table:'',column:'',method:'',parameters:{},group_by:[]}) }
function addCorrelation() { options.value.correlations.push({table:'',columns:[],group_by:[]}) }
const initialParameters:Record<string,()=>Record<string,unknown>> = {
  histogram:()=>({bins:20}),
  gaps:()=>({expected_seconds:3600,max_gap_seconds:7200}),
  'local-mad':()=>({window_seconds:3600,min_points:5,threshold:3.5}),
  'isolation-forest':()=>({columns:[],scale:'none',contamination:0.01,random_state:42,estimators:100}),
  lof:()=>({columns:[],scale:'none',contamination:0.01,neighbors:20}),
  iqr:()=>({threshold:1.5}),
  mad:()=>({threshold:3.5}),
  zscore:()=>({threshold:3}),
  'rare-frequency':()=>({threshold:0.01}),
  timeseries:()=>({max_points:500}),
  scatter:()=>({max_points:500}),
  'missing-values':()=>({max_examples:50,compare_columns:[],null_markers:[]}),
}
function prefillParameters(item:SilverAnalysisOptions['methods'][number]) {
  if(!item.table || !item.column || !item.method)return
  item.parameters={...initialParameters[item.method]?.(),...item.parameters}
}
function resetMethod(item:SilverAnalysisOptions['methods'][number]) {
  item.parameters={}
  prefillParameters(item)
}
function resetTable(item:SilverAnalysisOptions['methods'][number]) { item.column='';item.group_by=[];resetMethod(item) }
const valid = computed(() => options.value.methods.every(item=>{
  if(!item.table || !item.column || !item.method)return false
  const p=item.parameters
  if(item.method==='gaps')return Number(p.expected_seconds)>0 && Number(p.max_gap_seconds)>0
  if(item.method==='local-mad')return !!p.time_column && Number(p.window_seconds)>0 && Number(p.min_points)>=2 && Number(p.threshold)>0
  if(['isolation-forest','lof'].includes(item.method))return Array.isArray(p.columns) && p.columns.length>0 && !!p.time_column && !!p.reference_start && !!p.reference_end && Number(p.contamination)>0
  if(item.method==='missing-values')return Array.isArray(p.compare_columns) && Array.isArray(p.null_markers) && Number.isInteger(p.max_examples) && Number(p.max_examples)>=1 && Number(p.max_examples)<=200
  if(item.method==='histogram')return Number.isInteger(p.bins) && Number(p.bins)>=1 && Number(p.bins)<=100
  if(['timeseries','scatter'].includes(item.method))return !!p[item.method==='timeseries'?'time_column':'x_column'] && Number.isInteger(p.max_points) && Number(p.max_points)>=2 && Number(p.max_points)<=2000
  return typeof p.threshold==='number' && Number.isFinite(p.threshold) && p.threshold>0 && (item.method!=='rare-frequency' || p.threshold<=1)
}) && options.value.correlations.every(item=>item.table && item.columns.length>=2))
defineExpose({valid})
</script>

<template>
  <div class="space-y-5">
    <section class="space-y-3" aria-label="Méthodes d’analyse configurées">
      <h3 class="font-semibold">Méthodes d’analyse</h3>
      <p v-if="!options.methods.length" class="text-sm text-muted">Aucune méthode supplémentaire configurée. Les statistiques descriptives restent calculées sur toutes les données.</p>
      <div v-for="(item,index) in options.methods" :key="index" class="space-y-3 rounded-lg border border-default p-4" role="group" :aria-label="`Analyse ${index + 1}`">
        <h4 class="font-medium">Analyse {{ index + 1 }}</h4>
        <div class="grid gap-3 md:grid-cols-3">
          <UFormField label="Table analysée" required><USelect v-model="item.table" :items="tables.map(table=>table.name)" :disabled="disabled" placeholder="Choisir" class="w-full" @update:model-value="resetTable(item)" /></UFormField>
          <UFormField label="Colonne analysée" required><USelect v-model="item.column" :items="columns(item.table)" :disabled="disabled || !item.table" placeholder="Choisir" class="w-full" @update:model-value="prefillParameters(item)" /></UFormField>
          <UFormField label="Méthode d’analyse" required>
            <UTooltip :text="methods.find(method=>method.value===item.method)?.help" :disabled="!item.method" :delay-duration="200" disable-hoverable-content :ui="tooltipUi">
              <USelect v-model="item.method" :items="methods" :disabled="disabled" placeholder="Choisir" class="w-full" @update:model-value="resetMethod(item)">
                <template #item-label="{item:method}">
                  <UTooltip :text="method.help" :delay-duration="200" disable-hoverable-content :content="{side:'right'}" :ui="tooltipUi"><span class="block w-full">{{ method.label }}</span></UTooltip>
                </template>
              </USelect>
            </UTooltip>
          </UFormField>
        </div>
        <p v-if="!disabled" class="text-xs text-muted">{{ item.table && item.column && item.method ? 'Paramètres préremplis avec des valeurs de départ modifiables. Choisissez explicitement les éventuelles colonnes de temps ou d’abscisse avant de lancer l’analyse.' : 'Sélectionnez la table, la colonne et la méthode pour préremplir les paramètres.' }}</p>
        <SilverParametersForm v-model="item.parameters" kind="analysis" :method="item.method" :columns="columns(item.table)" :disabled="disabled || !item.table || !item.column || !item.method" />
        <UFormField label="Groupes de comparaison" hint="Aucun groupe sélectionné : analyse globale."><USelect v-model="item.group_by" multiple :items="columns(item.table)" :disabled="disabled" placeholder="Choisir les colonnes" class="w-full" /></UFormField>
        <UButton v-if="!disabled" label="Retirer l’analyse" color="error" variant="ghost" @click="options.methods.splice(index,1)" />
      </div>
      <UButton v-if="!disabled" label="Ajouter une méthode d’analyse" icon="i-lucide-plus" color="neutral" @click="addMethod" />
    </section>
    <section class="space-y-3 border-t border-default pt-4" aria-label="Corrélations configurées">
      <h3 class="flex flex-wrap items-center gap-1 font-semibold">
        <span>Corrélations</span>
        <template v-for="(correlation,index) in correlations" :key="correlation.label">
          <span v-if="index" aria-hidden="true">/</span>
          <UTooltip :text="correlation.help" :delay-duration="200" disable-hoverable-content :ui="tooltipUi"><span tabindex="0" class="cursor-help underline decoration-dotted underline-offset-4">{{ correlation.label }}</span></UTooltip>
        </template>
      </h3>
      <p v-if="!options.correlations.length" class="text-sm text-muted">Aucune corrélation configurée.</p>
      <div v-for="(item,index) in options.correlations" :key="index" class="space-y-3 rounded-lg border border-default p-4" role="group" :aria-label="`Corrélation ${index + 1}`">
        <UFormField label="Table de corrélation" required><USelect v-model="item.table" :items="tables.map(table=>table.name)" :disabled="disabled" placeholder="Choisir" class="w-full" @update:model-value="item.columns=[];item.group_by=[]" /></UFormField>
        <UFormField label="Colonnes à comparer" required hint="Sélectionnez au moins deux colonnes."><USelect v-model="item.columns" multiple :items="columns(item.table)" :disabled="disabled || !item.table" class="w-full" /></UFormField>
        <UFormField label="Groupes de corrélation" hint="Aucun groupe sélectionné : corrélation globale."><USelect v-model="item.group_by" multiple :items="columns(item.table)" :disabled="disabled" class="w-full" /></UFormField>
        <UButton v-if="!disabled" label="Retirer la corrélation" color="error" variant="ghost" @click="options.correlations.splice(index,1)" />
      </div>
      <UButton v-if="!disabled" label="Ajouter une corrélation" icon="i-lucide-plus" color="neutral" @click="addCorrelation" />
    </section>
    <p v-if="!valid" class="text-sm text-warning" role="status">Complétez les paramètres de chaque analyse avant de lancer le traitement.</p>
  </div>
</template>
