"""Qt workflow regressions: injected artificial images and temporary DBs only."""
from unittest.mock import patch
import numpy as np
from PySide6.QtWidgets import QInputDialog,QScrollArea
from qt_test_helpers import QtFixture
from src.sensor import SensorError,synthetic_image

class GUIWorkflows(QtFixture):
    def test_fresh_profile_controls_and_cancelled_setup(self):
        self.window.show_page('Enrollment');self.assertFalse(self.window.buttons['en_start'].isEnabled())
        self.window.login();self.assertFalse(self.app.admin);self.assertIsNone(self.app.db.setting('admin_password'))
    def test_setup_mismatch_short_cancel_confirmation_and_success(self):
        for answers in ([('password-one',True),('password-two',True)],[('short',True),('short',True)],[('password-one',True),('',False)]):
            self.attempt(lambda:self.login_answers(answers))
            self.assertFalse(self.app.admin);self.assertIsNone(self.app.db.setting('admin_password'))
        self.unlock();self.window.show_page('Enrollment');self.assertTrue(self.window.buttons['en_start'].isEnabled())
    def test_wrong_existing_password_remains_locked(self):
        self.unlock();self.window.lock()
        self.attempt(lambda:self.login_answers([('wrong',True)]))
        self.window.show_page('Enrollment');self.assertFalse(self.app.admin);self.assertFalse(self.window.buttons['en_start'].isEnabled())
    def test_non_default_student_propagates_to_prebuilt_pages(self):
        self.unlock();self.window.show_page('Enrollment');self.window.show_page('Attendance');self.student('SV809')
        self.assertEqual(self.window.get('en_sid'),'SV809');self.assertEqual(self.window.get('at_sid'),'SV809')
    def test_two_samples_controls_progress_and_success(self):
        self.unlock();self.student();self.allow_capture();self.window.show_page('Enrollment')
        self.set('en_count','2')  # Explicit legacy-sized research protocol.
        self.assertFalse(self.window.buttons['en_capture'].isEnabled());self.check('en_consent');self.window.start_enrollment()
        self.window.capture_enrollment();self.wait();self.assertEqual(len(self.window.draft.samples),1)
        self.assertEqual(self.window.scanners['Enrollment'].phase,'IDLE','A valid first sample is not a failed/retry state')
        self.assertFalse(self.app.db.query('SELECT * FROM templates'));self.assertIn('2',self.window.buttons['en_capture'].text())
        self.window.capture_enrollment();self.wait();self.assertEqual(len(self.app.db.query('SELECT * FROM templates')),1)
        self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertEqual(self.window.scanners['Enrollment'].phase,'SUCCESS')
        old=self.app.db.template('SV009','SCREENING')['template']
        self.window.start_enrollment()
        with patch.object(self.app,'capture',return_value=np.full((80,80),255,np.uint8)):
            for expected in ('RETRY','RETRY','FAILED'):
                self.window.capture_enrollment();self.wait()
                self.assertEqual(self.window.scanners['Enrollment'].phase,expected)
        self.assertTrue(self.window.draft.done);self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertEqual(self.app.db.template('SV009','SCREENING')['template'],old)
    def test_full_non_default_journey_duplicate_closed_and_reopen(self):
        self.unlock();self.student('SV809');self.allow_capture();self.enrollment();self.session('BUOI809')
        self.window.show_page('Attendance');self.check('at_consent');self.assertEqual(self.window.get('at_session'),'BUOI809')
        self.window.attend();self.wait();self.assertEqual(len(self.app.db.query('SELECT * FROM attendance')),1)
        self.assertEqual(self.window.tables['Attendance'].rowCount(),1)
        self.window.attend();self.wait();self.assertEqual(len(self.app.db.query('SELECT * FROM attendance')),1)
        self.assertIn('đã điểm danh',self.result('Attendance').lower());self.app.db.session_status('BUOI809','CLOSED')
        self.assertEqual(self.app.authenticate('SV809','BUOI809')['status'],'SESSION_CLOSED')
        self.window.refresh_all();self.assertFalse(self.window.buttons['at_scan'].isEnabled())
        self.window.close();self.pump();self.window.deleteLater();self.pump()
        from src.attendance import Application
        from src.database import Database
        from src.sensor import SyntheticSensor
        self.app=Application(Database(self.path,'SIMULATION'),SyntheticSensor());self.open_window();self.window.show_page('Attendance')
        self.assertEqual(self.window.tables['Attendance'].rowCount(),1);self.assertFalse(self.app.admin)
    def test_no_consent_creates_no_template_or_attendance(self):
        self.unlock();self.student();self.allow_capture();self.window.show_page('Enrollment');self.attempt(self.window.start_enrollment)
        self.assertIsNone(self.window.draft);self.session();self.window.show_page('Attendance');self.attempt(self.window.attend)
        self.assertFalse(self.app.db.query('SELECT * FROM templates'));self.assertFalse(self.app.db.query('SELECT * FROM attendance'))
    def test_new_student_gets_different_anonymous_participant(self):
        self.unlock();self.student();self.allow_capture();self.enrollment();first=self.window.get('en_pid')
        self.student('SV010');self.window.show_page('Enrollment');self.assertNotEqual(self.window.get('en_pid'),first)
        self.assertFalse(self.window.checks['en_consent'].isChecked())
    def test_cancel_after_capture_never_saves_template(self):
        self.unlock();self.student();self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent');self.window.start_enrollment()
        def capture(cancel,**kwargs):cancel.set();return synthetic_image()
        with patch.object(self.app,'capture',side_effect=capture):self.window.capture_enrollment();self.wait()
        self.assertTrue(self.window.draft.done);self.assertFalse(self.app.db.query('SELECT * FROM templates'))
    def test_raw_error_is_actionable_in_enrollment(self):
        self.unlock();self.student();self.allow_capture();self.window.show_page('Enrollment');self.check('en_consent');self.window.start_enrollment()
        with patch.object(self.app,'capture',side_effect=SensorError('RAW 0x80070005')):self.window.capture_enrollment();self.wait()
        self.assertIn('0x80070005',self.result('Enrollment'));self.assertFalse(self.app.db.query('SELECT * FROM templates'));self.assertFalse(self.window.busy)
    def test_small_window_all_pages_reachable_by_scroll(self):
        self.window.resize(1024,768)
        for page in ('Enrollment','Experiments','Settings','Quality Analysis'):
            self.window.show_page(page);self.pump(.03);self.assertEqual(self.window.current,page)
            areas=[a for a in self.window.findChildren(QScrollArea) if a.isVisible()];self.assertTrue(areas)
            for area in areas:
                bar=area.verticalScrollBar();bar.setValue(bar.maximum());self.pump();self.assertEqual(bar.value(),bar.maximum())
    def test_real_product_has_no_synthetic_settings_or_mode_switch(self):
        self.window.show_page('Settings');self.assertNotIn('set_seed',self.window.controls)
        self.assertNotIn('MÔ PHỎNG',self.text().upper())
        from PySide6.QtWidgets import QPushButton
        self.assertFalse(any('đổi nguồn' in b.text().lower() or 'mô phỏng' in b.text().lower() for b in self.window.findChildren(QPushButton)))
    def test_translated_options_map_to_service_values(self):
        self.window.show_page('Enrollment');self.assertEqual(self.window.get('en_method'),'SCREENING')
        self.assertEqual(self.window.get('en_phase'),'pilot');self.window.show_page('Attendance');self.assertEqual(str(self.window.get('at_level')),'3')
    def test_claimed_identity_selection_is_synchronized_across_pages(self):
        self.unlock();self.student('SV090')
        for page in ('Enrollment','Attendance','Experiments'):self.window.show_page(page)
        self.assertEqual(self.window.get('en_sid'),'SV090');self.assertEqual(self.window.get('at_sid'),'SV090');self.assertEqual(self.window.get('ex_sid'),'SV090')
    def test_active_enrollment_blocks_template_deletion(self):
        self.unlock();self.student();self.window.show_page('Enrollment');self.check('en_consent');self.window.start_enrollment()
        self.assertFalse(self.window.buttons['en_delete'].isEnabled());self.assertIsInstance(self.attempt(self.window.delete_fingerprint),ValueError)
        self.assertFalse(self.app.db.query('SELECT * FROM templates'))
    def test_injected_different_identity_displays_no_match(self):
        self.unlock();self.student();self.allow_capture();self.enrollment();self.session();self.window.show_page('Attendance');self.check('at_consent')
        with patch.object(self.app,'capture',return_value=synthetic_image(27)):self.window.attend();self.wait()
        self.assertIn('không khớp',self.result('Attendance').lower());self.assertFalse(self.app.db.query('SELECT * FROM attendance'))

if __name__=='__main__':
    import unittest
    unittest.main()
