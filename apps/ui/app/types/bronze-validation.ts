import type { BronzeContractConfig } from './contract'
export interface BronzeValidationContext {id:string;sha256:string;configs:BronzeContractConfig[]}
export interface BronzeValidationReport {
  file_id:string;filename:string;validated_at:string;valid:boolean;stale:boolean;context:BronzeValidationContext[]
  checks:{rule:number;label:string;status:'passed'|'failed'|'blocked'|'not_applicable';detail:string;errors:{location:string;message:string;rule:number}[]}[]
}
