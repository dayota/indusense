<script setup lang="ts">
const parameters = defineModel<Record<string,unknown>>({ required:true })
const props = defineProps<{ kind:'conversion'|'derived'|'rule'|'analysis'; method:string; columns?:string[]; disabled?:boolean }>()
const p = parameters
const pipelineSteps=computed(()=>(p.value.steps ?? []) as {method:string;parameters:Record<string,unknown>;justification:string}[])
function addStep(){p.value.steps=[...pipelineSteps.value,{method:'',parameters:{},justification:''}]}
const choices = computed(() => props.method==='MERGE' ? [{label:'Concaténer',value:'concat'},{label:'Fusionner date et heure en UTC',value:'date-time-utc'}] : [{label:'Constante explicitement définie',value:'constant'},{label:'Propagation temporelle bornée',value:'forward-fill'}])
const active = computed(() => props.kind==='derived' ? String(p.value.method ?? '') : props.method)
const fields = computed(() => {
  if(props.kind==='analysis' && active.value==='gaps')return [['expected_seconds','Cadence attendue (secondes)','positive'],['max_gap_seconds','Durée maximale d’un intervalle (secondes)','positive']]
  if(props.kind==='analysis' && active.value==='local-mad')return [['time_column','Colonne temporelle','column'],['window_seconds','Fenêtre passée (secondes)','positive'],['min_points','Points minimaux','integer'],['threshold','Seuil MAD','positive']]
  if(props.kind==='analysis' && ['isolation-forest','lof'].includes(active.value))return [['time_column','Colonne temporelle','column'],['reference_start','Début de référence inclus (ISO avec fuseau)','text'],['reference_end','Fin de référence exclue (ISO avec fuseau)','text'],['contamination','Contamination (0 à 0,5)','positive'],...(active.value==='lof' ? [['neighbors','Nombre de voisins','integer']]:[['estimators','Nombre d’arbres','integer'],['random_state','Graine aléatoire','integer']])]
  if(props.kind==='analysis' && active.value==='missing-values')return [['max_examples','Nombre maximal de lignes à consulter par groupe (1 à 200)','integer']]
  if(props.kind==='conversion') return ({linear:[['factor','Facteur','number'],['offset','Décalage','number'],['source_unit','Unité source','text'],['target_unit','Unité cible','text']], 'datetime-format':[['format','Format de date','text']],timezone:[['source_timezone','Fuseau source','text'],['target_timezone','Fuseau cible','text']]} as Record<string,string[][]>)[active.value] ?? []
  if(props.kind==='derived') return ({concat:[['separator','Séparateur','text']], 'forward-fill':[['time_column','Colonne temporelle','column'],['segment_column','Colonne de segment','column'],['max_gap_seconds','Durée maximale de propagation (secondes)','positive']]} as Record<string,string[][]>)[active.value] ?? []
  if(props.kind==='analysis') return active.value==='histogram' ? [['bins','Nombre de classes (1 à 100)','integer']] : ['timeseries','scatter'].includes(active.value) ? [[active.value==='timeseries'?'time_column':'x_column',active.value==='timeseries'?'Colonne temporelle avec fuseau':'Colonne en abscisse','column'],['max_points','Nombre maximal de points (2 à 2000)','integer']] : active.value ? [['threshold',active.value==='rare-frequency'?'Fréquence maximale (entre 0 et 1)':'Seuil positif','positive']] : []
  return active.value==='bounds' ? [['min','Borne minimale','number'],['max','Borne maximale','number']] : ['iqr','mad','zscore'].includes(active.value) ? [['threshold','Seuil positif','positive']] : []
})
const grouped = computed(() => (props.kind==='derived' && active.value==='forward-fill') || (props.kind==='rule' && ['iqr','mad','zscore'].includes(active.value)))
function text(key:string) { return typeof p.value[key]==='string' || typeof p.value[key]==='number' ? String(p.value[key]) : undefined }
function setField(key:string,type:string,value:unknown) { if(type==='number'||type==='positive'||type==='integer') { if(value==='') delete p.value[key]; else p.value[key]=Number(value) } else p.value[key]=String(value) }
function chooseMethod(next: string) {
  parameters.value = {method:next}
  if(next==='forward-fill') parameters.value.group_by=[]
}
const groups = computed({get:()=>Array.isArray(p.value.group_by) ? p.value.group_by as string[] : [],set:(value:string[])=>{p.value.group_by=value}})
const allowedValues = computed({get:()=>Array.isArray(p.value.values) ? p.value.values as unknown[] : [],set:(value:unknown[])=>{p.value.values=value}})
const compareColumns = computed({get:()=>Array.isArray(p.value.compare_columns) ? p.value.compare_columns as string[] : [],set:(value:string[])=>{p.value.compare_columns=value}})
const nullMarkers = computed({get:()=>Array.isArray(p.value.null_markers) ? p.value.null_markers as string[] : [],set:(value:string[])=>{p.value.null_markers=value}})
function addAllowed() { if(!Array.isArray(p.value.values)) p.value.values=[]; (p.value.values as unknown[]).push('') }
function validValue(value:unknown):boolean {
  if(value===undefined)return false
  if(typeof value==='number')return Number.isFinite(value)
  if(Array.isArray(value))return value.every(validValue)
  if(value!==null && typeof value==='object')return Object.values(value).every(validValue)
  return true
}
const valid = computed(() => {
  if(props.kind==='conversion' && props.method==='pipeline')return pipelineSteps.value.length>0 && pipelineSteps.value.every(step=>!!step.method && !!step.justification.trim())
  if(!active.value)return false
  if(!fields.value.every(([key,,type])=>{
    const value=p.value[key!]
    if(['number','positive','integer'].includes(type!))return typeof value==='number' && Number.isFinite(value) && (type!=='positive' || value>0) && (type!=='integer' || Number.isInteger(value))
    return typeof value==='string' && (key==='separator' || !!value.trim())
  }))return false
  if(grouped.value && (!Array.isArray(p.value.group_by) || (active.value==='forward-fill' && !p.value.group_by.length)))return false
  if(props.kind==='derived' && !choices.value.some(choice=>choice.value===active.value))return false
  if(props.kind==='derived' && active.value==='constant')return Object.hasOwn(p.value,'value') && validValue(p.value.value)
  if(props.kind==='rule' && active.value==='bounds')return Number(p.value.min)<=Number(p.value.max)
  if(props.kind==='rule' && active.value==='allowed')return allowedValues.value.length>0 && allowedValues.value.every(validValue)
  if(props.kind==='analysis' && active.value==='histogram')return Number(p.value.bins)>=1 && Number(p.value.bins)<=100
  if(props.kind==='analysis' && active.value==='missing-values')return Number(p.value.max_examples)>=1 && Number(p.value.max_examples)<=200 && Array.isArray(p.value.compare_columns) && Array.isArray(p.value.null_markers)
  if(props.kind==='analysis' && ['timeseries','scatter'].includes(active.value))return Number(p.value.max_points)>=2 && Number(p.value.max_points)<=2000
  if(props.kind==='analysis' && active.value==='rare-frequency')return Number(p.value.threshold)<=1
  return true
})
const validity = inject<Ref<Record<string,boolean>>>('silverJsonValidity',ref({}))
const id=useId()
watch(valid,next=>{validity.value[id]=next},{immediate:true})
onBeforeUnmount(()=>{delete validity.value[id]})
</script>

<template>
  <div class="space-y-3 rounded border border-default p-3">
    <template v-if="kind==='analysis' && ['isolation-forest','lof'].includes(method)"><UFormField label="Colonnes numériques comparées"><USelect v-model="p.columns as string[]" multiple :items="columns" :disabled="disabled" /></UFormField><UFormField label="Échelle"><USelect v-model="p.scale as string" :items="[{label:'Unités conservées',value:'none'},{label:'Standardisation ajustée sur la référence',value:'standard'}]" :disabled="disabled" /></UFormField></template>
    <template v-if="kind==='conversion' && method==='pipeline'"><div v-for="(step,index) in pipelineSteps" :key="index" class="space-y-3 border-b border-default pb-3"><UFormField :label="`Conversion ${index+1}`"><USelect v-model="step.method" :items="['identity','trim','lower','upper','decimal-comma','linear','datetime-format','timezone']" :disabled="disabled" @update:model-value="step.parameters={}" /></UFormField><UFormField label="Justification"><UInput v-model="step.justification" :disabled="disabled" class="w-full" /></UFormField><SilverParametersForm v-model="step.parameters" kind="conversion" :method="step.method" :disabled="disabled" /><UButton v-if="!disabled" label="Retirer l’étape" color="error" variant="ghost" @click="pipelineSteps.splice(index,1)" /></div><UButton v-if="!disabled" label="Ajouter une conversion" variant="outline" @click="addStep" /></template>
    <UFormField v-if="kind==='derived'" label="Méthode de dérivation" required><USelect :model-value="String(p.method ?? '')" :items="choices" :disabled="disabled || !method" placeholder="Choisir une méthode" class="w-full" @update:model-value="chooseMethod(String($event))" /></UFormField>
    <div v-if="fields.length" class="grid gap-3 md:grid-cols-2">
      <UFormField v-for="field in fields" :key="field[0]" :label="field[1]" required>
        <USelect v-if="field[2]==='column'" :model-value="text(field[0]!)" :items="columns ?? []" :disabled="disabled" placeholder="Choisir" class="w-full" @update:model-value="setField(field[0]!,field[2]!, $event)" />
        <UInput v-else :model-value="text(field[0]!)" :type="['number','positive','integer'].includes(field[2]!) ? 'number':'text'" :step="field[2]==='integer' ? '1':'any'" :disabled="disabled" class="w-full" @update:model-value="setField(field[0]!,field[2]!, $event)" />
      </UFormField>
    </div>
    <p v-if="kind==='conversion' && method && !fields.length" class="text-xs text-muted">Cette conversion ne nécessite aucun paramètre.</p>
    <template v-if="kind==='analysis' && active==='missing-values'">
      <UFormField label="Autres colonnes à comparer" hint="La colonne analysée est toujours incluse. Ajoutez des colonnes pour rechercher les absences simultanées."><USelect v-model="compareColumns" multiple :items="columns ?? []" :disabled="disabled" placeholder="Choisir les colonnes" class="w-full" /></UFormField>
      <SilverStringList v-model="nullMarkers" label="Marqueurs textuels d’absence à rechercher" :disabled="disabled" />
      <p class="text-xs text-muted">Aucun marqueur comme NA ou N/A n’est présélectionné. La comparaison est exacte ; ce choix ne modifie pas le contrat. Les compteurs portent sur toutes les lignes, même si leur consultation est limitée.</p>
    </template>
    <p v-if="kind==='conversion' && method==='datetime-format'" class="text-xs text-muted">Exemple : %d/%m/%Y pour 31/12/2026.</p>
    <p v-if="kind==='conversion' && method==='timezone'" class="text-xs text-muted">Identifiants de fuseau IANA, par exemple Europe/Paris ou UTC.</p>
    <p v-if="kind==='derived' && active==='date-time-utc'" class="text-xs text-muted">Choisissez exactement deux colonnes d’entrée, dans l’ordre : date puis heure.</p>
    <UCheckbox v-if="kind==='derived' && active==='concat'" :model-value="p.separator===''" label="Sans séparateur (texte vide)" :disabled="disabled" @update:model-value="$event ? p.separator='' : delete p.separator" />
    <SilverValueField v-if="kind==='derived' && active==='constant'" v-model="p.value" label="Valeur constante" :disabled="disabled" />
    <UFormField v-if="grouped" label="Colonnes de regroupement" :required="active==='forward-fill'" :hint="active==='forward-fill' ? 'Au moins un groupe est obligatoire.' : 'Aucun groupe sélectionné : comparaison globale.'"><USelect v-model="groups" multiple :items="columns ?? []" :disabled="disabled" class="w-full" placeholder="Choisir les colonnes" /></UFormField>
    <template v-if="kind==='rule' && active==='allowed'">
      <h4 class="text-sm font-medium">Valeurs autorisées</h4>
      <div v-for="(_,index) in allowedValues" :key="index" class="space-y-2"><SilverValueField v-model="allowedValues[index]" :label="`Valeur autorisée ${index + 1}`" :disabled="disabled" /><UButton v-if="!disabled" label="Retirer la valeur autorisée" color="error" variant="ghost" @click="allowedValues.splice(index,1)" /></div>
      <UButton v-if="!disabled" label="Ajouter une valeur autorisée" color="neutral" variant="soft" @click="addAllowed" />
    </template>
    <p v-if="!valid && !disabled" class="text-xs text-warning" role="status">Complétez les paramètres requis avec des valeurs valides.</p>
  </div>
</template>
