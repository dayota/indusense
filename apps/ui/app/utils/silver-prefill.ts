import type { SilverTable } from '../types/silver'

/** Remplit uniquement les champs vides ; aucune politique métier n’est déduite. */
export function prefillSilverTable(table:SilverTable,proposals:SilverTable[],ready:boolean):number {
  let count=0
  const source=proposals.find(item=>item.source_table===table.source_table)
  if(!table.justification.trim() && source?.justification && !table.joins.length){table.justification=source.justification;count++}
  const columns=new Map(proposals.flatMap(item=>item.columns.map(column=>[item.source_table+'.'+column.source_name,column] as const)))
  for(const column of table.columns){
    if(column.privacy.action==='drop')continue
    const key=column.source_name.includes('.') ? column.source_name : table.source_table+'.'+column.source_name
    const candidate=columns.get(key)
    if(!candidate)continue
    for(const field of ['type','silver_type','unit','description'] as const){
      if(!column[field]?.trim() && candidate[field]){column[field]=candidate[field];count++}
    }
    if(column.nullable===null && typeof candidate.nullable==='boolean'){column.nullable=candidate.nullable;count++}
    if(ready && candidate.conversion.method==='identity' && column.type===candidate.type && column.silver_type===candidate.silver_type && (column.unit ?? '')===(candidate.unit ?? '') && !Object.keys(column.conversion.parameters).length){
      if(!column.conversion.method){column.conversion.method='identity';count++}
      if(column.conversion.method==='identity' && !column.conversion.justification.trim()){
        column.conversion.justification=candidate.conversion.justification;count++
      }
    }
  }
  if(ready && source?.deduplication.compare_columns.length && !table.deduplication.compare_columns.length){
    const contributing=table.columns.filter(column=>column.privacy.action!=='drop').map(column=>column.source_name)
    if(contributing.length && contributing.every(name=>columns.has(name.includes('.') ? name : table.source_table+'.'+name))){table.deduplication.compare_columns=[...new Set(contributing)];count++}
  }
  return count
}
