import copy
from pathlib import Path
import unittest
from indusense_ingestion.gold import proposal,validate,compute

ROOT=Path(__file__).resolve().parents[3]

def recipe():
    config=proposal();config['purpose']='Observer une machine sans utiliser le futur'
    config['observations'].update(source_table='measures',entity_column='machine',time_column='at',justification='Un relevé horaire par machine')
    config['features']=[{'name':'last_value','source_table':'measures','entity_column':'machine','time_column':'at','available_column':'available','column':'value','availability':'column','availability_justification':'','segment_column':'','justification':'Dernière valeur effectivement reçue','type':'NUMBER','sql_type':'DOUBLE PRECISION','method':'last','window_seconds':7200,'lag_seconds':0,'min_points':1,'include_current':True}]
    config['target'].update(method='none',justification='Exploration non supervisée')
    config['partitions'].update(mode='chronological',purge_seconds=0,justification='Mesurer une généralisation dans le futur')
    for name,start,end in [('train',0,4),('validation',4,8),('test',8,12)]:config['partitions'][name].update(start=f'2026-01-01T{start:02}:00:00Z',end=f'2026-01-01T{end:02}:00:00Z')
    return config

def sources():
    return {'measures':[{'_row_id':str(i),'machine':'M1','at':f'2026-01-01T{i:02}:00:00Z','available':f'2026-01-01T{i:02}:30:00Z','value':i} for i in range(12)]}

class GoldTests(unittest.TestCase):
    def test_draft_has_no_invented_target_and_publication_requires_decisions(self):
        config=recipe();config['target']=proposal()['target'];config['features'][0]['availability']=''
        issues=validate(config,{'measures':['machine','at','available','value']},ROOT)
        self.assertTrue(any('cible' in item for item in issues));self.assertTrue(any('Disponibilité' in item for item in issues))
        with self.assertRaises(ValueError):validate(config,{'measures':['machine','at','available','value']},ROOT,complete=True)

    def test_features_use_available_past_and_never_other_entities(self):
        config=recipe();data=sources();data['measures'].append({'_row_id':'other','machine':'M2','at':'2026-01-01T00:00:00Z','available':'2026-01-01T00:00:00Z','value':99999})
        config['observations']['entities']=['M1'];result=compute(config,data)
        self.assertIsNone(result['rows'][0]['data']['last_value']);self.assertEqual(result['rows'][1]['data']['last_value'],0)
        self.assertEqual(result['metrics']['partitions'],{'train':4,'validation':4,'test':4})
        self.assertFalse(result['preprocessing']['fit_performed'])
        self.assertEqual(result['hash'],compute(config,data)['hash'])

    def test_labels_require_maturity_coverage_and_review_and_purge_crossings(self):
        config=recipe();config['target'].update(method='binary-event',source_table='events',entity_column='machine',time_column='at',available_column='reviewed',value_column='event',positive_values=['failure'],horizon_seconds=3600,consolidation_seconds=3600,as_of='2026-01-01T13:00:00Z',matching='entity-time-reviewed',justification='Panne confirmée pendant (t,t+H]')
        config['target']['censor']['justification']='Aucune intervention dans ce scénario validé'
        data=sources();data['events']=[{'_row_id':'event1','machine':'M1','at':'2026-01-01T01:00:00Z','reviewed':'2026-01-01T03:00:00Z','event':'failure'}]
        result=compute(config,data);first=result['rows'][0]
        self.assertEqual(first['label_status'],'pending-review');self.assertIsNone(first['split'])
        self.assertEqual(result['rows'][2]['label_status'],'unknown')
        config['target']['coverage']=[{'entity':'M1','from':'2026-01-01T00:00:00Z','to':'2026-01-01T12:00:00Z','source':'registre validé','justification':'Couverture négative vérifiée'}]
        decisions={first['id']:{'action':'confirm','reason':'Événement apparié par le métier','evidence_hash':first['evidence_hash']}}
        result=compute(config,data,decisions=decisions)
        self.assertEqual(result['rows'][0]['label_status'],'confirmed')
        self.assertEqual(result['rows'][2]['label'],0)
        self.assertTrue(any(item['reason']=='purged_target_or_label_availability' for item in result['exclusions']))
        config['target']['as_of']='2026-01-01T01:00:00Z';self.assertEqual(compute(config,data)['rows'][0]['label_status'],'unknown')

    def test_group_partitions_and_recipe_reject_overlapping_entities(self):
        config=recipe();config['partitions'].update(mode='groups',justification='Machines inédites')
        for name in ('train','validation','test'):config['partitions'][name]['entities']=['M1']
        with self.assertRaises(ValueError):validate(config,{'measures':['machine','at','available','value']},ROOT,complete=True)

    def test_unconfirmed_or_unplaceable_event_never_becomes_a_negative(self):
        config=recipe();config['target'].update(method='binary-event',source_table='events',entity_column='machine',time_column='at',available_column='reviewed',value_column='event',positive_values=['failure'],horizon_seconds=3600,consolidation_seconds=0,as_of='2026-02-01T00:00:00Z',matching='source-validated')
        config['target']['coverage']=[{'entity':'M1','from':'2026-01-01T00:00:00Z','to':'2026-01-02T00:00:00Z','source':'registre','justification':'Suivi complet'}]
        data=sources();data['events']=[{'_row_id':'pending','machine':'M1','at':'2026-01-01T01:00:00Z','reviewed':None,'event':'failure'}]
        self.assertIsNone(compute(config,data)['rows'][0]['label'])
        data['events'][0]['at']=None;self.assertTrue(all(row['label'] is None for row in compute(config,data)['rows']))
