"""Default six-view Qt journey with injected artificial images; no WBF access."""
from unittest.mock import patch
from qt_test_helpers import QtFixture
from src.sensor import synthetic_image


class MultiViewUI(QtFixture):
    def start(self):
        self.unlock();self.student('MV001');self.allow_capture();self.window.show_page('Enrollment')
        self.check('en_consent');self.window.start_enrollment()

    def test_default_six_capture_journey_shows_each_step_and_saves_only_at_six(self):
        self.start();self.assertEqual(self.window.get('en_count'),'6')
        self.assertEqual(self.window.draft.target_samples,6)
        self.assertFalse(self.window.controls['en_count'].isEnabled())
        self.assertFalse(self.window.buttons['en_start'].isEnabled())
        self.assertEqual(self.window.buttons['en_capture'].kind,'primary')
        for i in range(6):
            self.assertIn(f'{i+1} / 6',self.window.buttons['en_capture'].text())
            with patch.object(self.app,'capture',return_value=synthetic_image()) as capture:
                self.window.capture_enrollment();self.wait()
            self.assertIn(f'Mẫu {i+1} / 6',capture.call_args.kwargs['prompt'])
            if i<5:
                self.assertFalse(self.app.db.query('SELECT 1 FROM templates'))
                self.assertEqual(self.window.scanners['Enrollment'].phase,'IDLE')
                self.assertIn(f'Mẫu {i+2} / 6',self.window.scanners['Enrollment'].detail.text())
                self.assertIn(f'{i+1} / 6',self.result('Enrollment'))
        self.assertEqual(self.window.scanners['Enrollment'].phase,'SUCCESS')
        self.assertIn('6 / 6',self.result('Enrollment'))
        self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertTrue(self.window.buttons['en_start'].isEnabled())
        self.assertTrue(self.window.controls['en_count'].isEnabled())

    def test_six_view_result_explains_when_only_one_reference_meets_threshold(self):
        result={'status':'NO_MATCH','score':.60,'threshold':.75,'Q':80,
                'alignment':{'reference_count':6,'reference_scores':(.94,.60,.5,.4,.3,.2)}}
        text=self.window.result_text(result)
        self.assertIn('1 / 6',text);self.assertIn('ít nhất 2',text)
        self.assertIn('không khớp',text)

    def test_cancel_after_fifth_capture_discards_draft_without_a_template(self):
        self.start()
        for _ in range(5):self.window.capture_enrollment();self.wait()
        self.window.cancel_enrollment()
        self.assertTrue(self.window.draft.done);self.assertEqual(self.window.draft.samples,[])
        self.assertFalse(self.app.db.query('SELECT 1 FROM templates'))
        self.assertFalse(self.window.buttons['en_capture'].isEnabled())
        self.assertIn('Đã hủy',self.result('Enrollment'))
