<script setup lang="ts">
import type { SilverAnalysis } from '~/types/silver'
defineProps<{ analysis: SilverAnalysis; hideIntro?:boolean }>()
const maximum = (bins: { count: number }[]) => Math.max(1,...bins.map(bin => bin.count))
function coordinate(value:number,points:{x:number;y:number}[],axis:'x'|'y') { const values=points.map(point=>point[axis]);const low=Math.min(...values),high=Math.max(...values);const ratio=(value-low)/(high-low||1);return axis==='x'?20+ratio*600:170-ratio*150 }
const line = (points:{x:number;y:number}[]) => points.map(point=>`${coordinate(point.x,points,'x')},${coordinate(point.y,points,'y')}`).join(' ')
</script>
<template>
  <div class="space-y-5">
    <UAlert v-if="!hideIntro" color="info" :title="analysis.scope==='bronze' ? 'Exploration Bronze — aucune transformation Silver' : 'Diagnostic complet — aucune correction automatique'" description="Les compteurs portent sur toutes les lignes. Les méthodes statistiques signalent des candidats à examiner ; elles ne constituent pas une décision de suppression." />
    <UCard v-for="(table,name) in analysis.tables" :key="name">
      <template #header><div class="flex flex-wrap items-center justify-between gap-2"><h3 class="font-semibold">{{ name }}</h3><span v-if="analysis.scope==='bronze'" class="text-sm text-muted">{{ table.rows }} lignes · {{ table.exact_duplicate_rows }} doublons exacts observés · toutes les lignes conservées</span><span v-else class="text-sm text-muted">{{ table.rows }} lignes · {{ table.copies }} copies · {{ table.conflicts }} conflits · {{ table.pending }} anomalies bloquantes</span></div></template>
      <div class="space-y-4">
        <p v-if="table.raw_distinct_rows!==undefined" class="text-sm text-muted">{{ table.raw_distinct_rows }} lignes distinctes brutes · {{ table.distinct_rows }} lignes distinctes typées</p>
        <div v-for="(column,columnName) in table.columns" :key="columnName" class="space-y-2">
          <div class="flex flex-wrap justify-between gap-2 text-sm"><span class="font-medium">{{ columnName }}</span><span>{{ column.missing }} / {{ column.rows }} absentes à l’origine · {{ column.output_nulls }} NULL en sortie · {{ column.distinct }} valeurs distinctes · {{ column.conversion_errors }} incompatibilités</span></div>
          <p v-if="analysis.scope==='bronze'" class="text-xs text-muted">{{ column.empty_strings }} textes vides dans les valeurs brutes. Les valeurs typées et les incompatibilités sont celles déjà enregistrées en Bronze.</p>
          <p v-if="column.raw_distinct!==undefined" class="text-xs text-muted">{{ column.raw_distinct }} valeurs distinctes brutes hors NULL · {{ column.distinct }} valeurs distinctes typées hors NULL</p>
          <div class="h-2 overflow-hidden rounded bg-elevated" :aria-label="`Valeurs absentes de ${columnName}`"><div class="h-full rounded bg-warning" :style="{width: `${100*column.missing/Math.max(1,column.rows)}%`}" /></div>
          <div v-if="column.numeric" class="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted"><span v-for="(value,key) in column.numeric" :key="key">{{ key }} : {{ value.toLocaleString('fr-FR',{maximumFractionDigits:4}) }}</span></div>
        </div>
      </div>
    </UCard>
    <UCard v-for="(method,index) in analysis.methods" :key="index">
      <template #header><h3 class="font-semibold">{{ method.table }} · {{ method.column }} · {{ method.method==='missing-values' ? 'Recherche des valeurs manquantes' : method.method }}</h3></template>
      <div v-for="(group,groupIndex) in method.groups" :key="groupIndex" class="mb-4 space-y-3">
        <p class="text-sm text-muted">Groupe {{ group.group }} · {{ group.rows }} lignes</p>
        <SilverMissingValuesView v-if="group.missing_columns" :group="group" />
        <UAlert v-if="group.note" color="warning" :description="group.note" />
        <p v-if="group.suspect_rows !== undefined" class="text-sm">{{ group.suspect_rows }} valeurs atypiques à examiner.</p>
        <p v-if="group.rare_rows !== undefined" class="text-sm">{{ group.rare_rows }} lignes portent une valeur sous le seuil de fréquence choisi.</p>
        <svg v-if="group.bins?.length" viewBox="0 0 640 190" class="max-h-56 w-full" role="img" :aria-label="`Histogramme de ${method.column}`">
          <path d="M20 160H630" stroke="currentColor" opacity=".3" />
          <g v-for="(bin,binIndex) in group.bins" :key="binIndex"><rect :x="20+610*binIndex/group.bins.length" :y="160-145*bin.count/maximum(group.bins)" :width="Math.max(1,610/group.bins.length-2)" :height="145*bin.count/maximum(group.bins)" fill="var(--ui-primary)"><title>{{ bin.min.toFixed(3) }} → {{ bin.max.toFixed(3) }} : {{ bin.count }} lignes</title></rect></g>
          <text x="20" y="182" fill="currentColor" font-size="11">{{ group.bins[0]?.min.toFixed(3) }}</text><text x="630" y="182" text-anchor="end" fill="currentColor" font-size="11">{{ group.bins[group.bins.length-1]?.max.toFixed(3) }}</text>
        </svg>
        <UTable v-if="group.values?.length" :data="group.values" />
        <template v-if="group.points?.length">
          <p class="text-xs text-muted">{{ group.points.length }} points affichés sur {{ group.available_points }} disponibles{{ group.sampled ? ' — graphique échantillonné, compteurs calculés sur toutes les lignes' : '' }}.</p>
          <svg viewBox="0 0 640 210" class="max-h-64 w-full" role="img" :aria-label="`${method.method} de ${method.column}`"><path d="M20 15V175H630" stroke="currentColor" opacity=".3" fill="none" /><polyline v-if="group.series" :points="line(group.points)" fill="none" stroke="var(--ui-primary)" stroke-width="1" opacity=".5" /><circle v-for="(point,pointIndex) in group.points" :key="pointIndex" :cx="coordinate(point.x,group.points,'x')" :cy="coordinate(point.y,group.points,'y')" r="2.5" fill="var(--ui-primary)"><title>{{ point.label }} : {{ point.y }}</title></circle><text x="20" y="199" fill="currentColor" font-size="10">{{ group.points[0]?.label }}</text><text x="630" y="199" text-anchor="end" fill="currentColor" font-size="10">{{ group.points[group.points.length-1]?.label }}</text></svg>
        </template>
      </div>
    </UCard>
    <UCard v-for="(matrix,index) in analysis.correlations" :key="index"><template #header><h3 class="font-semibold">Corrélations — {{ matrix.table }} · {{ matrix.group }}</h3></template><p class="mb-3 text-xs text-muted">Les coefficients ne prouvent pas une causalité. Le nombre de paires réellement disponibles est affiché.</p><UTable :data="matrix.cells" /></UCard>
  </div>
</template>
