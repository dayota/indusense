<script setup lang="ts">
const values = defineModel<string[]>({ required: true })
defineProps<{ label: string; disabled?: boolean }>()
</script>

<template>
  <fieldset class="space-y-2">
    <legend class="text-sm font-medium">{{ label }}</legend>
    <p class="text-xs text-muted">Une valeur par ligne. Un champ laissé vide représente le texte vide.</p>
    <div v-for="(_,index) in values" :key="index" class="flex items-center gap-2">
      <UInput v-model="values[index]" :aria-label="`${label} — valeur ${index + 1}`" :disabled="disabled" placeholder="Texte exact, éventuellement vide" class="min-w-0 flex-1" />
      <UButton v-if="!disabled" icon="i-lucide-trash-2" :aria-label="`Retirer la valeur ${index + 1}`" color="error" variant="ghost" @click="values.splice(index,1)" />
    </div>
    <p v-if="!values.length" class="text-xs text-muted">Aucune valeur déclarée.</p>
    <UButton v-if="!disabled" label="Ajouter une valeur" icon="i-lucide-plus" color="neutral" variant="soft" @click="values.push('')" />
  </fieldset>
</template>
