import copy
import unittest
from indusense_api.services.silver_prefill import enrich
from indusense_api.services.silver_v2 import proposal


class SilverPrefillTests(unittest.TestCase):
    def test_only_current_nonempty_compatible_columns_receive_identity_and_no_policy_is_invented(self):
        catalog={'raw':[{'target_name':name,'type':'TEXT','silver_type':'TEXT'} for name in ('ok','bad','empty')]}
        configs=[{'target':{'table':'raw','natural_key':['ok']},'description':'Description métier déjà validée'}]
        report={'id':'analysis','analyzed_at':'2026-12-01T00:00:00Z','tables':{'raw':{'rows':5,'exact_duplicate_rows':1,'columns':{
            name:{'rows':0 if name=='empty' else 5,'conversion_errors':1 if name=='bad' else 0,'distinct':2,'output_nulls':1} for name in ('ok','bad','empty')}}},'methods':[{'values':['NE-PAS-COPIER-VALEUR']} ]}
        original=copy.deepcopy(report)
        result,evidence=enrich(proposal(catalog),configs,report,ready=True)
        self.assertEqual([column['conversion']['method'] for column in result['tables'][0]['columns']],['identity','',''])
        self.assertEqual(result['tables'][0]['justification'],configs[0]['description'])
        self.assertEqual(result['tables'][0]['primary_key'],[])
        self.assertEqual(evidence['tables']['raw']['declared_key'],['ok'])
        self.assertNotIn('NE-PAS-COPIER-VALEUR',str(evidence));self.assertEqual(report,original)
        result,evidence=enrich(proposal(catalog),configs,report,ready=False)
        self.assertTrue(all(column['conversion']['method']=='' for column in result['tables'][0]['columns']))
        self.assertEqual(evidence['tables'],{});self.assertEqual(result['tables'][0]['deduplication']['compare_columns'],[])

    def test_dropped_sources_do_not_gain_diagnostics_or_partial_key_suggestions(self):
        catalog={'raw':[{'target_name':name,'type':'TEXT','silver_type':'TEXT'} for name in ('id','secret')]}
        config=proposal(catalog);config['tables'][0]['columns'][1]['privacy']['action']='drop'
        report={'tables':{'raw':{'rows':1,'columns':{name:{'rows':1,'conversion_errors':0,'distinct':1,'output_nulls':0} for name in ('id','secret')}}}}
        result,evidence=enrich(proposal(catalog),[{'target':{'table':'raw','natural_key':['id','secret']}}],report,ready=True,privacy_config=config)
        self.assertNotIn('secret',evidence['tables']['raw']['columns'])
        self.assertEqual(evidence['tables']['raw']['declared_key'],[])
        self.assertEqual(result['tables'][0]['columns'][1]['conversion']['method'],'')
