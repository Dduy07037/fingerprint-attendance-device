"""Persistent/local service acceptance checks; all captures are mathematical images."""
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.attendance import Application
from src.database import Database
from src.experiments import export_analysis,compare_methods,summarize
from src.fingerprint_matcher import unpack
from src.sensor import SyntheticSensor,synthetic_image
import src.enrollment as enrollment_module


class ServiceAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'acceptance.db'
        self.db=Database(self.path,'SIMULATION')
        self.sensor=SyntheticSensor()
        self.app=Application(self.db,self.sensor)
        self.app.login('acceptance-only-password')
        self.db.add_student('SV123','ĐẶNG THỊ ĐỨC')
        self.db.participant('P01','pilot',True)

    def tearDown(self):
        self.temp.cleanup()

    def enroll(self,method='SCREENING',pid='P01',finger='RI',sid='SV123'):
        draft=self.app.enrollment(sid,pid,finger,method,target_samples=2)
        draft.add(synthetic_image())
        self.assertEqual(draft.add(synthetic_image())[0],'ENROLLED')
        return draft

    def session(self):
        self.db.create_session('BUOI123')
        self.db.session_status('BUOI123','OPEN')

    def test_vietnamese_roster_search_accepts_case_accents_and_plain_typing(self):
        for term in ('đặng','ĐỨC','dang thi duc','duc',' sv123 '):
            with self.subTest(term=term):
                self.assertEqual([r['student_id'] for r in self.db.students(term)],['SV123'])
        self.assertEqual(self.db.students('khong co'),[])

    def test_profile_reopen_retains_enrollment_session_and_attendance(self):
        self.enroll();self.session()
        self.assertEqual(self.app.authenticate('SV123','BUOI123')['status'],'ATTENDANCE_RECORDED')
        reopened=Application(Database(self.path,'SIMULATION'),SyntheticSensor())
        self.assertFalse(reopened.admin)
        reopened.login('acceptance-only-password')
        self.assertIn('SCREENING',reopened.db.students()[0]['fingerprint'])
        self.assertEqual(reopened.authenticate('SV123','BUOI123')['status'],'DUPLICATE')
        self.assertEqual(len(reopened.db.query('SELECT * FROM attendance')),1)

    def test_deleting_reference_during_capture_revokes_pending_attendance(self):
        self.enroll();self.session()
        def capture(**kwargs):
            self.db.delete_templates('SV123')
            return synthetic_image()
        with patch.object(self.sensor,'capture',side_effect=capture):
            result=self.app.authenticate('SV123','BUOI123')
        self.assertEqual(result['status'],'TEMPLATE_CHANGED')
        self.assertFalse(self.db.query('SELECT * FROM attendance'))

    def test_replacing_reference_during_capture_rejects_stale_verification(self):
        self.enroll();self.session()
        def capture(**kwargs):
            self.enroll()
            return synthetic_image()
        with patch.object(self.sensor,'capture',side_effect=capture):
            result=self.app.authenticate('SV123','BUOI123')
        self.assertEqual(result['status'],'TEMPLATE_CHANGED')
        self.assertFalse(self.db.query('SELECT * FROM attendance'))

    def test_two_methods_cannot_silently_represent_different_fingers_or_people(self):
        self.enroll('BASELINE')
        self.db.participant('P02','pilot',True)
        for pid,finger in (('P02','RI'),('P01','LI')):
            with self.subTest(pid=pid,finger=finger):
                with self.assertRaisesRegex(ValueError,'same participant and finger'):
                    self.app.enrollment('SV123',pid,finger,'SCREENING',target_samples=2)
        self.enroll('SCREENING')

    def test_concurrent_drafts_recheck_identity_at_atomic_save(self):
        first=self.app.enrollment('SV123','P01','RI','BASELINE',target_samples=2)
        second=self.app.enrollment('SV123','P01','LI','SCREENING',target_samples=2)
        first.add(synthetic_image());second.add(synthetic_image())
        first.add(synthetic_image())
        with self.assertRaisesRegex(ValueError,'same participant and finger'):
            second.add(synthetic_image())
        self.assertTrue(second.done)
        self.assertEqual(len(self.db.query('SELECT * FROM templates')),1)

    def test_research_snapshot_keeps_actual_enrollment_policy_after_q_changes(self):
        self.enroll()
        self.app.set_config(60,[.65,.75,.85],'PILOT change, not calibrated')
        self.app.authenticate('SV123',trial={'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'})
        recorded=json.loads(self.db.query('SELECT config FROM trials')[0]['config'])
        self.assertEqual(recorded['q_threshold'],60)
        self.assertEqual(recorded['enrollment_policy']['q_threshold'],55)

    def test_screening_and_baseline_reference_policy_mismatch_is_not_pooled(self):
        self.enroll('BASELINE')
        self.app.set_config(60,[.65,.75,.85],'PILOT change')
        self.enroll('SCREENING')
        for method in ('BASELINE','SCREENING'):
            self.app.authenticate('SV123',method=method,trial={'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'})
        groups,errors=summarize(self.db.query('SELECT * FROM trials'))
        self.assertEqual(errors,[])
        self.assertEqual(compare_methods(groups),[])

    def test_invalid_reference_float_overflow_and_flat_arrays_are_rejected(self):
        for value in (0.,1e300):
            buffer=io.BytesIO()
            np.savez_compressed(buffer,ridges=np.full((2,80,80),value),masks=np.ones((2,80,80),np.uint8))
            with self.assertRaisesRegex(ValueError,'Invalid template data'):
                unpack(buffer.getvalue())

    def test_blank_attendance_session_cannot_silently_become_verification(self):
        self.enroll()
        with patch.object(self.sensor,'capture') as capture:
            with self.assertRaises(ValueError):
                self.app.authenticate('SV123','')
            capture.assert_not_called()
        self.assertFalse(self.db.query('SELECT * FROM attendance'))

    def test_incomplete_research_details_do_not_capture_or_log_normal_verification(self):
        self.enroll()
        for details in ({},[],{'participant_id':'P01','phase':'pilot'}):
            with self.subTest(details=details):
                with patch.object(self.sensor,'capture') as capture:
                    with self.assertRaises(ValueError):
                        self.app.authenticate('SV123',trial=details)
                    capture.assert_not_called()
        self.assertFalse(self.db.query('SELECT * FROM trials'))

    def test_non_numeric_settings_are_friendly_validation_errors(self):
        for q,levels in ((None,[.6,.7,.8]),(55,None),(55,['bad',.7,.8])):
            with self.assertRaisesRegex(ValueError,'numeric Q'):
                self.app.set_config(q,levels,None)

    def test_evaluation_reference_completeness_counts_pairs_and_two_fingers(self):
        self.db.participant('P06','evaluation',True)
        self.db.add_student('P06_RI');self.db.add_student('P06_LI')
        for sid,finger in (('P06_RI','RI'),('P06_LI','LI')):
            for method in ('BASELINE','SCREENING'):
                self.enroll(method,'P06',finger,sid)
        result=export_analysis(self.db,Path(self.temp.name)/'export')
        refs=result['completeness']['references']
        self.assertEqual(refs['enrolled_references'],4)
        self.assertEqual(refs['distinct_fingers'],2)
        self.assertEqual(refs['paired_claimed_ids'],2)
        self.assertEqual(refs['missing_references'],44)

    def assert_late_enrollment_cancelled(self,stage,replacement=False):
        if replacement:
            self.enroll()
        before=self.db.query('SELECT * FROM templates')
        draft=self.app.enrollment('SV123','P01','RI','SCREENING',target_samples=2)
        draft.add(synthetic_image())
        cancel=threading.Event()
        native=getattr(enrollment_module,stage)
        def interrupt(*args,**kwargs):
            result=native(*args,**kwargs)
            cancel.set()
            return result
        with patch('src.enrollment.'+stage,side_effect=interrupt):
            status,_=draft.add(synthetic_image(),cancel=cancel)
        self.assertEqual(status,'ENROLLMENT_CANCELLED')
        self.assertTrue(draft.done)
        self.assertEqual(draft.samples,[])
        self.assertEqual(self.db.query('SELECT * FROM templates'),before)
        self.assertEqual(self.db.query("SELECT status FROM events WHERE kind='ENROLLMENT_FINAL' ORDER BY id DESC LIMIT 1")[0]['status'],'ENROLLMENT_CANCELLED')

    def test_cancel_during_enrollment_comparison_creates_no_template(self):
        self.assert_late_enrollment_cancelled('compare')

    def test_cancel_during_enrollment_comparison_preserves_replaced_reference(self):
        self.assert_late_enrollment_cancelled('compare',replacement=True)

    def test_cancel_during_enrollment_protection_creates_no_template(self):
        self.assert_late_enrollment_cancelled('protect')

    def test_cancel_during_enrollment_protection_preserves_replaced_reference(self):
        self.assert_late_enrollment_cancelled('protect',replacement=True)

    def test_cancel_during_first_sample_analysis_or_extraction_keeps_no_sample(self):
        for stage in ('analyze','extract'):
            with self.subTest(stage=stage):
                draft=self.app.enrollment('SV123','P01','RI','SCREENING',target_samples=2)
                cancel=threading.Event()
                native=getattr(enrollment_module,stage)
                def interrupt(*args,**kwargs):
                    result=native(*args,**kwargs)
                    cancel.set()
                    return result
                with patch('src.enrollment.'+stage,side_effect=interrupt):
                    status,_=draft.add(synthetic_image(),cancel=cancel)
                self.assertEqual(status,'ENROLLMENT_CANCELLED')
                self.assertTrue(draft.done)
                self.assertEqual(draft.samples,[])
                self.assertFalse(self.db.query('SELECT * FROM templates'))

    def test_precancelled_enrollment_does_not_analyze(self):
        draft=self.app.enrollment('SV123','P01','RI','SCREENING',target_samples=2)
        cancel=threading.Event();cancel.set()
        with patch('src.enrollment.analyze') as analysis:
            self.assertEqual(draft.add(synthetic_image(),cancel=cancel)[0],'ENROLLMENT_CANCELLED')
            analysis.assert_not_called()
        self.assertTrue(draft.done)


if __name__=='__main__':
    unittest.main(verbosity=2)
