"""Regression coverage for analysis integrity, using artificial records only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.database import Database
from src.experiments import summarize, calibration_curve, study_completeness, export_analysis, compare_methods


def row(trial_id='one', **overrides):
    values=dict(trial_id=trial_id,timestamp='2026-12-02T00:00:00+00:00',
                phase='pilot',mode='SIMULATION',method='BASELINE',level=3,
                config='config one',participant_id='P01',actual_finger='RI',
                claimed_id='DEMO001',condition='NORMAL',truth='GENUINE',
                status='MATCH',score=.9,threshold=.75,Q=80.,
                acquisition_ms=1.,analysis_ms=1.,matching_ms=1.,total_ms=4.,error='')
    values.update(overrides)
    return values


class ExperimentRegressions(unittest.TestCase):
    def test_missing_score_does_not_crash_or_count_as_decision(self):
        groups,errors=summarize([row(),row('bad',score=None)])
        self.assertEqual(groups[0]['attempts'],1)
        self.assertEqual(groups[0]['FRR'],0)
        self.assertTrue(any('Missing decision score' in e for e in errors))

    def test_nonfinite_and_malformed_fields_are_excluded(self):
        for field,value in [('score',float('nan')),('Q',float('inf')),
                            ('total_ms',float('nan')),('acquisition_ms',None),
                            ('level','invalid'),('truth','UNKNOWN')]:
            with self.subTest(field=field):
                groups,errors=summarize([row(**{field:value})])
                self.assertEqual(groups,[])
                self.assertTrue(errors)

    def test_duplicate_trial_does_not_change_denominators(self):
        data=[row('genuine'),row('impostor',truth='IMPOSTOR',score=.1,status='NO_MATCH')]
        groups,errors=summarize(data+[data[1]])
        self.assertEqual(groups[0]['attempts'],2)
        self.assertEqual(groups[0]['impostor_matched'],1)
        self.assertEqual(groups[0]['FAR'],0)
        self.assertEqual(len(errors),1)

    def test_threshold_sweep_keeps_configuration_snapshots_separate(self):
        data=[row('g1'),row('i1',truth='IMPOSTOR',score=.2,status='NO_MATCH'),
              row('g2',config='config two',score=.1,status='NO_MATCH'),
              row('i2',config='config two',truth='IMPOSTOR',score=.8)]
        curves=calibration_curve(data)
        at75={r['config']:r for r in curves if r['threshold']==.75}
        self.assertEqual(at75['config one']['FAR'],0)
        self.assertEqual(at75['config one']['FRR'],0)
        self.assertEqual(at75['config two']['FAR'],1)
        self.assertEqual(at75['config two']['FRR'],1)
        self.assertEqual(at75['config one']['genuine_n'],1)

    def test_pilot_classes_from_different_configs_cannot_form_a_curve(self):
        self.assertEqual(calibration_curve([row(),row('two',config='other',truth='IMPOSTOR')]),[])

    def test_calibration_rejects_nonfinite_scores_and_covers_negative_thresholds(self):
        data=[row(),row('i',truth='IMPOSTOR',score=-.2,status='NO_MATCH'),
              row('bad',score=float('nan')),row('none',score=None)]
        curves=calibration_curve(data)
        self.assertEqual(len(curves),201)
        at_negative=next(r for r in curves if r['threshold']==-.1)
        self.assertEqual(at_negative['FAR'],0)
        self.assertEqual(at_negative['genuine_n'],1)

    def test_cancellation_is_separate_and_does_not_fill_evaluation_slot(self):
        data=[row('good',phase='evaluation'),
              row('cancel',phase='evaluation',status='CANCELLED',score=None,Q=None)]
        groups,errors=summarize(data)
        self.assertEqual(errors,[])
        self.assertEqual(groups[0]['genuine_matched'],1)
        self.assertEqual(groups[0]['cancelled'],1)
        self.assertEqual(groups[0]['missing_genuine'],119)
        self.assertEqual(groups[0]['cancellation_rate'],.5)
        self.assertEqual(groups[0]['acquisition_failure_rate'],0)
        progress=study_completeness(data,'SIMULATION')
        self.assertEqual(progress['evaluation_attempts'],1)
        self.assertEqual(progress['cancelled_evaluation_attempts'],1)
        base=next(c for c in progress['configurations'] if c['method']=='BASELINE' and c['level']==3)
        self.assertEqual(base['missing']['GENUINE'],119)

    def test_comparison_retains_config_identity(self):
        groups,_=summarize([row('base',status='NO_MATCH',score=.1),
                           row('screen',method='SCREENING')])
        comparison=compare_methods(groups)[0]
        self.assertEqual(comparison['config'],'config one')
        self.assertEqual(comparison['relative_FRR_reduction'],1)

    def test_export_retains_bad_raw_record_but_excludes_it_from_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Database(Path(temp)/'test.db','SIMULATION')
            db.participant('P01','pilot',True)
            db.trial(row('valid'))
            db.trial(row('bad',score=None))
            folder=Path(temp)/'export'
            result=export_analysis(db,folder)
            self.assertEqual(result['records_received'],2)
            self.assertEqual(result['records_analyzed'],1)
            self.assertTrue(result['validation_errors'])
            self.assertIn('bad',(folder/'trials.csv').read_text(encoding='utf-8-sig'))
            parsed=json.loads((folder/'analysis.json').read_text(encoding='utf-8'))
            self.assertEqual(parsed['groups'][0]['attempts'],1)
            self.assertTrue((folder/'distributions.png').is_file())


if __name__=='__main__':
    unittest.main(verbosity=2)
