<script setup lang="ts">
import { analysisMethods } from '~/data/analysis-documentation'
import type { AnalysisAvailability } from '~/data/analysis-documentation'

useHead({ title: 'Documentation — Analyse des données — InduSense' })

const search = ref('')
const stage = ref('all')
const availability = ref('all')
const stageOptions = [
  { label: 'Toutes les étapes', value: 'all' },
  { label: 'Bronze → Silver', value: 'bronze-silver' },
  { label: 'Silver → Gold', value: 'silver-gold' },
]
const availabilityOptions = [
  { label: 'Toutes les méthodes', value: 'all' },
  { label: 'Disponibles en Bronze', value: 'bronze' },
  { label: 'Dans le parcours Silver', value: 'silver' },
  { label: 'Compléments documentaires', value: 'complement' },
]
const sections: { id: AnalysisAvailability; title: string; description: string; icon: string }[] = [
  { id: 'bronze', title: 'Analyse approfondie Bronze', description: 'Les contrôles et méthodes disponibles à l’étape 6 du palier Bronze.', icon: 'i-lucide-scan-search' },
  { id: 'silver', title: 'Exploration dans le parcours Silver', description: 'Les méthodes supplémentaires du formulaire d’analyse Silver, utilisables sur les données Bronze ou en simulation Silver.', icon: 'i-lucide-chart-no-axes-combined' },
  { id: 'complement', title: 'Pour aller plus loin', description: 'Des pistes pour la préparation et la modélisation. Leur présence dans ce guide n’ajoute aucun algorithme aux formulaires actuels.', icon: 'i-lucide-lightbulb' },
]
const availabilityLabels = { bronze: 'Disponible en Bronze', silver: 'Parcours Silver', complement: 'Complément documentaire' }
const stageLabels = { 'bronze-silver': 'Bronze → Silver', 'silver-gold': 'Silver → Gold' }
function normalize(value: string) {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('fr')
}
const filteredMethods = computed(() => {
  const terms = normalize(search.value).trim().split(/\s+/).filter(Boolean)
  return analysisMethods.filter(method =>
    (stage.value === 'all' || method.stages.some(value => value === stage.value))
    && (availability.value === 'all' || method.availability === availability.value)
    && terms.every(term => normalize([method.title, method.definition, method.explanation, method.useCase, method.benefit, method.parameters, method.limitations, method.timing].join(' ')).includes(term)),
  )
})
const visibleSections = computed(() => sections.map(section => ({
  ...section, methods: filteredMethods.value.filter(method => method.availability === section.id),
})).filter(section => section.methods.length))
function resetFilters() { search.value = ''; stage.value = 'all'; availability.value = 'all' }
</script>

<template>
  <DocumentationPage title="Analyse des données">
      <div class="mx-auto w-full max-w-7xl space-y-8">
        <header class="space-y-3">
          <UBadge variant="subtle" icon="i-lucide-book-open">Guide des méthodes</UBadge>
          <h1 class="text-3xl font-semibold tracking-tight text-highlighted">Comprendre l’analyse des données</h1>
          <p class="max-w-3xl leading-7 text-muted">Définition, fonctionnement, cas d’usage et intérêt de chaque méthode, avec un repère pour savoir quand l’utiliser dans le parcours Bronze, Silver et Gold.</p>
        </header>

        <section aria-labelledby="stages-title" class="space-y-3">
          <h2 id="stages-title" class="text-lg font-semibold">À quelle étape utiliser ces méthodes ?</h2>
          <div class="grid gap-4 md:grid-cols-2">
            <UCard>
              <h3 class="flex items-center gap-2 font-semibold"><UIcon name="i-lucide-scan-search" class="size-5 text-primary" />Bronze → Silver · Comprendre et fiabiliser</h3>
              <p class="mt-2 text-sm leading-6 text-muted">Profiler les sources, examiner les absences, les doublons et les valeurs atypiques. Valider les interprétations avec le métier pour définir les règles de préparation Silver.</p>
            </UCard>
            <UCard>
              <h3 class="flex items-center gap-2 font-semibold"><UIcon name="i-lucide-sparkles" class="size-5 text-primary" />Silver → Gold · Préparer l’usage final</h3>
              <p class="mt-2 text-sm leading-6 text-muted">Recontrôler les données préparées, étudier les relations et construire les variables adaptées aux analyses ou aux modèles. Les repères Gold décrivent un usage conseillé ; le parcours Gold reste à implémenter.</p>
            </UCard>
          </div>
          <p class="text-sm text-muted">Une méthode peut être utile aux deux transitions. Les badges d’étape indiquent l’usage conseillé ; le badge de disponibilité indique où la méthode est accessible aujourd’hui.</p>
        </section>

        <UAlert color="info" variant="subtle" icon="i-lucide-info" title="En Bronze, l’analyse est un diagnostic">
          <template #description>Les compteurs portent sur toutes les lignes. Les signalements proposent des observations à examiner avec le métier ; l’analyse approfondie ne corrige, ne supprime et n’impute aucune donnée. Les descriptions et les colonnes dérivées déclarées dans les contrats restent des annotations à ce stade.</template>
        </UAlert>

        <section aria-label="Rechercher une méthode" class="space-y-3">
          <div class="flex flex-col gap-3 xl:flex-row">
            <UInput v-model="search" icon="i-lucide-search" placeholder="Rechercher une méthode, un besoin, un exemple…" aria-label="Rechercher dans les méthodes" class="min-w-0 flex-1" />
            <USelect v-model="stage" :items="stageOptions" aria-label="Filtrer par étape conseillée" class="w-full xl:w-48" />
            <USelect v-model="availability" :items="availabilityOptions" aria-label="Filtrer par disponibilité" class="w-full xl:w-64" />
          </div>
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p role="status" class="text-sm text-muted">{{ filteredMethods.length }} méthode{{ filteredMethods.length > 1 ? 's' : '' }} sur {{ analysisMethods.length }}</p>
            <UButton v-if="search || stage !== 'all' || availability !== 'all'" label="Réinitialiser les filtres" icon="i-lucide-rotate-ccw" color="neutral" variant="ghost" size="sm" @click="resetFilters" />
          </div>
        </section>

        <div v-if="filteredMethods.length" class="grid items-start gap-8 lg:grid-cols-[220px_minmax(0,1fr)]">
          <nav aria-label="Sommaire des méthodes" class="space-y-4 rounded-lg border border-default p-4 lg:sticky lg:top-4 lg:max-h-[calc(100dvh-12rem)] lg:overflow-y-auto">
            <p class="text-sm font-semibold">Sur cette page</p>
            <div v-for="section in visibleSections" :key="section.id" class="space-y-2">
              <a :href="`#${section.id}`" class="block text-xs font-semibold uppercase tracking-wide text-muted hover:text-primary">{{ section.title }}</a>
              <a v-for="method in section.methods" :key="method.id" :href="`#${method.id}`" class="block rounded px-2 py-1 text-sm hover:bg-elevated hover:text-primary focus-visible:outline-primary">{{ method.title }}</a>
            </div>
          </nav>

          <div class="min-w-0 space-y-10">
            <section v-for="section in visibleSections" :id="section.id" :key="section.id" class="scroll-mt-4 space-y-5" :aria-labelledby="`${section.id}-title`">
              <header>
                <h2 :id="`${section.id}-title`" class="flex items-center gap-2 text-xl font-semibold"><UIcon :name="section.icon" class="size-5 shrink-0 text-primary" />{{ section.title }}</h2>
                <p class="mt-2 text-sm leading-6 text-muted">{{ section.description }}</p>
              </header>
              <UCard v-for="method in section.methods" :id="method.id" :key="method.id" as="article" class="scroll-mt-4" :aria-labelledby="`${method.id}-title`">
                <template #header>
                  <div class="space-y-3">
                    <h3 :id="`${method.id}-title`" class="text-lg font-semibold text-highlighted"><a :href="`#${method.id}`" class="hover:text-primary">{{ method.title }}</a></h3>
                    <div class="flex flex-wrap gap-2">
                      <UBadge :color="method.availability === 'complement' ? 'neutral' : 'primary'" variant="subtle">{{ availabilityLabels[method.availability] }}</UBadge>
                      <UBadge v-for="methodStage in method.stages" :key="methodStage" color="neutral" variant="outline">{{ stageLabels[methodStage] }}</UBadge>
                    </div>
                  </div>
                </template>
                <dl class="grid gap-x-6 gap-y-5 text-sm leading-6 md:grid-cols-2">
                  <div><dt class="font-semibold text-highlighted">Définition</dt><dd class="mt-1 text-muted">{{ method.definition }}</dd></div>
                  <div><dt class="font-semibold text-highlighted">Fonctionnement</dt><dd class="mt-1 text-muted">{{ method.explanation }}</dd></div>
                  <div><dt class="font-semibold text-highlighted">Cas d’usage</dt><dd class="mt-1 text-muted">{{ method.useCase }}</dd></div>
                  <div><dt class="font-semibold text-highlighted">Intérêt</dt><dd class="mt-1 text-muted">{{ method.benefit }}</dd></div>
                  <div><dt class="font-semibold text-highlighted">Réglages et disponibilité</dt><dd class="mt-1 text-muted">{{ method.parameters }}</dd></div>
                  <div><dt class="font-semibold text-highlighted">Limites et interprétation</dt><dd class="mt-1 text-muted">{{ method.limitations }}</dd></div>
                </dl>
                <template #footer>
                  <p class="text-sm leading-6"><span class="font-semibold">Quand l’utiliser ? </span>{{ method.timing }}</p>
                  <a v-if="method.reference" :href="method.reference.url" target="_blank" rel="noopener noreferrer" class="mt-3 inline-flex items-center gap-1 text-sm text-primary underline underline-offset-4">{{ method.reference.label }}<UIcon name="i-lucide-arrow-up-right" class="size-4" /><span class="sr-only"> (nouvel onglet)</span></a>
                </template>
              </UCard>
            </section>
          </div>
        </div>
        <UEmpty v-else icon="i-lucide-search-x" title="Aucune méthode ne correspond" description="Essayez un autre terme ou élargissez les filtres.">
          <template #actions><UButton label="Réinitialiser les filtres" color="neutral" variant="outline" @click="resetFilters" /></template>
        </UEmpty>

        <UCard>
          <template #header><h2 class="font-semibold">Lire les résultats et préparer la suite</h2></template>
          <ul class="list-disc space-y-2 pl-5 text-sm leading-6 text-muted">
            <li>Commencez par les compteurs et les distributions, puis choisissez les détecteurs adaptés à chaque type de colonne. Les méthodes Bronze s’appliquent globalement à la table ; le parcours Silver permet des groupes de comparaison.</li>
            <li>Les réglages communs Bronze peuvent être personnalisés par colonne. La réinitialisation d’une colonne rétablit les réglages communs. Relancez les tables concernées après modification ; toutes doivent être à jour pour la validation finale.</li>
            <li>Le réglage « Exemples par groupe » limite les lignes d’exemple présentées, sans réduire le nombre de lignes analysées. Les quatre détecteurs sont activés par défaut lorsqu’ils sont applicables.</li>
            <li>Une anomalie statistique est une question à examiner. Documentez la décision métier avant d’introduire une correction, une exclusion ou une règle de transformation en Silver.</li>
            <li>Pour la modélisation, séparez les jeux avant d’apprendre les paramètres d’imputation, de mise à l’échelle ou d’encodage. Appliquez ensuite les paramètres de l’entraînement aux jeux de validation et de test.</li>
          </ul>
          <a href="https://scikit-learn.org/stable/common_pitfalls.html#data-leakage" target="_blank" rel="noopener noreferrer" class="mt-4 inline-block text-sm text-primary underline underline-offset-4">Référence : scikit-learn — prévenir les fuites de données <span class="sr-only">(nouvel onglet)</span></a>
        </UCard>
      </div>
  </DocumentationPage>
</template>
