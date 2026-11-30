<script setup lang="ts">
import {modelManagementError} from '~/utils/model-management'
const props=defineProps<{modelId:string;modelName:string;version?:{id:string;number:number};compact?:boolean}>()
const emit=defineEmits<{deleted:[]}>()
const baseURL=useApiBase(),toast=useToast(),route=useRoute()
const open=ref(false),confirmation=ref(''),busy=ref(false),exporting=ref(false),error=ref('')
const expected=computed(()=>props.version ? `Version ${props.version.number}` : props.modelName)
watch(open,()=>{confirmation.value='';error.value=''})
async function exportModel(){
  exporting.value=true;error.value=''
  try{
    const blob=await $fetch<Blob>(`/models/${props.modelId}/export`,{baseURL,responseType:'blob'})
    const url=URL.createObjectURL(blob),anchor=document.createElement('a')
    anchor.href=url;anchor.download=`${props.modelName.replace(/[^\p{L}\p{N}_-]/gu,'_')}.indusense.zip`
    anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
    toast.add({title:'Archive du modèle téléchargée',description:'Toutes les versions et leurs données sont incluses.',color:'success'})
  }catch(failure){toast.add({title:'Export impossible',description:await modelManagementError(failure),color:'error'})}
  finally{exporting.value=false}
}
async function remove(){
  if(confirmation.value!==expected.value || busy.value)return
  busy.value=true;error.value=''
  try{
    const result=await $fetch<{deleted:boolean;warnings:string[]}>(props.version ? `/model-versions/${props.version.id}` : `/models/${props.modelId}`,{baseURL,method:'DELETE',body:{confirmation:confirmation.value}})
    open.value=false
    await refreshNuxtData('workflow-models')
    toast.add({title:props.version ? 'Version supprimée':'Modèle supprimé',description:result.warnings.join(' ') || undefined,color:result.warnings.length ? 'warning':'success'})
    if(route.query.modele===props.modelId && (!props.version || route.query.version===props.version.id))await navigateTo(props.version ? `/modeles?modele=${props.modelId}`:'/modeles')
    emit('deleted')
  }catch(failure){error.value=await modelManagementError(failure)}finally{busy.value=false}
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-1">
    <UTooltip v-if="!version" text="Exporter le modèle et toutes ses versions"><UButton icon="i-lucide-download" :label="compact ? undefined:'Exporter'" :aria-label="`Exporter le modèle ${modelName}`" color="neutral" variant="ghost" :loading="exporting" @click="exportModel" /></UTooltip>
    <UTooltip :text="version ? `Supprimer la version ${version.number}`:'Supprimer le modèle et toutes ses versions'"><UButton icon="i-lucide-trash-2" :label="compact ? undefined:'Supprimer'" :aria-label="version ? `Supprimer la version ${version.number}`:`Supprimer le modèle ${modelName}`" color="error" variant="ghost" @click="open=true" /></UTooltip>
  </div>
  <UModal v-model:open="open" :dismissible="!busy" :title="version ? `Supprimer la version ${version.number} ?`:`Supprimer ${modelName} ?`" description="Cette suppression est définitive." :close="!busy">
    <template #body>
      <div class="space-y-4">
        <UAlert color="warning" variant="subtle" icon="i-lucide-triangle-alert" :description="version ? 'Les données, contrats, fichiers et rapports propres à cette version seront supprimés. Les autres versions seront conservées.':'Toutes les versions, leurs données, contrats, fichiers et rapports seront supprimés. Tu peux exporter le modèle avant de continuer.'" />
        <UButton v-if="!version" label="Exporter une archive avant suppression" icon="i-lucide-download" color="neutral" variant="outline" :loading="exporting" :disabled="busy" @click="exportModel" />
        <form id="delete-model-form" @submit.prevent="remove"><UFormField :label="`Pour confirmer, saisis « ${expected} »`" required><UInput v-model="confirmation" autofocus autocomplete="off" aria-label="Confirmation de suppression" class="w-full" :disabled="busy" /></UFormField></form>
        <UAlert v-if="error" color="error" :description="error" />
      </div>
    </template>
    <template #footer><div class="flex w-full justify-end gap-2"><UButton label="Annuler" color="neutral" variant="outline" :disabled="busy" @click="open=false" /><UButton type="submit" form="delete-model-form" label="Supprimer définitivement" color="error" icon="i-lucide-trash-2" :loading="busy" :disabled="confirmation!==expected || busy || exporting" /></div></template>
  </UModal>
</template>
