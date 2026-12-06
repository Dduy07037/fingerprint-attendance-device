"""Partial-sensor regressions. Artificial patterns are NOT biometric FAR/FRR."""
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch,MagicMock

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.attendance import Application
from src.database import Database
from src.experiments import summarize,compare_methods
from src.fingerprint_matcher import (extract,compare,compare_legacy,verify,pack,unpack,
                                    _translation_map,Match,LEVELS,MATCHER_VERSION)
from src.privacy import unprotect
from src.sensor import SyntheticSensor,ElanSensor,synthetic_image,reject_message,SensorError


def textured_pattern(seed=8):
    """Curved artificial ridges with spatially varying phase, no human pixels."""
    rng=np.random.default_rng(seed)
    y,x=np.mgrid[:80,:80]
    phase=cv2.GaussianBlur(rng.normal(0,1,(80,80)).astype(np.float32),(0,0),5)*38
    return np.clip(128+85*np.sin(.65*x+.38*y+.003*(x-40)**2+phase),0,255).astype(np.uint8)


class AlignmentTests(unittest.TestCase):
    def test_masked_ncc_maps_agree_with_independent_direct_sums(self):
        rng=np.random.default_rng(73)
        r,p=[rng.normal(20,15,(80,80)).astype(np.float32) for _ in range(2)]
        rm,pm=[(rng.random((80,80))>.2).astype(np.uint8) for _ in range(2)]
        scores,counts=_translation_map((r,rm),(p,pm),1024)
        for dx,dy in ((0,0),(-23,13),(17,-21),(-7,-3),(24,24)):
            ry,rx=slice(max(0,dy),min(80,80+dy)),slice(max(0,dx),min(80,80+dx))
            py,px=slice(max(0,-dy),min(80,80-dy)),slice(max(0,-dx),min(80,80-dx))
            mask=(rm[ry,rx]>0)&(pm[py,px]>0)
            a,b=r[ry,rx][mask].astype(float),p[py,px][mask].astype(float)
            a-=a.mean();b-=b.mean()
            expected=np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b))
            self.assertEqual(counts[24+dy,24+dx],mask.sum())
            self.assertAlmostEqual(scores[24+dy,24+dx],expected,5)

    def test_odd_pixel_and_larger_translation_are_recovered(self):
        image=textured_pattern();reference=extract(image)
        for dx,dy in ((13,0),(-17,1),(1,-15),(3,5)):
            probe=cv2.warpAffine(image,np.float32([[1,0,dx],[0,1,dy]]),(80,80),borderValue=128)
            result=compare(reference,extract(probe))
            self.assertGreater(result.score,.85,(dx,dy,result))
            self.assertEqual((result.dx,result.dy),(-dx,-dy))
        displaced=cv2.warpAffine(image,np.float32([[1,0,13],[0,1,0]]),(80,80),borderValue=128)
        self.assertLess(compare_legacy(reference,extract(displaced)).score,.75)

    def test_larger_rotations_recover_a_known_spatial_pattern(self):
        image=textured_pattern();reference=extract(image)
        for angle in (-21,17,24):
            probe=cv2.warpAffine(image,cv2.getRotationMatrix2D((39.5,39.5),angle,1),(80,80),borderValue=128)
            result=compare(reference,extract(probe))
            self.assertGreater(result.score,.85,(angle,result))
            self.assertLessEqual(abs(result.angle+angle),1)

    def test_insufficient_overlap_never_yields_a_match(self):
        rng=np.random.default_rng(4);r=rng.normal(0,10,(80,80)).astype(np.float32)
        a=np.zeros((80,80),np.uint8);a[:,:25]=1
        b=np.zeros((80,80),np.uint8);b[:,55:]=1
        self.assertEqual(compare((r,a),(r,b)).score,-1)

    def test_different_textures_and_periodic_distractors_fail_all_default_levels(self):
        reference=extract(textured_pattern())
        for seed in (1,2,3,5,13,29):
            self.assertLess(compare(reference,extract(textured_pattern(seed))).score,min(LEVELS.values()))
        # These nearly periodic cases exposed overfitting when small overlap and
        # scale search were combined. They are explicit software regressions.
        reference=extract(synthetic_image())
        for seed in (27,42,991):
            self.assertLess(compare(reference,extract(synthetic_image(seed))).score,min(LEVELS.values()))

    def test_six_view_decision_requires_two_scores_not_the_single_best(self):
        sample=extract(textured_pattern())
        for scores,expected in (([.99,.40,.3,.2,.1,0],.40),([.90,.82,.3,.2,.1,0],.82)):
            with patch('src.fingerprint_matcher.compare',side_effect=[Match(s) for s in scores]):
                result=verify([sample]*6,textured_pattern())
            self.assertEqual(result.score,expected);self.assertEqual(result.required_matches,2)
            self.assertEqual(result.reference_count,6);self.assertEqual(result.best_score,scores[0])
            self.assertEqual(len(result.reference_scores),6)

    def test_legacy_dispatch_uses_the_unchanged_algorithm(self):
        sample=extract(textured_pattern())
        with patch('src.fingerprint_matcher.compare',side_effect=AssertionError('v2 not allowed')):
            result=verify([sample,sample],textured_pattern(),version='masked-ncc-v1')
        self.assertAlmostEqual(result.score,1);self.assertEqual(result.required_matches,1)
        for version,count in (('unknown',2),('masked-ncc-v1',6),(MATCHER_VERSION,3)):
            with self.assertRaises(ValueError):verify([sample]*count,textured_pattern(),version)

    def test_six_float32_views_roundtrip_but_oversized_archives_fail(self):
        sample=extract(textured_pattern());blob=pack([sample]*6)
        self.assertEqual(len(unpack(blob)),6)
        self.assertTrue(np.array_equal(unpack(blob)[5][0],sample[0]))
        for count in (1,3,7,100):
            buffer=io.BytesIO();np.savez_compressed(buffer,ridges=np.stack([sample[0]]*count),masks=np.stack([sample[1]]*count))
            with self.assertRaises(ValueError):unpack(buffer.getvalue())


class MultiViewServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Database(Path(self.temp.name)/'partial.db','SIMULATION')
        self.sensor=SyntheticSensor();self.app=Application(self.db,self.sensor)
        self.app.login('synthetic-only-password');self.db.add_student('TEST01');self.db.participant('P01','pilot',True)

    def tearDown(self):self.temp.cleanup()

    def draft(self,method='SCREENING',**kwargs):return self.app.enrollment('TEST01','P01','RI',method,**kwargs)

    def enroll(self,method='SCREENING',**kwargs):
        draft=self.draft(method,**kwargs)
        for _ in range(draft.target_samples):status,_=draft.add(synthetic_image())
        self.assertEqual(status,'ENROLLED');return draft

    def test_default_six_sample_enrollment_saves_only_after_the_last_capture(self):
        draft=self.draft();self.assertEqual(draft.target_samples,6)
        for i in range(5):
            status,_=draft.add(synthetic_image())
            self.assertIn(status,('SAMPLE_1_ACCEPTED_LIFT_AND_REPLACE_SAME_FINGER','SAMPLE_ACCEPTED'))
            self.assertFalse(self.db.query('SELECT 1 FROM templates'))
            self.assertEqual(len(draft.samples),i+1)
        self.assertEqual(draft.add(synthetic_image())[0],'ENROLLED')
        row=self.db.template('TEST01','SCREENING')
        self.assertEqual(len(unpack(unprotect(row['template'],'SIMULATION'))),6)
        policy=json.loads(row['config']);self.assertEqual(policy['required_matches'],2)
        self.assertEqual(len(draft.qualities),6);self.assertEqual(draft.samples,[])

    def test_retry_budget_resets_for_each_accepted_sample(self):
        draft=self.draft();blank=np.full((80,80),128,np.uint8)
        for _ in range(6):
            self.assertEqual(draft.add(blank)[0],'QUALITY_RETRY');self.assertEqual(draft.attempts,1)
            draft.add(synthetic_image())
            if not draft.done:self.assertEqual(draft.attempts,0)
        self.assertTrue(draft.done)

    def test_each_later_view_needs_anchor_and_another_view(self):
        draft=self.draft();draft.add(synthetic_image());draft.add(synthetic_image())
        with patch('src.enrollment.compare',side_effect=[Match(.9),Match(.1)]):
            self.assertEqual(draft.add(synthetic_image())[0],'INCONSISTENT_SAMPLES_RETRY')
        self.assertEqual(len(draft.samples),2)
        with patch('src.enrollment.compare',return_value=Match(.1)):
            self.assertEqual(draft.add(synthetic_image())[0],'INCONSISTENT_SAMPLES_RETRY')
        self.assertFalse(self.db.query('SELECT 1 FROM templates'))

    def test_different_artificial_pattern_cannot_contaminate_the_bank(self):
        draft=self.draft('BASELINE');draft.add(synthetic_image())
        for _ in range(3):status,_=draft.add(synthetic_image(27))
        self.assertEqual(status,'ENROLLMENT_FAILED');self.assertFalse(self.db.query('SELECT 1 FROM templates'))

    def test_cancel_at_every_intermediate_stage_retains_old_template(self):
        self.enroll(target_samples=2);original=self.db.template('TEST01','SCREENING')['template']
        for accepted in range(1,6):
            draft=self.draft()
            for _ in range(accepted):draft.add(synthetic_image())
            draft.cancel()
            self.assertEqual(self.db.template('TEST01','SCREENING')['template'],original)
            self.assertEqual(draft.samples,[])

    def test_cancel_during_sixth_sample_protection_retains_old_template(self):
        from src.privacy import protect
        self.enroll(target_samples=2);original=self.db.template('TEST01','SCREENING')['template']
        draft=self.draft();cancel=threading.Event()
        for _ in range(5):draft.add(synthetic_image())
        def stop(*args):result=protect(*args);cancel.set();return result
        with patch('src.enrollment.protect',side_effect=stop):status,_=draft.add(synthetic_image(),cancel)
        self.assertEqual(status,'ENROLLMENT_CANCELLED');self.assertEqual(self.db.template('TEST01','SCREENING')['template'],original)

    def test_six_view_attendance_and_negative_probe_use_real_computed_scores(self):
        self.enroll();self.db.create_session('CLASS01');self.db.session_status('CLASS01','OPEN')
        with patch.object(self.sensor,'capture',return_value=synthetic_image(42)):
            result=self.app.authenticate('TEST01','CLASS01')
        self.assertEqual(result['status'],'NO_MATCH');self.assertFalse(self.db.query('SELECT 1 FROM attendance'))
        result=self.app.authenticate('TEST01','CLASS01')
        self.assertEqual(result['status'],'ATTENDANCE_RECORDED');self.assertEqual(result['sample_count'],6)
        self.assertEqual(self.app.authenticate('TEST01','CLASS01')['status'],'DUPLICATE')

    def test_varied_acquisitions_enroll_then_recognize_a_new_displaced_probe(self):
        rng=np.random.default_rng(44);image=textured_pattern();draft=self.draft()
        for dx,dy in ((0,0),(0,0),(-5,0),(5,0),(0,-5),(0,5)):
            moved=cv2.warpAffine(image,np.float32([[1,0,dx],[0,1,dy]]),(80,80),borderValue=128)
            pixels=np.clip(moved.astype(float)+rng.normal(0,2,(80,80)),0,255).astype(np.uint8)
            status,_=draft.add(pixels)
        self.assertEqual(status,'ENROLLED')
        probe=cv2.warpAffine(image,np.float32([[1,0,17],[0,1,0]]),(80,80),borderValue=128)
        with patch.object(self.sensor,'capture',return_value=probe):result=self.app.authenticate('TEST01')
        self.assertEqual(result['status'],'MATCH');self.assertGreater(result['score'],.85)
        with patch.object(self.sensor,'capture',return_value=textured_pattern(3)):result=self.app.authenticate('TEST01')
        self.assertEqual(result['status'],'NO_MATCH');self.assertLess(result['score'],.65)

    def test_existing_v1_references_stay_usable_without_rewriting_any_blob(self):
        self.enroll(target_samples=2)
        with self.db.connect() as connection:connection.execute("UPDATE templates SET version='masked-ncc-v1'")
        before=self.db.template('TEST01','SCREENING')['template']
        with patch('src.fingerprint_matcher.compare',side_effect=AssertionError('v2 must not change legacy decisions')):
            result=self.app.authenticate('TEST01')
        self.assertEqual(result['status'],'MATCH');self.assertEqual(result['matcher'],'masked-ncc-v1')
        self.assertEqual(self.db.template('TEST01','SCREENING')['template'],before)

    def test_research_does_not_pool_two_view_and_six_view_protocols(self):
        self.enroll('BASELINE',target_samples=2);self.enroll('SCREENING')
        trial={'participant_id':'P01','actual_finger':'RI','phase':'pilot','condition':'NORMAL'}
        for method in ('BASELINE','SCREENING'):self.app.authenticate('TEST01',method=method,trial=trial)
        groups,errors=summarize(self.db.query('SELECT * FROM trials'))
        self.assertEqual(errors,[]);self.assertEqual(len(groups),2)
        self.assertEqual(compare_methods(groups),[])
        self.assertEqual({json.loads(g['config'])['sample_count'] for g in groups},{2,6})

    def test_invalid_capture_count_does_not_start_a_draft(self):
        for count in (0,3,7,True,6.,'6'):
            with self.assertRaises(ValueError):self.draft(target_samples=count)
        self.assertFalse(self.db.query("SELECT 1 FROM events WHERE kind='ENROLLMENT_START'"))


class CaptureFeedbackTests(unittest.TestCase):
    def test_prompt_is_a_separate_worker_argument_and_does_not_change_image_transport(self):
        proc=MagicMock();proc.returncode=0;proc.poll.return_value=0
        pixels=synthetic_image();proc.communicate.return_value=(pixels.tobytes(),b'')
        prompt='Mẫu 3 / 6 · Lệch trái rất nhẹ. Giữ cùng ngón.'
        with patch('src.sensor.subprocess.Popen',return_value=proc) as launch:
            result=ElanSensor().capture(prompt=prompt)
        command=launch.call_args.args[0];self.assertEqual(command[-2:],['--prompt',prompt])
        self.assertTrue(np.array_equal(result,pixels))

    def test_empty_worker_failure_has_transport_details_instead_of_empty_error(self):
        proc=MagicMock();proc.returncode=1;proc.poll.return_value=1;proc.communicate.return_value=(b'',b'\n')
        with patch('src.sensor.subprocess.Popen',return_value=proc):
            with self.assertRaisesRegex(SensorError,'worker exit 1; received 0 of 6400'):ElanSensor().capture()

    def test_reject_feedback_keeps_unknown_causes_explicit(self):
        self.assertIn('chất lượng',reject_message(7));self.assertIn('lệch trái',reject_message(3))
        for code in (0,999):self.assertIn('không cung cấp',reject_message(code))


if __name__=='__main__':unittest.main(verbosity=2)
