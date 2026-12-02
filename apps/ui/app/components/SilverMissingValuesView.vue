<script setup lang="ts">
import type { SilverAnalysis, SilverMissingExample } from '~/types/silver'
import type { TableColumn } from '@nuxt/ui'
const props=defineProps<{group:SilverAnalysis['methods'][number]['groups'][number]}>()
const page=ref(1)
watch(()=>props.group,()=>{page.value=1})
const percent=(value:number)=>`${(100*value).toLocaleString('fr-FR',{maximumFractionDigits:2})} %`
const labels:Record<string,string>={nulls:'NULL observé',source_nulls:'NULL source',empty_strings:'Texte vide',whitespace_strings:'Espaces seuls',declared_markers:'Marqueur déclaré',conversion_errors:'Conversion ou contrat incompatible'}
const statistics=computed(()=>(props.group.missing_columns ?? []).map(column=>({
  Colonne:column.column,'NULL observés':column.nulls,'Part de NULL':percent(column.nulls/Math.max(1,props.group.rows)),'NULL source':column.source_nulls,
  'Textes vides':column.empty_strings,'Espaces seuls':column.whitespace_strings,
  'Marqueurs déclarés':column.declared_markers,'Incompatibilités':column.conversion_errors,
  'Lignes concernées':column.affected,'Part des lignes':percent(column.missing_ratio),
})))
const patterns=computed(()=>(props.group.missing_patterns ?? []).map(pattern=>({'Colonnes concernées simultanément':pattern.columns.join(', '),Lignes:pattern.count,Part:percent(pattern.ratio)})))
const examples=computed(()=>(props.group.missing_examples ?? []).slice((page.value-1)*10,page.value*10))
function display(value:unknown) { return value==null ? 'NULL' : typeof value==='string' ? JSON.stringify(value) : typeof value==='object' ? JSON.stringify(value) : String(value) }
const columns=computed<TableColumn<SilverMissingExample>[]>(()=>[
  {id:'origin',header:'Provenance',cell:({row})=>row.original.sources.map(source=>`${source.schema}.${source.table} · ligne ${source.row_number} · batch ${source.batch_id}`).join(' ; ') || row.original.row_id},
  ...(props.group.missing_columns ?? []).map((column,index)=>({id:`value-${index}`,header:column.column,cell:({row}:{row:{original:SilverMissingExample}})=>display(row.original.values[column.column])})),
  {id:'reasons',header:'Observations',cell:({row})=>Object.entries(row.original.reasons).map(([name,reasons])=>`${name} : ${reasons.map(reason=>labels[reason] ?? reason).join(', ')}`).join(' ; ')},
])
</script>

<template>
  <div class="space-y-4">
    <p class="text-sm font-medium">{{ group.affected_rows }} ligne(s) concernée(s) sur {{ group.rows }} — {{ percent(group.affected_ratio ?? 0) }}</p>
    <p class="text-xs text-muted">Les catégories peuvent se recouper : un échec de conversion peut aussi produire un NULL. Chaque ligne n’est comptée qu’une fois dans « Lignes concernées ». Les espaces et textes vides sont signalés sans être transformés.</p>
    <UTable :data="statistics" aria-label="Valeurs manquantes par colonne" />
    <h4 class="text-sm font-semibold">Répartition des absences simultanées</h4>
    <UTable v-if="patterns.length" :data="patterns" aria-label="Absences simultanées" />
    <p v-else class="text-sm text-muted">Aucune valeur manquante ou incompatibilité détectée sur les colonnes sélectionnées.</p>
    <h4 class="text-sm font-semibold">Lignes concernées — lecture seule</h4>
    <p class="text-xs text-muted">{{ group.missing_examples?.length ?? 0 }} ligne(s) consultable(s) sur {{ group.affected_rows }}{{ group.examples_limited ? ' : limite choisie atteinte. Augmentez-la dans les paramètres pour en consulter davantage (200 maximum par groupe).' : '.' }} Les valeurs affichées respectent les conversions et la politique de confidentialité du jeu analysé ; aucune valeur brute protégée n’est révélée.</p>
    <UTable v-if="examples.length" :data="examples" :columns="columns" aria-label="Lignes avec valeurs manquantes" />
    <UPagination v-if="(group.missing_examples?.length ?? 0)>10" v-model:page="page" :total="group.missing_examples?.length ?? 0" :items-per-page="10" />
  </div>
</template>
