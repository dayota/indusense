<script setup lang="ts">
import type { SilverPrivacy } from '~/types/silver'
const policy = defineModel<SilverPrivacy>({ required: true })
defineProps<{ disabled: boolean }>()
</script>
<template>
  <div class="grid items-start gap-3 rounded border border-default p-3 md:grid-cols-2">
    <UFormField label="Anonymisation — choix explicite" required><USelect v-model="policy.action" :disabled="disabled" :items="[{ label: 'Aucune — à justifier', value: 'none' }, { label: 'Supprimer la valeur (NULL)', value: 'redact' }, { label: 'Pseudonymiser par HMAC-SHA256', value: 'hmac' }]" placeholder="Choisir une méthode" class="w-full" /></UFormField>
    <UFormField label="Justification de ce choix" required><UInput v-model="policy.justification" :disabled="disabled" class="w-full" /></UFormField>
    <UFormField v-if="policy.action === 'hmac'" label="Référence du secret serveur" hint="Le secret lui-même ne doit jamais être saisi ici." required class="md:col-span-2"><UInput v-model="policy.secret_ref" :disabled="disabled" placeholder="INDUSENSE_ANON_OPERATORS" class="w-full" /></UFormField>
    <p v-if="policy.action === 'hmac'" class="text-xs text-muted md:col-span-2">La pseudonymisation conserve une liaison stable ; elle ne constitue pas une anonymisation irréversible.</p>
  </div>
</template>
