<script setup lang="ts">
import type { SilverPrivacy } from '~/types/silver'
const policy = defineModel<SilverPrivacy>({ required: true })
defineProps<{ disabled: boolean }>()
</script>
<template>
  <div class="grid items-start gap-3 rounded border border-default p-3 md:grid-cols-2">
    <UFormField label="Confidentialité — choix explicite" required><USelect v-model="policy.action" :disabled="disabled" :items="[{ label: 'Conserver la valeur — à justifier', value: 'none' }, { label: 'Masquer la valeur (NULL)', value: 'redact' }, { label: 'Pseudonymiser par HMAC-SHA256', value: 'hmac' }, { label: 'Supprimer complètement la colonne', value: 'drop' }]" placeholder="Choisir une méthode" class="w-full" /></UFormField>
    <UFormField label="Justification de ce choix" required><UInput v-model="policy.justification" :disabled="disabled" class="w-full" /></UFormField>
    <UFormField v-if="policy.action === 'hmac'" label="Référence du secret serveur" hint="Le secret lui-même ne doit jamais être saisi ici." required class="md:col-span-2"><UInput v-model="policy.secret_ref" :disabled="disabled" placeholder="INDUSENSE_ANON_OPERATORS" class="w-full" /></UFormField>
    <p v-if="policy.action === 'hmac'" class="text-xs text-muted md:col-span-2">La pseudonymisation conserve une liaison stable ; elle ne constitue pas une anonymisation irréversible.</p>
    <p v-if="policy.action === 'drop'" class="text-xs text-muted md:col-span-2">Retire cette colonne des sorties Silver. Les données Bronze restent conservées. Les autres colonnes peuvent encore permettre une identification.</p>
    <p v-if="policy.action === 'drop'" class="text-xs text-muted md:col-span-2">Retirez ses dépendances (clés, jointures, déduplication, conversions, règles et dérivations). Pour une colonne source retirée, seule la conversion neutre identity sans paramètres est acceptée. Ce choix s’applique aux nouvelles exécutions, sans effacer les anciennes versions.</p>
  </div>
</template>
