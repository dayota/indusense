import type { Model } from '~/types/workflow'

const emptyModels=():Model[]=>[]

export function useModelCatalog(){
  return useFetch<Model[]>('/models',{key:'workflow-models',baseURL:useApiBase(),default:emptyModels})
}
