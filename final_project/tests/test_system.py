"""Software tests use SYNTHETIC images; these are not biometric accuracy tests."""
import csv
import ctypes as ct
import importlib.util
import contextlib
import io
import runpy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.database import Database,identifier
from src.image_quality import analyze
from src.sensor import SyntheticSensor,ElanSensor,SensorError,synthetic_image,parse_bir,BIR,ANSIHeader,ANSIRecord
from src.fingerprint_matcher import extract,compare,pack,unpack
from src.attendance import Application
from src.privacy import protect,unprotect,password_record,check_password
from src.experiments import summarize,compare_methods,export_analysis,trial_plan


class SoftwareTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)
        self.db=Database(self.path/'simulation.db','SIMULATION')
        self.sensor=SyntheticSensor()
        self.app=Application(self.db,self.sensor);self.app.login('testing-password')
        self.db.add_student('DEMO001')
        self.db.participant('P01','pilot',True)

    def tearDown(self):self.tmp.cleanup()

    def enroll(self,method='SCREENING'):
        e=self.app.enrollment('DEMO001','P01','RI',method,target_samples=2)
        self.assertIn('SAMPLE_1',e.add(self.sensor.capture())[0])
        self.assertEqual(e.add(self.sensor.capture())[0],'ENROLLED')
        return e

    def test_quality_formula_and_old_equivalence(self):
        q,gray,mask=analyze(synthetic_image())
        self.assertAlmostEqual(q.Q,100*(.25*q.C+.35*q.F+.40*q.O),10)
        self.assertTrue(q.usable)
        for x in (q.C,q.F,q.O):self.assertTrue(0<=x<=1)
        self.assertEqual(mask.shape,(80,80))
        self.assertAlmostEqual(q.Q,q.Q_old,5)

    def test_qv2_parity_with_original_source(self):
        original=Path(__file__).resolve().parents[2]/'src/elan_quality_v2.py'
        image=synthetic_image()
        for partial in (False,True):
            sample=image.copy()
            if partial:sample[:,:35]=255
            namespace={'__file__':str(original),'__name__':'original_quality_test'}
            with patch('runpy.run_path',return_value={'image':sample}),contextlib.redirect_stdout(io.StringIO()):
                exec(compile(original.read_text(encoding='utf-8-sig'),str(original),'exec'),namespace)
            q,_,_=analyze(sample)
            for field,old in (('C','C_new'),('F','F_new'),('O','O_new'),('Q','Q_new'),('Q_old','Q_old')):
                self.assertAlmostEqual(getattr(q,field),namespace[old],5)

    def test_calibration_uses_pilot_only(self):
        from src.experiments import calibration_curve
        base={'phase':'pilot','status':'MATCH','mode':'SIMULATION','method':'BASELINE'}
        rows=[{**base,'truth':'GENUINE','score':.9},{**base,'truth':'IMPOSTOR','score':.2},
              {**base,'phase':'evaluation','truth':'IMPOSTOR','score':1.}]
        curve=calibration_curve(rows)
        at75=next(r for r in curve if r['threshold']==.75)
        self.assertEqual(at75['FAR'],0);self.assertEqual(at75['FRR'],0)
        self.assertEqual(at75['impostor_n'],1)

    def test_quality_invalid_shape_and_dtype(self):
        for image in (np.zeros((80,79),np.uint8),np.zeros((80,80),np.float32),np.zeros((80,80,3),np.uint8)):
            with self.assertRaises(ValueError):analyze(image)

    def test_blank_and_noise_quality_do_not_crash(self):
        for level in (0,127,255):
            q,_,_=analyze(np.full((80,80),level,np.uint8));self.assertFalse(q.usable);self.assertEqual(q.Q,0)
        q,_,_=analyze(np.random.default_rng(1).integers(0,256,(80,80),np.uint8))
        self.assertLess(q.O,.7)

    def test_partial_coverage_and_blur(self):
        full=synthetic_image();partial=full.copy();partial[:,:50]=255
        self.assertLess(analyze(partial)[0].F,analyze(full)[0].F)
        blurred=cv2.GaussianBlur(full,(15,15),4)
        self.assertLess(analyze(blurred)[0].Q,analyze(full)[0].Q)

    def test_matching_identity_shift_rotation_and_impostor(self):
        image=synthetic_image();a=extract(image)
        self.assertAlmostEqual(compare(a,a).score,1,6)
        moved=cv2.warpAffine(image,np.float32([[1,0,4],[0,1,-2]]),(80,80),borderValue=255)
        self.assertGreater(compare(a,extract(moved)).score,.85)
        rotated=cv2.warpAffine(image,cv2.getRotationMatrix2D((39.5,39.5),5,1),(80,80),borderValue=255)
        self.assertGreater(compare(a,extract(rotated)).score,.75)
        noise=np.random.default_rng(3).integers(0,256,(80,80),np.uint8)
        self.assertLess(compare(a,extract(noise)).score,.45)

    def test_constant_image_cannot_match(self):
        with self.assertRaises(ValueError):extract(np.full((80,80),255,np.uint8))

    def test_template_roundtrip(self):
        a=extract(synthetic_image());blob=pack([a,a]);self.assertAlmostEqual(compare(unpack(blob)[0],a).score,1)
        with self.assertRaises(ValueError):unprotect(protect(blob,'SIMULATION'),'REAL_ELAN_EXPERIMENTAL')

    @unittest.skipUnless(os.name=='nt','Windows DPAPI only')
    def test_real_dpapi_roundtrip(self):
        data=b'SYNTHETIC test bytes only';cipher=protect(data,'REAL_ELAN_EXPERIMENTAL')
        self.assertNotIn(data,cipher);self.assertEqual(unprotect(cipher,'REAL_ELAN_EXPERIMENTAL'),data)

    def test_enrollment_requires_two_consistent_samples(self):
        e=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        e.add(self.sensor.capture())
        with self.assertRaises(ValueError):self.db.template('DEMO001','SCREENING')
        e.add(self.sensor.capture());self.assertTrue(self.db.template('DEMO001','SCREENING')['template'])

    def test_quality_retries_have_limit(self):
        e=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        for _ in range(3):status,q=e.add(np.full((80,80),255,np.uint8))
        self.assertEqual(status,'ENROLLMENT_FAILED');self.assertTrue(e.done)
        with self.assertRaises(ValueError):self.db.template('DEMO001','SCREENING')

    def test_baseline_skips_extra_q_filter(self):
        self.app.set_config(100,[.65,.75,.85],'TEST ONLY')
        self.enroll('BASELINE')
        e=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        self.assertEqual(e.add(self.sensor.capture())[0],'QUALITY_RETRY')

    def test_failed_replacement_retains_old_template(self):
        self.enroll();old=self.db.template('DEMO001','SCREENING')['template']
        e=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        for _ in range(3):e.add(np.full((80,80),255,np.uint8))
        self.assertEqual(old,self.db.template('DEMO001','SCREENING')['template'])

    def test_inconsistent_samples_and_cancel(self):
        e=self.app.enrollment('DEMO001','P01','RI','BASELINE',target_samples=2);e.add(self.sensor.capture())
        noise=np.random.default_rng(3).integers(0,256,(80,80),np.uint8)
        self.assertEqual(e.add(noise)[0],'INCONSISTENT_SAMPLES_RETRY');e.cancel()
        self.assertTrue(e.done)

    def test_capture_failures_during_enrollment(self):
        e=self.app.enrollment('DEMO001','P01','RI','SCREENING',target_samples=2)
        for _ in range(3):status,q=e.acquisition_failure('test timeout')
        self.assertEqual(status,'ENROLLMENT_FAILED')

    def test_students_crud_and_status(self):
        self.assertEqual(self.db.students()[0]['fingerprint'],'NOT ENROLLED')
        self.db.update_student('DEMO001','Example');self.assertEqual(len(self.db.students('example')),1)
        with self.assertRaises(sqlite3.IntegrityError):self.db.add_student('DEMO001')
        with self.assertRaises(ValueError):self.db.add_student("'; DROP TABLE students;")
        self.enroll();self.db.delete_templates('DEMO001');self.assertEqual(self.db.students()[0]['fingerprint'],'NOT ENROLLED')
        self.db.delete_student('DEMO001');self.assertEqual(len(self.db.students()),0)

    def test_end_to_end_attendance_and_duplicate(self):
        self.enroll();self.db.create_session('SESSION01');self.db.session_status('SESSION01','OPEN')
        result=self.app.authenticate('DEMO001','SESSION01');self.assertEqual(result['status'],'ATTENDANCE_RECORDED')
        self.assertEqual(self.app.authenticate('DEMO001','SESSION01')['status'],'DUPLICATE')
        self.assertEqual(self.db.query('SELECT COUNT(*) n FROM attendance')[0]['n'],1)
        self.assertEqual(self.db.query('SELECT verification_mode FROM attendance')[0]['verification_mode'],'SIMULATION')

    def test_unknown_student_session_and_closed(self):
        self.assertEqual(self.app.authenticate('UNKNOWN','SESSION01')['status'],'UNKNOWN_STUDENT')
        self.assertEqual(self.app.authenticate('DEMO001','MISSING')['status'],'UNKNOWN_SESSION')
        self.db.create_session('SESSION01');self.assertEqual(self.app.authenticate('DEMO001','SESSION01')['status'],'SESSION_CLOSED')

    def test_missing_template(self):
        with self.assertRaisesRegex(ValueError,'TEMPLATE_NOT_FOUND'):self.app.authenticate('DEMO001')

    def test_no_match_never_records_attendance(self):
        self.enroll();self.db.create_session('SESSION01');self.db.session_status('SESSION01','OPEN')
        noise=np.random.default_rng(3).integers(0,256,(80,80),np.uint8)
        with patch.object(self.sensor,'capture',return_value=noise):r=self.app.authenticate('DEMO001','SESSION01')
        self.assertEqual(r['status'],'NO_MATCH');self.assertEqual(self.db.query('SELECT COUNT(*) n FROM attendance')[0]['n'],0)

    def test_sensor_failure_separate_from_nonmatch(self):
        self.enroll()
        with patch.object(self.sensor,'capture',side_effect=SensorError('timeout')):r=self.app.authenticate('DEMO001')
        self.assertEqual(r['status'],'ACQUISITION_FAILURE');self.assertIsNone(r['score'])

    def test_unusable_capture_separate_from_nonmatch(self):
        self.enroll()
        with patch.object(self.sensor,'capture',return_value=np.zeros((80,80),np.uint8)):r=self.app.authenticate('DEMO001')
        self.assertEqual(r['status'],'PROCESSING_FAILURE');self.assertIsNone(r['score'])

    def test_session_closed_between_capture_and_write(self):
        self.enroll();self.db.create_session('SESSION01');self.db.session_status('SESSION01','OPEN')
        def capture(**kwargs):self.db.session_status('SESSION01','CLOSED');return synthetic_image()
        with patch.object(self.sensor,'capture',side_effect=capture):r=self.app.authenticate('DEMO001','SESSION01')
        self.assertEqual(r['status'],'SESSION_CLOSED')

    def test_admin_and_consent(self):
        self.app.admin=False
        with self.assertRaises(PermissionError):self.app.enrollment('DEMO001','P01','RI','BASELINE',target_samples=2)
        with self.assertRaises(PermissionError):self.app.login('wrong-password')
        with self.assertRaises(ValueError):self.db.participant('P02','pilot',False)
        with self.assertRaises(ValueError):self.db.participant('P01','evaluation',True)

    def test_real_and_synthetic_db_cannot_mix(self):
        with self.assertRaises(ValueError):Database(self.db.path,'REAL_ELAN_EXPERIMENTAL')
        with self.assertRaises(ValueError):Application(self.db,ElanSensor())

    def test_csv_export_and_formula_safety(self):
        self.db.update_student('DEMO001','=1+1');out=self.path/'students.csv';self.db.export('students',out)
        with out.open(encoding='utf-8-sig') as source:rows=list(csv.DictReader(source))
        self.assertEqual(rows[0]['name'],"'=1+1")
        self.assertEqual(rows[0]['dataset_mode'],'SIMULATION')
        with self.assertRaises(ValueError):self.db.export('templates',self.path/'forbidden.csv')

    def test_experiment_ground_truth_and_no_attendance(self):
        self.enroll();trial={'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'}
        self.app.authenticate('DEMO001',trial=trial)
        self.assertEqual(self.db.query('SELECT truth FROM trials')[0]['truth'],'GENUINE')
        trial['actual_finger']='LI';self.app.authenticate('DEMO001',trial=trial)
        self.assertEqual(self.db.query('SELECT truth FROM trials ORDER BY timestamp DESC')[0]['truth'],'IMPOSTOR')
        self.assertFalse(self.db.query('SELECT * FROM attendance'))
        result=export_analysis(self.db,self.path/'export');self.assertEqual(len(result['groups']),1)

    def test_evaluation_freezes_thresholds_and_templates(self):
        self.db.participant('P02','evaluation',True)
        e=self.app.enrollment('DEMO001','P02','RI','SCREENING',target_samples=2);e.add(synthetic_image());e.add(synthetic_image())
        self.app.authenticate('DEMO001',trial={'participant_id':'P02','actual_finger':'RI','phase':'evaluation','condition':'NORMAL'})
        with self.assertRaises(ValueError):self.app.set_config(56,[.6,.7,.8],'test')
        with self.assertRaises(ValueError):self.app.enrollment('DEMO001','P02','RI','SCREENING',target_samples=2)

    def test_empty_metrics_are_not_zero_accuracy(self):
        result=export_analysis(self.db,self.path/'empty');self.assertEqual(result['groups'],[])
        self.assertIsNone(result['enrollment']['failure_rate_finalized'])
        self.assertEqual(result['completeness']['evaluation_attempts'],0)
        self.assertEqual(len(result['completeness']['configurations']),6)

    def test_plan_has_no_fabricated_results(self):
        out=self.path/'plan.csv';trial_plan(out)
        with out.open(encoding='utf-8-sig') as source:rows=list(csv.DictReader(source))
        self.assertEqual(len(rows),1440);self.assertEqual({r['outcome'] for r in rows},{'NOT_COLLECTED'})

    def test_bir_parser_bounds_and_layout(self):
        bir=BIR();bir.StandardDataBlock.Size=ct.sizeof(ANSIHeader)+ct.sizeof(ANSIRecord)+6400;bir.StandardDataBlock.Offset=ct.sizeof(BIR)
        h=ANSIHeader();h.FormatIdentifier=0x46495200;h.ElementCount=1;h.PixelDepth=8
        r=ANSIRecord();r.Width=r.Height=80;r.BlockLength=ct.sizeof(ANSIRecord)+6400
        blob=bytes(bir)+bytes(h)+bytes(r)+synthetic_image().tobytes()
        self.assertTrue(np.array_equal(parse_bir(blob),synthetic_image()))
        for bad in (b'',blob[:-1],bytes(len(blob))):
            with self.assertRaises(SensorError):parse_bir(bad)

    def test_cancelled_sensor(self):
        cancel=threading.Event();cancel.set()
        with self.assertRaises(SensorError):self.sensor.capture(cancel)

    def test_capture_child_pipe_and_timeout(self):
        real_popen=subprocess.Popen
        with patch('src.sensor.subprocess.Popen',side_effect=lambda *a,**kw:real_popen([sys.executable,'-c','import sys;sys.stdout.buffer.write(bytes(6400))'],**kw)):
            self.assertEqual(ElanSensor().capture(timeout=5).shape,(80,80))
        with patch('src.sensor.subprocess.Popen',side_effect=lambda *a,**kw:real_popen([sys.executable,'-c','import time;time.sleep(5)'],**kw)):
            with self.assertRaisesRegex(SensorError,'timeout'):ElanSensor().capture(timeout=.1)

    def test_metric_denominators_exclude_acquisition_failure(self):
        base=dict(phase='pilot',mode='SIMULATION',method='BASELINE',level=3,config='TEST',actual_finger='RI',participant_id='P01',Q=80,total_ms=1,acquisition_ms=1,analysis_ms=0,matching_ms=0)
        rows=[dict(base,trial_id=str(i),truth=truth,status=status,score=score) for i,(truth,status,score) in enumerate([
            ('GENUINE','MATCH',.9),('GENUINE','NO_MATCH',.2),('GENUINE','ACQUISITION_FAILURE',None),
            ('IMPOSTOR','NO_MATCH',.1),('IMPOSTOR','MATCH',.9),('IMPOSTOR','PROCESSING_FAILURE',None)])]
        groups,errors=summarize(rows);g=groups[0]
        self.assertEqual(errors,[]);self.assertEqual(g['FRR'],.5);self.assertEqual(g['FAR'],.5)
        self.assertEqual(g['acquisition_failure_rate'],1/6)
        screened={**g,'method':'SCREENING','FRR':.25,'FAR':.5}
        self.assertEqual(compare_methods([g,screened])[0]['relative_FRR_reduction'],.5)

    def test_database_unique_and_foreign_key_constraints(self):
        self.db.create_session('SESSION01');self.db.session_status('SESSION01','OPEN')
        self.assertEqual(self.db.commit_verified('DEMO001','SESSION01',.9,.75),'ATTENDANCE_RECORDED')
        self.assertEqual(self.db.commit_verified('DEMO001','SESSION01',.9,.75),'DUPLICATE')
        with self.db.connect() as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("INSERT INTO attendance(session_id,student_id,recorded_at,verification_mode,score,threshold) VALUES ('MISSING','DEMO001','TEST','SIMULATION',1,.75)")

    def test_original_core_regression(self):
        p=Path(__file__).resolve().parents[2]/'src'/'attendance_core.py'
        spec=importlib.util.spec_from_file_location('original_core',p);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.run_tests()


if __name__=='__main__':unittest.main(verbosity=2)
