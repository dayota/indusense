<script setup lang="ts">
const value = defineModel<unknown>({ required: true })
const props = defineProps<{ label: string; disabled?: boolean; hint?: string }>()
const validity = inject<Ref<Record<string, boolean>>>('silverJsonValidity', ref({}))
const id = useId()
const draft = ref('')
const failure = ref('')
defineExpose({ valid: computed(() => !failure.value) })
watch(value, next => { draft.value = JSON.stringify(next, null, 2); failure.value = ''; validity.value[id] = true }, { immediate: true, deep: true })
function update(text: string) {
  draft.value = text
  try { value.value = JSON.parse(text); failure.value = ''; validity.value[id] = true }
  catch { failure.value = 'JSON invalide : corrige la saisie avant de continuer.'; validity.value[id] = false }
}
onBeforeUnmount(() => { delete validity.value[id] })
</script>
<template><UFormField :label="props.label" :hint="props.hint" :error="failure"><UTextarea :model-value="draft" :disabled="props.disabled" :rows="4" class="w-full" :ui="{ base: 'font-mono text-xs' }" @update:model-value="update(String($event))" /></UFormField></template>
