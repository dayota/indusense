<script setup lang="ts">
const values=defineModel<(string|number|boolean|null)[]>({required:true})
defineProps<{label:string;disabled:boolean}>()
</script>
<template><div class="space-y-2"><p class="text-sm font-medium">{{ label }}</p><div v-for="(_,index) in values" :key="index" class="flex items-end gap-2"><SilverValueField v-model="values[index]" :label="`Valeur ${index+1}`" :disabled="disabled" scalar-only class="flex-1" /><UButton v-if="!disabled" icon="i-lucide-x" aria-label="Retirer la valeur" color="neutral" @click="values.splice(index,1)" /></div><UButton v-if="!disabled" label="Ajouter une valeur" color="neutral" variant="outline" @click="values.push('')" /></div></template>
