import copy
import json
import unittest
from unittest.mock import patch

from test_silver_v2 import ROOT,column,contract,records
from indusense_ingestion.silver_contracts import validate
from indusense_ingestion.silver_engine import transform
from indusense_ingestion.silver_analysis import analyze
from indusense_ingestion.silver_privacy import published,validate_drops

SECRET='personne-privee@example.invalid'


def config():
    value=contract([column('id'),column('value','INTEGER'),column('secret')])
    table=value['tables'][0]
    table['columns'][-1]['privacy']={'action':'drop','justification':'Identité sans utilité dans Silver'}
    table['deduplication']['compare_columns']=['id','value']
    return value


class SilverDropTests(unittest.TestCase):
    def test_drop_is_removed_before_conversion_and_leaves_only_a_value_free_decision(self):
        value=config();sources=records([{'id':'1','value':'2','secret':SECRET},{'id':'2','value':'invalide','secret':SECRET}]);before=copy.deepcopy(sources)
        validate(value,{'raw':['id','value','secret']},ROOT)
        from indusense_ingestion import silver_engine
        convert=silver_engine.convert
        seen=[]
        def capture(raw,spec):seen.append(spec['target_name']);return convert(raw,spec)
        with patch.object(silver_engine,'convert',side_effect=capture):result=transform(value,sources,{})
        self.assertNotIn('secret',seen);self.assertEqual(sources,before)
        self.assertEqual([row['state'] for row in result['measures']],['retained','pending'])
        for row in result['measures']:
            self.assertNotIn('secret',row['data']);self.assertNotIn('secret',row['quality'])
            decision=next(item for item in row['changes'] if item['method']=='privacy/drop')
            self.assertNotIn('old',decision);self.assertNotIn('new',decision)
        self.assertNotIn(SECRET,json.dumps(result))
        other=copy.deepcopy(sources)
        for row in other['raw']:row['raw']['secret']='autre secret'
        self.assertEqual(transform(value,other,{}),result)
        report=analyze(published(value),result,{'methods':[],'correlations':[]})
        self.assertNotIn('secret',report['tables']['measures']['columns'])

    def test_dropped_derived_column_is_never_calculated(self):
        value=config();table=value['tables'][0]
        table['derived_columns']=[{'target_name':'derived_secret','type':'TEXT','silver_type':'TEXT','nullable':False,'operation':'MERGE','operate_on_columns':['id','id'],'parameters':{'method':'concat','separator':'|'},'justification':'Ancienne dérivation','privacy':{'action':'drop','justification':'Ne pas publier ce rapprochement'}}]
        validate(value,{'raw':['id','value','secret']},ROOT)
        with patch('indusense_ingestion.silver_engine.merge',side_effect=AssertionError('Dérivation supprimée exécutée')):
            result=transform(value,records([{'id':'one','value':'2','secret':SECRET}]),{})
        self.assertNotIn('derived_secret',result['measures'][0]['data'])
        self.assertNotIn('one|one',json.dumps(result))

    def test_dependencies_are_rejected_with_their_context(self):
        cases=[('clé primaire',lambda t:t.update(primary_key=['secret'])),
               ('déduplication',lambda t:t['deduplication']['compare_columns'].append('secret')),
               ('conversion',lambda t:t['columns'][-1]['conversion'].update(method='trim')),
               ('règle',lambda t:t['rules'].append({'column':'secret','method':'allowed','parameters':{'values':['x']},'action':'flag','justification':'Contrôle'})),
               ('règle',lambda t:t['rules'].append({'column':'value','method':'mad','parameters':{'threshold':3,'group_by':['secret']},'action':'flag','justification':'Contrôle'})),
               ('dérivée',lambda t:t['derived_columns'].append({'target_name':'copie','operation':'MERGE','operate_on_columns':['secret'],'parameters':{}})),
               ('jointure gauche',lambda t:t['joins'].append({'source_table':'raw','left_columns':['secret'],'right_columns':['id']})),
               ('jointure droite',lambda t:t['joins'].append({'source_table':'raw','left_columns':['id'],'right_columns':['secret']})),
               ('temporelle',lambda t:t['joins'].append({'source_table':'raw','left_columns':['id'],'right_columns':['id'],'temporal':{'time_column':'secret','valid_from':'value','valid_to':'id'}})),
               ('validité',lambda t:t['joins'].append({'source_table':'raw','left_columns':['id'],'right_columns':['id'],'temporal':{'time_column':'value','valid_from':'secret','valid_to':'id'}})),
               ('étrangère',lambda t:t['foreign_keys'].append({'columns':['secret'],'references_table':'measures','references_columns':['id']})),
               ('propagation',lambda t:t['derived_columns'].append({'target_name':'fill','operation':'IMP','operate_on_columns':['value'],'parameters':{'method':'forward-fill','group_by':['id'],'time_column':'value','segment_column':'secret'}}))]
        for context,change in cases:
            with self.subTest(context=context):
                value=config();change(value['tables'][0])
                with self.assertRaisesRegex(ValueError,context):validate_drops(value)
        value=config();value['tables'][0]['columns'].append({**column('secret'),'target_name':'alias'})
        with self.assertRaisesRegex(ValueError,'projection'):validate_drops(value)
        value=config();value['tables'][0]['columns'][-1]['privacy']['justification']=' '
        with self.assertRaisesRegex(ValueError,'justifiée'):validate(value,{'raw':['id','value','secret']},ROOT)

    def test_existing_actions_keep_their_behavior(self):
        for action in ('none','redact','hmac'):
            with self.subTest(action=action):
                value=config();table=value['tables'][0];table['deduplication']['compare_columns'].append('secret')
                table['columns'][-1]['privacy']={'action':action,'justification':'Choix explicite'}
                if action=='hmac':table['columns'][-1]['privacy']['secret_ref']='INDUSENSE_ANON_TEST'
                validate(value,{'raw':['id','value','secret']},ROOT)
                result=transform(value,records([{'id':'one','value':'2','secret':SECRET}]),{'INDUSENSE_ANON_TEST':b'test-key'})['measures'][0]
                self.assertIn('secret',result['data'])
                if action=='none':self.assertEqual(result['data']['secret'],SECRET)
                elif action=='redact':self.assertIsNone(result['data']['secret'])
                else:self.assertEqual(len(result['data']['secret']),64);self.assertNotIn(SECRET,json.dumps(result))
