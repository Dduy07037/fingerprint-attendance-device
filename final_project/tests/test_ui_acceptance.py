"""Qt acceptance: production presentation with injected test pixels, never WBF."""
from dataclasses import replace
import threading,time
import numpy as np
from unittest.mock import patch
from PySide6.QtCore import QAbstractAnimation,QTimer
from qt_test_helpers import QtFixture
from src.sensor import SensorError,synthetic_image
from src.image_quality import analyze
from src.fingerprint_matcher import compare

class UIAcceptance(QtFixture):
    def prepare_reference(self,sid='SV201'):
        self.unlock();self.student(sid);self.allow_capture();self.enrollment()

    def test_primary_navigation_opens_two_named_features(self):
        from src.gui import PROJECT_TITLE
        self.assertIn(PROJECT_TITLE,self.original_title)
        for page in ('Attendance','Quality Analysis'):
            self.window.nav_buttons[page].click();self.pump()
            self.assertEqual(self.window.current,page);self.assertIn(page,self.window.scanners)

    def test_capture_lifecycle_cancel_stops_waiting_animation(self):
        self.allow_capture();self.window.show_page('Quality Analysis');self.check('q_consent')
        started=threading.Event()
        def capture(cancel):
            started.set()
            if not cancel.wait(3):raise TimeoutError('Test never cancelled capture')
            raise SensorError('Capture cancelled by test')
        with patch.object(self.app,'capture',side_effect=capture):
            self.window.quality_capture();self.assertTrue(started.wait(1));self.pump(.05)
            scanner=self.window.scanners['Quality Analysis']
            self.assertNotEqual(scanner.phase,'IDLE');self.assertTrue(self.window.busy)
            self.window.cancel.set();self.wait()
        self.assertEqual(scanner.phase,'CANCELLED')
        self.assertFalse(any(a.state()==QAbstractAnimation.State.Running for a in scanner.findChildren(QAbstractAnimation)))
        self.assertFalse(self.app.db.query('SELECT * FROM attendance'))

    def test_product_identifies_only_real_sensor_without_fake_ready(self):
        self.assertIn('ELAN',self.text())
        self.assertNotIn('SIMULATION',self.text())
        self.assertNotIn('MÔ PHỎNG',self.text().upper())
        self.assertFalse(self.window.readiness and self.window.readiness.get('ready_for_capture'))

    def test_quality_summary_uses_measured_values_and_usability(self):
        self.window.show_page('Quality Analysis');summary=self.window.q_summary
        q,_,_=analyze(synthetic_image(42));summary.set_quality(q,55)
        self.assertAlmostEqual(float(summary.values['Q'].text()),q.Q,places=0)
        for key in ('C','F','O'):self.assertAlmostEqual(float(summary.values[key].text()),getattr(q,key),places=3)
        summary.set_quality(replace(q,Q=99,usable=False),55)
        self.assertIn('thu lại',summary.verdict.text().lower())
        summary.clear();self.assertTrue(all(v.text() in ('—','--','') for v in summary.values.values()))

    def test_quality_capture_and_clear_never_create_attendance_or_templates(self):
        self.allow_capture();self.window.show_page('Quality Analysis');self.check('q_consent')
        with patch.object(self.app,'capture',return_value=synthetic_image(27)):
            self.window.quality_capture();self.wait()
        q,gray,mask=analyze(synthetic_image(27))
        self.assertAlmostEqual(float(self.window.q_summary.values['Q'].text()),q.Q,places=0)
        for preview,expected in zip(self.window.q_previews,(synthetic_image(27),gray.astype(np.uint8),mask.astype(np.uint8)*255)):
            self.assertTrue(np.array_equal(preview.array,expected),'Technical preview must retain the measured pixels')
        self.window.set_reduce_transparency(True)
        self.assertTrue(np.array_equal(self.window.q_previews[0].array,synthetic_image(27)))
        self.assertFalse(self.app.db.query('SELECT * FROM templates'));self.assertFalse(self.app.db.query('SELECT * FROM attendance'))
        self.window.clear_previews();self.assertTrue(all(v.text() in ('—','--','') for v in self.window.q_summary.values.values()))

    def test_persistent_real_product_settings_survive_reopen(self):
        self.window.set_reduce_motion(True);self.window.set_reduce_transparency(True)
        self.assertIn(str(self.app.db.setting('ui_reduce_motion')).lower(),('1','true'))
        self.assertIn(str(self.app.db.setting('ui_reduce_transparency')).lower(),('1','true'))
        self.window.close();self.pump();self.window.deleteLater();self.pump();self.open_window()
        self.assertIn(str(self.app.db.setting('ui_reduce_motion')).lower(),('1','true'))
        self.assertIn(str(self.app.db.setting('ui_reduce_transparency')).lower(),('1','true'))
        self.assertNotIn('set_seed',self.window.controls)
        self.window.set_reduce_motion(False)
        self.window.close();self.pump();self.window.deleteLater();self.pump()
        with patch('src.gui.system_reduce_motion',return_value=True) as query:
            self.open_window()
        query.assert_not_called()
        self.assertFalse(self.window.reduced_motion,'An explicit saved preference overrides the OS default')

    def test_selected_unenrolled_student_stays_selected_when_opening_registration(self):
        self.prepare_reference();self.student('SV202');self.window.show_page('Attendance')
        self.assertEqual(self.window.get('at_sid'),'SV202');self.assertFalse(self.window.buttons['at_scan'].isEnabled())
        self.window.show_page('Enrollment');self.assertEqual(self.window.get('en_sid'),'SV202')

    def test_selected_closed_session_stays_selected_when_opening_sessions(self):
        self.prepare_reference();self.session('BUOI201');self.window.change_session('CLOSED')
        self.window.show_page('Attendance');self.assertFalse(self.window.buttons['at_scan'].isEnabled())
        self.window.show_page('Sessions');self.assertEqual(self.window.get('session_id'),'BUOI201')

    def test_selected_template_and_open_session_enable_computed_verification(self):
        self.prepare_reference('SV987');self.session('BUOI987');self.window.show_page('Attendance');self.check('at_consent')
        self.assertTrue(self.window.buttons['at_scan'].isEnabled());self.window.buttons['at_scan'].click();self.wait()
        rows=self.app.db.query('SELECT * FROM attendance');self.assertEqual([(r['student_id'],r['session_id']) for r in rows],[('SV987','BUOI987')])
        self.window.attend();self.wait();self.assertEqual(len(self.app.db.query('SELECT * FROM attendance')),1)
        self.assertIn('đã điểm danh',self.result('Attendance').lower())

    def test_blocked_readiness_prevents_capture_without_touching_hardware(self):
        self.window.readiness={'ready_for_capture':False,'raw_open_hresult':'0x80070005','reason':'RAW 0x80070005'}
        self.window.show_page('Quality Analysis');self.check('q_consent')
        with patch.object(self.app,'capture') as capture:self.attempt(self.window.quality_capture);self.pump();capture.assert_not_called()
        self.assertFalse(self.app.db.query('SELECT * FROM attendance'))

    def test_changing_claimed_student_clears_old_success_and_consent(self):
        self.prepare_reference('SV987');self.session();self.window.show_page('Attendance');self.check('at_consent')
        self.window.attend();self.wait();self.assertIn('đã ghi nhận điểm danh',self.result('Attendance').lower())
        self.student('SV988');self.window.show_page('Attendance')
        self.assertFalse(self.window.checks['at_consent'].isChecked())
        self.assertNotIn('đã ghi nhận điểm danh',self.result('Attendance').lower())

    def test_close_disposes_window_timers_and_animation(self):
        self.window.show_page('Quality Analysis');scanner=self.window.scanners['Quality Analysis']
        self.window.close();self.pump(.05)
        self.assertFalse(self.window.isVisible())
        self.assertFalse(any(t.isActive() for t in self.window.findChildren(QTimer)))
        self.assertFalse(any(a.state()==QAbstractAnimation.State.Running for a in self.window.findChildren(QAbstractAnimation)))

    def test_close_while_capture_active_waits_and_discards_late_image(self):
        self.allow_capture();self.window.show_page('Quality Analysis');self.check('q_consent')
        started,seen,released,stopped=[threading.Event() for _ in range(4)]
        def capture(cancel):
            started.set()
            if not cancel.wait(3):raise TimeoutError('Window did not cancel')
            seen.set()
            if not released.wait(3):raise TimeoutError('Test did not release worker')
            stopped.set();return synthetic_image()
        before=self.app.db.query('SELECT COUNT(*) n FROM events')[0]['n']
        try:
            with patch.object(self.app,'capture',side_effect=capture),patch.object(self.window.q_summary,'set_quality') as display:
                self.window.quality_capture();self.assertTrue(started.wait(1));self.window.close()
                self.assertTrue(seen.wait(1));self.assertTrue(self.window.closing);released.set();self.wait()
                self.assertTrue(stopped.is_set());self.assertFalse(self.window.isVisible());display.assert_not_called()
        finally:released.set()
        self.assertEqual(self.app.db.query('SELECT COUNT(*) n FROM events')[0]['n'],before)

    def test_readiness_failure_before_opening_quality_keeps_scan_blocked(self):
        self.window.readiness={'ready_for_capture':False,'raw_open_hresult':'0x80070005','reason':'RAW denied'}
        self.window.show_page('Quality Analysis');self.check('q_consent')
        with patch.object(self.app,'capture') as capture:self.attempt(self.window.quality_capture);capture.assert_not_called()
        self.assertFalse(self.window.busy)

    def test_enrollment_sample_one_requires_second_capture_without_premature_save(self):
        self.unlock();self.student('SV765');self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent')
        self.window.start_enrollment();self.window.capture_enrollment();self.wait()
        self.assertEqual(len(self.window.draft.samples),1);self.assertFalse(self.window.draft.done)
        self.assertFalse(self.app.db.query('SELECT * FROM templates'));self.assertIn('2',self.window.buttons['en_capture'].text())

    def test_readiness_retry_allows_new_capture_without_stale_error(self):
        self.window.readiness={'ready_for_capture':False,'reason':'denied'};self.window.show_page('Quality Analysis');self.check('q_consent')
        self.attempt(self.window.quality_capture);self.allow_capture()
        self.window.quality_capture();self.wait();self.assertNotEqual(self.window.q_summary.values['Q'].text(),'—')
        self.assertNotIn('denied',self.result('Quality Analysis').lower())

    def test_waiting_capture_does_not_claim_an_image_or_completed_match(self):
        self.allow_capture();self.window.show_page('Quality Analysis');self.check('q_consent')
        released=threading.Event()
        def capture(cancel):
            if not released.wait(3):raise TimeoutError('Test release missing')
            return synthetic_image()
        try:
            with patch.object(self.app,'capture',side_effect=capture):
                self.window.quality_capture();self.pump(.06)
                self.assertTrue(self.window.busy);self.assertEqual(self.window.q_summary.values['Q'].text(),'—')
                self.assertNotIn('thành công',self.result('Quality Analysis').lower());released.set();self.wait()
        finally:released.set()

    def test_gui_enrollment_cancel_during_comparison_does_not_save_template(self):
        self.unlock();self.student('SV676');self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent')
        self.window.start_enrollment();self.window.capture_enrollment();self.wait()
        def matching(*args):result=compare(*args);self.window.cancel.set();return result
        with patch('src.enrollment.compare',side_effect=matching):self.window.capture_enrollment();self.wait()
        self.assertTrue(self.window.draft.done);self.assertEqual(self.window.draft.samples,[])
        self.assertFalse(self.app.db.query('SELECT * FROM templates'))
        finals=self.app.db.query("SELECT status FROM events WHERE kind='ENROLLMENT_FINAL'")
        self.assertEqual([r['status'] for r in finals],['ENROLLMENT_CANCELLED'])

    def test_gui_sensor_cancellation_ends_enrollment_without_consuming_retry(self):
        self.unlock();self.student('SV677');self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent')
        self.window.start_enrollment()
        def capture(cancel,**kwargs):cancel.set();raise SensorError('Cancelled test capture')
        with patch.object(self.app,'capture',side_effect=capture):self.window.capture_enrollment();self.wait()
        self.assertTrue(self.window.draft.done);self.assertEqual(self.window.draft.attempts,0)
        self.assertFalse(self.app.db.query('SELECT * FROM templates'))
        self.assertFalse(self.app.db.query("SELECT * FROM events WHERE kind='ENROLLMENT_SAMPLE'"))

    def test_cancel_after_attendance_commit_displays_the_recorded_truth(self):
        self.prepare_reference('SV680');self.session('BUOI680')
        self.window.show_page('Attendance');self.check('at_consent')
        authenticate=self.app.authenticate
        def commit_then_cancel(*args,**kwargs):
            result=authenticate(*args,**kwargs)
            self.assertEqual(result['status'],'ATTENDANCE_RECORDED')
            self.window.cancel.set()
            return result
        with patch.object(self.app,'authenticate',side_effect=commit_then_cancel):
            self.window.attend();self.wait()
        self.assertEqual(len(self.app.db.query('SELECT * FROM attendance')),1)
        self.assertIn('đã ghi nhận điểm danh',self.result('Attendance').lower())
        self.assertEqual(self.window.scanners['Attendance'].phase,'SUCCESS')

    def test_cancel_after_enrollment_commit_does_not_hide_the_saved_template(self):
        self.unlock();self.student('SV681');self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent')
        self.set('en_count','2')
        self.window.start_enrollment();self.window.capture_enrollment();self.wait()
        add=self.window.draft.add
        def commit_then_cancel(*args,**kwargs):
            result=add(*args,**kwargs)
            self.assertEqual(result[0],'ENROLLED')
            self.window.cancel.set()
            return result
        with patch.object(self.window.draft,'add',side_effect=commit_then_cancel):
            self.window.capture_enrollment();self.wait()
        self.assertEqual(len(self.app.db.query('SELECT * FROM templates')),1)
        self.assertTrue(self.window.draft.done)
        self.assertEqual(self.window.scanners['Enrollment'].phase,'SUCCESS')
        self.assertIn('đã lưu',self.result('Enrollment').lower())

    def test_known_unavailable_sensor_stays_blocked_after_page_and_attempt_reset(self):
        self.prepare_reference('SV690');self.session('BUOI690')
        self.window.readiness={'ready_for_capture':False,'raw_open_hresult':'0x80070005','reason':'RAW denied'}
        self.window.refresh_all();self.window.show_page('Attendance')
        self.assertFalse(self.window.buttons['at_scan'].isEnabled())
        self.assertEqual(self.window.scanners['Attendance'].phase,'UNAVAILABLE')
        self.window.next_attendance()
        self.assertFalse(self.window.buttons['at_scan'].isEnabled())
        self.assertEqual(self.window.scanners['Attendance'].phase,'UNAVAILABLE')
        self.window.show_page('Quality Analysis')
        self.assertFalse(self.window.buttons['q_capture'].isEnabled())
        self.assertEqual(self.window.scanners['Quality Analysis'].phase,'UNAVAILABLE')
        self.window.show_page('Enrollment');self.check('en_consent');self.window.start_enrollment()
        self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertEqual(self.window.scanners['Enrollment'].phase,'UNAVAILABLE')
        self.assertEqual(len(self.app.db.query('SELECT * FROM templates')),1)
        self.assertFalse(self.app.db.query('SELECT * FROM attendance'))

    def test_automatic_selection_after_student_deletion_clears_old_result_and_consent(self):
        self.prepare_reference('SV701');self.session('BUOI701');self.student('SV702')
        self.window.show_page('Attendance');self.set('at_sid','SV701');self.check('at_consent')
        with patch.object(self.app,'capture',return_value=synthetic_image(27)):
            self.window.attend();self.wait()
        self.assertIn('không khớp',self.result('Attendance').lower())
        self.assertFalse(self.app.db.query('SELECT * FROM attendance'))
        # Equivalent to another app window removing this still-unused student.
        self.app.db.delete_student('SV701');self.window.refresh_all();self.pump()
        self.assertEqual(self.window.get('at_sid'),'SV702')
        self.assertFalse(self.window.checks['at_consent'].isChecked())
        self.assertNotIn('không khớp',self.result('Attendance').lower())

    def test_cancel_after_pilot_event_commit_displays_the_recorded_truth(self):
        self.unlock();self.allow_capture();self.window.show_page('Experiments');self.check('ex_consent')
        event=self.app.db.event
        def commit_then_cancel(kind,status,*args,**kwargs):
            result=event(kind,status,*args,**kwargs)
            if kind=='PILOT_QUALITY' and status=='SUCCESS':self.window.cancel.set()
            return result
        with patch.object(self.app.db,'event',side_effect=commit_then_cancel):
            self.window.pilot_capture();self.wait()
        rows=self.app.db.query("SELECT status FROM events WHERE kind='PILOT_QUALITY'")
        self.assertEqual([r['status'] for r in rows],['SUCCESS'])
        self.assertEqual(self.window.scanners['Experiments'].phase,'SUCCESS')
        self.assertNotIn('hủy',self.result('Experiments').lower())
        self.assertIn('Q',self.result('Experiments'))

    def test_cancel_after_research_trial_commit_keeps_recorded_match_decision(self):
        self.prepare_reference('SV708');self.window.show_page('Experiments')
        authenticate=self.app.authenticate
        for expected,image in (('MATCH',synthetic_image()),('NO_MATCH',synthetic_image(27))):
            with self.subTest(expected=expected):
                self.check('ex_consent')
                def commit_then_cancel(*args,**kwargs):
                    result=authenticate(*args,**kwargs)
                    self.assertEqual(result['status'],expected)
                    self.window.cancel.set()
                    return result
                with patch.object(self.app,'capture',return_value=image),patch.object(self.app,'authenticate',side_effect=commit_then_cancel):
                    self.window.experiment();self.wait()
                recorded=self.app.db.query('SELECT status FROM trials ORDER BY timestamp DESC LIMIT 1')[0]['status']
                self.assertEqual(recorded,expected)
                self.assertEqual(self.window.scanners['Experiments'].phase,'SUCCESS' if expected=='MATCH' else 'FAILED')
                self.assertNotIn('đã hủy',self.result('Experiments').lower())
        self.assertEqual(len(self.app.db.query('SELECT * FROM trials')),2)
        self.assertFalse(self.app.db.query('SELECT * FROM attendance'))

    def test_cancel_after_first_enrollment_sample_discards_draft_and_disables_second(self):
        self.unlock();self.student('SV709');self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent')
        self.window.start_enrollment();add=self.window.draft.add
        def accept_then_cancel(*args,**kwargs):
            result=add(*args,**kwargs)
            self.assertIn('SAMPLE_1_ACCEPTED',result[0]);self.window.cancel.set()
            return result
        with patch.object(self.window.draft,'add',side_effect=accept_then_cancel):
            self.window.capture_enrollment();self.wait()
        self.assertTrue(self.window.draft.done);self.assertEqual(self.window.draft.samples,[])
        self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertEqual(self.window.scanners['Enrollment'].phase,'CANCELLED')
        self.assertFalse(self.app.db.query('SELECT * FROM templates'))
        final=self.app.db.query("SELECT status FROM events WHERE kind='ENROLLMENT_FINAL' ORDER BY id DESC LIMIT 1")[0]['status']
        self.assertEqual(final,'ENROLLMENT_CANCELLED')

if __name__=='__main__':
    import unittest
    unittest.main()
