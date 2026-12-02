<script setup lang="ts">
const value=defineModel<string>({required:true})
const props=defineProps<{items:{label:string;value:string}[];emptyLabel:string;disabled?:boolean}>()
// Reka Select reserves the empty string. Keep that UI detail out of contracts.
const selection=computed({get:()=>value.value ? `value:${value.value}`:'unset',set:(selected:string)=>{value.value=selected==='unset'?'':selected.slice(6)}})
const options=computed(()=>[{label:props.emptyLabel,value:'unset'},...props.items.map(item=>({...item,value:`value:${item.value}`}))])
</script>
<template><USelect v-model="selection" :items="options" :disabled="disabled" class="w-full" /></template>
