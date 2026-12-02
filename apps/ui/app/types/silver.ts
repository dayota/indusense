export interface SilverPrivacy { action: '' | 'none' | 'redact' | 'hmac' | 'drop'; justification: string; secret_ref?: string }
export interface SilverColumn {
  source_name: string; target_name: string; type: string; silver_type: string; nullable: boolean | null
  null_values: string[]; unit?: string; description?: string; justification: string
  conversion: { method: string; parameters: Record<string, unknown>; justification: string }; privacy: SilverPrivacy
}
export interface SilverDerived { target_name: string; operation: string; operate_on_columns: string[]; type: string; silver_type: string; nullable: boolean | null; parameters: Record<string, unknown>; justification: string; privacy: SilverPrivacy }
export interface SilverRelation { columns: string[]; references_table: string; references_columns: string[]; match: string; on_missing: string; justification: string }
export interface SilverJoin { source_table: string; left_columns: string[]; right_columns: string[]; kind: string; cardinality: string; on_missing: string; justification: string;temporal?:{time_column:string;valid_from:string;valid_to:string} }
export interface SilverRule { column: string; method: string; parameters: Record<string, unknown>; action: string; justification: string }
export interface SilverTable {
  name: string; source_table: string; justification: string; primary_key: string[]
  deduplication: { method: string; compare_columns: string[]; justification: string }; joins: SilverJoin[]; columns: SilverColumn[]
  derived_columns: SilverDerived[]; rules: SilverRule[]; foreign_keys: SilverRelation[]
}
export interface SilverConfig { version: string; kind: string; description?: string; justification?: string; tables: SilverTable[]; excluded_columns: { source_table: string; column: string; justification: string }[] }
export interface SilverContractEditor {config:SilverConfig;existing:boolean;saved:boolean;path:string}
export interface SilverMetric { received: number; retained: number; copies: number; pending: number; excluded: number; reintegrated: number; reconciled: boolean }
export interface SilverAnalysisOptions {
  methods: {table:string;column:string;method:string;parameters:Record<string,unknown>;group_by:string[];justification?:string}[]
  correlations: {table:string;columns:string[];group_by:string[];justification?:string}[]
}
export interface SilverMissingColumn {
  column:string;nulls:number;source_nulls:number;empty_strings:number;whitespace_strings:number
  declared_markers:number;conversion_errors:number;affected:number;missing_ratio:number
}
export interface SilverMissingExample {
  row_id:string;sources:{schema:string;table:string;row_number:number;batch_id:string}[]
  values:Record<string,unknown>;reasons:Record<string,string[]>
}
export interface SilverAnalysis {
  scope?: 'bronze'
  options?: SilverAnalysisOptions
  tables: Record<string, { rows: number; retained: number; copies: number; conflicts: number; pending: number; exact_duplicate_rows?: number; distinct_rows?:number;raw_distinct_rows?:number; columns: Record<string, { rows: number; missing: number; output_nulls: number; distinct: number; raw_distinct?:number; conversion_errors: number; empty_strings?: number; numeric?: Record<string, number> }> }>
  methods: { table: string; column: string; method: string; groups: { group: string; rows: number;examples?:{row_id:string;value:unknown}[];gaps?:{from:string;to:string;seconds:number}[]; suspect_rows?: number; rare_rows?: number; note?: string; bins?: { min: number; max: number; count: number }[]; points?: {x:number;y:number;label:string}[]; available_points?:number; sampled?:boolean; series?:boolean; values?: { value: string; count: number; ratio: number }[]; affected_rows?:number;affected_ratio?:number;missing_columns?:SilverMissingColumn[];missing_patterns?:{columns:string[];count:number;ratio:number}[];missing_examples?:SilverMissingExample[];examples_limited?:boolean }[] }[]
  correlations: { table: string; group: string; cells: { left: string; right: string; pairs: number; pearson: number | null; spearman: number | null }[] }[]
}
export interface SilverState {
  bronze_prefill?:{ready:boolean;analysis_id:string|null;analyzed_at:string|null;tables:Record<string,{rows:number;exact_duplicate_rows:number;declared_key:string[];columns:Record<string,{rows:number;distinct:number;raw_distinct?:number;output_nulls:number;conversion_errors:number}>}>}
  privacy_notice?:string
  exploration?:SilverAnalysis|null;post_analysis?:SilverAnalysis|null;bronze_report?:SilverAnalysis|null;final_seal?:Record<string,unknown>|null
  bronze_declarations?: Record<string, { target_name:string; operation:string; operate_on_columns:string[]; silver_type:string; parameters?:Record<string,unknown>;description?:string }[]>
  revision: number; config: SilverConfig | null; proposal: SilverConfig; readonly: boolean; status: string
  state: string; schema_name: string; database_name: string; can_validate: boolean
  sources: Record<string, { target_name: string; type: string; silver_type: string }[]>
  analysis: SilverAnalysis | null; migration: { hash: string; sql: string } | null; approved_hash: string | null
  metrics: Record<string, SilverMetric>
  runs: { id: string; status: string; phase: string; created_at: string; completed_at: string | null; error: string | null; report: Record<string, unknown> | null }[]
}
export interface SilverIssue { row_id: string; table_name: string; candidate: Record<string, unknown>; errors: { column: string; message: string }[]; state: string; reason: string | null; sources: { table: string; schema: string; row_number: number; batch_id: string; source_hash: string }[] }
