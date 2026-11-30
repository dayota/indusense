import type { ModelVersion,ModelVersionStatus } from '~/types/workflow'

export const MODEL_STAGES=[
  {label:'Bronze',value:'bronze',icon:'i-lucide-database'},
  {label:'Silver',value:'silver',icon:'i-lucide-layers'},
  {label:'Gold',value:'gold',icon:'i-lucide-sparkles'},
  {label:'Entraînement',value:'training',icon:'i-lucide-brain-circuit'},
  {label:'Promotion',value:'promotion',icon:'i-lucide-trophy'}
] as const
export type ModelStage=typeof MODEL_STAGES[number]['value']

export function findModelVersion(versions:ModelVersion[],requestedId:unknown){
  return versions.find(version=>version.id===requestedId) ?? versions[0]
}

export function stageForStatus(status:ModelVersionStatus):ModelStage{
  if(status==='ingestion-bronze')return 'bronze'
  if(status==='ingestion-silver')return 'silver'
  if(status==='ingestion-gold')return 'gold'
  if(status==='training')return 'training'
  return 'promotion'
}

export function isModelStage(value:unknown):value is ModelStage{
  return MODEL_STAGES.some(stage=>stage.value===value)
}

export function stageAccessible(stage:ModelStage,status:ModelVersionStatus){
  return MODEL_STAGES.findIndex(item=>item.value===stage)<=MODEL_STAGES.findIndex(item=>item.value===stageForStatus(status))
}
