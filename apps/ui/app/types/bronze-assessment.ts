import type { SilverAnalysis } from './silver'
import type { BronzeContractConfig } from './contract'
export interface BronzeBusinessQuestion {id:string;table:string;column:string;reason:string;count:number|null;question:string;answer:string;answer_revision:number;answered_at:string|null;dismissed:boolean;origin?:'manual';created_at?:string}
export interface BronzeMethodSettings {methods:string[];rare_frequency:number;iqr:number;mad:number;zscore:number;max_examples:number}
export interface BronzeTableAnalysisSettings extends BronzeMethodSettings {columns:Record<string,BronzeMethodSettings>}
export interface BronzeAnalysisSettings extends BronzeMethodSettings {tables:Record<string,BronzeTableAnalysisSettings>}
export interface BronzeAnalysisSuggestions {
  table:string;generated_at:string;settings:BronzeTableAnalysisSettings;explanations:string[]
  profile:{rows:number;columns:number;null_cells:number;raw_distinct_rows:number;exact_duplicate_rows:number}
  columns:Record<string,{type:string;rows:number;nulls:number;distinct:number;numeric_count:number;methods:Record<string,{applicable:boolean;recommended:boolean;threshold:number;candidates:number;reason:string}>}>
}
export interface BronzeAssessment {
  ready:boolean;revision:number;metadata_editable:boolean;markdown:string|null;defaults:BronzeAnalysisSettings
  current_tables:string[]
  files:{id:string;filename:string;format:string;configs:BronzeContractConfig[]}[]
  schema:{column_types:string[];operations:string[];timezones:string[];silver_types:Record<string,string[]>;postgres_types:string[]}
  report:(SilverAnalysis & {id:string;analyzed_at:string;settings:BronzeAnalysisSettings;questions:BronzeBusinessQuestion[]})|null
}
