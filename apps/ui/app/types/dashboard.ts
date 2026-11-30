import type { Model,ModelVersion } from './workflow'

export type ResourceKind='report'|'artifact'|'deliverable'|'contract'
export interface DashboardVersion extends ModelVersion {
  created_at:string;read_only:boolean;file_count:number;source_rows:number;bronze_state:string|null;silver_state:string|null
  database_name:string|null;resource_counts:Partial<Record<ResourceKind,number>>;event_count:number;last_event_at:string|null
}
export interface DashboardResource {
  id:string;version_id:string;version_number:number;stage:string;kind:ResourceKind;filename:string;path:string|null
  size_bytes:number|null;modified_at:string|null;generated:boolean;download_path:string
  preview_type:'markdown'|'json'|'text'|'image'|'pdf'|null;preview_path:string|null
}
export interface ResourceTextPreview {filename:string;format:'markdown'|'json'|'text';text:string;truncated:boolean;limit_bytes:number}
export interface DashboardHistory {
  id:number;model_version_id:string;version_number:number;action:string;created_at:string;details:Record<string,unknown>
}
export interface WorkflowDashboard {
  scope:'model'|'version';model:Omit<Model,'versions'> & {created_at:string;database_name:string|null};versions:DashboardVersion[]
  resources:DashboardResource[];resource_counts:Partial<Record<ResourceKind,number>>;history:DashboardHistory[];history_total:number
}
