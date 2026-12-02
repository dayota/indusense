<script setup lang="ts">
import type { SilverConfig, SilverTable, SilverState } from '~/types/silver'
import { prefillSilverTable } from '~/utils/silver-prefill'
const config = defineModel<SilverConfig>({ required: true })
const description = computed({
  get: () => config.value.description ?? config.value.justification ?? '',
  set: (value: string) => { config.value.description = value; delete config.value.justification }
})
const props = defineProps<{ sources: SilverState['sources']; declarations?: SilverState['bronze_declarations']; bronzePrefill?:SilverState['bronze_prefill']; proposals?:SilverTable[]; columnTypes: string[]; postgresTypes: string[]; disabled: boolean;versionLocked?:boolean }>()
const validity = ref<Record<string, boolean>>({})
provide('silverJsonValidity', validity)
defineExpose({ valid: computed(() => Object.values(validity.value).every(Boolean)) })
const selected = ref(0)
const table = computed(() => config.value.tables[selected.value])
const diagnostic=computed(()=>props.bronzePrefill?.tables[table.value?.source_table ?? ''])
const prefillNotice=ref('')
function prefill(){if(!table.value)return;const count=prefillSilverTable(table.value,props.proposals ?? [],props.bronzePrefill?.ready ?? false);prefillNotice.value=count ? `${count} champ(s) vide(s) prérempli(s). Les valeurs déjà saisies ont été conservées. Vérifiez les propositions avant de sauvegarder.`:'Aucun champ vide compatible à compléter. Les choix déjà saisis restent conservés.'}
function columnDiagnostic(name:string){
  const key=name.includes('.') ? name : `${table.value?.source_table}.${name}`
  const separator=key.indexOf('.')
  return props.bronzePrefill?.tables[key.slice(0,separator)]?.columns[key.slice(separator+1)]
}
const sourceToAdd = ref('')
const sourceColumns = computed(() => table.value ? [...(props.sources[table.value.source_table] ?? []).map(column => column.target_name), ...table.value.joins.flatMap(join => (props.sources[join.source_table] ?? []).map(column => `${join.source_table}.${column.target_name}`))] : [])
const outputs = computed(() => table.value ? [...table.value.columns, ...table.value.derived_columns].map(column => column.target_name).filter(Boolean) : [])
function addTable() {
  if (!sourceToAdd.value) return
  const name = sourceToAdd.value
  const value: SilverTable = { name: `${name}_silver`, source_table: name, justification: '', primary_key: [], deduplication: { method: '', compare_columns: [], justification: '' }, joins: [], columns: [], derived_columns: [], foreign_keys: [], rules: [] }
  config.value.tables.push(value); selected.value = config.value.tables.length - 1
}
function addColumn() {
  table.value?.columns.push({ source_name: '', target_name: '', type: '', silver_type: '', nullable: null, null_values: [], justification: '', conversion: { method: '', parameters: {}, justification: '' }, privacy: { action: '', justification: '' } })
}
function ruleParameters(method: string): Record<string,unknown> {
  return ['iqr','mad','zscore'].includes(method) ? {group_by:[]} : method==='allowed' ? {values:[]} : {}
}
function removeTable() { config.value.tables.splice(selected.value, 1); selected.value = Math.max(0, selected.value - 1) }
function bronzeColumns(source: string) {
  return (props.sources[source] ?? []).map(column => column.target_name)
}
function joinLeftColumns(index: number) {
  if (!table.value) return []
  return [...bronzeColumns(table.value.source_table), ...table.value.joins.slice(0, index).flatMap(join =>
    bronzeColumns(join.source_table).map(column => `${join.source_table}.${column}`))]
}
function addJoin() {
  table.value?.joins.push({ source_table: '', left_columns: [''], right_columns: [''], kind: '', cardinality: '', on_missing: 'quarantine', justification: '' })
}
function addDeclaration(declaration: NonNullable<SilverState['bronze_declarations']>[string][number]) {
  table.value?.derived_columns.push({target_name:declaration.target_name,operation:declaration.operation,
    operate_on_columns:[...declaration.operate_on_columns],silver_type:declaration.silver_type,type:'',nullable:null,
    parameters:structuredClone(toRaw(declaration.parameters ?? {})),justification:declaration.description ?? '',privacy:{action:'',justification:''}})
}
</script>

<template>
  <div class="space-y-5">
    <div class="grid gap-4 md:grid-cols-[12rem_minmax(0,1fr)]">
      <UFormField label="Version du contrat" required><UInput v-model="config.version" :disabled="disabled || versionLocked" class="w-full" placeholder="1.0.0" /></UFormField>
      <UFormField label="Description (optionnelle)"><UInput v-model="description" :disabled="disabled" class="w-full" /></UFormField>
    </div>
    <UAlert v-if="prefillNotice" color="info" :description="prefillNotice" />
    <div class="grid items-start gap-4 md:grid-cols-[max-content_minmax(0,1fr)]">
      <nav aria-label="Tables du contrat Silver" class="flex min-w-64 flex-col gap-2 rounded-lg border border-default p-2 md:sticky md:top-0">
        <UButton v-for="(item,index) in config.tables" :key="index" :label="item.name || 'Nouvelle table'" icon="i-lucide-table-2" :variant="selected === index ? 'soft' : 'ghost'" :color="selected === index ? 'primary' : 'neutral'" class="justify-start" @click="selected = index" />
        <template v-if="!disabled"><USelect v-model="sourceToAdd" :items="Object.keys(sources)" placeholder="Source Bronze" /><UButton label="Ajouter une table cible" color="neutral" :disabled="!sourceToAdd" @click="addTable" /></template>
      </nav>
      <UCard v-if="table" class="min-w-0">
        <template #header><div class="flex items-center justify-between gap-3"><h2 class="font-semibold">{{ table.name || 'Table Silver' }}</h2><UButton v-if="!disabled" label="Retirer la table" color="error" variant="ghost" @click="removeTable" /></div></template>
        <div class="mb-4 space-y-3 rounded-lg border border-default bg-elevated/30 p-3">
          <p class="text-sm font-medium">Préremplissage depuis Bronze — étape 6</p>
          <p v-if="diagnostic" class="text-sm text-muted">{{ diagnostic.rows.toLocaleString('fr-FR') }} lignes · {{ diagnostic.exact_duplicate_rows.toLocaleString('fr-FR') }} copies exactes observées<span v-if="diagnostic.declared_key.length"> · Clé déclarée en Bronze : {{ diagnostic.declared_key.join(', ') }} (à confirmer en Silver)</span></p>
          <p class="text-xs text-muted">Les métadonnées et conversions Identité proposées restent à vérifier. Les NULL, valeurs distinctes et doublons observés ne définissent pas automatiquement une contrainte métier. Clés, nullabilité non déclarée en Bronze, confidentialité, règles et seuils restent des choix explicites.</p>
          <UButton v-if="!disabled" label="Préremplir les champs vides depuis Bronze" icon="i-lucide-sparkles" color="neutral" :disabled="!bronzePrefill?.ready || !diagnostic" @click="prefill" />
          <p v-if="!bronzePrefill?.ready" class="text-xs text-warning">Une analyse approfondie Bronze à jour est nécessaire pour les propositions fondées sur les observations.</p>
        </div>
        <UTabs :items="[{label:'Général',slot:'general'},{label:'Colonnes',slot:'columns'},{label:'Dérivations et qualité',slot:'rules'},{label:'Relations et jointures',slot:'relations'}]" :unmount-on-hide="false" variant="link">
          <template #general><div class="space-y-4 pt-4">
            <div class="grid gap-3 md:grid-cols-2"><UFormField label="Table cible" required><UInput v-model="table.name" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Source Bronze" required><USelect v-model="table.source_table" :items="Object.keys(sources)" :disabled="disabled" class="w-full" /></UFormField></div>
            <UFormField label="Grain et justification de la table" required><UTextarea v-model="table.justification" :disabled="disabled" class="w-full" /></UFormField>
            <UFormField label="Clé primaire métier" required><USelect v-model="table.primary_key" multiple :items="outputs" :disabled="disabled" placeholder="Choisir les colonnes" class="w-full" /></UFormField>
            <UFormField label="Traitement des doublons" required><USelect v-model="table.deduplication.method" :items="[{label:'Regrouper les copies exactes confirmées',value:'exact-copies'},{label:'Mettre toutes les duplications en quarantaine',value:'quarantine-all'}]" :disabled="disabled" placeholder="Choix obligatoire" class="w-full" /></UFormField>
            <UFormField label="Colonnes sources comparées pour confirmer les copies" required><USelect v-model="table.deduplication.compare_columns" multiple :items="sourceColumns" :disabled="disabled" placeholder="Périmètre explicite — inclure au minimum les colonnes utilisées" class="w-full" /></UFormField>
            <UFormField label="Justification de la clé et du traitement des doublons" required><UTextarea v-model="table.deduplication.justification" :disabled="disabled" class="w-full" /></UFormField>
            <UAccordion v-if="declarations?.[table.source_table]?.length" :items="[{label:'Déclarations héritées du contrat Bronze',slot:'declarations'}]"><template #declarations><div class="space-y-3 py-3"><div v-for="declaration in declarations?.[table.source_table] ?? []" :key="declaration.target_name" class="space-y-2 rounded border border-default p-3"><p class="text-sm">{{ declaration.operation }} → {{ declaration.target_name }} ({{ declaration.operate_on_columns.join(', ') }})</p><UButton v-if="['MERGE','IMP'].includes(declaration.operation) && !disabled" label="Ajouter au contrat Silver pour configuration" color="neutral" :disabled="outputs.includes(declaration.target_name)" @click="addDeclaration(declaration)" /><p v-else class="text-xs text-muted">À définir explicitement dans les règles Silver correspondantes, ou à réserver à Gold selon les guides 14. Rien n’est exécuté depuis cette déclaration seule.</p></div></div></template></UAccordion>
          </div></template>
          <template #columns><div class="space-y-5 pt-4">
            <div v-for="(column,index) in table.columns" :key="index" class="space-y-4 rounded-lg border border-default p-4">
              <p v-if="columnDiagnostic(column.source_name)" class="text-xs leading-5 text-muted">Diagnostic Bronze : {{ columnDiagnostic(column.source_name)!.rows }} lignes · {{ columnDiagnostic(column.source_name)!.output_nulls }} NULL typés · {{ columnDiagnostic(column.source_name)!.distinct }} valeurs distinctes typées · {{ columnDiagnostic(column.source_name)!.conversion_errors }} incompatibilités de conversion.</p>
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Colonne source" required><USelect v-model="column.source_name" :items="sourceColumns" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Nom cible" required><UInput v-model="column.target_name" :disabled="disabled" class="w-full" /></UFormField></div>
              <div class="grid items-start gap-3 lg:grid-cols-[1fr_2fr_1fr]"><UFormField label="Type de donnée" required><USelect v-model="column.type" :items="columnTypes" :disabled="disabled" class="w-full" /></UFormField><PostgresSilverTypeField v-model="column.silver_type" :items="postgresTypes" :disabled="disabled" /><UFormField label="Valeur nulle autorisée" required><USelect :model-value="column.nullable ?? undefined" :items="[{label:'Oui',value:true},{label:'Non',value:false}]" :disabled="disabled" placeholder="À préciser" class="w-full" @update:model-value="column.nullable = Boolean($event)" /></UFormField></div>
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Unité"><UInput v-model="column.unit" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Description"><UInput v-model="column.description" :disabled="disabled" class="w-full" /></UFormField></div>
              <UFormField label="Justification de la colonne et du type" required><UInput v-model="column.justification" :disabled="disabled" class="w-full" /></UFormField>
              <SilverStringList v-model="column.null_values" label="Textes signifiant une absence" :disabled="disabled" />
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Conversion" required><USelect v-model="column.conversion.method" @update:model-value="column.conversion.parameters = {}" :items="[{label:'Identité',value:'identity'},{label:'Retirer les espaces externes',value:'trim'},{label:'Minuscules',value:'lower'},{label:'Majuscules',value:'upper'},{label:'Virgule décimale',value:'decimal-comma'},{label:'Conversion d’unité linéaire',value:'linear'},{label:'Format de date explicite',value:'datetime-format'},{label:'Conversion de fuseau explicite',value:'timezone'},{label:'Suite ordonnée de conversions',value:'pipeline'}]" :disabled="disabled" placeholder="Choix obligatoire" class="w-full" /></UFormField><UFormField label="Justification de conversion" required><UInput v-model="column.conversion.justification" :disabled="disabled" class="w-full" /></UFormField></div>
              <SilverParametersForm v-model="column.conversion.parameters" kind="conversion" :method="column.conversion.method" :disabled="disabled" />
              <SilverPrivacyField v-model="column.privacy" :disabled="disabled" />
              <UButton v-if="!disabled" label="Retirer cette colonne de la cible" color="error" variant="ghost" @click="table.columns.splice(index,1)" />
            </div>
            <UButton v-if="!disabled" label="Ajouter une colonne" color="neutral" @click="addColumn" />
          </div></template>
          <template #rules><div class="space-y-4 pt-4">
            <UAlert color="info" title="Aucune transformation automatique" description="Les valeurs rares sont signalées. Les transformations apprises pour un modèle restent réservées à Gold. Toute dérivation ou imputation doit être déclarée et justifiée." />
            <div v-for="(derived,index) in table.derived_columns" :key="index" class="space-y-3 rounded border border-default p-4">
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Nom de la colonne dérivée"><UInput v-model="derived.target_name" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Opération"><USelect v-model="derived.operation" @update:model-value="derived.parameters = {}" :items="[{label:'Fusion — MERGE',value:'MERGE'},{label:'Estimation déclarée — IMP',value:'IMP'}]" :disabled="disabled" placeholder="Choisir" class="w-full" /></UFormField></div>
              <UFormField label="Colonnes d’entrée, dans l’ordre"><USelect v-model="derived.operate_on_columns" multiple :items="outputs.filter(name=>name!==derived.target_name)" :disabled="disabled" class="w-full" /></UFormField>
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Type de donnée"><USelect v-model="derived.type" :items="columnTypes" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Valeur nulle autorisée"><USelect :model-value="derived.nullable ?? undefined" :items="[{label:'Oui',value:true},{label:'Non',value:false}]" :disabled="disabled" placeholder="À préciser" class="w-full" @update:model-value="derived.nullable=Boolean($event)" /></UFormField></div>
              <PostgresSilverTypeField v-model="derived.silver_type" :items="postgresTypes" :disabled="disabled" />
              <SilverParametersForm v-model="derived.parameters" kind="derived" :method="derived.operation" :columns="outputs.filter(name=>name!==derived.target_name)" :disabled="disabled" />
              <UFormField label="Justification de la dérivation"><UInput v-model="derived.justification" :disabled="disabled" class="w-full" /></UFormField>
              <SilverPrivacyField v-model="derived.privacy" :disabled="disabled" />
              <UButton v-if="!disabled" label="Retirer la dérivation" color="error" variant="ghost" @click="table.derived_columns.splice(index,1)" />
            </div>
            <UButton v-if="!disabled" label="Ajouter une colonne dérivée" color="neutral" @click="table.derived_columns.push({target_name:'',operation:'',operate_on_columns:[],type:'',silver_type:'',nullable:null,parameters:{},justification:'',privacy:{action:'',justification:''}})" />
            <div v-for="(rule,index) in table.rules" :key="index" class="space-y-3 rounded border border-default p-4">
              <div class="grid gap-3 md:grid-cols-2"><UFormField label="Colonne contrôlée"><USelect v-model="rule.column" :items="outputs" :disabled="disabled" class="w-full" /></UFormField><UFormField label="Méthode de qualité"><USelect v-model="rule.method" @update:model-value="rule.parameters = ruleParameters(rule.method); rule.action = ''" :items="[{label:'Bornes métier confirmées',value:'bounds'},{label:'Valeurs autorisées',value:'allowed'},{label:'IQR',value:'iqr'},{label:'MAD',value:'mad'},{label:'Z-score',value:'zscore'}]" :disabled="disabled" class="w-full" /></UFormField></div>
              <SilverParametersForm v-model="rule.parameters" kind="rule" :method="rule.method" :columns="outputs" :disabled="disabled" />
              <UFormField label="Action explicite"><USelect v-model="rule.action" :items="['bounds','allowed'].includes(rule.method) ? [{label:'Signaler et conserver',value:'flag'},{label:'Mettre en quarantaine',value:'quarantine'}] : [{label:'Signaler et conserver',value:'flag'}]" :disabled="disabled" placeholder="Choisir" class="w-full" /></UFormField>
              <UFormField label="Justification de la règle et des seuils"><UInput v-model="rule.justification" :disabled="disabled" class="w-full" /></UFormField><UButton v-if="!disabled" label="Retirer la règle" color="error" variant="ghost" @click="table.rules.splice(index,1)" />
            </div>
            <UButton v-if="!disabled" label="Ajouter une règle de qualité" color="neutral" @click="table.rules.push({column:'',method:'',parameters:{},action:'',justification:''})" />
          </div></template>
          <template #relations><div class="space-y-4 pt-4">
            <div v-for="(relation,index) in table.foreign_keys" :key="index" class="space-y-3 rounded border border-default p-3">
              <UFormField label="Colonnes de la clé étrangère"><USelect v-model="relation.columns" multiple :items="outputs" :disabled="disabled" class="w-full" /></UFormField>
              <UFormField label="Table référencée"><USelect v-model="relation.references_table" :items="config.tables.map(item => item.name)" :disabled="disabled" class="w-full" /></UFormField>
              <UFormField label="Colonnes référencées"><USelect v-model="relation.references_columns" multiple :items="config.tables.find(item => item.name === relation.references_table)?.primary_key ?? []" :disabled="disabled" class="w-full" /></UFormField>
              <UFormField label="Comportement des clés partiellement nulles"><USelect v-model="relation.match" :items="[{label:'SIMPLE — une composante nulle dispense du contrôle',value:'simple'},{label:'FULL — toutes nulles ou toutes renseignées',value:'full'}]" :disabled="disabled" placeholder="Choix obligatoire" class="w-full" /></UFormField>
              <UFormField label="Justification de la relation"><UInput v-model="relation.justification" :disabled="disabled" class="w-full" /></UFormField>
              <p class="text-xs text-muted">Une référence absente sera mise en quarantaine.</p><UButton v-if="!disabled" label="Retirer la relation" color="error" variant="ghost" @click="table.foreign_keys.splice(index,1)" />
            </div>
            <UButton v-if="!disabled" label="Ajouter une relation" color="neutral" @click="table.foreign_keys.push({columns:[],references_table:'',references_columns:[],match:'',on_missing:'quarantine',justification:''})" />
            <section aria-label="Jointures de sources Bronze" class="space-y-3 border-t border-default pt-4">
              <h3 class="font-semibold">Jointures de sources Bronze</h3>
              <p class="text-sm text-muted">Associez les colonnes deux à deux. Les jointures sont appliquées dans l’ordre ; les colonnes des sources déjà jointes sont accessibles sous la forme table.colonne.</p>
              <p v-if="!table.joins.length" class="text-sm text-muted">Aucune jointure définie.</p>
              <div v-for="(join,index) in table.joins" :key="index" class="space-y-4 rounded-lg border border-default p-4" :aria-label="`Jointure ${index + 1}`" role="group">
                <h4 class="font-medium">Jointure {{ index + 1 }}</h4>
                <UFormField label="Source Bronze à joindre" required><USelect v-model="join.source_table" :items="Object.keys(sources)" :disabled="disabled" placeholder="Choisir une table Bronze" class="w-full" @update:model-value="join.right_columns = join.right_columns.map(() => '')" /></UFormField>
                <div v-for="(_,pairIndex) in join.left_columns" :key="pairIndex" class="grid items-end gap-3 md:grid-cols-[1fr_1fr_auto]" :aria-label="`Correspondance ${pairIndex + 1}`" role="group">
                  <UFormField :label="`Colonne source (gauche) ${pairIndex + 1}`" required><USelect v-model="join.left_columns[pairIndex]" :items="joinLeftColumns(index)" :disabled="disabled" placeholder="Choisir une colonne" class="w-full" /></UFormField>
                  <UFormField :label="`Colonne jointe (droite) ${pairIndex + 1}`" required><USelect v-model="join.right_columns[pairIndex]" :items="bronzeColumns(join.source_table)" :disabled="disabled || !join.source_table" placeholder="Choisir une colonne" class="w-full" /></UFormField>
                  <UButton v-if="!disabled" :label="`Retirer la correspondance ${pairIndex + 1}`" icon="i-lucide-trash-2" color="error" variant="ghost" :disabled="join.left_columns.length <= 1" @click="join.left_columns.splice(pairIndex,1); join.right_columns.splice(pairIndex,1)" />
                </div>
                <UButton v-if="!disabled" label="Ajouter une correspondance" icon="i-lucide-plus" color="neutral" variant="soft" @click="join.left_columns.push(''); join.right_columns.push('')" />
                <div class="grid gap-3 md:grid-cols-2">
                  <UFormField label="Type de jointure" required><USelect v-model="join.kind" :items="[{label:'Gauche (LEFT)',value:'left'},{label:'Interne (INNER)',value:'inner'}]" :disabled="disabled" placeholder="Choisir" class="w-full" /></UFormField>
                  <UFormField label="Cardinalité attendue" required><USelect v-model="join.cardinality" :items="[{label:'Plusieurs vers un (N:1)',value:'many-to-one'},{label:'Un vers un (1:1)',value:'one-to-one'}]" :disabled="disabled" placeholder="Choisir" class="w-full" /></UFormField>
                </div>
                <UCheckbox :model-value="!!join.temporal" label="Référentiel avec périodes de validité" :disabled="disabled" @update:model-value="$event ? join.temporal={time_column:'',valid_from:'',valid_to:''} : delete join.temporal" />
                <div v-if="join.temporal" class="grid gap-3 md:grid-cols-3"><UFormField label="Instant de la ligne source"><USelect v-model="join.temporal.time_column" :items="joinLeftColumns(index)" :disabled="disabled" /></UFormField><UFormField label="Début inclus de validité"><USelect v-model="join.temporal.valid_from" :items="bronzeColumns(join.source_table)" :disabled="disabled" /></UFormField><UFormField label="Fin exclue de validité (NULL : ouverte)"><USelect v-model="join.temporal.valid_to" :items="bronzeColumns(join.source_table)" :disabled="disabled" /></UFormField></div>
                <UFormField label="Justification de la jointure" required><UTextarea v-model="join.justification" :disabled="disabled" class="w-full" /></UFormField>
                <p class="text-xs text-muted">Une correspondance absente sera mise en quarantaine.</p>
                <UButton v-if="!disabled" label="Retirer la jointure" color="error" variant="ghost" @click="table.joins.splice(index,1)" />
              </div>
              <UButton v-if="!disabled" label="Ajouter une jointure" icon="i-lucide-plus" color="neutral" @click="addJoin" />
            </section>
          </div></template>
        </UTabs>
      </UCard>
    </div>
    <UCard>
      <template #header><h2 class="font-semibold">Colonnes explicitement exclues du modèle Silver</h2></template>
      <section aria-label="Exclusions justifiées" class="space-y-4">
        <p class="text-sm text-muted">Chaque colonne Bronze doit être utilisée dans le modèle Silver ou exclue avec une justification.</p>
        <p v-if="!config.excluded_columns.length" class="text-sm text-muted">Aucune exclusion définie.</p>
        <div v-for="(exclusion,index) in config.excluded_columns" :key="index" class="space-y-3 rounded-lg border border-default p-4" :aria-label="`Exclusion ${index + 1}`" role="group">
          <div class="grid gap-3 md:grid-cols-2">
            <UFormField label="Table source Bronze" required><USelect v-model="exclusion.source_table" :items="Object.keys(sources)" :disabled="disabled" placeholder="Choisir une table" class="w-full" @update:model-value="exclusion.column = ''" /></UFormField>
            <UFormField label="Colonne à exclure" required><USelect v-model="exclusion.column" :items="bronzeColumns(exclusion.source_table)" :disabled="disabled || !exclusion.source_table" placeholder="Choisir une colonne" class="w-full" /></UFormField>
          </div>
          <UFormField label="Justification de l’exclusion" required><UTextarea v-model="exclusion.justification" :disabled="disabled" class="w-full" /></UFormField>
          <UButton v-if="!disabled" label="Retirer l’exclusion" color="error" variant="ghost" @click="config.excluded_columns.splice(index,1)" />
        </div>
        <UButton v-if="!disabled" label="Ajouter une exclusion" icon="i-lucide-plus" color="neutral" @click="config.excluded_columns.push({source_table:'',column:'',justification:''})" />
      </section>
    </UCard>
  </div>
</template>
