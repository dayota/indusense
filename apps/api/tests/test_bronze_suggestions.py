import json
import math
import unittest

from indusense_api.services import bronze_assessment,bronze_suggestions
from indusense_ingestion.silver_engine import rare_scores


def make_profile(columns,values):
    config={'target':{'table':'mesures'},'columns':[{'target_name':name,'type':kind} for name,kind in columns]}
    rows=[{'data':dict(zip((name for name,_ in columns),row))} for row in values]
    return bronze_suggestions.profile(config,rows,{'raw_distinct_rows':len(rows),'exact_duplicate_rows':0})


class BronzeSuggestionsTests(unittest.TestCase):
    def test_numeric_proposals_adapt_to_distribution_and_match_analysis_scores(self):
        values=[math.exp(index/20) for index in range(200)]
        proposal=make_profile([('value','NUMBER')],[[value] for value in values])
        methods=proposal['columns']['value']['methods']
        self.assertGreater(methods['iqr']['threshold'],1.5)
        for method in ('iqr','mad','zscore'):
            with self.subTest(method=method):
                self.assertTrue(methods[method]['applicable'])
                self.assertTrue(methods[method]['recommended'])
                found,note=rare_scores(values,method,methods[method]['threshold'])
                self.assertIsNone(note);self.assertEqual(methods[method]['candidates'],len(found))
        self.assertFalse(methods['rare-frequency']['applicable'])
        self.assertEqual(proposal['profile']['rows'],200)
        self.assertEqual(bronze_assessment.options({'tables':{'mesures':proposal['settings']}})['tables']['mesures'],proposal['settings'])

    def test_frequency_uses_observed_counts_and_total_rows(self):
        proposal=make_profile([('category','TEXT')],[['common']]*998+[['rare']]*2)
        frequency=proposal['columns']['category']['methods']['rare-frequency']
        self.assertEqual(frequency['threshold'],.002);self.assertEqual(frequency['candidates'],2)
        self.assertTrue(frequency['recommended']);self.assertIn('2/1000',frequency['reason'])

    def test_excluded_types_zero_dispersion_small_samples_and_nulls(self):
        for kind in ('IDENTIFIER','DATE','TIME','TIMESTAMP','TIMESTAMPTZ','BOOLEAN'):
            with self.subTest(kind=kind):
                proposal=make_profile([('id',kind)],[['same']]*30)
                self.assertFalse(proposal['columns']['id']['methods']['rare-frequency']['applicable'])
        constant=make_profile([('value','INTEGER')],[[4]]*30)
        for method in ('iqr','mad','zscore'):
            self.assertFalse(constant['columns']['value']['methods'][method]['applicable'])
        self.assertEqual(constant['settings']['columns']['value']['methods'],[])
        small=make_profile([('value','NUMBER')],[[1],[2],[3],[None]])
        self.assertEqual(small['settings']['columns']['value']['methods'],[])
        self.assertIn('Petit effectif',small['columns']['value']['methods']['iqr']['reason'])
        missing=make_profile([('value','NUMBER')],[[None]]*4)
        self.assertEqual(missing['profile']['null_cells'],4)
        empty=make_profile([('value','NUMBER')],[])
        self.assertEqual(empty['settings']['max_examples'],1)
        for proposal in (constant,small,missing,empty):json.dumps(proposal,allow_nan=False)

    def test_columns_get_their_own_thresholds_and_common_values_summarize_them(self):
        proposal=make_profile([('normal','NUMBER'),('skewed','NUMBER')],[[index,math.exp(index/20)] for index in range(200)])
        ordinary=proposal['settings']['columns']['normal']['iqr'];skewed=proposal['settings']['columns']['skewed']['iqr']
        self.assertNotEqual(ordinary,skewed)
        self.assertAlmostEqual(proposal['settings']['iqr'],(ordinary+skewed)/2)
        self.assertLessEqual(proposal['settings']['max_examples'],50)
