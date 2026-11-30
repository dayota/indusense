<script setup lang="ts">
import {modelManagementError} from '~/utils/model-management'
const baseURL=useApiBase(),toast=useToast()
const open=ref(false),file=ref<File>(),name=ref(''),busy=ref(false),checking=ref(false),error=ref('')
const preview=ref<{name:string;description:string;versions:number;files:number;size_bytes:number}>()
watch(open,()=>{file.value=undefined;preview.value=undefined;name.value='';error.value=''})
async function selectFile(event:Event){
  const selected=(event.target as HTMLInputElement).files?.[0]
  file.value=selected;preview.value=undefined;error.value=''
  if(!selected)return
  if(selected.size>512*1024*1024){error.value='L’archive est limitée à 512 Mio.';return}
  checking.value=true
  try{
    const body=new FormData();body.append('file',selected)
    preview.value=await $fetch('/models/import/preview',{baseURL,method:'POST',body})
    name.value=`${preview.value!.name} (copie)`.slice(0,120)
  }catch(failure){error.value=await modelManagementError(failure)}finally{checking.value=false}
}
async function importModel(){
  if(!file.value || !preview.value || !name.value.trim() || busy.value)return
  busy.value=true;error.value=''
  try{
    const body=new FormData();body.append('file',file.value);body.append('name',name.value.trim())
    const result=await $fetch<{id:string;name:string;notice:string}>('/models/import',{baseURL,method:'POST',body})
    await refreshNuxtData('workflow-models');open.value=false
    toast.add({title:`Modèle « ${result.name} » importé`,description:result.notice,color:'success'})
    await navigateTo(`/modeles?modele=${result.id}`)
  }catch(failure){error.value=await modelManagementError(failure)}finally{busy.value=false}
}
</script>

<template>
  <UButton label="Importer un modèle" icon="i-lucide-upload" color="neutral" variant="outline" @click="open=true" />
  <UModal v-model:open="open" :dismissible="!busy && !checking" :close="!busy && !checking" title="Importer un modèle" description="Restaure une archive InduSense dans un nouveau modèle indépendant.">
    <template #body><form id="import-model-form" class="space-y-4" @submit.prevent="importModel">
      <UFormField label="Archive du modèle (.indusense.zip)" required><input type="file" accept=".zip,application/zip" aria-label="Archive du modèle" :disabled="busy || checking" class="block w-full rounded-md border border-default p-3 text-sm file:mr-3 file:rounded file:border-0 file:bg-elevated file:px-3 file:py-2" @change="selectFile" /></UFormField>
      <p v-if="checking" role="status" class="flex items-center gap-2 text-sm text-muted"><UIcon name="i-lucide-loader-circle" class="animate-spin" />Vérification du contenu et des empreintes…</p>
      <template v-if="preview"><UAlert color="success" variant="subtle" icon="i-lucide-archive" :title="preview.name" :description="`${preview.versions} version(s) · ${preview.files} fichier(s) · ${(preview.size_bytes/1024/1024).toLocaleString('fr-FR',{maximumFractionDigits:1})} Mio décompressés`" /><UFormField label="Nom du modèle importé" required><UInput v-model="name" maxlength="120" class="w-full" :disabled="busy" /></UFormField><p class="text-xs text-muted">Les préparations en cours demanderont une nouvelle analyse et une nouvelle approbation de migration.</p></template>
      <UAlert v-if="error" color="error" :description="error" />
    </form></template>
    <template #footer><div class="flex w-full justify-end gap-2"><UButton label="Annuler" color="neutral" variant="outline" :disabled="busy || checking" @click="open=false" /><UButton type="submit" form="import-model-form" label="Importer le modèle" icon="i-lucide-upload" :loading="busy" :disabled="!preview || !name.trim() || checking || busy" /></div></template>
  </UModal>
</template>
