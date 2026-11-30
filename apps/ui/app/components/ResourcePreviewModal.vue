<script setup lang="ts">
import MarkdownIt from 'markdown-it'
import type {DashboardResource,ResourceTextPreview} from '~/types/dashboard'
const resource=defineModel<DashboardResource|null>('resource',{default:null})
const publicApi=useRuntimeConfig().public.apiBase
const busy=ref(false),failure=ref(''),preview=ref<ResourceTextPreview|null>(null),blobURL=ref('')
let sequence=0
function release(){if(blobURL.value)URL.revokeObjectURL(blobURL.value);blobURL.value=''}
watch(resource,async item=>{
  const current=++sequence;release();preview.value=null;failure.value=''
  if(!item?.preview_path){busy.value=false;return}
  busy.value=true
  try{
    if(item.preview_type==='image'||item.preview_type==='pdf'){
      const blob=await $fetch<Blob>(publicApi+item.preview_path,{responseType:'blob'})
      if(current===sequence)blobURL.value=URL.createObjectURL(blob)
    }else{
      const result=await $fetch<ResourceTextPreview>(publicApi+item.preview_path)
      if(current===sequence)preview.value=result
    }
  }catch(error){if(current===sequence){const detail=(error as {data?:{detail?:string}}).data?.detail;failure.value=typeof detail==='string'?detail:'Impossible de charger l’aperçu. Le téléchargement reste disponible.'}}
  finally{if(current===sequence)busy.value=false}
})
onBeforeUnmount(()=>{sequence++;release()})
const text=computed(()=>{
  if(preview.value?.format==='json' && !preview.value.truncated){try{return JSON.stringify(JSON.parse(preview.value.text),null,2)}catch{}}
  return preview.value?.text ?? ''
})
const markdown=new MarkdownIt({html:false,linkify:false})
// Un rapport ne doit ni exécuter du HTML ni charger des images distantes à l'ouverture.
markdown.renderer.rules.image=(tokens,index)=>markdown.utils.escapeHtml(tokens[index]?.content ?? '')
markdown.renderer.rules.link_open=(tokens,index,options,_env,self)=>{
  tokens[index]!.attrSet('target','_blank');tokens[index]!.attrSet('rel','noopener noreferrer')
  return self.renderToken(tokens,index,options)
}
const html=computed(()=>markdown.render(text.value))
</script>

<template>
  <UModal :open="!!resource" :title="resource?.filename ?? 'Aperçu du document'" description="Consultation du document" :transition="false" :ui="{content:'sm:max-w-5xl max-h-[90vh]',body:'min-h-0 overflow-y-auto'}" @update:open="value=>{if(!value)resource=null}">
    <template #body>
      <div v-if="busy" role="status" class="space-y-3"><p class="text-sm text-muted">Chargement de l’aperçu…</p><USkeleton class="h-64" /></div>
      <UAlert v-else-if="failure" color="error" :description="failure" />
      <template v-else-if="preview">
        <UAlert v-if="preview.truncated" color="warning" :description="`Aperçu limité aux premiers ${preview.limit_bytes/1024} Ko. Télécharge le document pour consulter son contenu complet.`" class="mb-4" />
        <article v-if="preview.format==='markdown'" class="resource-markdown" :aria-label="`Aperçu de ${resource?.filename}`" v-html="html" />
        <pre v-else class="overflow-auto rounded-lg bg-elevated p-4 text-xs leading-6" :aria-label="`Aperçu de ${resource?.filename}`"><code>{{ text }}</code></pre>
      </template>
      <img v-else-if="blobURL && resource?.preview_type==='image'" :src="blobURL" :alt="resource.filename" class="mx-auto max-h-[65vh] max-w-full object-contain" />
      <iframe v-else-if="blobURL && resource?.preview_type==='pdf'" :src="blobURL" :title="resource.filename" class="h-[65vh] w-full rounded border border-default" />
    </template>
    <template #footer><div class="flex w-full justify-end gap-2"><UButton v-if="resource" :to="publicApi+resource.download_path" external icon="i-lucide-download" label="Télécharger" color="neutral" variant="outline" /><UButton label="Fermer" color="neutral" @click="resource=null" /></div></template>
  </UModal>
</template>

<style scoped>
.resource-markdown { overflow-wrap:anywhere; font-size:.875rem; line-height:1.7; }
.resource-markdown :deep(h1), .resource-markdown :deep(h2), .resource-markdown :deep(h3), .resource-markdown :deep(h4) { margin:1.5rem 0 .75rem; font-weight:600; line-height:1.4; }
.resource-markdown :deep(h1) { font-size:1.5rem; }
.resource-markdown :deep(h2) { font-size:1.25rem; }
.resource-markdown :deep(> :first-child) { margin-top:0; }
.resource-markdown :deep(p), .resource-markdown :deep(ul), .resource-markdown :deep(ol) { margin:.75rem 0; }
.resource-markdown :deep(ul) { list-style:disc; padding-left:1.5rem; }
.resource-markdown :deep(ol) { list-style:decimal; padding-left:1.5rem; }
.resource-markdown :deep(table) { display:block; max-width:100%; overflow-x:auto; border-collapse:collapse; margin:1rem 0; }
.resource-markdown :deep(th), .resource-markdown :deep(td) { border:1px solid var(--ui-border); padding:.5rem .75rem; text-align:left; }
.resource-markdown :deep(th), .resource-markdown :deep(pre) { background:var(--ui-bg-elevated); }
.resource-markdown :deep(pre) { overflow-x:auto; padding:1rem; border-radius:.5rem; }
.resource-markdown :deep(code) { font-size:.85em; }
.resource-markdown :deep(a) { color:var(--ui-primary); text-decoration:underline; }
</style>
