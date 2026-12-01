<script setup lang="ts">
const value = defineModel<unknown>({ required: true })
const props = defineProps<{ label: string; disabled?: boolean;scalarOnly?:boolean }>()
const kind = computed(() => value.value === null ? 'null' : Array.isArray(value.value) ? 'array' : typeof value.value === 'object' ? 'object' : typeof value.value === 'number' ? 'number' : typeof value.value === 'boolean' ? 'boolean' : 'string')
const fieldName = ref('')
const items = computed(()=>[{label:'Texte',value:'string'},{label:'Nombre',value:'number'},{label:'Booléen',value:'boolean'},{label:'NULL',value:'null'},{label:'Liste',value:'array'},{label:'Objet',value:'object'}].filter(item=>!props.scalarOnly || ['string','number','boolean'].includes(item.value)))
function changeKind(next: string) { value.value = ({string:'',number:undefined,boolean:undefined,null:null,array:[],object:{}} as Record<string,unknown>)[next]; selectedKind.value = next }
const selectedKind = ref(kind.value)
watch(value, next => { if(next !== undefined) selectedKind.value = kind.value }, {deep:true})
const array = computed(() => Array.isArray(value.value) ? value.value : [])
const object = computed(() => value.value && typeof value.value === 'object' && !Array.isArray(value.value) ? value.value as Record<string,unknown> : {})
function addField() { if(fieldName.value && !Object.hasOwn(object.value,fieldName.value)) { object.value[fieldName.value]='';fieldName.value='' } }
function setNumber(next:unknown) { value.value=next==='' || next==null ? undefined : Number(next) }
</script>

<template>
  <fieldset class="space-y-2 rounded border border-default p-3">
    <legend class="px-1 text-sm font-medium">{{ props.label }}</legend>
    <UFormField label="Nature de la valeur"><USelect :model-value="selectedKind" :items="items" :disabled="disabled" class="w-full" @update:model-value="changeKind(String($event))" /></UFormField>
    <UInput v-if="selectedKind==='string'" :model-value="String(value ?? '')" :aria-label="label" :disabled="disabled" class="w-full" placeholder="Texte exact, éventuellement vide" @update:model-value="value=String($event)" />
    <UInput v-else-if="selectedKind==='number'" :model-value="typeof value==='number' ? value : undefined" type="number" step="any" :aria-label="label" :disabled="disabled" class="w-full" @update:model-value="setNumber" />
    <USelect v-else-if="selectedKind==='boolean'" :model-value="typeof value==='boolean' ? value : undefined" :items="[{label:'Vrai',value:true},{label:'Faux',value:false}]" :aria-label="label" :disabled="disabled" placeholder="Choisir" class="w-full" @update:model-value="value=$event" />
    <p v-else-if="selectedKind==='null'" class="text-sm text-muted">Valeur explicitement nulle.</p>
    <template v-else-if="selectedKind==='array'">
      <div v-for="(_,index) in array" :key="index" class="space-y-2">
        <SilverValueField v-model="array[index]" :label="`Élément ${index + 1}`" :disabled="disabled" />
        <UButton v-if="!disabled" label="Retirer l’élément" color="error" variant="ghost" @click="array.splice(index,1)" />
      </div>
      <UButton v-if="!disabled" label="Ajouter un élément" color="neutral" variant="soft" @click="array.push('')" />
    </template>
    <template v-else-if="selectedKind==='object'">
      <div v-for="(_,key) in object" :key="key" class="space-y-2">
        <SilverValueField v-model="object[key]" :label="String(key)" :disabled="disabled" />
        <UButton v-if="!disabled" label="Retirer la propriété" color="error" variant="ghost" @click="delete object[key]" />
      </div>
      <div v-if="!disabled" class="flex gap-2"><UInput v-model="fieldName" aria-label="Nom de la propriété" class="min-w-0 flex-1" /><UButton label="Ajouter une propriété" :disabled="!fieldName || Object.hasOwn(object,fieldName)" color="neutral" @click="addField" /></div>
    </template>
    <UCheckbox v-if="selectedKind==='string'" :model-value="value===''" label="Utiliser un texte vide" :disabled="disabled" @update:model-value="value=$event ? '' : undefined" />
  </fieldset>
</template>
