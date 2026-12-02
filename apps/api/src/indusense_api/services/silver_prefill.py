"""Propositions techniques fondées sur le contrat et le diagnostic Bronze courant."""
import copy
from indusense_ingestion.silver_privacy import dropped_sources


def enrich(proposal,configs,report,*,ready,privacy_config=None):
    result=copy.deepcopy(proposal)
    by_name={config['target']['table']:config for config in configs}
    hidden=dropped_sources(privacy_config) if privacy_config else set()
    evidence={'ready':bool(ready),'analysis_id':report.get('id') if ready else None,
              'analyzed_at':report.get('analyzed_at') if ready else None,'tables':{}}
    for table in result['tables']:
        source=table['source_table'];original=by_name.get(source,{})
        # Une description déjà écrite en Bronze est reprise, jamais inventée.
        table['justification']=original.get('description','')
        if not ready:continue
        stats=report.get('tables',{}).get(source)
        if not stats:continue
        columns={name:{key:value[key] for key in ('rows','distinct','raw_distinct','output_nulls','conversion_errors') if key in value}
                 for name,value in stats['columns'].items() if (source,name) not in hidden}
        key=original.get('target',{}).get('natural_key',[])
        evidence['tables'][source]={'rows':stats['rows'],'exact_duplicate_rows':stats.get('exact_duplicate_rows',0),
            'declared_key':key if all((source,name) not in hidden for name in key) else [],
            'columns':columns}
        table['deduplication']['compare_columns']=[column['source_name'] for column in table['columns'] if (source,column['source_name']) not in hidden]
        for column in table['columns']:
            metric=columns.get(column['source_name'])
            if metric and metric['rows']>0 and metric['conversion_errors']==0:
                column['conversion']={'method':'identity','parameters':{},'justification':
                    f"Proposition issue de l’analyse Bronze : {metric['rows']} lignes, aucune incompatibilité de conversion observée. Format conservé ; à confirmer par la simulation Silver."}
    return result,evidence
