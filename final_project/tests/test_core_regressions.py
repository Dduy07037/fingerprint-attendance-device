"""Regression tests for failures found during the second review; synthetic only."""
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.attendance import Application
from src.database import Database,identifier
from src.fingerprint_matcher import extract,pack,unpack,verify
from src.sensor import SyntheticSensor,ElanSensor,SensorError,synthetic_image


class CoreRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Database(Path(self.temp.name)/'test.db','SIMULATION')
        self.sensor=SyntheticSensor()
        self.app=Application(self.db,self.sensor)
        self.app.login('synthetic-only-password')
        self.db.add_student('DEMO001')
        self.db.participant('P01','pilot',True)

    def tearDown(self):
        self.temp.cleanup()

    def enroll(self,pid='P01',method='SCREENING'):
        draft=self.app.enrollment('DEMO001',pid,'RI',method,target_samples=2)
        draft.add(synthetic_image())
        self.assertEqual(draft.add(synthetic_image())[0],'ENROLLED')
        return draft

    def open_session(self):
        self.db.create_session('CLASS009')
        self.db.session_status('CLASS009','OPEN')

    def test_research_trial_cannot_record_attendance(self):
        self.enroll();self.open_session()
        with patch.object(self.sensor,'capture') as capture:
            with self.assertRaisesRegex(ValueError,'Research trials cannot record attendance'):
                self.app.authenticate('DEMO001','CLASS009',trial={
                    'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'})
            capture.assert_not_called()
        self.assertFalse(self.db.query('SELECT * FROM attendance'))
        self.assertFalse(self.db.query('SELECT * FROM trials'))

    def test_cancel_during_capture_never_records_attendance(self):
        self.enroll();self.open_session();cancel=threading.Event()
        def capture(**kwargs):
            cancel.set()
            return synthetic_image()
        with patch.object(self.sensor,'capture',side_effect=capture):
            result=self.app.authenticate('DEMO001','CLASS009',cancel=cancel)
        self.assertEqual(result['status'],'CANCELLED')
        self.assertIsNone(result['score'])
        self.assertFalse(self.db.query('SELECT * FROM attendance'))

    def test_cancel_during_matching_never_records_attendance(self):
        self.enroll();self.open_session();cancel=threading.Event()
        def matching(samples,image,**kwargs):
            result=verify(samples,image,**kwargs)
            cancel.set()
            return result
        with patch('src.attendance.verify',side_effect=matching):
            result=self.app.authenticate('DEMO001','CLASS009',cancel=cancel)
        self.assertEqual(result['status'],'CANCELLED')
        self.assertFalse(self.db.query('SELECT * FROM attendance'))

    def test_two_concurrent_verifications_record_only_once(self):
        self.enroll();self.open_session()
        barrier=threading.Barrier(2)
        def capture(**kwargs):
            barrier.wait(timeout=5)
            return synthetic_image()
        with patch.object(self.sensor,'capture',side_effect=capture):
            with ThreadPoolExecutor(max_workers=2) as workers:
                futures=[workers.submit(self.app.authenticate,'DEMO001','CLASS009') for _ in range(2)]
                statuses=[future.result(timeout=10)['status'] for future in futures]
        self.assertCountEqual(statuses,['ATTENDANCE_RECORDED','DUPLICATE'])
        self.assertEqual(self.db.query('SELECT COUNT(*) n FROM attendance')[0]['n'],1)

    def test_cancelled_research_capture_is_logged_separately(self):
        self.enroll();cancel=threading.Event();cancel.set()
        result=self.app.authenticate('DEMO001',cancel=cancel,trial={
            'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'})
        self.assertEqual(result['status'],'CANCELLED')
        self.assertEqual(self.db.query('SELECT status FROM trials')[0]['status'],'CANCELLED')
        self.assertIn('cancel',result['error'].lower())

    def test_invalid_captures_consume_enrollment_retry_budget(self):
        draft=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        for image in (None,np.zeros((79,80),np.uint8),np.zeros((80,80),np.float32)):
            status,q=draft.add(image)
            self.assertIsNone(q)
        self.assertEqual(status,'ENROLLMENT_FAILED')
        self.assertTrue(draft.done)
        with self.assertRaisesRegex(ValueError,'already finished'):
            draft.add(synthetic_image())
        self.assertFalse(self.db.query('SELECT * FROM templates'))

    def test_capture_error_is_retained_and_final_draft_rejects_more_attempts(self):
        draft=self.app.enrollment('DEMO001','P01','RI','BASELINE',target_samples=2)
        for _ in range(3):
            draft.acquisition_failure('Open RAW: HRESULT 0x80070005')
        events=self.db.query("SELECT details FROM events WHERE kind='ENROLLMENT_SAMPLE'")
        self.assertEqual(len(events),3)
        self.assertIn('0x80070005',json.loads(events[0]['details'])['error'])
        with self.assertRaisesRegex(ValueError,'already finished'):
            draft.acquisition_failure('late error')
        self.assertEqual(len(self.db.query("SELECT * FROM events WHERE kind='ENROLLMENT_SAMPLE'")),3)

    def test_deletion_normalizes_id_and_reports_unknown_student(self):
        self.enroll()
        self.db.delete_templates(' demo001 ')
        self.assertFalse(self.db.query('SELECT * FROM templates'))
        self.db.delete_student(' demo001 ')
        self.assertFalse(self.db.students())
        for action in (self.db.delete_student,self.db.delete_templates):
            with self.assertRaisesRegex(ValueError,'Unknown student'):
                action('UNKNOWN')

    def test_missing_identifier_and_invalid_participant_phase_are_user_errors(self):
        for value in (None,123,[]):
            with self.assertRaises(ValueError):identifier(value)
        with self.assertRaisesRegex(ValueError,'Select development'):
            self.db.participant('P02','mistyped phase',True)

    def test_settings_require_exactly_three_finite_thresholds(self):
        for levels in ([],[.6],[.6,.7],[.6,.7,.8,.9],[.6,float('nan'),.8]):
            with self.assertRaises(ValueError):self.app.set_config(55,levels,'test')
        for q in (float('nan'),float('inf'),-1,101):
            with self.assertRaises(ValueError):self.app.set_config(q,[.6,.7,.8],'test')
        self.assertEqual(self.app.config()['q_threshold'],55)

    def test_draft_created_before_evaluation_cannot_replace_reference(self):
        self.db.participant('P02','evaluation',True)
        self.enroll('P02','BASELINE')
        self.enroll('P02','SCREENING')
        old=self.db.template('DEMO001','SCREENING')['template']
        draft=self.app.enrollment('DEMO001','P02','RI','SCREENING',target_samples=2)
        draft.add(synthetic_image())
        self.app.authenticate('DEMO001',method='BASELINE',trial={
            'participant_id':'P02','actual_finger':'RI','phase':'evaluation','condition':'NORMAL'})
        with self.assertRaisesRegex(ValueError,'templates frozen'):
            draft.add(synthetic_image())
        self.assertTrue(draft.done)
        self.assertEqual(self.db.template('DEMO001','SCREENING')['template'],old)

    def test_sensor_start_failure_is_classified_as_acquisition_error(self):
        with patch('src.sensor.subprocess.Popen',side_effect=OSError('test launch denied')):
            with self.assertRaisesRegex(SensorError,'Cannot start sensor capture process'):
                ElanSensor().capture()

    def test_precancelled_real_capture_does_not_start_a_process(self):
        cancel=threading.Event();cancel.set()
        with patch('src.sensor.subprocess.Popen') as process:
            with self.assertRaisesRegex(SensorError,'cancelled'):
                ElanSensor().capture(cancel)
            process.assert_not_called()

    def test_invalid_template_archive_and_mask_are_rejected(self):
        sample=extract(synthetic_image())
        self.assertEqual(len(unpack(pack([sample,sample]))),2)
        for blob in (b'',b'corrupted archive'):
            with self.assertRaisesRegex(ValueError,'Invalid template data'):
                unpack(blob)
        for value in (2,float('nan')):
            buffer=io.BytesIO()
            np.savez_compressed(buffer,ridges=np.stack([sample[0],sample[0]]),
                                masks=np.full((2,80,80),value))
            with self.assertRaisesRegex(ValueError,'Invalid template data'):
                unpack(buffer.getvalue())


if __name__=='__main__':
    unittest.main(verbosity=2)
