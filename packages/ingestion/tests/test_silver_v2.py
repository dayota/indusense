import copy
import json
from pathlib import Path
import unittest

from indusense_ingestion.silver_engine import transform,typed
from indusense_ingestion.silver_contracts import validate
from indusense_ingestion.silver_analysis import analyze

ROOT=Path(__file__).resolve().parents[3]


def column(name,kind='TEXT'):
    return {'source_name':name,'target_name':name,'type':kind,'silver_type':{'TEXT':'TEXT','INTEGER':'BIGINT','TIMESTAMPTZ':'TIMESTAMPTZ'}[kind],
        'nullable':True,'null_values':[''],'justification':'Convention métier vérifiée','conversion':{'method':'identity','parameters':{},'justification':'Format source conforme'},
        'privacy':{'action':'none','justification':'Champ technique non nominatif'}}


def contract(columns):
    return {'version':'1.0.0','kind':'SILVER','justification':'Dataset réutilisable',
        'tables':[{'name':'measures','source_table':'raw','justification':'Un relevé par identifiant','primary_key':['id'],
                  'deduplication':{'method':'exact-copies','compare_columns':[column['source_name'] for column in columns],'justification':'Copies du même événement'},'joins':[],
                  'columns':columns,'derived_columns':[],'rules':[],'foreign_keys':[]}],'excluded_columns':[]}


def records(values):
    return {'raw':[{'raw':value,'sources':[{'schema':'1-bronze','table':'raw','row_number':index+1,'source_hash':'a'*64,'batch_id':'b'}]} for index,value in enumerate(values)]}


class SilverEngineTests(unittest.TestCase):
    def test_global_description_is_optional_and_legacy_contracts_are_preserved(self):
        legacy=contract([column('id')])
        for metadata in ({}, {'description':''}, {'description':'Description facultative'},
                         {'justification':''}, {'justification':'Ancien objectif'}):
            with self.subTest(metadata=metadata):
                config=copy.deepcopy(legacy);config.pop('justification');config.update(metadata)
                before=copy.deepcopy(config)
                self.assertEqual(validate(config,{'raw':['id']},ROOT),before)
                self.assertEqual(config,before)

    def test_optional_description_does_not_make_decision_justifications_optional(self):
        config=contract([column('id')]);config.pop('justification')
        for path in (('justification',),('deduplication','justification'),('columns',0,'privacy','justification')):
            with self.subTest(path=path):
                candidate=copy.deepcopy(config);value=candidate['tables'][0]
                for key in path[:-1]:value=value[key]
                value[path[-1]]=' '
                with self.assertRaisesRegex(ValueError,'Toute décision doit être justifiée'):
                    validate(candidate,{'raw':['id']},ROOT)

    def test_diagnostics_respect_reference_population_and_time(self):
        from indusense_ingestion.silver_diagnostics import diagnose,validate as check
        rows=[{'id':str(i),'data':{'x':i,'at':f'2026-01-01T00:{i:02}:00+00:00'}} for i in range(12)]
        rows[-1]['data']['x']=999
        gaps=diagnose('gaps',rows,'at',{'expected_seconds':30,'max_gap_seconds':50})
        self.assertEqual(gaps['gap_count'],11);self.assertEqual(gaps['estimated_missing'],11)
        for method in ('isolation-forest','lof'):
            p={'columns':['x'],'time_column':'at','reference_start':'2026-01-01T00:00:00Z','reference_end':'2026-01-01T00:10:00Z','contamination':.1,'scale':'standard'}
            p.update({'neighbors':3} if method=='lof' else {'estimators':50,'random_state':42})
            check(method,p,{'x','at'});result=diagnose(method,rows,'x',p)
            self.assertEqual(result['reference_rows'],10);self.assertEqual(result['scored_rows'],2)
            self.assertEqual(result,diagnose(method,rows,'x',p))
            if method=='lof':self.assertTrue(any(item['row_id']=='11' for item in result['examples']))
        local=diagnose('local-mad',rows,'x',{'time_column':'at','window_seconds':600,'min_points':3,'threshold':3.5})
        self.assertTrue(any(item['row_id']=='11' for item in local['examples']))

    def test_ordered_conversions_and_derived_business_keys(self):
        config=contract([column('id'),column('value','INTEGER')])
        config['tables'][0]['columns'][1]['conversion']={'method':'pipeline','justification':'Format source documenté','parameters':{'steps':[
            {'method':'trim','parameters':{},'justification':'Espaces externes non significatifs'},
            {'method':'decimal-comma','parameters':{},'justification':'Séparateur décimal source'}]}}
        config['tables'][0]['derived_columns']=[{'target_name':'key','type':'TEXT','silver_type':'TEXT','nullable':False,'operation':'MERGE','operate_on_columns':['id','id'],'parameters':{'method':'concat','separator':'_'},'justification':'Clé stable','privacy':{'action':'none','justification':'Identifiant technique'}}]
        config['tables'][0]['primary_key']=['key']
        validate(config,{'raw':['id','value']},ROOT)
        rows=transform(config,records([{'id':'001','value':' 2 '},{'id':'001','value':' 2 '}]),{})['measures']
        self.assertEqual([row['state'] for row in rows].count('copy'),1)
        self.assertEqual(rows[0]['data']['key'],'001_001')
        self.assertEqual(rows[0]['data']['value'],2)

    def test_temporal_reference_never_selects_an_arbitrary_revision(self):
        config=contract([column('id'),column('at','TIMESTAMPTZ')]);table=config['tables'][0]
        table['joins']=[{'source_table':'ref','left_columns':['id'],'right_columns':['id'],'kind':'left','cardinality':'many-to-one','on_missing':'quarantine','justification':'Version valable à la mesure','temporal':{'time_column':'at','valid_from':'start','valid_to':'end'}}]
        table['columns'].append({**column('ref.name'),'target_name':'name'})
        table['deduplication']['compare_columns'].append('ref.name')
        sources=records([{'id':'1','at':'2026-02-01T00:00:00+00:00'}])
        sources['ref']=[{'raw':row,'sources':[]} for row in [{'id':'1','name':'old','start':'2026-01-01T00:00:00Z','end':'2026-02-01T00:00:00Z'},{'id':'1','name':'new','start':'2026-02-01T00:00:00Z','end':None}]]
        rows=transform(config,sources,{})['measures'];self.assertEqual(rows[0]['data']['name'],'new')
        sources['ref'].append(sources['ref'][-1]);self.assertEqual(transform(config,sources,{})['measures'][0]['state'],'pending')

    def test_missing_values_distinguishes_categories_patterns_and_limited_examples(self):
        config=contract([column('id'),column('value'),column('other'),column('machine')])
        for spec in config['tables'][0]['columns']:spec['null_values']=['','NA']
        values=[{'id':str(index),'value':value,'other':other,'machine':machine} for index,(value,other,machine) in enumerate([
            (None,'','a'),('','present','a'),(' \t',None,'a'),('NA','NA','b'),('N/A','present','b'),('0','false','b')])]
        result=transform(config,records(values),{})
        before=copy.deepcopy(result)
        options={'methods':[{'table':'measures','column':'value','method':'missing-values',
            'parameters':{'compare_columns':['other'],'null_markers':['N/A'],'max_examples':2},'group_by':[]}],'correlations':[]}
        group=analyze(config,result,options)['methods'][0]['groups'][0]
        self.assertEqual(group['affected_rows'],5)
        value=group['missing_columns'][0]
        self.assertEqual([value[key] for key in ('nulls','source_nulls','empty_strings','whitespace_strings','declared_markers')],[3,1,1,1,2])
        self.assertEqual(group['missing_patterns'][0]['columns'],['value','other'])
        self.assertEqual(group['missing_patterns'][0]['count'],3)
        self.assertTrue(group['examples_limited']);self.assertEqual(len(group['missing_examples']),2)
        self.assertEqual(result,before)
        options['methods'][0]['group_by']=['machine']
        self.assertEqual([group['affected_rows'] for group in analyze(config,result,options)['methods'][0]['groups']],[3,2])
        options['methods'][0]['parameters']['compare_columns']=['unknown']
        with self.assertRaises(ValueError):analyze(config,result,options)

    def test_missing_values_never_exposes_protected_source_inputs(self):
        config=contract([column('id'),column('badge')])
        config['tables'][0]['columns'][1]['privacy']={'action':'hmac','secret_ref':'INDUSENSE_ANON_TEST','justification':'Protection'}
        result=transform(config,records([{'id':'a','badge':'secret-badge'}]),{'INDUSENSE_ANON_TEST':b'secret'})
        result['measures'][0]['analysis_inputs']={'badge':'secret-badge'}
        options={'methods':[{'table':'measures','column':'badge','method':'missing-values',
            'parameters':{'compare_columns':[],'null_markers':['secret-badge'],'max_examples':1},'group_by':[]}],'correlations':[]}
        group=analyze(config,result,options)['methods'][0]['groups'][0]
        self.assertEqual(group['affected_rows'],1)
        self.assertNotIn('secret-badge',json.dumps(group))
        self.assertEqual(len(group['missing_examples'][0]['values']['badge']),64)

    def test_analysis_and_correlations_do_not_require_justifications(self):
        config=contract([column('id'),column('value','INTEGER'),column('other','INTEGER')])
        result=transform(config,records([{'id':str(index),'value':str(index),'other':str(index*2)} for index in range(4)]),{})
        options={'methods':[{'table':'measures','column':'value','method':'histogram','parameters':{'bins':2},'group_by':[]}],
                 'correlations':[{'table':'measures','columns':['value','other'],'group_by':[]}]}
        report=analyze(config,result,options)
        self.assertEqual(len(report['methods']),1)
        self.assertEqual(report['correlations'][0]['cells'][1]['pearson'],1)
        for spec in options['methods']+options['correlations']:spec['justification']=''
        self.assertEqual(len(analyze(config,result,options)['correlations']),1)
        del options['methods'][0]['parameters']
        with self.assertRaises(ValueError):analyze(config,result,options)

    def test_conflicts_are_all_quarantined_and_exact_copies_keep_lineage(self):
        config=contract([column('id'),column('value','INTEGER')])
        sources=records([{'id':'a','value':'1'},{'id':'a','value':'2'},{'id':'b','value':'3'},{'id':'b','value':'3'}]);before=copy.deepcopy(sources)
        result=transform(config,sources,{})['measures']
        self.assertEqual([row['state'] for row in result],['pending','pending','retained','copy'])
        self.assertEqual(result[3]['canonical_id'],result[2]['id']);self.assertEqual(sources,before)

    def test_explicit_privacy_requires_secret_and_does_not_leak_original_in_changes(self):
        config=contract([column('id'),column('badge')]);privacy={'action':'hmac','secret_ref':'INDUSENSE_ANON_TEST','justification':'Liaison approuvée sans badge lisible'}
        config['tables'][0]['columns'][1]['privacy']=privacy
        sources=records([{'id':'a','badge':'secret-badge'},{'id':'b','badge':'secret-badge'}])
        missing=transform(config,sources,{})['measures']
        self.assertTrue(all(row['state']=='pending' and row['data']['badge'] is None for row in missing))
        # The secret is resolved before execution by the service; pure conversion also reports failure without publishing raw content.
        result=transform(config,sources,{'INDUSENSE_ANON_TEST':b'secret'})['measures']
        self.assertEqual(result[0]['data']['badge'],result[1]['data']['badge'])
        self.assertEqual(len(result[0]['data']['badge']),64)
        self.assertNotIn('secret-badge',json.dumps([row['changes'] for row in result]))

    def test_forward_fill_respects_real_duration_and_operating_segment(self):
        config=contract([column('id'),column('value','INTEGER'),column('time','TIMESTAMPTZ'),column('machine'),column('segment')])
        config['tables'][0]['derived_columns']=[{'target_name':'estimated','operation':'IMP','operate_on_columns':['value'],'type':'INTEGER','silver_type':'BIGINT','nullable':True,
            'parameters':{'method':'forward-fill','group_by':['machine'],'time_column':'time','segment_column':'segment','max_gap_seconds':300},
            'justification':'Propagation bornée validée','privacy':{'action':'none','justification':'Mesure physique'}}]
        values=[{'id':str(index),'value':value,'time':instant,'machine':'m','segment':segment} for index,(value,instant,segment) in enumerate([
            ('5','2026-01-01T00:00:00+00:00','a'),('','2026-01-01T00:02:00+00:00','a'),('','2026-01-01T00:07:00+00:00','a'),('','2026-01-01T00:03:00+00:00','b')])]
        result=transform(config,records(values),{})['measures']
        self.assertEqual([row['data']['estimated'] for row in result],[5,5,None,None])
        self.assertEqual([row['data']['value'] for row in result],[5,None,None,None])

    def test_no_implicit_rounding_and_no_automatic_statistical_rejection(self):
        spec=column('value','INTEGER');spec.update(type='DECIMAL',silver_type='NUMERIC(6,2)')
        with self.assertRaises(ValueError):typed('12.345',spec)
        config=contract([column('id'),column('value','INTEGER')])
        config['tables'][0]['rules']=[{'column':'value','method':'iqr','parameters':{'threshold':1.5,'group_by':[]},'action':'quarantine','justification':'Test'}]
        with self.assertRaisesRegex(ValueError,'jamais rejeter'):validate(config,{'raw':['id','value']},ROOT)

    def test_analysis_methods_are_descriptive_and_mad_zero_is_reported(self):
        config=contract([column('id'),column('value','INTEGER')]);result=transform(config,records([{'id':str(index),'value':'1'} for index in range(4)]),{})
        analysis=analyze(config,result,{'methods':[{'table':'measures','column':'value','method':'mad','parameters':{'threshold':3},'group_by':[],'justification':'Comparer la dispersion'}],'correlations':[]})
        self.assertIn('nulle',analysis['methods'][0]['groups'][0]['note'])
        self.assertEqual(sum(row['state']=='retained' for row in result['measures']),4)

    def test_time_plot_sampling_is_explicit_and_does_not_change_counts(self):
        config=contract([column('id'),column('value','INTEGER'),column('time','TIMESTAMPTZ')])
        rows=[{'id':str(index),'value':str(index),'time':f'2026-01-01T00:0{index}:00+00:00'} for index in range(5)]
        result=transform(config,records(rows),{})
        analysis=analyze(config,result,{'methods':[{'table':'measures','column':'value','method':'timeseries','parameters':{'time_column':'time','max_points':2},'group_by':[],'justification':'Observer la tendance'}],'correlations':[]})
        group=analysis['methods'][0]['groups'][0]
        self.assertTrue(group['sampled']);self.assertEqual(group['available_points'],5);self.assertEqual(len(group['points']),2)
        self.assertEqual(analysis['tables']['measures']['rows'],5)


if __name__=='__main__':unittest.main()
