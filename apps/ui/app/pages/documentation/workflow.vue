<script setup lang="ts">
import { workflowStages } from '~/data/ingestion-workflow'
import { documentPageUrl } from '~~/shared/types/documentation'
useHead({ title: 'Workflow de l’ingestion au Gold dataset — InduSense' })
const references = [
  { label: 'Processus d’ingestion Bronze', path: 'ingestion_donnees/01-INGESTION_PROCESS.md' },
  { label: 'Bronze vers Silver — guide didactique', path: 'ingestion_donnees/14_bronze_vers_silver_guide_stagiaires-didactique.md' },
  { label: 'Bronze vers Silver — guide complet', path: 'ingestion_donnees/14_bronze_vers_silver_guide_stagiaires-complete.md' },
  { label: 'De la source au dataset d’entraînement', path: 'ingestion_donnees/02-GUIDE_INGESTION_DONNEES.md' },
  { label: 'Atelier local : versionner un Gold Parquet avec DVC', path: 'ingestion_donnees/18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md' },
]
</script>

<template>
  <DocumentationPage title="Workflow vers Gold">
    <header class="space-y-3">
      <UBadge icon="i-lucide-workflow" variant="subtle">Le parcours des données</UBadge>
      <h1 class="text-3xl font-semibold tracking-tight text-highlighted">De l’ingestion au dataset Gold</h1>
      <p class="max-w-3xl leading-7 text-muted">Comprendre ce que chaque palier reçoit, ce qu’il produit et ce qui autorise le passage à la suite. Les sources restent traçables et les décisions de préparation sont documentées.</p>
    </header>
    <nav aria-label="Étapes du workflow" class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <a v-for="(stage, index) in workflowStages" :key="stage.id" :href="`#${stage.id}`" class="rounded-lg border border-default p-4 hover:border-primary focus-visible:outline-primary">
        <div class="flex items-center justify-between"><UIcon :name="stage.icon" class="size-6 text-primary" /><span class="text-xs text-muted">0{{ index + 1 }}</span></div>
        <p class="mt-3 font-semibold">{{ stage.title }}</p>
        <p class="mt-2 text-xs text-muted">{{ stage.status }}</p>
      </a>
    </nav>
    <UAlert color="info" icon="i-lucide-info" title="Où en est l’application ?" description="Bronze et Silver sont disponibles. La validation Silver ouvre le statut ingestion-gold. Les étapes de construction, d’export et de validation du dataset Gold ci-dessous décrivent la cible du projet ; elles ne sont pas encore exécutables dans l’interface." />
    <div class="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_260px]">
      <div class="min-w-0 space-y-6">
        <UCard v-for="stage in workflowStages" :id="stage.id" :key="stage.id" as="section" class="scroll-mt-4" :aria-labelledby="`${stage.id}-title`">
          <template #header>
            <div class="flex flex-wrap items-center justify-between gap-3">
              <h2 :id="`${stage.id}-title`" class="flex items-center gap-2 text-xl font-semibold"><UIcon :name="stage.icon" class="size-5 shrink-0 text-primary" />{{ stage.title }}</h2>
              <UBadge :color="stage.id === 'gold' ? 'warning' : 'neutral'" variant="subtle">{{ stage.status }}</UBadge>
            </div>
            <p class="mt-3 text-sm leading-6 text-muted">{{ stage.goal }}</p>
          </template>
          <ol class="space-y-5">
            <li v-for="[title, description] in stage.steps" :key="title" class="border-l-2 border-primary/30 pl-4">
              <h3 class="font-semibold">{{ title }}</h3>
              <p class="mt-2 text-sm leading-7 text-muted">{{ description }}</p>
            </li>
          </ol>
          <template #footer>
            <dl class="space-y-3 text-sm leading-6">
              <div><dt class="font-semibold">Livrables</dt><dd class="mt-1 text-muted">{{ stage.output }}</dd></div>
              <div><dt class="font-semibold">Point de contrôle</dt><dd class="mt-1 text-muted">{{ stage.gate }}</dd></div>
            </dl>
          </template>
        </UCard>
      </div>
      <aside class="space-y-5 xl:sticky xl:top-4" aria-label="Repères et références">
        <UCard>
          <template #header><h2 class="font-semibold">Un exemple concret</h2></template>
          <ol class="list-decimal space-y-3 pl-4 text-sm leading-6 text-muted">
            <li><strong class="text-highlighted">Bronze :</strong> archiver les mesures de température, incidents et maintenances avec leur provenance.</li>
            <li><strong class="text-highlighted">Silver :</strong> harmoniser les unités et la chronologie, traiter les conflits et conserver les décisions de correction.</li>
            <li><strong class="text-highlighted">Gold :</strong> à 14 h, calculer les variables sur le passé disponible ; déterminer ensuite si une panne confirmée survient dans l’horizon convenu.</li>
          </ol>
          <p class="mt-4 text-xs leading-5 text-muted">Une maintenance connue seulement après 14 h ne peut pas servir de prédicteur à 14 h.</p>
        </UCard>
        <UCard>
          <template #header><h2 class="font-semibold">À garder à chaque étape</h2></template>
          <ul class="list-disc space-y-2 pl-4 text-sm leading-6 text-muted"><li>La version et les empreintes des entrées.</li><li>Le contrat et la recette utilisés.</li><li>Les métriques et contrôles de sortie.</li><li>Les décisions et leurs justifications.</li><li>La provenance des données produites.</li></ul>
        </UCard>
      </aside>
    </div>
    <UCard>
      <template #header><h2 class="font-semibold">Approfondir le parcours</h2></template>
      <div class="flex flex-wrap gap-3"><UButton to="/documentation/methodes" label="Choisir une méthode d’analyse" icon="i-lucide-scan-search" color="neutral" variant="outline" /><UButton to="/documentation/ressources" label="Tous les documents et images" icon="i-lucide-folder-open" color="neutral" variant="outline" /></div>
      <ul class="mt-5 space-y-3 text-sm"><li v-for="reference in references" :key="reference.path"><NuxtLink :to="documentPageUrl(reference.path)" class="text-primary underline underline-offset-4">{{ reference.label }}</NuxtLink></li></ul>
      <p class="mt-5 text-xs leading-5 text-muted">Les guides de référence conservent leur contexte historique. Ce workflow synthétise le parcours relationnel actuel ; les descriptions plus anciennes peuvent présenter d’autres conventions.</p>
    </UCard>
  </DocumentationPage>
</template>
